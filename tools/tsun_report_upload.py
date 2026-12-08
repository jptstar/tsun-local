#!/usr/bin/env python3
# Copyright (C) 2026 Jean-Philippe TESTART (jptstar)
# SPDX-License-Identifier: GPL-3.0-or-later

"""Canonical privacy-safe uploader for TSUN Local diagnostic reports.

This module owns the complete desktop/observer upload path: local privacy
validation, optional model association, HTTPS submission and bounded retries for
transient failures.  Keeping those responsibilities here avoids runtime monkey
patching and guarantees that every caller uses the same retry/privacy policy.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import socket
import time
from typing import Any, Callable, Iterable, Sequence
from urllib import error, request

REPORT_UPLOAD_URL = "https://tsun-local-reports-uploader.jp-810.workers.dev/report"
MAX_REPORT_BYTES = 524288
DEFAULT_TIMEOUT = 20.0

DEFAULT_UPLOAD_ATTEMPTS = 5
DEFAULT_RETRY_DELAYS = (0.75, 2.0, 5.0, 10.0)
MAX_RETRY_AFTER_SECONDS = 30.0
RETRYABLE_HTTP_STATUS = frozenset({408, 425, 429, 500, 502, 503, 504})

FORBIDDEN_KEYS = frozenset(
    {
        "monitor_sn",
        "monitor_serial",
        "serial_number",
        "logger_ip",
        "ip_address",
        "mac",
        "mac_address",
        "ssid",
        "password",
        "wifi_password",
        "token",
        "access_token",
        "refresh_token",
        "email",
        "e_mail",
        # Tuya credentials must never reach the upload service even if a future
        # probe accidentally adds them to the JSON structure.
        "device_id",
        "dev_id",
        "local_key",
        "localkey",
        "tuya_local_key",
    }
)

_DEVICE_SUFFIX_RE = re.compile(r"^(?P<model>.+?)\s+[xX×]\s*(?P<quantity>\d{1,2})$")
_DEVICE_PREFIX_RE = re.compile(r"^(?P<quantity>\d{1,2})\s*[xX×]\s*(?P<model>.+)$")
_MODEL_POWER_RE = re.compile(
    r"^TSOL-(?:MS|MX|MP|MG|ML)(?P<power>\d{3,4})(?:D(?:-T)?|Elite|Lite)?$",
    re.IGNORECASE,
)


class ReportUploadError(RuntimeError):
    """Raised when a report cannot be safely submitted."""


def _assert_string(value: str, name: str, max_length: int) -> str:
    if not isinstance(value, str):
        raise ReportUploadError(f"{name} must be text")
    cleaned = value.strip()
    if len(cleaned) > max_length:
        raise ReportUploadError(f"{name} is too long")
    return cleaned


def _find_forbidden_key(value: Any, path: str = "$", depth: int = 0) -> str | None:
    if depth > 40:
        raise ReportUploadError("diagnostic nesting is too deep")
    if isinstance(value, list):
        for index, child in enumerate(value):
            found = _find_forbidden_key(child, f"{path}[{index}]", depth + 1)
            if found:
                return found
        return None
    if not isinstance(value, dict):
        return None
    for key, child in value.items():
        key_text = str(key)
        if key_text.lower() in FORBIDDEN_KEYS:
            return f"{path}.{key_text}"
        found = _find_forbidden_key(child, f"{path}.{key_text}", depth + 1)
        if found:
            return found
    return None


def validate_diagnostic(diagnostic: Any) -> dict[str, Any]:
    """Validate one diagnostic before any network transmission occurs."""
    if not isinstance(diagnostic, dict):
        raise ReportUploadError("diagnostic JSON must contain an object")
    forbidden = _find_forbidden_key(diagnostic)
    if forbidden:
        raise ReportUploadError(f"diagnostic contains a forbidden privacy field: {forbidden}")
    return diagnostic


def load_diagnostic(path: Path) -> dict[str, Any]:
    """Load one local diagnostic and apply the local privacy gate."""
    path = Path(path)
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise ReportUploadError(f"cannot read diagnostic file: {path.name}") from exc
    if size <= 0:
        raise ReportUploadError(f"diagnostic file is empty: {path.name}")
    if size > MAX_REPORT_BYTES:
        raise ReportUploadError(f"diagnostic file is too large: {path.name}")
    try:
        diagnostic = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ReportUploadError(f"diagnostic file is not valid JSON: {path.name}") from exc
    return validate_diagnostic(diagnostic)


def parse_declared_devices(text: str) -> list[dict[str, Any]]:
    """Parse and merge a human-entered inverter inventory."""
    if not isinstance(text, str):
        raise ReportUploadError("device list must be text")

    merged: dict[str, dict[str, Any]] = {}
    for raw_line in text.replace(";", "\n").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        model = line
        quantity = 1
        match = _DEVICE_SUFFIX_RE.match(line) or _DEVICE_PREFIX_RE.match(line)
        if match:
            model = match.group("model").strip()
            quantity = int(match.group("quantity"))

        model = _assert_string(model, "device model", 80)
        if not model:
            raise ReportUploadError("device model cannot be empty")
        if not 1 <= quantity <= 99:
            raise ReportUploadError("device quantity must be between 1 and 99")

        key = model.casefold()
        if key in merged:
            new_quantity = int(merged[key]["quantity"]) + quantity
            if new_quantity > 99:
                raise ReportUploadError(f"device quantity exceeds 99 for {model}")
            merged[key]["quantity"] = new_quantity
        else:
            if len(merged) >= 50:
                raise ReportUploadError("too many different device models")
            merged[key] = {"model": model, "quantity": quantity}

    return sorted(merged.values(), key=lambda item: str(item["model"]).casefold())


def _model_nominal_power(model: str) -> int | None:
    match = _MODEL_POWER_RE.fullmatch(model.strip())
    return int(match.group("power")) if match else None


def _verified_tsun_capture(diagnostic: dict[str, Any]) -> bool:
    """Trust inventory matching only after a real, complete TSUN protocol exchange.

    A Tuya LAN discovery, an unresolved host or a read of another vendor's
    logger is not evidence that it is the user's declared TSUN microinverter.
    This check intentionally does not affect raw capture or read-only probes.
    """
    metadata = diagnostic.get("metadata")
    summary = diagnostic.get("capture_summary")
    if not isinstance(metadata, dict) or not isinstance(summary, dict):
        return False
    if str(metadata.get("detected_protocol") or "").lower() not in {
        "1511", "02b0", "1097"
    }:
        return False
    if metadata.get("protocol_validation_status") != "validated":
        return False
    if not (
        type(summary.get("successful_block_reads")) is int
        and summary["successful_block_reads"] > 0
        and type(summary.get("unique_raw_registers")) is int
        and summary["unique_raw_registers"] > 0
    ):
        return False
    logger_web = diagnostic.get("logger_web")
    if isinstance(logger_web, dict):
        web_summary = logger_web.get("summary")
        if isinstance(web_summary, dict):
            raw_profile = str(web_summary.get("logger_raw_profile") or "").lower()
            if "deye" in raw_profile:
                return False
    return True


def _diagnostic_rated_power(diagnostic: dict[str, Any]) -> int | None:
    if not _verified_tsun_capture(diagnostic):
        return None
    measurements = diagnostic.get("decoded_known_measurements")
    if not isinstance(measurements, dict):
        return None
    for key in ("rated_power", "max_designed_power"):
        value = measurements.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        if not 0 < value < 20001:
            continue
        rounded = round(value)
        if 1 <= rounded <= 20000:
            return rounded
    return None


def _expanded_declared_models(
    declared_devices: Iterable[dict[str, Any]],
) -> list[str]:
    result: list[str] = []
    for index, item in enumerate(declared_devices):
        if not isinstance(item, dict):
            raise ReportUploadError(f"declared device {index + 1} is invalid")
        model = _assert_string(str(item.get("model", "")), "device model", 80)
        if not model:
            raise ReportUploadError("device model cannot be empty")
        try:
            quantity = int(item.get("quantity", 1))
        except (TypeError, ValueError) as exc:
            raise ReportUploadError("device quantity must be an integer") from exc
        if not 1 <= quantity <= 99:
            raise ReportUploadError("device quantity must be between 1 and 99")
        result.extend([model] * quantity)
        if len(result) > 99:
            raise ReportUploadError("too many declared inverter units")
    return result


def _pop_model(remaining: list[str], model: str) -> bool:
    wanted = model.casefold()
    for index, candidate in enumerate(remaining):
        if candidate.casefold() == wanted:
            remaining.pop(index)
            return True
    return False


def _annotate_model(diagnostic: dict[str, Any], model: str, method: str) -> None:
    metadata = diagnostic.setdefault("metadata", {})
    if not isinstance(metadata, dict):
        raise ReportUploadError("diagnostic metadata must contain an object")
    metadata["model_supplied_by_user"] = model
    metadata["model_assignment"] = {
        "source": "declared_inventory",
        "method": method,
        "confidence": "unambiguous",
    }


def associate_declared_models(
    diagnostics: list[dict[str, Any]],
    declared_devices: Iterable[dict[str, Any]],
) -> dict[int, str]:
    """Associate inventory only when the evidence is unambiguous.

    Extra LAN diagnostics are allowed, but discovery order and matching device
    counts are *never* used as identity proof.  Only validated TSUN reads with
    a matching nominal rated power can inherit an inventory model.  Untested
    Tuya, offline, Deye and ambiguous devices remain unassigned, even when they
    are the only discovered network device.

    If fewer diagnostics than declared units are present, assignment is disabled
    because evidence is incomplete.
    """
    remaining = _expanded_declared_models(declared_devices)
    for diagnostic in diagnostics:
        metadata = diagnostic.get("metadata")
        if isinstance(metadata, dict):
            previous = metadata.get("model_assignment")
            if isinstance(previous, dict) and previous.get("source") == "declared_inventory":
                metadata.pop("model_assignment")
                metadata["model_supplied_by_user"] = None

    if not diagnostics or not remaining or len(remaining) > len(diagnostics):
        return {}

    unresolved: set[int] = set(range(len(diagnostics)))
    assignments: dict[int, str] = {}

    for index, diagnostic in enumerate(diagnostics):
        metadata = diagnostic.get("metadata")
        existing = (
            metadata.get("model_supplied_by_user")
            if isinstance(metadata, dict)
            else None
        )
        if isinstance(existing, str) and existing.strip():
            model = existing.strip()
            if not _pop_model(remaining, model):
                return {}
            unresolved.discard(index)
            assignments[index] = model

    captures_by_power: dict[int, list[int]] = {}
    for index in sorted(unresolved):
        rated = _diagnostic_rated_power(diagnostics[index])
        if rated is not None:
            captures_by_power.setdefault(rated, []).append(index)

    for rated, indices in captures_by_power.items():
        candidates = [model for model in remaining if _model_nominal_power(model) == rated]
        if len(indices) > len(candidates) or len({model.casefold() for model in candidates}) != 1:
            continue
        model = candidates[0]
        for index in indices:
            _annotate_model(diagnostics[index], model, "rated_power_match")
            assignments[index] = model

    return assignments


def annotate_report_files(
    paths: Iterable[Path],
    declared_devices: Iterable[dict[str, Any]],
) -> dict[Path, str]:
    """Persist safe per-report model links before upload when resolvable."""
    path_list = [Path(path) for path in paths]
    device_list = list(declared_devices)
    if not path_list or not device_list:
        return {}
    diagnostics = [load_diagnostic(path) for path in path_list]
    previous_metadata = [
        dict(doc["metadata"]) if isinstance(doc.get("metadata"), dict) else None
        for doc in diagnostics
    ]
    assignments = associate_declared_models(diagnostics, device_list)
    result: dict[Path, str] = {}
    for index, path in enumerate(path_list):
        if index in assignments:
            result[path] = assignments[index]
        if diagnostics[index].get("metadata") == previous_metadata[index]:
            continue
        diagnostic = validate_diagnostic(diagnostics[index])
        encoded = (json.dumps(diagnostic, ensure_ascii=False, indent=2) + "\n").encode(
            "utf-8"
        )
        if len(encoded) > MAX_REPORT_BYTES:
            raise ReportUploadError(
                f"diagnostic file is too large after model annotation: {path.name}"
            )
        temporary = path.with_suffix(path.suffix + ".model.tmp")
        try:
            temporary.write_bytes(encoded)
            temporary.replace(path)
        except OSError as exc:
            raise ReportUploadError(f"cannot annotate diagnostic file: {path.name}") from exc
        finally:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass
    return result


def build_payload(
    diagnostic: dict[str, Any],
    *,
    consent: bool,
    tester_name: str = "",
    declared_devices: Iterable[dict[str, Any]] = (),
) -> dict[str, Any]:
    """Build the exact schema accepted by the report upload Worker."""
    if consent is not True:
        raise ReportUploadError("explicit consent is required")
    diagnostic = validate_diagnostic(diagnostic)
    name = _assert_string(tester_name, "tester name", 80)

    devices: list[dict[str, Any]] = []
    for index, item in enumerate(declared_devices):
        if not isinstance(item, dict):
            raise ReportUploadError(f"declared device {index + 1} is invalid")
        model = _assert_string(str(item.get("model", "")), "device model", 80)
        if not model:
            raise ReportUploadError("device model cannot be empty")
        try:
            quantity = int(item.get("quantity", 1))
        except (TypeError, ValueError) as exc:
            raise ReportUploadError("device quantity must be an integer") from exc
        if not 1 <= quantity <= 99:
            raise ReportUploadError("device quantity must be between 1 and 99")
        devices.append({"model": model, "quantity": quantity})
    if len(devices) > 50:
        raise ReportUploadError("too many different device models")

    return {
        "schema_version": 1,
        "consent": True,
        "tester_profile": {
            "name": name,
            "declared_devices": devices,
        },
        "diagnostic": diagnostic,
    }


def _server_error_message(exc: error.HTTPError) -> str:
    try:
        raw = exc.read(4096)
        body = json.loads(raw.decode("utf-8", errors="replace"))
        message = body.get("error") if isinstance(body, dict) else None
    except (AttributeError, OSError, ValueError, UnicodeError):
        message = None
    if isinstance(message, str) and message.strip():
        return message.strip()
    return f"HTTP {exc.code}"


def upload_diagnostic(
    diagnostic: dict[str, Any],
    *,
    consent: bool,
    tester_name: str = "",
    declared_devices: Iterable[dict[str, Any]] = (),
    endpoint: str = REPORT_UPLOAD_URL,
    timeout: float = DEFAULT_TIMEOUT,
    user_agent: str = "TSUN-Local-Diagnostic",
) -> dict[str, Any]:
    """Perform one HTTPS upload attempt and return the server receipt."""
    payload = build_payload(
        diagnostic,
        consent=consent,
        tester_name=tester_name,
        declared_devices=declared_devices,
    )
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(body) > MAX_REPORT_BYTES:
        raise ReportUploadError("report is too large after adding upload metadata")

    req = request.Request(
        endpoint,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": user_agent,
        },
    )
    try:
        with request.urlopen(req, timeout=timeout) as response:
            response_body = response.read(MAX_REPORT_BYTES + 1)
    except error.HTTPError as exc:
        raise ReportUploadError(f"upload rejected: {_server_error_message(exc)}") from exc
    except (error.URLError, TimeoutError, socket.timeout, OSError) as exc:
        raise ReportUploadError("upload service is unreachable") from exc

    if len(response_body) > MAX_REPORT_BYTES:
        raise ReportUploadError("upload service returned an invalid response")
    try:
        result = json.loads(response_body.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ReportUploadError("upload service returned invalid JSON") from exc
    if not isinstance(result, dict) or result.get("ok") is not True:
        message = result.get("error") if isinstance(result, dict) else None
        raise ReportUploadError(str(message or "upload failed"))
    if not isinstance(result.get("report_id"), str):
        raise ReportUploadError("upload service did not return a report ID")
    return result


def _is_retryable(exc: ReportUploadError) -> bool:
    cause = exc.__cause__
    if isinstance(cause, error.HTTPError):
        return int(cause.code) in RETRYABLE_HTTP_STATUS
    return isinstance(cause, (error.URLError, TimeoutError, socket.timeout, OSError))


def _retry_after_seconds(exc: ReportUploadError) -> float | None:
    cause = exc.__cause__
    if not isinstance(cause, error.HTTPError):
        return None
    headers = getattr(cause, "headers", None) or getattr(cause, "hdrs", None)
    if headers is None:
        return None
    try:
        raw = headers.get("Retry-After")
    except (AttributeError, TypeError):
        return None
    if raw is None:
        return None
    try:
        delay = float(str(raw).strip())
    except (TypeError, ValueError):
        return None
    if delay < 0:
        return None
    return min(delay, MAX_RETRY_AFTER_SECONDS)


def _retry_delay(
    exc: ReportUploadError,
    *,
    attempt: int,
    retry_delays: Sequence[float],
) -> float:
    retry_after = _retry_after_seconds(exc)
    if retry_after is not None:
        return retry_after
    if not retry_delays:
        return 0.0
    delay_index = min(attempt - 1, len(retry_delays) - 1)
    return max(0.0, float(retry_delays[delay_index]))


def _final_transient_message(exc: ReportUploadError, *, path: Path, attempts: int) -> str:
    cause = exc.__cause__
    if isinstance(cause, error.HTTPError):
        status = int(cause.code)
        if status == 429:
            stage = "Upload service reached but rate-limited (HTTP 429)"
        else:
            stage = f"Upload service reached but temporarily unavailable (HTTP {status})"
    else:
        stage = "Network/timeout: upload service could not be reached"
    return (
        f"{stage} after {attempts} attempts. "
        f"The diagnostic report is still saved locally as {Path(path).name}. "
        "Retry later or use the email fallback."
    )


def upload_file(
    path: Path,
    *,
    consent: bool,
    tester_name: str = "",
    declared_devices: Iterable[dict[str, Any]] = (),
    endpoint: str = REPORT_UPLOAD_URL,
    timeout: float = DEFAULT_TIMEOUT,
    user_agent: str = "TSUN-Local-Diagnostic",
    attempts: int = DEFAULT_UPLOAD_ATTEMPTS,
    retry_delays: Sequence[float] = DEFAULT_RETRY_DELAYS,
    sleep: Callable[[float], None] = time.sleep,
    on_retry: Callable[[int, int, float], None] | None = None,
) -> dict[str, Any]:
    """Load once, then retry only safe transient HTTPS failures.

    Permanent local validation/client errors are never retried.  The report file
    is never deleted or rewritten by this function, so a final network failure
    always leaves a local fallback available.
    """
    if attempts < 1:
        raise ValueError("attempts must be at least 1")

    local_path = Path(path)
    diagnostic = load_diagnostic(local_path)

    for attempt in range(1, attempts + 1):
        try:
            return upload_diagnostic(
                diagnostic,
                consent=consent,
                tester_name=tester_name,
                declared_devices=declared_devices,
                endpoint=endpoint,
                timeout=timeout,
                user_agent=user_agent,
            )
        except ReportUploadError as exc:
            if not _is_retryable(exc):
                raise
            if attempt >= attempts:
                raise ReportUploadError(
                    _final_transient_message(exc, path=local_path, attempts=attempts)
                ) from exc
            delay = _retry_delay(exc, attempt=attempt, retry_delays=retry_delays)
            if on_retry is not None:
                on_retry(attempt, attempts, delay)
            if delay > 0:
                sleep(delay)

    raise AssertionError("unreachable")
