#!/usr/bin/env python3
# Copyright (C) 2026 Jean-Philippe TESTART (jptstar)
# SPDX-License-Identifier: GPL-3.0-or-later

"""Standalone, privacy-safe, strictly read-only TSUN hardware dump tool.

The tool uses only the Python standard library. It supports the local TSUN
protocol families currently researched by TSUN Local: 1511, 02B0, 1097 and experimental 3026.

Discovery deliberately uses several independent read-only paths because TSUN
logger generations do not all answer the same discovery service reliably:
UDP 48899, bounded TCP 8899 scanning, local HTTP identity pages, an AP identity
probe with logger SN=0, and passive Tuya/ThingClips LAN detection on UDP
6666/6667/7000 plus TCP 6668. No inverter configuration write operation is
implemented anywhere in this file.
"""

from __future__ import annotations

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime, timezone
import errno
import hashlib
import http.client
from html.parser import HTMLParser
from ipaddress import IPv4Address, IPv4Network, ip_network
import json
import locale
import math
import os
from pathlib import Path
import re
import select
import socket
import sys
import time
from typing import Any, Callable, Iterable
from urllib.parse import urljoin, urlsplit
import urllib.error
import urllib.request


TOOL_VERSION = "2.9.3"
DUMP_FORMAT = "tsun-local-hardware-dump"
SCHEMA_VERSION = 3
SOURCE_URL = "https://raw.githubusercontent.com/jptstar/tsun-local/main/tools/tsun_dump.py"
REPORT_EMAIL = "dev@jptstar.com"
REPORT_UPLOAD_URL = "https://tsun-local-reports-uploader.jp-810.workers.dev/report"
REPORT_UPLOAD_MAX_BYTES = 524288
REPORT_UPLOAD_TIMEOUT = 20.0
REPORT_UPLOAD_FORBIDDEN_KEYS = frozenset(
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
    }
)

UPDATE_RELEASE_BASE = (
    "https://github.com/jptstar/tsun-local/releases/download/diagnostic-latest"
)
UPDATE_MANIFEST_URL = f"{UPDATE_RELEASE_BASE}/update.json"
UPDATE_TIMEOUT = 3.0
UPDATE_MAX_MANIFEST_BYTES = 64 * 1024
UPDATE_MAX_ASSET_BYTES = 150 * 1024 * 1024
UPDATE_COMPONENT_DUMP = "dump"
UPDATE_COMPONENT_WINDOWS_GUI = "windows_gui"

DEFAULT_PORT = 8899
DEFAULT_DISCOVERY_PORT = 48899
TUYA_TCP_PORT = 6668
TUYA_UDP_PORTS = (6666, 6667, 7000)
TUYA_DISCOVERY_MAX_PACKET = 65535
TUYA_DISCOVERY_TIMEOUT_CAP = 3.0
DEFAULT_DISCOVERY_TIMEOUT = 4.0
DEFAULT_TCP_SCAN_TIMEOUT = 0.45
DEFAULT_HTTP_SCAN_TIMEOUT = 0.35
DEFAULT_HTTP_PAGE_TIMEOUT = 1.5
DEFAULT_TIMEOUT = 6.0
DEFAULT_DISCOVERY_CONCURRENCY = 64
DEFAULT_SNAPSHOTS = 3
DEFAULT_SNAPSHOT_INTERVAL = 3.0
MAX_MODBUS_REGISTERS_PER_READ = 16
MAX_HTTP_PAGE_SIZE = 512 * 1024
MAX_LOGGER_WEB_PATHS = 24
MIN_SCAN_PREFIX = 24
PROTOCOL_PROBE_RETRIES = 3
PROTOCOL_RETRY_DELAY = 0.4
CHARACTERIZATION_REPEATS = 3
CHARACTERIZATION_CONTROL_REPEATS = 2
CHARACTERIZATION_TIMEOUT_CAP = 2.0
CHARACTERIZATION_MARKER_WAIT = 1.0
CHARACTERIZATION_DELAY = 0.15
SHORT_LOGGER_MARKERS = (b"\x05\x00", b"\x06\x00")
VALIDATED_PROTOCOLS = ("1511", "02b0", "1097")
EXPERIMENTAL_PROTOCOLS = ("3026",)
SUPPORTED_PROTOCOLS = (*VALIDATED_PROTOCOLS, *EXPERIMENTAL_PROTOCOLS)

# Probe catalogs are deliberately capability-based.  Public diagnostics expose
# protocol/framing names only, never the names of third-party implementations.
RESEARCH_PROBE_TIMEOUT_CAP = 2.0
RESEARCH_PROBE_DELAY = 0.12
RESEARCH_PASSIVE_WAIT = 0.25
V5_COMMAND_RESPONSE_CONTROLS = (0x1510, 0x0510)
LOCAL_PROBE_CATALOG: tuple[dict[str, Any], ...] = (
    {
        "id": "local_1511_min",
        "maturity": "validated",
        "protocol": "1511",
        "envelope": "solarman_v5",
        "kind": "native_1511",
        "sensor_list": 0x0000,
        "address_tag": 0xA1,
        "native_function": 0x01,
        "start": 0x0BB8,
        "count": 1,
        "sequence_mode": "legacy_zero",
    },
    {
        "id": "local_02b0_min",
        "maturity": "validated",
        "protocol": "02b0",
        "envelope": "solarman_v5",
        "kind": "modbus_rtu",
        "function": 0x03,
        "sensor_list": 0x02B0,
        "start": 0x3000,
        "count": 1,
        "sequence_mode": "legacy_zero",
    },
    {
        "id": "local_1097_min",
        "maturity": "validated",
        "protocol": "1097",
        "envelope": "solarman_v5",
        "kind": "modbus_rtu",
        "function": 0x03,
        "sensor_list": 0x1097,
        "start": 0x1100,
        "count": 1,
        "sequence_mode": "legacy_zero",
    },
    {
        "id": "local_3026_min",
        "maturity": "experimental",
        "protocol": "3026",
        "envelope": "solarman_v5",
        "kind": "modbus_rtu",
        "function": 0x03,
        "sensor_list": 0x3026,
        "start": 0x0000,
        "count": 1,
        "sequence_mode": "legacy_zero",
    },
)

# Broader read-only fingerprints are attempted only after the validated/local
# path failed.  They intentionally reproduce known protocol transactions rather
# than associating a probe with a product, project or integration name.
RESEARCH_PROBE_CATALOG: tuple[dict[str, Any], ...] = (
    {
        "id": "v5_02b0_full",
        "maturity": "research",
        "protocol": "02b0",
        "envelope": "solarman_v5",
        "kind": "modbus_rtu",
        "function": 0x03,
        "sensor_list": 0x02B0,
        "start": 0x3000,
        "count": 48,
        "sequence_mode": "adaptive",
    },
    {
        "id": "v5_1097_identity",
        "maturity": "research",
        "protocol": "1097",
        "envelope": "solarman_v5",
        "kind": "modbus_rtu",
        "function": 0x03,
        "sensor_list": 0x1097,
        "start": 0x1000,
        "count": 16,
        "sequence_mode": "adaptive",
    },
    {
        "id": "v5_3026_full",
        "maturity": "research",
        "protocol": "3026",
        "envelope": "solarman_v5",
        "kind": "modbus_rtu",
        "function": 0x03,
        "sensor_list": 0x3026,
        "start": 0x0000,
        "count": 45,
        "sequence_mode": "adaptive",
    },
    {
        "id": "v5_1511_full",
        "maturity": "research",
        "protocol": "1511",
        "envelope": "solarman_v5",
        "kind": "native_1511",
        "sensor_list": 0x1511,
        "address_tag": 0xA1,
        "native_function": 0x01,
        "start": 0x0BB8,
        "count": 32,
        "sequence_mode": "adaptive",
    },
)

# Extra probes are useful for difficult full captures but are not part of the
# automatic minimal fallback.  Only Modbus read functions are allowed.
RESEARCH_EXTENDED_PROBE_CATALOG: tuple[dict[str, Any], ...] = (
    {
        "id": "v5_02b0_fc04_min",
        "maturity": "research",
        "protocol": "02b0",
        "envelope": "solarman_v5",
        "kind": "modbus_rtu",
        "function": 0x04,
        "sensor_list": 0x02B0,
        "start": 0x3000,
        "count": 1,
        "sequence_mode": "adaptive",
    },
    {
        "id": "v5_1097_fc04_min",
        "maturity": "research",
        "protocol": "1097",
        "envelope": "solarman_v5",
        "kind": "modbus_rtu",
        "function": 0x04,
        "sensor_list": 0x1097,
        "start": 0x1100,
        "count": 1,
        "sequence_mode": "adaptive",
    },
)

TSUN_INVERTER_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("GEN3 · 1 in 1", ("TSOL-MS300", "TSOL-MS350", "TSOL-MS400", "TSOL-MX400", "TSOL-MX450")),
    ("GEN4 · 1097", ("TSOL-MX500", "TSOL-MX3000D", "TSOL-MX3000D-T")),
    ("GEN3 · 2 in 1", ("TSOL-MS600", "TSOL-MS700", "TSOL-MS800", "TSOL-MX800", "TSOL-MX900", "TSOL-MX1000", "TSOL-MX800Elite", "TSOL-MX800Lite")),
    ("GEN3 · 4 in 1", ("TSOL-MS1600", "TSOL-MS1800", "TSOL-MS2000", "TSOL-MX2250")),
    ("6 in 1 · single phase · generation unconfirmed", ("TSOL-MX2400D", "TSOL-MX2500D", "TSOL-MX2700D", "TSOL-MX3300D")),
    ("6 in 1 · three phase · generation unconfirmed", ("TSOL-MX2400D-T", "TSOL-MX2500D-T", "TSOL-MX2700D-T", "TSOL-MX3300D-T")),
    ("TITAN", ("TSOL-MS3000", "TSOL-MP2250", "TSOL-MP3000", "TSOL-MP3680", "TSOL-MP3750", "TSOL-MP4000", "TSOL-MP4600", "TSOL-MP5000", "TSOL-MP6000")),
    ("MG · high-power PV", ("TSOL-MG700", "TSOL-MG750", "TSOL-MG800", "TSOL-MG1400", "TSOL-MG1500", "TSOL-MG1600", "TSOL-MG2800", "TSOL-MG3000", "TSOL-MG3200")),
    ("ML · AC module", ("TSOL-ML500",)),
    ("Partner hardware", ("Sunology PLAY 2",)),
)
TSUN_INVERTER_MODELS: tuple[str, ...] = tuple(
    model for _group, models in TSUN_INVERTER_GROUPS for model in models
)
PROFILE_DIR_NAME = "TSUN Local Diagnostic"
PROFILE_FILE_NAME = "upload_profile.json"

DISCOVERY_MESSAGES = (
    b"WIFIKIT-214028-READ",
    b"HF-A11ASSISTHREAD",
    b"devicelinkfind",
)
LOGGER_AT_DISCOVERY_MESSAGES = (
    b"WIFIKIT-214028-READ",
    b"HF-A11ASSISTHREAD",
)
LOGGER_DNS_QUERY = b"AT+WSDNS\n"
LOGGER_AT_QUIT = b"AT+Q\n"
LOGGER_AT_MAX_RESPONSE = 2048
LOGGER_JS_RESEARCH_FUNCTIONS = (
    "sta_form_apply",
    "step_setting_apply",
    "server_setting_apply",
    "sw_upload_apply",
    "yzsw_upload_apply",
    "internetSet",
    "wirelessSet",
)
MAX_JS_FUNCTION_BODY = 6000
LOGGER_STATUS_PATHS = ("/index_cn.html", "/index.html", "/status.html", "/")
LOGGER_PROFILE_PATHS = ("/hide_set_edit.html",)
LOGGER_RESEARCH_PATHS = (
    "/wireless.html",
    "/wizard.html",
    "/remote.html",
    "/update.html",
    "/invupdate.html",
)
LOGGER_WEB_CAPTURE_PATHS = (
    *LOGGER_STATUS_PATHS,
    *LOGGER_PROFILE_PATHS,
    *LOGGER_RESEARCH_PATHS,
)
LOGGER_WEB_AUTH = base64.b64encode(b"admin:admin").decode("ascii")
_ALLOWED_WEB_SUFFIXES = (".htm", ".html", ".shtml", ".xhtml", ".cgi", ".asp")
_WEB_ACTION_TOKENS = (
    "reboot", "restart", "reset", "factory", "restore", "upgrade",
    "update", "flash", "upload", "delete", "format", "erase",
)

_SERIAL_TOKEN = re.compile(r"(?<!\d)(\d{8,10})(?!\d)")
_SAFE_NAME = re.compile(r"[^a-z0-9._-]+")
_FIRMWARE_PROTOCOL_TOKEN = re.compile(
    r"(?:^|[_-])(1511|1097|02b0|3026)(?=[_-]|$)", re.IGNORECASE
)
_FIRMWARE_PATTERNS = (
    re.compile(
        r"\b(?:webdata|cover)[_-]ver\s*[:=]\s*[\"']"
        r"([A-Za-z0-9][A-Za-z0-9._-]{1,79})",
        re.IGNORECASE,
    ),
    re.compile(
        r"firmware\s*version[^A-Za-z0-9]+"
        r"([A-Za-z0-9][A-Za-z0-9._-]{1,79})",
        re.IGNORECASE,
    ),
)
_LOGGER_SN_PATTERNS = (
    re.compile(
        r"\bcover[_-]mid\b[\s\S]{0,160}?([1-9]\d{7,9})",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:device|logger|monitor)[_-]?(?:serial(?:_number)?|sn)\b"
        r"[\s\S]{0,160}?([1-9]\d{7,9})",
        re.IGNORECASE,
    ),
    re.compile(r"\bAP_([1-9]\d{7,9})\b", re.IGNORECASE),
)

_MAC_TOKEN = re.compile(
    r"\b([0-9A-F]{2})[:-]([0-9A-F]{2})[:-]([0-9A-F]{2})[:-]"
    r"([0-9A-F]{2})[:-]([0-9A-F]{2})[:-]([0-9A-F]{2})\b",
    re.IGNORECASE,
)
_IPV4_TOKEN = re.compile(
    r"(?<!\d)(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}"
    r"(?:25[0-5]|2[0-4]\d|1?\d?\d)(?!\d)"
)
_EMAIL_TOKEN = re.compile(
    r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE
)
_INVERTER_SERIAL_PATTERNS = (
    re.compile(
        r"\bwebdata[_-]sn\s*[:=]\s*[\"']\s*"
        r"([A-Za-z0-9][A-Za-z0-9_-]{3,63})\s*[\"']",
        re.IGNORECASE,
    ),
    re.compile(
        r"\binverter[_-]?(?:serial(?:_number)?|sn)\b\s*[:=]\s*[\"']\s*"
        r"([A-Za-z0-9][A-Za-z0-9_-]{3,63})\s*[\"']",
        re.IGNORECASE,
    ),
)
_RAW_PROFILE_PATTERNS = (
    re.compile(
        r"\binv_tp\b\s*[:=]\s*[\"']\s*([^\"']{1,127}?)\s*[\"']",
        re.IGNORECASE,
    ),
)

_LOGGER_PROFILE_PAIR_PATTERN = re.compile(
    r"(?P<id>\d{1,6})\s*:\s*(?P<name>Tengsheng_[A-Za-z0-9._-]{1,96})",
    re.IGNORECASE,
)
_LOGGER_PROFILE_OPTION_PATTERN = re.compile(
    r"<option[^>]+value\s*=\s*[\"'](?P<id>\d{1,6})[\"'][^>]*>"
    r"[\s\S]{0,160}?(?P<name>Tengsheng_[A-Za-z0-9._-]{1,96})",
    re.IGNORECASE,
)
_LOGGER_PROFILE_SELECTED_ID_PATTERNS = (
    re.compile(
        r"\binv_tp_seld\b\s*[:=]\s*[\"']?\s*(\d{1,6})",
        re.IGNORECASE,
    ),
    re.compile(
        r"\binv_set\b\s*[:=]\s*[\"']?\s*(\d{1,6})(?:\s*[,;])",
        re.IGNORECASE,
    ),
)
_WIFI_SIGNAL_PATTERNS = (
    (
        "cover_sta_rssi",
        re.compile(
            r"\bcover_sta_rssi\b\s*[:=]\s*[\"']?\s*"
            r"(?P<value>-?\d{1,3})\s*(?P<unit>dBm|%)?",
            re.IGNORECASE,
        ),
    ),
    (
        "sta_rssi",
        re.compile(
            r"\bsta[_-]rssi\b\s*[:=]\s*[\"']?\s*"
            r"(?P<value>-?\d{1,3})\s*(?P<unit>dBm|%)?",
            re.IGNORECASE,
        ),
    ),
    (
        "wifi_rssi",
        re.compile(
            r"\b(?:wifi|wlan)[_-]rssi\b\s*[:=]\s*[\"']?\s*"
            r"(?P<value>-?\d{1,3})\s*(?P<unit>dBm|%)?",
            re.IGNORECASE,
        ),
    ),
    (
        "wifi_signal",
        re.compile(
            r"\b(?:cover[_-]sta[_-]signal|wifi[_-]signal|wlan[_-]signal|signal[_-]strength)\b"
            r"\s*[:=]\s*[\"']?\s*(?P<value>-?\d{1,3})\s*(?P<unit>dBm|%)?",
            re.IGNORECASE,
        ),
    ),
    (
        "visible_wifi_label",
        re.compile(
            r"(?:wi[\s_-]?fi|wlan)[\s\S]{0,40}?"
            r"(?:signal(?:\s*strength)?|rssi)[^\d-]{0,20}"
            r"(?P<value>-?\d{1,3})\s*(?P<unit>dBm|%)?",
            re.IGNORECASE,
        ),
    ),
)

_WIFI_SIGNAL_PRIORITY = {
    source: index for index, (source, _pattern) in enumerate(_WIFI_SIGNAL_PATTERNS)
}

_SENSITIVE_FIELD_NAME = (
    r"[A-Za-z0-9_-]*(?:ssid|password|passwd|pwd|psk|token|secret|"
    r"api[_-]?key|access[_-]?key|username|user_name|email)[A-Za-z0-9_-]*"
)
_SENSITIVE_ASSIGNMENT = re.compile(
    rf"(?P<prefix>\b{_SENSITIVE_FIELD_NAME}\b\s*[:=]\s*)"
    r"(?P<quote>[\"'])(?P<value>.*?)(?P=quote)",
    re.IGNORECASE | re.DOTALL,
)
_SENSITIVE_HTML_NAME_VALUE = re.compile(
    rf"(?P<prefix><[^>]*\b(?:name|id)\s*=\s*[\"']{_SENSITIVE_FIELD_NAME}[\"']"
    r"[^>]*\bvalue\s*=\s*)(?P<quote>[\"'])(?P<value>.*?)(?P=quote)",
    re.IGNORECASE | re.DOTALL,
)


class TsunProtocolError(Exception):
    """Raised when a TSUN protocol frame is invalid."""


class ProtocolDetectionError(RuntimeError):
    """Raised after every bounded supported-protocol probe has failed."""

    def __init__(self, message: str, attempts: list[dict[str, Any]]) -> None:
        super().__init__(message)
        self.attempts = attempts
        self.host_level_failure: str | None = None


class TsunUpdateError(Exception):
    """Raised when a diagnostic self-update cannot be validated safely."""


def _version_key(value: str) -> tuple[int, int, int, int]:
    """Return a comparable numeric key for the diagnostic release versions."""
    core = value.strip().split("+", 1)[0].split("-", 1)[0]
    parts = core.split(".")
    if not 1 <= len(parts) <= 4 or any(not part.isdigit() for part in parts):
        raise TsunUpdateError(f"Invalid update version: {value!r}")
    numbers = [int(part) for part in parts]
    numbers.extend([0] * (4 - len(numbers)))
    return tuple(numbers)  # type: ignore[return-value]


def _download_bytes(url: str, *, timeout: float, max_bytes: int) -> bytes:
    """Download one bounded HTTPS resource from the public diagnostic release."""
    if not url.startswith("https://github.com/"):
        raise TsunUpdateError("Update URL is not an approved GitHub HTTPS URL")
    request = urllib.request.Request(
        url,
        headers={"User-Agent": f"TSUN-Local-Diagnostic/{TOOL_VERSION}"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = response.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise TsunUpdateError("Update download exceeds the allowed size")
    return data


def fetch_update_manifest(timeout: float = UPDATE_TIMEOUT) -> dict[str, Any]:
    """Fetch and validate the rolling diagnostic release manifest."""
    raw = _download_bytes(
        UPDATE_MANIFEST_URL, timeout=timeout, max_bytes=UPDATE_MAX_MANIFEST_BYTES
    )
    try:
        manifest = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as err:
        raise TsunUpdateError("Invalid diagnostic update manifest") from err
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 1:
        raise TsunUpdateError("Unsupported diagnostic update manifest")
    if not isinstance(manifest.get("components"), dict):
        raise TsunUpdateError("Diagnostic update manifest has no components")
    return manifest


def select_update_component(
    manifest: dict[str, Any], component: str, current_version: str
) -> dict[str, str] | None:
    """Return one newer validated component description, or None when current."""
    components = manifest.get("components")
    if not isinstance(components, dict):
        raise TsunUpdateError("Diagnostic update manifest has no components")
    candidate = components.get(component)
    if not isinstance(candidate, dict):
        raise TsunUpdateError(f"Diagnostic update component {component!r} is missing")

    version = candidate.get("version")
    asset = candidate.get("asset")
    sha256 = candidate.get("sha256")
    if not isinstance(version, str) or not isinstance(asset, str) or not isinstance(sha256, str):
        raise TsunUpdateError("Diagnostic update component metadata is incomplete")
    if Path(asset).name != asset or not re.fullmatch(r"[A-Za-z0-9._-]+", asset):
        raise TsunUpdateError("Unsafe diagnostic update asset name")
    if not re.fullmatch(r"[0-9a-fA-F]{64}", sha256):
        raise TsunUpdateError("Invalid diagnostic update SHA-256")
    if _version_key(version) <= _version_key(current_version):
        return None
    return {
        "component": component,
        "version": version,
        "asset": asset,
        "sha256": sha256.lower(),
        "build_commit": str(manifest.get("build_commit") or ""),
    }


def check_for_update(
    component: str, current_version: str, *, timeout: float = UPDATE_TIMEOUT
) -> dict[str, str] | None:
    """Check the rolling release and return a newer component when available."""
    return select_update_component(
        fetch_update_manifest(timeout=timeout), component, current_version
    )


def download_verified_update(
    update: dict[str, str], destination: Path, *, timeout: float = UPDATE_TIMEOUT
) -> Path:
    """Download one release asset and write it only after SHA-256 verification."""
    asset = update["asset"]
    expected = update["sha256"].lower()
    payload = _download_bytes(
        f"{UPDATE_RELEASE_BASE}/{asset}",
        timeout=timeout,
        max_bytes=UPDATE_MAX_ASSET_BYTES,
    )
    actual = hashlib.sha256(payload).hexdigest()
    if actual != expected:
        raise TsunUpdateError(
            f"SHA-256 mismatch for {asset}: expected {expected}, got {actual}"
        )

    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    staged = destination.with_name(f".{destination.name}.download-{os.getpid()}")
    try:
        staged.write_bytes(payload)
        os.replace(staged, destination)
    finally:
        try:
            staged.unlink()
        except FileNotFoundError:
            pass
    return destination


def update_python_script_if_available(
    *, timeout: float = UPDATE_TIMEOUT
) -> dict[str, str]:
    """Atomically replace this standalone .py when a newer verified release exists."""
    if getattr(sys, "frozen", False):
        return {"status": "not_applicable", "version": TOOL_VERSION}

    update = check_for_update(UPDATE_COMPONENT_DUMP, TOOL_VERSION, timeout=timeout)
    if update is None:
        return {"status": "up_to_date", "version": TOOL_VERSION}

    target = Path(__file__).resolve()
    try:
        mode = target.stat().st_mode
    except OSError as err:
        raise TsunUpdateError(f"Cannot inspect current script: {err}") from err

    staged = target.with_name(f".{target.name}.update-{os.getpid()}")
    try:
        download_verified_update(update, staged, timeout=timeout)
        os.replace(staged, target)
        try:
            os.chmod(target, mode)
        except OSError:
            pass
    except OSError as err:
        raise TsunUpdateError(
            "A newer diagnostic script is available, but the current file cannot "
            "be replaced automatically"
        ) from err
    finally:
        try:
            staged.unlink()
        except FileNotFoundError:
            pass

    return {
        "status": "updated",
        "version": update["version"],
        "target": str(target),
    }


@dataclass(slots=True)
class DiscoveryDevice:
    """One logger candidate discovered by one or more read-only methods."""

    host: str
    serial_candidates: set[int] = field(default_factory=set)
    replies: int = 0
    sources: set[str] = field(default_factory=set)
    firmware_version: str | None = None
    protocol_hint: str | None = None
    tcp_8899_open: bool = False
    http_open: bool = False
    tuya_6668_open: bool = False
    tuya_udp_seen: bool = False
    tuya_udp_ports: set[int] = field(default_factory=set)
    tuya_framing: set[str] = field(default_factory=set)


_HOST_UNREACHABLE_ERRNOS = frozenset(
    code
    for code in (
        getattr(errno, name, None)
        for name in ("EHOSTUNREACH", "ENETUNREACH", "ENETDOWN", "EHOSTDOWN")
    )
    if code is not None
)
# Connecting to an unreachable address must not block for the whole read
# timeout on every attempt: a LAN logger answers a TCP SYN in milliseconds.
CONNECT_TIMEOUT_CAP = 3.0


def safe_error_details(error: Exception) -> dict[str, str]:
    """Return useful error details without addresses, serials or payload IDs."""
    result = {"type": type(error).__name__}
    if isinstance(error, TsunProtocolError):
        result["detail"] = str(error)
    elif isinstance(error, TimeoutError):
        result["detail"] = "timeout waiting for device response"
    elif isinstance(error, ConnectionResetError):
        result["detail"] = "connection reset by device"
    elif isinstance(error, ConnectionRefusedError):
        result["detail"] = "connection refused by device"
    elif isinstance(error, socket.gaierror):
        result["detail"] = "host name could not be resolved"
    elif (
        isinstance(error, OSError)
        and error.errno in _HOST_UNREACHABLE_ERRNOS
    ):
        result["detail"] = "network or host unreachable"
    phase = getattr(error, "tsun_phase", None)
    if phase in ("connect", "read"):
        result["phase"] = phase
    return result


def _tag_phase(error: BaseException, phase: str) -> None:
    """Remember whether a transport error happened while connecting or reading."""
    if getattr(error, "tsun_phase", None) is None:
        try:
            error.tsun_phase = phase  # type: ignore[attr-defined]
        except Exception:
            pass


def _open_connection(
    host: str, port: int, timeout: float
) -> socket.socket:
    """Open a TCP connection, tagging connect-phase errors for classification."""
    try:
        return socket.create_connection(
            (host, port), timeout=min(timeout, CONNECT_TIMEOUT_CAP)
        )
    except OSError as err:
        _tag_phase(err, "connect")
        raise


# ---------------------------------------------------------------------------
# AP envelope + protocol framing (READ ONLY)
# ---------------------------------------------------------------------------

def checksum_ap(data: bytes) -> int:
    return sum(data) & 0xFF


def build_ap_frame(
    logger_sn: int,
    payload: bytes,
    sensor_list: int = 0,
    *,
    sequence: int = 0,
) -> bytes:
    if logger_sn != 0 and not _valid_monitor_sn(logger_sn):
        raise ValueError("Monitor SN must fit the four-byte logger field")
    if not 0 <= sensor_list <= 0xFFFF:
        raise ValueError("sensor_list must fit the two-byte AP field")
    if not 0 <= sequence <= 0xFFFF:
        raise ValueError("sequence must fit the two-byte AP field")
    data = b"\x02" + sensor_list.to_bytes(2, "little") + bytes(12) + payload
    scope = (
        len(data).to_bytes(2, "little")
        + b"\x10\x45"
        + sequence.to_bytes(2, "little")
        + logger_sn.to_bytes(4, "little")
        + data
    )
    return b"\xA5" + scope + bytes((checksum_ap(scope), 0x15))


def _recv_exact(sock: socket.socket, count: int) -> bytes:
    data = bytearray()
    while len(data) < count:
        chunk = sock.recv(count - len(data))
        if not chunk:
            raise TsunProtocolError("Unexpected end of TCP stream")
        data.extend(chunk)
    return bytes(data)


def read_ap_frame(sock: socket.socket) -> bytes:
    header = _recv_exact(sock, 3)
    if header[0] != 0xA5:
        raise TsunProtocolError("Invalid AP start marker")
    remaining = int.from_bytes(header[1:3], "little") + 10
    return header + _recv_exact(sock, remaining)


def _validate_ap_frame(frame: bytes) -> None:
    if len(frame) < 27 or frame[0] != 0xA5 or frame[-1] != 0x15:
        raise TsunProtocolError("Invalid AP frame markers or length")
    expected = int.from_bytes(frame[1:3], "little") + 13
    if len(frame) != expected:
        raise TsunProtocolError("Invalid AP frame length")
    if checksum_ap(frame[1:-2]) != frame[-2]:
        raise TsunProtocolError("Invalid AP checksum")


def extract_ap_logger_sn(frame: bytes) -> int:
    """Return the logger identity carried by a validated AP response."""
    _validate_ap_frame(frame)
    logger_sn = int.from_bytes(frame[7:11], "little")
    if not _valid_monitor_sn(logger_sn):
        raise TsunProtocolError("AP response does not contain a logger identifier")
    return logger_sn


def _normalize_modbus_payload(payload: bytes) -> bytes:
    """Drop the optional TSUN 0xFF marker seen before some Modbus replies."""
    if (
        len(payload) >= 4
        and payload[0] == 0xFF
        and payload[1] == 0x01
        and payload[2] in (0x03, 0x04, 0x83, 0x84)
    ):
        return payload[1:]
    return payload


def parse_ap_frame(frame: bytes) -> bytes:
    _validate_ap_frame(frame)
    if frame[11] != 0x02:
        raise TsunProtocolError("Unexpected AP frame type")
    if frame[12] != 0x01:
        raise TsunProtocolError(f"AP returned status 0x{frame[12]:02X}")
    return _normalize_modbus_payload(frame[25:-2])


def crc16_modbus(data: bytes) -> bytes:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc.to_bytes(2, "little")


def build_modbus_request(start: int, end: int) -> bytes:
    """Build an FC03 Modbus RTU read request."""
    count = end - start + 1
    body = b"\x01\x03" + start.to_bytes(2, "big") + count.to_bytes(2, "big")
    return body + crc16_modbus(body)


def build_modbus_read_request(
    start: int, end: int, *, function: int = 0x03
) -> bytes:
    """Build a strictly read-only Modbus RTU FC03/FC04 request."""
    if function not in (0x03, 0x04):
        raise ValueError("Only read-only Modbus functions 0x03 and 0x04 are allowed")
    if not 0 <= start <= end <= 0xFFFF:
        raise ValueError("Invalid Modbus register range")
    count = end - start + 1
    if not 1 <= count <= 125:
        raise ValueError("Modbus read count must be between 1 and 125 registers")
    body = b"\x01" + bytes((function,)) + start.to_bytes(2, "big")
    body += count.to_bytes(2, "big")
    return body + crc16_modbus(body)


def parse_modbus_response(frame: bytes, start: int, end: int) -> dict[int, int]:
    if len(frame) < 5 or frame[0] != 0x01:
        raise TsunProtocolError("Invalid Modbus frame")
    if crc16_modbus(frame[:-2]) != frame[-2:]:
        raise TsunProtocolError("Invalid Modbus CRC")
    if frame[1] == 0x83:
        raise TsunProtocolError(f"Modbus exception 0x{frame[2]:02X}")
    if frame[1] != 0x03:
        raise TsunProtocolError("Unexpected Modbus function")
    count = end - start + 1
    data_length = frame[2]
    if data_length != count * 2 or len(frame) != 3 + data_length + 2:
        raise TsunProtocolError("Unexpected Modbus data length")
    values = frame[3 : 3 + data_length]
    return {
        start + index: int.from_bytes(values[index * 2 : index * 2 + 2], "big")
        for index in range(count)
    }


def crc16_1511(data: bytes) -> bytes:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc.to_bytes(2, "big")


def build_1511_request(address_tag: int, function: int, start: int, end: int) -> bytes:
    count = end - start + 1
    body = bytes((address_tag, function, 0x00)) + start.to_bytes(2, "big")
    body += b"\x00\x02" + count.to_bytes(2, "big")
    return body + crc16_1511(body)


def parse_1511_response(
    frame: bytes, address_tag: int, function: int, start: int, end: int
) -> dict[int, int]:
    if len(frame) < 11 or frame[0] != 0x7E:
        raise TsunProtocolError("Invalid 1511 frame")
    if crc16_1511(frame[1:-2]) != frame[-2:]:
        raise TsunProtocolError("Invalid 1511 CRC")
    if frame[1] != address_tag or frame[2] != (function | 0x80):
        raise TsunProtocolError("Unexpected 1511 address or response function")
    if frame[3] != 0x01:
        raise TsunProtocolError(f"1511 returned status 0x{frame[3]:02X}")
    if int.from_bytes(frame[4:6], "big") != start:
        raise TsunProtocolError("Unexpected 1511 start address")
    data_length = int.from_bytes(frame[6:8], "big")
    count = end - start + 1
    if data_length != count * 2 or len(frame) != 8 + data_length + 2:
        raise TsunProtocolError("Unexpected 1511 data length")
    values = frame[8 : 8 + data_length]
    return {
        start + index: int.from_bytes(values[index * 2 : index * 2 + 2], "little")
        for index in range(count)
    }


def exchange_ap(
    host: str,
    port: int,
    logger_sn: int,
    payload: bytes,
    *,
    sensor_list: int = 0,
    timeout: float = DEFAULT_TIMEOUT,
) -> bytes:
    request = build_ap_frame(logger_sn, payload, sensor_list=sensor_list)
    with _open_connection(host, port, timeout) as sock:
        sock.settimeout(timeout)
        try:
            sock.sendall(request)
            return parse_ap_frame(read_ap_frame(sock))
        except OSError as err:
            _tag_phase(err, "read")
            raise


def read_modbus_block(
    host: str,
    port: int,
    logger_sn: int,
    start: int,
    end: int,
    *,
    sensor_list: int,
    timeout: float,
) -> tuple[dict[int, int], bytes, bytes]:
    payload = build_modbus_request(start, end)
    response = exchange_ap(
        host, port, logger_sn, payload, sensor_list=sensor_list, timeout=timeout
    )
    return parse_modbus_response(response, start, end), payload, response



def _observe_02b0_read(
    host: str,
    port: int,
    logger_sn: int,
    start: int,
    end: int,
    *,
    sensor_list: int,
    timeout: float,
    marker_wait: float = CHARACTERIZATION_MARKER_WAIT,
) -> dict[str, Any]:
    """Observe one read without treating short logger markers as Modbus data."""
    payload = build_modbus_request(start, end)
    request = build_ap_frame(logger_sn, payload, sensor_list=sensor_list)
    started = time.monotonic()
    with _open_connection(host, port, timeout) as sock:
        sock.settimeout(timeout)
        try:
            sock.sendall(request)
            first_frame = read_ap_frame(sock)
        except OSError as err:
            _tag_phase(err, "read")
            raise
        first_latency_ms = round((time.monotonic() - started) * 1000, 1)
        first_payload = parse_ap_frame(first_frame)
        observation: dict[str, Any] = {
            "result": "failure",
            "latency_ms": first_latency_ms,
            "request_payload": payload.hex(" ").upper(),
            "first_payload": first_payload.hex(" ").upper(),
            "first_payload_bytes": len(first_payload),
        }

        if first_payload in SHORT_LOGGER_MARKERS:
            observation["result"] = "short_marker_only"
            observation["short_marker"] = first_payload.hex(" ").upper()
            followup_started = time.monotonic()
            try:
                sock.settimeout(min(timeout, marker_wait))
                second_frame = read_ap_frame(sock)
                second_payload = parse_ap_frame(second_frame)
            except (socket.timeout, TimeoutError):
                observation["followup"] = "none_before_timeout"
                observation["followup_wait_ms"] = round(
                    (time.monotonic() - followup_started) * 1000, 1
                )
                return observation
            except Exception as err:
                observation["followup"] = "invalid"
                observation["followup_error"] = safe_error_details(err)
                return observation

            observation["followup_payload"] = second_payload.hex(" ").upper()
            observation["followup_payload_bytes"] = len(second_payload)
            observation["followup_wait_ms"] = round(
                (time.monotonic() - followup_started) * 1000, 1
            )
            try:
                registers = parse_modbus_response(second_payload, start, end)
            except Exception as err:
                observation["followup"] = "non_modbus"
                observation["followup_error"] = safe_error_details(err)
            else:
                observation["result"] = "success_after_short_marker"
                observation["followup"] = "valid_modbus"
                observation["register_count"] = len(registers)
            return observation

        try:
            registers = parse_modbus_response(first_payload, start, end)
        except Exception as err:
            observation["error"] = safe_error_details(err)
        else:
            observation["result"] = "success"
            observation["register_count"] = len(registers)
        return observation


def _attempt_succeeded(attempt: dict[str, Any]) -> bool:
    return attempt.get("result") in ("success", "success_after_short_marker")


def _summarize_characterization_test(test: dict[str, Any]) -> None:
    attempts = test.get("attempts", [])
    test["successes"] = sum(_attempt_succeeded(item) for item in attempts)
    test["short_marker_only"] = sum(
        item.get("result") == "short_marker_only" for item in attempts
    )
    test["success_after_short_marker"] = sum(
        item.get("result") == "success_after_short_marker" for item in attempts
    )


def _characterization_test_by_id(
    tests: list[dict[str, Any]], test_id: str
) -> dict[str, Any] | None:
    return next((item for item in tests if item.get("id") == test_id), None)


def analyze_02b0_characterization(
    tests: list[dict[str, Any]], controls: list[dict[str, Any]]
) -> dict[str, Any]:
    """Classify only conclusions directly supported by the read matrix."""
    by_id = {item["id"]: item for item in tests}

    def successes(test_id: str) -> int:
        item = by_id.get(test_id)
        return int(item.get("successes", 0)) if item else 0

    over_16_ids = ("cross_boundary_17", "legacy_v153_22", "current_v154_v160_23")
    any_over_16_success = any(successes(test_id) for test_id in over_16_ids)
    if any_over_16_success:
        size_limit = "not_a_strict_16_register_limit"
    elif successes("cross_boundary_16") and successes("dynamic_3010_16"):
        size_limit = "evidence_supports_max_16_registers"
    else:
        size_limit = "inconclusive"

    short_markers = sorted(
        {
            attempt["short_marker"]
            for item in [*tests, *controls]
            for attempt in item.get("attempts", [])
            if attempt.get("short_marker")
        }
    )
    followup_modbus = any(
        attempt.get("result") == "success_after_short_marker"
        for item in [*tests, *controls]
        for attempt in item.get("attempts", [])
    )

    canonical_current = _characterization_test_by_id(tests, "current_v154_v160_23")
    control_current = _characterization_test_by_id(
        controls, "current_v154_v160_23_sensor_list_0000"
    )
    selector_comparison = "inconclusive"
    if canonical_current is not None and control_current is not None:
        canonical_ok = bool(canonical_current.get("successes"))
        control_ok = bool(control_current.get("successes"))
        if canonical_ok != control_ok:
            selector_comparison = "different_behavior_observed"
        elif canonical_ok and control_ok:
            selector_comparison = "both_selectors_succeeded"
        elif canonical_current.get("attempts") and control_current.get("attempts"):
            selector_comparison = "neither_selector_succeeded"

    return {
        "size_limit_16": size_limit,
        "register_0x3008_readable": bool(successes("start_3008_8")),
        "crosses_0x300F_boundary": bool(
            successes("cross_boundary_16") or successes("cross_boundary_17")
        ),
        "short_markers_seen": short_markers,
        "modbus_followup_after_short_marker_seen": followup_modbus,
        "sensor_list_02b0_vs_0000": selector_comparison,
        "interpretation_note": (
            "These are read-only observations, not assumptions about undocumented "
            "05 00 / 06 00 marker meanings."
        ),
    }


def characterize_02b0(
    host: str,
    port: int,
    logger_sn: int,
    timeout: float,
) -> dict[str, Any]:
    """Run a bounded, read-only matrix reproducing known 02B0 read shapes."""
    cases = (
        ("start_3008_8", 0x3008, 0x300F),
        ("cross_boundary_16", 0x3008, 0x3017),
        ("cross_boundary_17", 0x3008, 0x3018),
        ("legacy_v153_22", 0x3009, 0x301E),
        ("current_v154_v160_23", 0x3008, 0x301E),
        ("dynamic_3000_16", 0x3000, 0x300F),
        ("dynamic_3010_16", 0x3010, 0x301F),
        ("dynamic_3020_16", 0x3020, 0x302F),
    )
    test_timeout = min(timeout, CHARACTERIZATION_TIMEOUT_CAP)

    def run_case(
        test_id: str,
        start: int,
        end: int,
        sensor_list: int,
        repeats: int,
    ) -> dict[str, Any]:
        record: dict[str, Any] = {
            "id": test_id,
            "function": "0x03",
            "start": f"0x{start:04X}",
            "end": f"0x{end:04X}",
            "register_count": end - start + 1,
            "sensor_list": f"0x{sensor_list:04X}",
            "attempts": [],
        }
        for attempt_index in range(repeats):
            try:
                observation = _observe_02b0_read(
                    host,
                    port,
                    logger_sn,
                    start,
                    end,
                    sensor_list=sensor_list,
                    timeout=test_timeout,
                )
            except Exception as err:
                observation = {
                    "result": "failure",
                    "error": safe_error_details(err),
                }
            observation["attempt"] = attempt_index + 1
            record["attempts"].append(observation)
            if attempt_index + 1 < repeats:
                time.sleep(CHARACTERIZATION_DELAY)
        _summarize_characterization_test(record)
        return record

    tests = [
        run_case(test_id, start, end, 0x02B0, CHARACTERIZATION_REPEATS)
        for test_id, start, end in cases
    ]
    control_cases = (
        ("current_v154_v160_23_sensor_list_0000", 0x3008, 0x301E),
        ("dynamic_3010_16_sensor_list_0000", 0x3010, 0x301F),
    )
    controls = [
        run_case(test_id, start, end, 0x0000, CHARACTERIZATION_CONTROL_REPEATS)
        for test_id, start, end in control_cases
    ]
    return {
        "attempted": True,
        "read_only": True,
        "canonical_sensor_list": "0x02B0",
        "regular_dump_sensor_list": "0x02B0",
        "timeout_seconds": test_timeout,
        "short_marker_followup_wait_seconds": CHARACTERIZATION_MARKER_WAIT,
        "tests": tests,
        "sensor_list_controls": controls,
        "analysis": analyze_02b0_characterization(tests, controls),
    }


def read_1511_block(
    host: str,
    port: int,
    logger_sn: int,
    address_tag: int,
    function: int,
    start: int,
    end: int,
    *,
    timeout: float,
) -> tuple[dict[int, int], bytes, bytes]:
    payload = build_1511_request(address_tag, function, start, end)
    response = exchange_ap(host, port, logger_sn, payload, timeout=timeout)
    return (
        parse_1511_response(response, address_tag, function, start, end),
        payload,
        response,
    )


# ---------------------------------------------------------------------------
# Network discovery / target resolution
# ---------------------------------------------------------------------------

def _valid_monitor_sn(value: int) -> bool:
    return 0 < value <= 0xFFFFFFFF


def _serial_candidates_from_object(value: Any, key_hint: str = "") -> set[int]:
    found: set[int] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            found.update(_serial_candidates_from_object(child, str(key).lower()))
        return found
    if isinstance(value, list):
        for child in value:
            found.update(_serial_candidates_from_object(child, key_hint))
        return found
    if any(token in key_hint for token in ("serial", "logger", "monitor", "sn")):
        try:
            candidate = int(str(value).strip())
        except (TypeError, ValueError):
            return found
        if _valid_monitor_sn(candidate):
            found.add(candidate)
    return found


def serial_candidates_from_payload(payload: bytes) -> set[int]:
    """Extract plausible Monitor SN values from a discovery response."""
    text = payload.decode("utf-8", errors="replace").strip("\x00\r\n ")
    found: set[int] = set()
    try:
        parsed = json.loads(text)
    except (TypeError, ValueError):
        parsed = None
    if parsed is not None:
        found.update(_serial_candidates_from_object(parsed))
    else:
        for match in _SERIAL_TOKEN.finditer(text):
            candidate = int(match.group(1))
            if _valid_monitor_sn(candidate):
                found.add(candidate)
    return found


def _host_sort_key(host: str) -> tuple[int, int, int, int]:
    return tuple(int(part) for part in host.split("."))  # type: ignore[return-value]


def protocol_from_firmware(firmware: str | None) -> str | None:
    if not firmware:
        return None
    match = _FIRMWARE_PROTOCOL_TOKEN.search(firmware)
    return match.group(1).lower() if match else None


def _merge_device(target: DiscoveryDevice, incoming: DiscoveryDevice) -> None:
    target.serial_candidates.update(incoming.serial_candidates)
    target.replies += incoming.replies
    target.sources.update(incoming.sources)
    target.tcp_8899_open = target.tcp_8899_open or incoming.tcp_8899_open
    target.http_open = target.http_open or incoming.http_open
    target.tuya_6668_open = target.tuya_6668_open or incoming.tuya_6668_open
    target.tuya_udp_seen = target.tuya_udp_seen or incoming.tuya_udp_seen
    target.tuya_udp_ports.update(incoming.tuya_udp_ports)
    target.tuya_framing.update(incoming.tuya_framing)
    target.firmware_version = target.firmware_version or incoming.firmware_version
    target.protocol_hint = target.protocol_hint or incoming.protocol_hint


def _dns_address_scope(address: IPv4Address) -> str:
    """Return a privacy-safe classification for one DNS server address."""
    if address.is_unspecified:
        return "unset"
    if address.is_loopback:
        return "loopback"
    if address.is_link_local:
        return "link_local"
    if address.is_multicast:
        return "multicast"
    if address.is_private:
        return "private"
    if address.is_reserved:
        return "reserved"
    return "public"


def summarize_logger_dns_response(response: bytes) -> dict[str, Any]:
    """Summarize AT+WSDNS without retaining the DNS server address."""
    text = response.decode("utf-8", errors="replace").strip("\x00\r\n ")
    if not text.lower().startswith("+ok"):
        return {
            "supported": False,
            "response_status": "not_ok",
            "response_has_value": bool(text),
            "dns_server_present": False,
            "address_count": 0,
            "address_scopes": [],
        }

    value = text.split("=", 1)[1].strip() if "=" in text else ""
    addresses: list[IPv4Address] = []
    for match in _IPV4_TOKEN.finditer(value):
        try:
            addresses.append(IPv4Address(match.group(0)))
        except ValueError:
            continue
    scopes = sorted({_dns_address_scope(address) for address in addresses})
    return {
        "supported": True,
        "response_status": "ok",
        "response_has_value": bool(value),
        "dns_server_present": any(not address.is_unspecified for address in addresses),
        "address_count": len(addresses),
        "address_scopes": scopes,
    }


def probe_logger_dns_read_only(host: str, timeout: float) -> dict[str, Any]:
    """Query AT+WSDNS over UDP 48899 without changing logger configuration."""
    base: dict[str, Any] = {
        "attempted": True,
        "read_only": True,
        "transport": "udp48899",
        "command": "AT+WSDNS",
        "configuration_write_performed": False,
        "dns_server_address_stored": False,
    }
    last_error: dict[str, str] | None = None
    last_summary: dict[str, Any] | None = None

    for handshake in LOGGER_AT_DISCOVERY_MESSAGES:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        session_open = False
        try:
            sock.settimeout(timeout)
            sock.connect((host, DEFAULT_DISCOVERY_PORT))
            sock.send(handshake)
            handshake_response = sock.recv(LOGGER_AT_MAX_RESPONSE)
            if not handshake_response:
                continue

            # This acknowledgement enters the logger's existing AT assistant
            # session. The only actual query below is AT+WSDNS without '='.
            sock.send(b"+ok")
            session_open = True
            time.sleep(0.05)
            sock.send(LOGGER_DNS_QUERY)
            response = sock.recv(LOGGER_AT_MAX_RESPONSE)
            summary = summarize_logger_dns_response(response)
            last_summary = summary
            if summary["supported"]:
                return {
                    **base,
                    **summary,
                    "result": "supported",
                    "assistant_handshake": handshake.decode("ascii"),
                }
        except socket.timeout:
            last_error = {"type": "TimeoutError", "detail": "timeout waiting for AT response"}
        except OSError as err:
            last_error = safe_error_details(err)
        finally:
            if session_open:
                try:
                    sock.send(LOGGER_AT_QUIT)
                except OSError:
                    pass
            sock.close()

    result = {
        **base,
        "supported": False,
        "result": "no_supported_response",
    }
    if last_summary is not None:
        result.update(last_summary)
    if last_error is not None:
        result["error"] = last_error
    return result


def discover_udp_targets(
    targets: Iterable[str],
    *,
    port: int = DEFAULT_DISCOVERY_PORT,
    timeout: float = DEFAULT_DISCOVERY_TIMEOUT,
) -> list[DiscoveryDevice]:
    """Collect every logger answering the known read-only UDP probes."""
    devices: dict[str, DiscoveryDevice] = {}
    destinations = tuple(dict.fromkeys(targets))
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    try:
        sock.bind(("", port))
        for attempt in range(2):
            for target in destinations:
                for message in DISCOVERY_MESSAGES:
                    try:
                        sock.sendto(message, (target, port))
                    except OSError:
                        continue
            if attempt == 0:
                time.sleep(0.12)
        deadline = time.monotonic() + timeout
        while (remaining := deadline - time.monotonic()) > 0:
            sock.settimeout(remaining)
            try:
                payload, (source, _source_port) = sock.recvfrom(4096)
            except socket.timeout:
                break
            if payload in DISCOVERY_MESSAGES:
                continue
            device = devices.setdefault(source, DiscoveryDevice(host=source))
            device.replies += 1
            device.sources.add("udp48899")
            device.serial_candidates.update(serial_candidates_from_payload(payload))
    except OSError:
        return []
    finally:
        sock.close()
    return sorted(devices.values(), key=lambda item: _host_sort_key(item.host))


def discover_devices(
    *, port: int = DEFAULT_DISCOVERY_PORT, timeout: float = DEFAULT_DISCOVERY_TIMEOUT
) -> list[DiscoveryDevice]:
    """Backward-compatible global-broadcast UDP discovery helper."""
    return discover_udp_targets(("255.255.255.255",), port=port, timeout=timeout)


def _parse_scan_network(value: str) -> IPv4Network:
    network = ip_network(value.strip(), strict=False)
    if not isinstance(network, IPv4Network):
        raise ValueError("An IPv4 network is required")
    if network.prefixlen < MIN_SCAN_PREFIX:
        raise ValueError("Discovery network must be /24 or smaller")
    return network


def _network_around_host(host: str) -> IPv4Network:
    return ip_network(f"{IPv4Address(host)}/{MIN_SCAN_PREFIX}", strict=False)


def local_ipv4_networks() -> set[IPv4Network]:
    """Infer local private /24 networks without shell commands or packages."""
    addresses: set[str] = set()
    try:
        for item in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            addresses.add(item[4][0])
    except OSError:
        pass

    route_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # UDP connect selects a route but sends no application payload.
        route_socket.connect(("192.0.2.1", 9))
        addresses.add(route_socket.getsockname()[0])
    except OSError:
        pass
    finally:
        route_socket.close()

    networks: set[IPv4Network] = set()
    for value in addresses:
        try:
            address = IPv4Address(value)
        except ValueError:
            continue
        if (
            not address.is_private
            or address.is_loopback
            or address.is_link_local
            or address.is_multicast
            or address.is_unspecified
        ):
            continue
        networks.add(_network_around_host(str(address)))
    return networks


def _tcp_port_open(host: str, port: int, timeout: float) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def scan_tcp_network(
    network: IPv4Network,
    port: int,
    *,
    timeout: float = DEFAULT_TCP_SCAN_TIMEOUT,
) -> list[str]:
    """Find hosts accepting one TCP port without sending application data."""
    hosts = [str(host) for host in network.hosts()]
    if not hosts:
        return []
    found: list[str] = []
    workers = min(DEFAULT_DISCOVERY_CONCURRENCY, len(hosts))
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(_tcp_port_open, host, port, timeout): host for host in hosts}
        for future in as_completed(futures):
            host = futures[future]
            try:
                if future.result():
                    found.append(host)
            except OSError:
                pass
    return sorted(found, key=_host_sort_key)


DISCOVERY_SCAN_WORKERS = 96  # below the default macOS 256 descriptor limit


def scan_tcp_ports_parallel(
    networks: Iterable[IPv4Network],
    port_timeouts: dict[int, float],
) -> dict[int, list[str]]:
    """Scan several ports on several networks in one bounded worker pool.

    The pool is shared, so the three discovery ports no longer run one after
    another; the connect timeout of each port is unchanged.
    """
    jobs = [
        (str(host), port, timeout)
        for network in networks
        for host in network.hosts()
        for port, timeout in port_timeouts.items()
    ]
    found: dict[int, set[str]] = {port: set() for port in port_timeouts}
    if jobs:
        with ThreadPoolExecutor(
            max_workers=min(DISCOVERY_SCAN_WORKERS, len(jobs))
        ) as executor:
            futures = {
                executor.submit(_tcp_port_open, host, port, timeout): (host, port)
                for host, port, timeout in jobs
            }
            for future in as_completed(futures):
                host, port = futures[future]
                try:
                    if future.result():
                        found[port].add(host)
                except OSError:
                    pass
    return {
        port: sorted(hosts, key=_host_sort_key) for port, hosts in found.items()
    }


def _tuya_framing(payload: bytes, listen_port: int) -> str:
    '''Return a non-secret framing classification for one passive UDP packet.'''
    if payload.startswith(b"\x00\x00\x55\xaa"):
        return "tuya-55aa"
    if payload.startswith(b"\x00\x00\x66\x99"):
        return "tuya-6699"
    stripped = payload.lstrip()
    if stripped.startswith(b"{"):
        return "json/plaintext"
    if listen_port == 6667:
        return "tuya-encrypted/6667"
    if listen_port == 7000:
        return "tuya-app/7000"
    return "unknown"


def discover_tuya_udp(timeout: float) -> list[DiscoveryDevice]:
    '''Passively observe Tuya/ThingClips LAN announcements without sending data.'''
    if timeout <= 0:
        return []

    sockets: list[socket.socket] = []
    devices: dict[str, DiscoveryDevice] = {}
    for port in TUYA_UDP_PORTS:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("", port))
        except OSError:
            sock.close()
            continue
        sock.setblocking(False)
        sockets.append(sock)

    deadline = time.monotonic() + min(timeout, TUYA_DISCOVERY_TIMEOUT_CAP)
    try:
        while sockets:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            try:
                readable, _, _ = select.select(sockets, [], [], min(0.5, remaining))
            except (OSError, ValueError):
                break
            for sock in readable:
                try:
                    payload, (source, _source_port) = sock.recvfrom(
                        TUYA_DISCOVERY_MAX_PACKET
                    )
                except OSError:
                    continue
                try:
                    IPv4Address(source)
                except ValueError:
                    continue
                listen_port = int(sock.getsockname()[1])
                device = devices.setdefault(source, DiscoveryDevice(host=source))
                device.replies += 1
                device.sources.add(f"tuya_udp{listen_port}")
                device.tuya_udp_seen = True
                device.tuya_udp_ports.add(listen_port)
                device.tuya_framing.add(_tuya_framing(payload, listen_port))
    finally:
        for sock in sockets:
            sock.close()

    return sorted(devices.values(), key=lambda item: _host_sort_key(item.host))


def _tuya_candidate_metadata(
    device: DiscoveryDevice, *, user_selected_host: bool = False
) -> dict[str, Any]:
    '''Return privacy-safe Tuya evidence for a discovery report.'''
    return {
        "transport_kind": "tuya_oem_candidate",
        "tuya_tcp_6668": device.tuya_6668_open,
        "tuya_udp_seen": device.tuya_udp_seen,
        "tuya_udp_ports": sorted(device.tuya_udp_ports),
        "tuya_framing": sorted(device.tuya_framing),
        **tuya_inverter_assessment(
            tsun_link_evidence=_tsun_link_evidence(device),
            user_selected_host=user_selected_host,
        ),
    }


def _is_tuya_candidate(device: DiscoveryDevice) -> bool:
    return bool(device.tuya_6668_open or device.tuya_udp_seen)


def _tuya_tcp_reachability(host: str, timeout: float) -> dict[str, Any]:
    '''Open TCP 6668 without sending application data and report reachability.'''
    started = time.monotonic()
    try:
        with socket.create_connection(
            (host, TUYA_TCP_PORT), timeout=min(max(timeout, 0.05), 3.0)
        ):
            latency_ms = round((time.monotonic() - started) * 1000, 1)
            return {
                "reachable": True,
                "connect_latency_ms": latency_ms,
                "application_payload_sent": False,
            }
    except OSError as err:
        return {
            "reachable": False,
            "error": safe_error_details(err),
            "application_payload_sent": False,
        }


def _http_document(
    host: str, path: str, timeout: float, authenticated: bool
) -> str | None:
    connection = http.client.HTTPConnection(host, 80, timeout=timeout)
    headers = {
        "User-Agent": "TSUN-Local-Dump-Discovery",
        "Connection": "close",
    }
    if authenticated:
        headers["Authorization"] = f"Basic {LOGGER_WEB_AUTH}"
    try:
        connection.request("GET", path, headers=headers)
        response = connection.getresponse()
        if response.status != 200:
            response.read()
            return None
        body = response.read(MAX_HTTP_PAGE_SIZE + 1)
        if len(body) > MAX_HTTP_PAGE_SIZE:
            return None
        return body.decode("utf-8", errors="replace")
    except (OSError, http.client.HTTPException):
        return None
    finally:
        connection.close()


def _first_web_match(patterns: tuple[re.Pattern[str], ...], document: str) -> str | None:
    for pattern in patterns:
        if match := pattern.search(document):
            value = match.group(1).strip()
            if value:
                return value
    return None


def _extract_js_function_body(document: str, name: str) -> str | None:
    """Return one JavaScript function body by static source inspection only."""
    escaped = re.escape(name)
    patterns = (
        re.compile(rf"\bfunction\s+{escaped}\s*\([^)]*\)\s*\{{", re.IGNORECASE),
        re.compile(rf"\b{escaped}\s*=\s*function\s*\([^)]*\)\s*\{{", re.IGNORECASE),
    )
    match = next((candidate.search(document) for candidate in patterns if candidate.search(document)), None)
    if match is None:
        return None

    start = match.end() - 1
    depth = 0
    quote: str | None = None
    escaped_char = False
    line_comment = False
    block_comment = False

    for index in range(start, min(len(document), start + 20000)):
        char = document[index]
        nxt = document[index + 1] if index + 1 < len(document) else ""

        if line_comment:
            if char in "\r\n":
                line_comment = False
            continue
        if block_comment:
            if char == "*" and nxt == "/":
                block_comment = False
            continue
        if quote is not None:
            if escaped_char:
                escaped_char = False
            elif char == "\\":
                escaped_char = True
            elif char == quote:
                quote = None
            continue
        if char == "/" and nxt == "/":
            line_comment = True
            continue
        if char == "/" and nxt == "*":
            block_comment = True
            continue
        if char in ('"', "'", "`"):
            quote = char
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return document[start + 1:index]
    return None


def summarize_js_research_functions(document: str) -> list[dict[str, Any]]:
    """Capture privacy-scrubbed source bodies of selected logger JS functions."""
    result: list[dict[str, Any]] = []
    for name in LOGGER_JS_RESEARCH_FUNCTIONS:
        body = _extract_js_function_body(document, name)
        if body is None:
            continue
        scrubbed = anonymize_web_document(body).strip()
        truncated = len(scrubbed) > MAX_JS_FUNCTION_BODY
        if truncated:
            scrubbed = scrubbed[:MAX_JS_FUNCTION_BODY]
        result.append(
            {
                "name": name,
                "body": scrubbed,
                "body_sha256": hashlib.sha256(scrubbed.encode("utf-8")).hexdigest(),
                "truncated": truncated,
                "static_source_only": True,
                "javascript_executed": False,
            }
        )
    return result


class _WebInterfaceParser(HTMLParser):
    """Summarize forms and event hooks without submitting or executing them."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.forms: list[dict[str, Any]] = []
        self.script_sources: list[str] = []
        self.handlers: set[str] = set()
        self._current_form: dict[str, Any] | None = None

    @staticmethod
    def _attrs(attrs: list[tuple[str, str | None]]) -> dict[str, str]:
        return {name.lower(): value or "" for name, value in attrs}

    def _collect_handlers(self, attrs: dict[str, str]) -> None:
        for key in ("onclick", "onsubmit", "onchange"):
            value = attrs.get(key, "")
            for match in re.finditer(r"\b([A-Za-z_$][A-Za-z0-9_$]*)\s*\(", value):
                self.handlers.add(match.group(1))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attributes = self._attrs(attrs)
        self._collect_handlers(attributes)

        if tag == "script" and attributes.get("src"):
            self.script_sources.append(attributes["src"])
            return

        if tag == "form":
            form = {
                "method": (attributes.get("method") or "get").lower(),
                "action_raw": attributes.get("action") or "",
                "enctype": (attributes.get("enctype") or "").lower() or None,
                "fields": [],
            }
            self.forms.append(form)
            self._current_form = form
            return

        if self._current_form is None or tag not in ("input", "select", "textarea", "button"):
            return
        field_name = attributes.get("name") or attributes.get("id") or ""
        if not field_name or len(field_name) > 80:
            return
        field_type = attributes.get("type") or tag
        item = {"name": field_name, "type": field_type.lower()}
        if item not in self._current_form["fields"]:
            self._current_form["fields"].append(item)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "form":
            self._current_form = None


def _safe_same_logger_endpoint(value: str, current_path: str, host: str) -> str | None:
    """Normalize a same-logger endpoint for passive reporting only."""
    value = value.strip()
    if not value or value.startswith(("#", "javascript:")):
        return None
    try:
        target = urlsplit(urljoin(f"http://{host}{current_path}", value))
        port = target.port
    except ValueError:
        return None
    if target.scheme.lower() != "http" or target.hostname != host or port not in (None, 80):
        return None
    path = target.path or "/"
    if not path.startswith("/") or len(path) > 192:
        return None
    return path


def summarize_web_interface_read_only(
    document: str, current_path: str, host: str
) -> dict[str, Any]:
    """Extract passive form/endpoint metadata without requests, scripts or uploads."""
    parser = _WebInterfaceParser()
    try:
        parser.feed(document)
        parser.close()
    except (ValueError, TypeError):
        return {
            "path": current_path,
            "forms": [],
            "script_paths": [],
            "javascript_handlers": [],
            "candidate_local_endpoints": [],
        }

    forms: list[dict[str, Any]] = []
    endpoints: set[str] = set()
    for form in parser.forms:
        action = _safe_same_logger_endpoint(
            str(form.pop("action_raw", "")), current_path, host
        )
        if action:
            endpoints.add(action)
        forms.append({**form, "action": action})

    script_paths: list[str] = []
    for source in parser.script_sources:
        path = _safe_same_logger_endpoint(source, current_path, host)
        if path and path not in script_paths:
            script_paths.append(path)

    for match in re.finditer(
        r"[\"']([^\"']{1,160}(?:\.cgi|\.asp|\.html?|\.shtml))[\"']",
        document,
        re.IGNORECASE,
    ):
        path = _safe_same_logger_endpoint(match.group(1), current_path, host)
        if path:
            endpoints.add(path)

    return {
        "path": current_path,
        "forms": forms,
        "script_paths": script_paths,
        "javascript_handlers": sorted(parser.handlers),
        "javascript_function_sources": summarize_js_research_functions(document),
        "candidate_local_endpoints": sorted(endpoints),
        "read_only": True,
        "form_submission_performed": False,
        "javascript_executed": False,
        "upload_performed": False,
        "reboot_performed": False,
    }


class _LocalLinkParser(HTMLParser):
    """Collect navigation targets from local logger HTML without executing anything."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.targets: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attribute = "href" if tag == "a" else "src" if tag in ("frame", "iframe") else None
        if attribute is None:
            return
        for name, value in attrs:
            if name.lower() == attribute and value:
                self.targets.append(value)
                break


def _safe_local_web_path(value: str, current_path: str, host: str) -> str | None:
    """Return a same-logger, GET-only page path suitable for bounded evidence capture."""
    value = value.strip()
    if not value or value.startswith("#"):
        return None
    try:
        target = urlsplit(urljoin(f"http://{host}{current_path}", value))
        port = target.port
    except ValueError:
        return None
    if target.scheme.lower() != "http" or target.hostname != host or port not in (None, 80):
        return None
    path = target.path or "/"
    if not path.startswith("/") or len(path) > 192:
        return None
    lowered = path.lower()
    if any(token in lowered for token in _WEB_ACTION_TOKENS):
        return None
    leaf = lowered.rsplit("/", 1)[-1]
    if "." in leaf and not any(leaf.endswith(suffix) for suffix in _ALLOWED_WEB_SUFFIXES):
        return None
    return path


def _discover_local_web_paths(document: str, current_path: str, host: str) -> list[str]:
    """Discover passive same-device HTML navigation links from one logger page."""
    parser = _LocalLinkParser()
    try:
        parser.feed(document)
        parser.close()
    except (ValueError, TypeError):
        return []
    result: list[str] = []
    for target in parser.targets:
        path = _safe_local_web_path(target, current_path, host)
        if path is not None and path not in result:
            result.append(path)
    return result


def _parse_wifi_signal_metadata(document: str) -> tuple[int | None, str | None, str | None]:
    """Extract Wi-Fi signal across known firmware layouts, preserving its unit and source."""
    for source, pattern in _WIFI_SIGNAL_PATTERNS:
        if match := pattern.search(document):
            candidate = int(match.group("value"))
            raw_unit = (match.groupdict().get("unit") or "").lower()
            if raw_unit == "dbm":
                if -120 <= candidate <= 0:
                    return candidate, "dBm", source
                continue
            if raw_unit == "%":
                if 0 <= candidate <= 100:
                    return candidate, "%", source
                continue
            if candidate < 0:
                if -120 <= candidate <= 0:
                    return candidate, "dBm", source
            elif candidate <= 100:
                return candidate, "%", source
    return None, None, None


def _extract_logger_firmware(document: str) -> str | None:
    """Extract a real logger firmware value while ignoring UI help labels."""
    placeholders = {
        "main",
        "slave",
        "master",
        "primary",
        "secondary",
        "current",
        "version",
        "firmware",
        "number",
    }

    # Prefer explicit firmware variables. Optional quotes around the key also
    # cover JSON-like firmware pages in addition to the usual JavaScript form.
    explicit = re.compile(
        r"[\"']?\b(?:cover|webdata|logger|device|monitor)[_-]ver(?:sion)?\b[\"']?"
        r"\s*[:=]\s*[\"']\s*([A-Za-z0-9][A-Za-z0-9._-]{1,79})",
        re.IGNORECASE,
    )
    if match := explicit.search(document):
        return match.group(1).strip()

    # Keep the existing visible-label fallback for alternate firmware layouts,
    # but reject generic UI text such as "Firmware version (main)".
    for pattern in _FIRMWARE_PATTERNS:
        for match in pattern.finditer(document):
            candidate = match.group(1).strip()
            if candidate.lower() in placeholders or candidate.isdigit():
                continue
            return candidate
    return None


def _extract_logger_mac_oui(document: str) -> str | None:
    """Extract the logger MAC OUI only from actual named device fields."""
    mac_value = r"(?P<mac>[0-9A-F]{2}(?:[:-][0-9A-F]{2}){5})"
    field_names = (
        r"cover[_-]sta[_-]mac",
        r"cover[_-]ap[_-]mac",
        r"webdata[_-]mac",
        r"(?:logger|device|monitor|sta|ap)[_-]?mac",
        r"mac",
    )

    # Field priority matters: STA is the actual network-side logger identity
    # when both AP and STA values are present. Generic free-text MAC tokens are
    # deliberately ignored so examples such as "E.g. 00:01:02:..." cannot win.
    for field_name in field_names:
        assignment = re.compile(
            rf"[\"']?\b(?:{field_name})\b[\"']?\s*[:=]\s*[\"']?\s*{mac_value}",
            re.IGNORECASE,
        )
        if match := assignment.search(document):
            token = _MAC_TOKEN.search(match.group("mac"))
            if token:
                return ":".join(part.upper() for part in token.groups()[:3])

        element = re.compile(
            rf"(?:id|name)\s*=\s*[\"'](?:{field_name})[\"'][^>]*>\s*{mac_value}",
            re.IGNORECASE,
        )
        if match := element.search(document):
            token = _MAC_TOKEN.search(match.group("mac"))
            if token:
                return ":".join(part.upper() for part in token.groups()[:3])

    return None


def extract_logger_profile_candidates(document: str) -> dict[str, Any]:
    """Extract logger-internal Tengsheng profile IDs by static source inspection."""
    profiles: dict[tuple[str, str], dict[str, str]] = {}
    for pattern in (_LOGGER_PROFILE_PAIR_PATTERN, _LOGGER_PROFILE_OPTION_PATTERN):
        for match in pattern.finditer(document):
            profile_id = match.group("id").strip()
            name = match.group("name").strip()
            key = (profile_id, name.lower())
            profiles[key] = {
                "id": profile_id,
                "name": name,
                "raw": f"{profile_id}:{name}",
            }

    selected_id = _first_web_match(_LOGGER_PROFILE_SELECTED_ID_PATTERNS, document)
    raw_profile = _first_web_match(_RAW_PROFILE_PATTERNS, document)
    selected_profile: dict[str, str] | None = None
    if raw_profile:
        if match := _LOGGER_PROFILE_PAIR_PATTERN.search(raw_profile):
            selected_profile = {
                "id": match.group("id").strip(),
                "name": match.group("name").strip(),
                "raw": f"{match.group('id').strip()}:{match.group('name').strip()}",
            }
            selected_id = selected_id or selected_profile["id"]
            profiles[(selected_profile["id"], selected_profile["name"].lower())] = selected_profile

    return {
        "selected_id": selected_id,
        "selected_profile": selected_profile,
        "profiles": sorted(
            profiles.values(),
            key=lambda item: (int(item["id"]), item["name"].lower()),
        ),
        "evidence": {
            "inv_tp_seen": bool(re.search(r"\binv_tp\b", document, re.IGNORECASE)),
            "inv_tp_seld_seen": bool(re.search(r"\binv_tp_seld\b", document, re.IGNORECASE)),
            "inv_set_seen": bool(re.search(r"\binv_set\b", document, re.IGNORECASE)),
            "tengsheng_profile_seen": bool(_LOGGER_PROFILE_PAIR_PATTERN.search(document)),
        },
        "static_source_only": True,
        "javascript_executed": False,
    }


def _merge_logger_profile_catalog(
    catalog: dict[str, Any], document: str, source_path: str
) -> None:
    """Merge one HTML/JS source into the privacy-safe logger profile catalogue."""
    scan = extract_logger_profile_candidates(document)
    if catalog["selected_id"] is None and scan["selected_id"] is not None:
        catalog["selected_id"] = scan["selected_id"]
    if catalog["selected_profile"] is None and scan["selected_profile"] is not None:
        catalog["selected_profile"] = scan["selected_profile"]

    for key, value in scan["evidence"].items():
        catalog["evidence"][key] = bool(catalog["evidence"].get(key) or value)

    records = catalog["_records"]
    for profile in scan["profiles"]:
        record_key = f"{profile['id']}:{profile['name'].lower()}"
        if record_key not in records:
            records[record_key] = {**profile, "sources": []}
        if source_path not in records[record_key]["sources"]:
            records[record_key]["sources"].append(source_path)


def _finalize_logger_profile_catalog(catalog: dict[str, Any]) -> dict[str, Any]:
    """Return a stable JSON-ready catalogue with no internal aggregation fields."""
    profiles = sorted(
        catalog["_records"].values(),
        key=lambda item: (int(item["id"]), item["name"].lower()),
    )
    selected = catalog["selected_profile"]
    if selected is None and catalog["selected_id"] is not None:
        selected = next(
            (item for item in profiles if item["id"] == catalog["selected_id"]),
            None,
        )
    return {
        "selected_id": catalog["selected_id"],
        "selected_profile": selected,
        "discovered_profiles": profiles,
        "profile_count": len(profiles),
        "evidence": catalog["evidence"],
        "static_source_only": True,
        "javascript_executed": False,
        "form_submission_performed": False,
        "configuration_write_performed": False,
    }


def _logger_web_metadata(document: str) -> dict[str, Any]:
    """Extract non-identifying logger metadata plus a 3-character inverter prefix."""
    firmware = _extract_logger_firmware(document)
    inverter_serial = _first_web_match(_INVERTER_SERIAL_PATTERNS, document)
    raw_profile = _first_web_match(_RAW_PROFILE_PATTERNS, document)
    wifi_signal, wifi_unit, wifi_source = _parse_wifi_signal_metadata(document)
    mac_oui = _extract_logger_mac_oui(document)

    return {
        "logger_firmware_version": firmware,
        "logger_wifi_signal": wifi_signal,
        "logger_wifi_signal_unit": wifi_unit,
        "logger_wifi_signal_source": wifi_source,
        "logger_raw_profile": raw_profile,
        "logger_mac_oui": mac_oui,
        "inverter_serial_prefix": (inverter_serial[:3] if inverter_serial else None),
    }


def anonymize_web_document(document: str) -> str:
    """Return a research-useful web snapshot with device/user identifiers removed."""
    sanitized = document.replace("\r\n", "\n").replace("\r", "\n")

    inverter_serial = _first_web_match(_INVERTER_SERIAL_PATTERNS, document)
    if inverter_serial:
        replacement = f"{inverter_serial[:3]}<REDACTED>"
        sanitized = sanitized.replace(inverter_serial, replacement)

    # Remove any discovered Monitor/logger SN everywhere it appears, then also
    # scrub standalone 8-10 digit candidates to protect alternate firmware pages.
    logger_serials: set[str] = set()
    for pattern in _LOGGER_SN_PATTERNS:
        logger_serials.update(match.group(1) for match in pattern.finditer(document))
    for value in logger_serials:
        sanitized = sanitized.replace(value, "<LOGGER_SN>")
    sanitized = _SERIAL_TOKEN.sub("<LOGGER_SN>", sanitized)

    # Preserve only the MAC OUI (first three octets), never the complete address.
    def _mac_replacement(match: re.Match[str]) -> str:
        oui = ":".join(part.upper() for part in match.groups()[:3])
        return f"{oui}:XX:XX:XX"

    sanitized = _MAC_TOKEN.sub(_mac_replacement, sanitized)
    sanitized = _IPV4_TOKEN.sub("<IP>", sanitized)
    sanitized = _EMAIL_TOKEN.sub("<EMAIL>", sanitized)

    # Collect sensitive values first so duplicate visible copies are also removed.
    sensitive_values = {
        match.group("value")
        for pattern in (_SENSITIVE_ASSIGNMENT, _SENSITIVE_HTML_NAME_VALUE)
        for match in pattern.finditer(document)
        if match.group("value")
    }
    for value in sorted(sensitive_values, key=len, reverse=True):
        sanitized = sanitized.replace(value, "<REDACTED>")

    return sanitized


def capture_logger_web_pages(host: str, timeout: float) -> dict[str, Any]:
    """Capture bounded anonymized logger pages, including safe local links."""
    pages: list[dict[str, Any]] = []
    interface_analysis: list[dict[str, Any]] = []
    summary: dict[str, Any] = {
        "logger_firmware_version": None,
        "logger_wifi_signal": None,
        "logger_wifi_signal_unit": None,
        "logger_wifi_signal_source": None,
        "logger_raw_profile": None,
        "logger_mac_oui": None,
        "inverter_serial_prefix": None,
    }
    profile_catalog: dict[str, Any] = {
        "selected_id": None,
        "selected_profile": None,
        "_records": {},
        "evidence": {
            "inv_tp_seen": False,
            "inv_tp_seld_seen": False,
            "inv_set_seen": False,
            "tengsheng_profile_seen": False,
        },
    }

    pending = list(dict.fromkeys(LOGGER_WEB_CAPTURE_PATHS))
    queued = set(pending)
    attempted_paths: list[str] = []

    while pending and len(attempted_paths) < MAX_LOGGER_WEB_PATHS:
        path = pending.pop(0)
        attempted_paths.append(path)
        seen_hashes: set[str] = set()

        for authenticated in (False, True):
            document = _http_document(host, path, timeout, authenticated)
            if document is None:
                continue

            metadata = _logger_web_metadata(document)
            for key in (
                "logger_firmware_version",
                "logger_raw_profile",
                "logger_mac_oui",
                "inverter_serial_prefix",
            ):
                value = metadata[key]
                if summary[key] is None and value is not None:
                    summary[key] = value

            if metadata["logger_wifi_signal"] is not None:
                source = metadata["logger_wifi_signal_source"] or "unknown"
                current = summary["logger_wifi_signal_source"]
                current_source = (
                    str(current).rsplit(":", 1)[-1] if current is not None else None
                )
                new_priority = _WIFI_SIGNAL_PRIORITY.get(source, 999)
                current_priority = _WIFI_SIGNAL_PRIORITY.get(current_source, 999)
                if summary["logger_wifi_signal"] is None or new_priority < current_priority:
                    summary["logger_wifi_signal"] = metadata["logger_wifi_signal"]
                    summary["logger_wifi_signal_unit"] = metadata["logger_wifi_signal_unit"]
                    summary["logger_wifi_signal_source"] = f"{path}:{source}"

            _merge_logger_profile_catalog(profile_catalog, document, path)

            interface = summarize_web_interface_read_only(document, path, host)
            if (
                interface["forms"]
                or interface["script_paths"]
                or interface["javascript_handlers"]
                or path in LOGGER_RESEARCH_PATHS
            ):
                interface_analysis.append(interface)

            # Static external scripts can carry the complete inverter profile table.
            # Fetch only same-logger HTTP script paths discovered in already-read pages.
            for script_path in interface["script_paths"]:
                if script_path in queued or len(queued) >= MAX_LOGGER_WEB_PATHS:
                    continue
                queued.add(script_path)
                pending.append(script_path)

            sanitized = anonymize_web_document(document)
            digest = hashlib.sha256(sanitized.encode("utf-8")).hexdigest()
            if digest not in seen_hashes:
                seen_hashes.add(digest)
                pages.append(
                    {
                        "path": path,
                        "authenticated": authenticated,
                        "content_sha256": digest,
                        "content": sanitized,
                    }
                )

            for discovered in _discover_local_web_paths(document, path, host):
                if discovered in queued or len(queued) >= MAX_LOGGER_WEB_PATHS:
                    continue
                queued.add(discovered)
                pending.append(discovered)

    known = set(LOGGER_WEB_CAPTURE_PATHS)
    return {
        "attempted": True,
        "pages_found": len(pages),
        "page_paths_found": sorted({page["path"] for page in pages}),
        "paths_attempted": attempted_paths,
        "discovered_paths": [path for path in attempted_paths if path not in known],
        "summary": summary,
        "logger_profile_catalog": _finalize_logger_profile_catalog(profile_catalog),
        "interface_analysis": interface_analysis,
        "pages": pages,
        "privacy": {
            "raw_html_stored": False,
            "anonymized_html_stored": True,
            "logger_sn_stored": False,
            "host_ip_stored": False,
            "full_inverter_serial_stored": False,
            "inverter_serial_prefix_characters": 3,
            "full_mac_stored": False,
            "mac_oui_stored": True,
            "wifi_credentials_stored": False,
            "same_logger_links_only": True,
            "profile_catalog_names_and_ids_only": True,
            "external_scripts_get_only": True,
            "form_submission_performed": False,
            "javascript_executed": False,
            "firmware_upload_performed": False,
            "logger_reboot_performed": False,
            "max_page_paths": MAX_LOGGER_WEB_PATHS,
        },
    }

def _web_identity_from_document(
    document: str,
) -> tuple[set[int], str | None, str | None, bool]:
    serials: set[int] = set()
    for pattern in _LOGGER_SN_PATTERNS:
        for match in pattern.finditer(document):
            candidate = int(match.group(1))
            if _valid_monitor_sn(candidate):
                serials.add(candidate)

    firmware = _extract_logger_firmware(document)
    hint = protocol_from_firmware(firmware)
    recognized = bool(
        serials
        or hint
        or re.search(
            r"\b(?:webdata|cover)[_-](?:ver|mid|sn)\b",
            document,
            re.IGNORECASE,
        )
    )
    return serials, firmware, hint, recognized


def probe_logger_web(
    host: str,
    timeout: float,
    *,
    allow_authenticated: bool = False,
) -> DiscoveryDevice | None:
    """Identify a TSUN logger from local web pages without credential spraying."""
    aggregate = DiscoveryDevice(host=host, http_open=True)
    recognized = False
    for path in LOGGER_STATUS_PATHS:
        document = _http_document(host, path, timeout, False)
        if document is not None:
            serials, firmware, hint, is_tsun = _web_identity_from_document(document)
            aggregate.serial_candidates.update(serials)
            aggregate.firmware_version = aggregate.firmware_version or firmware
            aggregate.protocol_hint = aggregate.protocol_hint or hint
            recognized = recognized or is_tsun

        # Only send the legacy admin:admin credential to an explicitly targeted
        # host, or after the unauthenticated page has already identified TSUN.
        if (allow_authenticated or recognized) and not (
            aggregate.serial_candidates and aggregate.protocol_hint
        ):
            document = _http_document(host, path, timeout, True)
            if document is not None:
                serials, firmware, hint, is_tsun = _web_identity_from_document(document)
                aggregate.serial_candidates.update(serials)
                aggregate.firmware_version = aggregate.firmware_version or firmware
                aggregate.protocol_hint = aggregate.protocol_hint or hint
                recognized = recognized or is_tsun

        if aggregate.serial_candidates and aggregate.protocol_hint:
            break
    if not recognized:
        return None
    aggregate.sources.add("http80")
    return aggregate


def probe_ap_identity(host: str, port: int, timeout: float) -> int | None:
    """Retrieve logger SN from AP response identity using read-only SN=0 probes."""
    probes = (
        (build_1511_request(0xA1, 0x01, 0x0BB8, 0x0BD0), 0),
        (build_modbus_request(0x3009, 0x301E), 0),
        (build_modbus_request(0x1100, 0x1100), 0x1097),
    )
    for payload, sensor_list in probes:
        try:
            request = build_ap_frame(0, payload, sensor_list=sensor_list)
            with socket.create_connection((host, port), timeout=timeout) as sock:
                sock.settimeout(timeout)
                sock.sendall(request)
                frame = read_ap_frame(sock)
            return extract_ap_logger_sn(frame)
        except (OSError, TsunProtocolError, ValueError):
            continue
    return None


def _parallel_map(
    hosts: Iterable[str], function: Callable[[str], Any], *, workers: int = 24
) -> dict[str, Any]:
    host_list = list(dict.fromkeys(hosts))
    if not host_list:
        return {}
    result: dict[str, Any] = {}
    with ThreadPoolExecutor(max_workers=min(workers, len(host_list))) as executor:
        futures = {executor.submit(function, host): host for host in host_list}
        for future in as_completed(futures):
            host = futures[future]
            try:
                result[host] = future.result()
            except Exception:
                result[host] = None
    return result


def discover_candidates(
    args: argparse.Namespace,
) -> tuple[list[DiscoveryDevice], dict[str, int]]:
    """Combine every safe discovery path into one candidate set."""
    explicit_networks = {_parse_scan_network(value) for value in (args.network or [])}
    networks = set(explicit_networks)
    networks.update(local_ipv4_networks())

    udp_targets = {"255.255.255.255"}
    udp_targets.update(str(network.broadcast_address) for network in networks)
    port_timeouts = {
        args.port: args.tcp_scan_timeout,
        80: args.http_scan_timeout,
        TUYA_TCP_PORT: args.tcp_scan_timeout,
    }
    tcp_hosts: set[str] = set()
    http_hosts: set[str] = set()
    tuya_hosts: set[str] = set()
    scanned: set[IPv4Network] = set()

    def scan_networks(batch: set[IPv4Network]) -> None:
        for network in sorted(
            batch, key=lambda item: (int(item.network_address), item.prefixlen)
        ):
            print(
                f"Network discovery: scanning {network} on TCP {args.port}, "
                f"HTTP 80 and Tuya TCP {TUYA_TCP_PORT}..."
            )
        result = scan_tcp_ports_parallel(batch, port_timeouts)
        tcp_hosts.update(result.get(args.port, []))
        http_hosts.update(result.get(80, []))
        tuya_hosts.update(result.get(TUYA_TCP_PORT, []))
        scanned.update(batch)

    # UDP announcements are passive/broadcast waits: run them while the TCP
    # scan of the already-known local networks is in progress.
    with ThreadPoolExecutor(max_workers=2) as executor:
        udp_future = executor.submit(
            discover_udp_targets, udp_targets, timeout=args.discovery_timeout
        )
        tuya_future = executor.submit(discover_tuya_udp, args.discovery_timeout)
        scan_networks(set(networks))
        initial_udp = udp_future.result()
        tuya_udp = tuya_future.result()

    devices: dict[str, DiscoveryDevice] = {}
    extra: set[IPv4Network] = set()
    for incoming in (*initial_udp, *tuya_udp):
        current = devices.setdefault(incoming.host, DiscoveryDevice(host=incoming.host))
        _merge_device(current, incoming)
        found_network = _network_around_host(incoming.host)
        networks.add(found_network)
        if found_network not in scanned:
            extra.add(found_network)
    if extra:
        scan_networks(extra)

    candidate_hosts = sorted(tcp_hosts | http_hosts, key=_host_sort_key)
    if candidate_hosts:
        directed = discover_udp_targets(
            candidate_hosts,
            timeout=min(args.discovery_timeout, 2.5),
        )
        for incoming in directed:
            current = devices.setdefault(incoming.host, DiscoveryDevice(host=incoming.host))
            _merge_device(current, incoming)

    web_results = _parallel_map(
        sorted(http_hosts, key=_host_sort_key),
        lambda host: probe_logger_web(host, args.http_page_timeout),
    )
    for host, incoming in web_results.items():
        if incoming is None:
            continue
        current = devices.setdefault(host, DiscoveryDevice(host=host))
        _merge_device(current, incoming)

    ap_results = _parallel_map(
        sorted(tcp_hosts, key=_host_sort_key),
        lambda host: probe_ap_identity(host, args.port, min(args.timeout, 3.0)),
    )
    for host, logger_sn in ap_results.items():
        if logger_sn is None:
            continue
        current = devices.setdefault(host, DiscoveryDevice(host=host))
        current.serial_candidates.add(int(logger_sn))
        current.sources.add("ap_identity")

    # Keep 8899 candidates even when a busy logger missed all identity probes.
    # They are still verified later by a real read-only protocol transaction.
    for host in tcp_hosts:
        current = devices.setdefault(host, DiscoveryDevice(host=host))
        current.tcp_8899_open = True
        current.sources.add("tcp8899")
    for host in http_hosts:
        if host in devices:
            devices[host].http_open = True
    for host in tuya_hosts:
        current = devices.setdefault(host, DiscoveryDevice(host=host))
        current.tuya_6668_open = True
        current.sources.add("tuya_tcp6668")

    return (
        sorted(devices.values(), key=lambda item: _host_sort_key(item.host)),
        {
            "udp_devices": len(initial_udp),
            "tuya_udp_devices": len(tuya_udp),
            "tcp_candidates": len(tcp_hosts),
            "http_candidates": len(http_hosts),
            "tuya_tcp_candidates": len(tuya_hosts),
            "identified_candidates": len(devices),
            "networks_scanned": len(networks),
        },
    )


def resolve_single_host_identity(args: argparse.Namespace, host: str) -> DiscoveryDevice:
    """Resolve one explicit host through UDP, web and AP identity paths."""
    device = DiscoveryDevice(host=host)
    for incoming in discover_udp_targets(
        (host,), timeout=min(args.discovery_timeout, 2.5)
    ):
        if incoming.host == host:
            _merge_device(device, incoming)

    web = probe_logger_web(host, args.http_page_timeout, allow_authenticated=True)
    if web is not None:
        _merge_device(device, web)

    if _tcp_port_open(host, args.port, args.tcp_scan_timeout):
        device.tcp_8899_open = True
        device.sources.add("tcp8899")
        logger_sn = probe_ap_identity(host, args.port, min(args.timeout, 3.0))
        if logger_sn is not None:
            device.serial_candidates.add(logger_sn)
            device.sources.add("ap_identity")
    if _tcp_port_open(host, TUYA_TCP_PORT, args.tcp_scan_timeout):
        device.tuya_6668_open = True
        device.sources.add("tuya_tcp6668")
    for incoming in discover_tuya_udp(min(args.discovery_timeout, 1.5)):
        if incoming.host == host:
            _merge_device(device, incoming)
    return device


def _prompt_monitor_sn(
    prompt: str = "Monitor SN: ", *, allow_skip: bool = False
) -> int | None:
    """Read a Monitor SN using ordinary stdin for reliable Windows terminals."""
    while True:
        answer = input(prompt).strip()
        if allow_skip and not answer:
            return None
        try:
            number = int(answer)
        except ValueError:
            print(
                "Monitor SN must be numeric."
                + (" Press Enter to skip." if allow_skip else "")
            )
            continue
        if _valid_monitor_sn(number):
            return number
        print("Monitor SN must fit the four-byte logger field.")


def resolve_targets(
    args: argparse.Namespace,
) -> tuple[list[tuple[str, int, dict[str, Any]]], dict[str, int]]:
    """Resolve all candidates; --host deliberately restricts to one."""
    summary = {"devices_found": 0, "targets_resolved": 0, "targets_skipped": 0}

    if args.host is not None:
        host = args.host.strip()
        if not host:
            raise ValueError("A logger IP address is required")
        print("Identifying the supplied logger (UDP + TCP + HTTP + AP identity)...")
        device = resolve_single_host_identity(args, host)
        monitor_sn = args.serial
        discovered_sn = False
        if monitor_sn is None and len(device.serial_candidates) == 1:
            monitor_sn = next(iter(device.serial_candidates))
            discovered_sn = True
        tuya_candidate = (
            monitor_sn is None
            and not device.serial_candidates
            and _is_tuya_candidate(device)
        )
        if monitor_sn is None and not tuya_candidate:
            print("Monitor SN could not be resolved automatically.")
            monitor_sn = _prompt_monitor_sn()
        if tuya_candidate:
            monitor_sn = 0
            print("Tuya/ThingClips LAN candidate detected; no TSUN Monitor SN required.")
        assert monitor_sn is not None
        summary["devices_found"] = 1
        summary["targets_resolved"] = 1
        report = {
            "attempted": True,
            "devices_found": 1,
            "host_discovered": bool(device.sources),
            "monitor_sn_discovered": discovered_sn,
            "target_index": 1,
            "multi_device_scan": False,
            "sources": sorted(device.sources),
            "firmware_version": device.firmware_version,
            "protocol_hint": device.protocol_hint,
            "tuya_evidence": _is_tuya_candidate(device),
            **(_tuya_candidate_metadata(device, user_selected_host=True) if tuya_candidate else {}),
        }
        return [(host, monitor_sn, report)], summary

    print(
        "Searching for TSUN and Tuya/ThingClips devices "
        "(UDP + TCP 8899 + HTTP + AP identity + Tuya TCP 6668)..."
    )
    devices, stats = discover_candidates(args)
    summary["devices_found"] = len(devices)
    print(
        "Discovery results: "
        f"UDP={stats['udp_devices']}, TCP8899={stats['tcp_candidates']}, "
        f"HTTP={stats['http_candidates']}, TuyaUDP={stats['tuya_udp_devices']}, "
        f"TuyaTCP6668={stats['tuya_tcp_candidates']}, "
        f"identified={stats['identified_candidates']}, "
        f"networks={stats['networks_scanned']}"
    )

    if not devices:
        host = input("Logger IP address: ").strip()
        if not host:
            raise ValueError("A logger IP address is required")
        device = resolve_single_host_identity(args, host)
        monitor_sn = args.serial
        discovered_sn = False
        if monitor_sn is None and len(device.serial_candidates) == 1:
            monitor_sn = next(iter(device.serial_candidates))
            discovered_sn = True
        tuya_candidate = (
            monitor_sn is None
            and not device.serial_candidates
            and _is_tuya_candidate(device)
        )
        if monitor_sn is None and not tuya_candidate:
            print("Monitor SN could not be resolved automatically.")
            monitor_sn = _prompt_monitor_sn()
        if tuya_candidate:
            monitor_sn = 0
            print("Tuya/ThingClips LAN candidate detected; no TSUN Monitor SN required.")
        assert monitor_sn is not None
        summary["devices_found"] = 1
        summary["targets_resolved"] = 1
        report = {
            "attempted": True,
            "devices_found": 1,
            "host_discovered": bool(device.sources),
            "monitor_sn_discovered": discovered_sn,
            "target_index": 1,
            "multi_device_scan": False,
            "sources": sorted(device.sources),
            "firmware_version": device.firmware_version,
            "protocol_hint": device.protocol_hint,
            "tuya_evidence": _is_tuya_candidate(device),
            **(_tuya_candidate_metadata(device, user_selected_host=True) if tuya_candidate else {}),
        }
        return [(host, monitor_sn, report)], summary

    if args.serial is not None and len(devices) > 1:
        raise ValueError(
            "--serial/--monitor-sn without --host is ambiguous when several loggers "
            "are found; omit it or add --host"
        )

    print(f"{len(devices)} candidate logger(s) found. Every candidate will be validated.")
    targets: list[tuple[str, int, dict[str, Any]]] = []
    multi = len(devices) > 1
    for index, device in enumerate(devices, 1):
        sources = ", ".join(sorted(device.sources)) or "network scan"
        hint = f", firmware hint={device.protocol_hint}" if device.protocol_hint else ""
        print(f"Logger {index}/{len(devices)}: {device.host} [{sources}{hint}]")

        monitor_sn: int | None = None
        discovered_sn = False
        tuya_candidate = False
        if args.serial is not None and len(devices) == 1:
            monitor_sn = args.serial
        elif len(device.serial_candidates) == 1:
            monitor_sn = next(iter(device.serial_candidates))
            discovered_sn = True
        elif not device.serial_candidates and _is_tuya_candidate(device):
            monitor_sn = 0
            tuya_candidate = True
            print("  Tuya/ThingClips LAN candidate; no TSUN Monitor SN required.")
        else:
            state = "ambiguous" if device.serial_candidates else "missing"
            print(f"  Monitor SN {state}.")
            prompt = (
                f"Monitor SN for logger {index}/{len(devices)} at {device.host}"
                + (" (Enter to skip): " if multi else ": ")
            )
            monitor_sn = _prompt_monitor_sn(prompt, allow_skip=multi)
            if monitor_sn is None:
                print(f"Skipping logger {index}/{len(devices)}; no Monitor SN supplied.")
                summary["targets_skipped"] += 1
                continue

        report = {
            "attempted": True,
            "devices_found": len(devices),
            "host_discovered": True,
            "monitor_sn_discovered": discovered_sn,
            "target_index": index,
            "multi_device_scan": multi,
            "sources": sorted(device.sources),
            "firmware_version": device.firmware_version,
            "protocol_hint": device.protocol_hint,
            "tuya_evidence": _is_tuya_candidate(device),
            **(_tuya_candidate_metadata(device) if tuya_candidate else {}),
        }
        targets.append((device.host, monitor_sn, report))

    if not targets:
        raise ValueError("No discovered logger has a usable Monitor SN")
    summary["targets_resolved"] = len(targets)
    return targets, summary


# ---------------------------------------------------------------------------
# Capture plans / protocol detection
# ---------------------------------------------------------------------------

def split_modbus_range(start: int, end: int) -> list[tuple[int, int]]:
    blocks: list[tuple[int, int]] = []
    cursor = start
    while cursor <= end:
        chunk_end = min(end, cursor + MAX_MODBUS_REGISTERS_PER_READ - 1)
        blocks.append((cursor, chunk_end))
        cursor = chunk_end + 1
    return blocks


def capture_plans(protocol: str, full: bool) -> tuple[list[tuple], list[tuple]]:
    if protocol == "02b0":
        dynamic = split_modbus_range(0x3000, 0x302F)
        supplemental = (
            split_modbus_range(0x2000, 0x205F)
            if full
            else [
                (0x2007, 0x2007),
                *split_modbus_range(0x2011, 0x2013),
                *split_modbus_range(0x2014, 0x202C),
                *split_modbus_range(0x202D, 0x205F),
            ]
        )
        return dynamic, supplemental

    if protocol == "1097":
        dynamic = [
            *split_modbus_range(0x1100, 0x110F),
            *split_modbus_range(0x1200, 0x122F),
            *split_modbus_range(0x1300, 0x133F),
        ]
        supplemental = (
            [
                *split_modbus_range(0x1008, 0x100F),
                *split_modbus_range(0x1400, 0x144F),
            ]
            if full
            else [
                *split_modbus_range(0x1008, 0x100F),
                (0x1400, 0x1400),
                (0x1423, 0x1423),
                (0x1437, 0x1437),
            ]
        )
        return dynamic, supplemental

    if protocol == "3026":
        # Experimental read-only candidate family. Keep the capture raw until
        # the hardware mapping is validated on real devices.
        return split_modbus_range(0x0000, 0x002C), []

    if protocol == "1511":
        dynamic = [
            (0xA1, 0x01, 0x0BB8, 0x0BD7),
            (0xA2, 0x02, 0x0CE4, 0x0CE7),
            (0xA3, 0x03, 0x0E10, 0x0E2D),
            (0xA4, 0x04, 0x0ED8, 0x0EF5),
        ]
        return dynamic, [(0xA1, 0x21, 0x07D0, 0x082F)]

    raise ValueError(f"Unsupported protocol: {protocol}")


def _probe_protocol(
    protocol: str, host: str, port: int, sn: int, timeout: float
) -> None:
    if protocol == "1511":
        read_1511_block(
            host, port, sn, 0xA1, 0x01, 0x0BB8, 0x0BB8, timeout=timeout
        )
    elif protocol == "02b0":
        read_modbus_block(
            host,
            port,
            sn,
            0x3000,
            0x3000,
            sensor_list=0x02B0,
            timeout=timeout,
        )
    elif protocol == "1097":
        read_modbus_block(
            host,
            port,
            sn,
            0x1100,
            0x1100,
            sensor_list=0x1097,
            timeout=timeout,
        )
    elif protocol == "3026":
        read_modbus_block(
            host,
            port,
            sn,
            0x0000,
            0x0000,
            sensor_list=0x3026,
            timeout=timeout,
        )
    else:
        raise ValueError(f"Unsupported protocol: {protocol}")


def _host_level_failure_kind(error: BaseException) -> str | None:
    """Return a protocol-independent connectivity failure kind, if any.

    These failures happen before any TSUN frame is sent, so retrying the other
    protocol families on the same address cannot give a different answer.
    """
    if isinstance(error, socket.gaierror):
        return "dns"
    if isinstance(error, ConnectionRefusedError):
        return "refused"
    if (
        isinstance(error, OSError)
        and not isinstance(error, (TimeoutError, ConnectionResetError))
        and error.errno in _HOST_UNREACHABLE_ERRNOS
    ):
        return "unreachable"
    if (
        isinstance(error, TimeoutError)
        and getattr(error, "tsun_phase", None) == "connect"
    ):
        return "connect_timeout"
    return None


# Deterministic refusals need fewer confirmations than a connect timeout, which
# can be a sleeping Wi-Fi logger.
_HOST_LEVEL_CONFIRMATIONS = {
    "dns": 2,
    "unreachable": 2,
    "refused": 2,
    "connect_timeout": PROTOCOL_PROBE_RETRIES,
}


def detect_protocol(
    requested: str,
    host: str,
    port: int,
    sn: int,
    timeout: float,
    hint: str | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    attempts: list[dict[str, Any]] = []
    if requested != "auto":
        candidates = (requested,)
    elif hint in SUPPORTED_PROTOCOLS:
        candidates = (hint, *(item for item in SUPPORTED_PROTOCOLS if item != hint))
    else:
        candidates = SUPPORTED_PROTOCOLS

    last_error: Exception | None = None
    host_level: str | None = None
    for position, protocol in enumerate(candidates):
        failures: list[dict[str, Any]] = []
        kinds: list[str | None] = []
        for attempt in range(1, PROTOCOL_PROBE_RETRIES + 1):
            try:
                _probe_protocol(protocol, host, port, sn, timeout)
            except Exception as err:
                last_error = err
                failures.append(
                    {"attempt": attempt, "error": safe_error_details(err)}
                )
                kinds.append(_host_level_failure_kind(err))
                kind = kinds[0]
                if (
                    kind is not None
                    and all(item == kind for item in kinds)
                    and attempt >= _HOST_LEVEL_CONFIRMATIONS[kind]
                ):
                    host_level = kind
                    break
                if attempt < PROTOCOL_PROBE_RETRIES:
                    time.sleep(PROTOCOL_RETRY_DELAY)
                continue
            attempts.append(
                {"protocol": protocol, "result": "success", "attempt": attempt}
            )
            return protocol, attempts
        attempts.append(
            {"protocol": protocol, "result": "failure", "attempts": failures}
        )
        if host_level is not None:
            # The TCP connection itself failed identically on every attempt;
            # the remaining protocol families would only repeat that failure.
            for skipped in candidates[position + 1 :]:
                attempts.append(
                    {
                        "protocol": skipped,
                        "result": "skipped",
                        "reason": f"host_level_failure:{host_level}",
                    }
                )
            break

    error = ProtocolDetectionError(
        "No supported TSUN local protocol detected after "
        f"{PROTOCOL_PROBE_RETRIES} attempts per protocol",
        attempts,
    )
    error.host_level_failure = host_level
    raise error from last_error


@dataclass(slots=True)
class _V5SequenceState:
    """Sequence state used by a direct Solarman V5 client session."""

    receive_index: int = 0
    send_index: int = 0

    def next_send(self) -> int:
        self.send_index = (self.send_index + 1) & 0xFF
        return (self.receive_index << 8) | self.send_index

    def observe(self, value: int) -> None:
        self.receive_index = (value >> 8) & 0xFF
        self.send_index = value & 0xFF


def _probe_descriptor(probe: dict[str, Any]) -> dict[str, Any]:
    """Return a stable, privacy-safe catalog descriptor for reports/tests."""
    result: dict[str, Any] = {
        "id": str(probe["id"]),
        "maturity": str(probe["maturity"]),
        "protocol": str(probe["protocol"]),
        "envelope": str(probe["envelope"]),
        "kind": str(probe["kind"]),
        "sequence_mode": str(probe.get("sequence_mode", "n/a")),
        "read_only": True,
    }
    if "sensor_list" in probe:
        result["sensor_list"] = f"0x{int(probe['sensor_list']):04X}"
    if "function" in probe:
        result["function"] = f"0x{int(probe['function']):02X}"
    if "start" in probe:
        result["start"] = f"0x{int(probe['start']):04X}"
    if "count" in probe:
        result["count"] = int(probe["count"])
    return result


def diagnostic_probe_catalogs(*, full: bool) -> dict[str, list[dict[str, Any]]]:
    """Expose the capability catalogs without implementation provenance names."""
    research = [*RESEARCH_PROBE_CATALOG]
    if full:
        research.extend(RESEARCH_EXTENDED_PROBE_CATALOG)
    return {
        "local": [_probe_descriptor(item) for item in LOCAL_PROBE_CATALOG],
        "research": [_probe_descriptor(item) for item in research],
    }


def _order_research_probes(
    requested: str, hint: str | None, *, full: bool
) -> list[dict[str, Any]]:
    probes = [dict(item) for item in RESEARCH_PROBE_CATALOG]
    if full:
        probes.extend(dict(item) for item in RESEARCH_EXTENDED_PROBE_CATALOG)
    if requested != "auto":
        probes = [item for item in probes if item["protocol"] == requested]
    elif hint in SUPPORTED_PROTOCOLS:
        probes.sort(key=lambda item: item["protocol"] != hint)
    return probes


def _build_catalog_payload(probe: dict[str, Any]) -> bytes:
    start = int(probe["start"])
    end = start + int(probe["count"]) - 1
    if probe["kind"] == "modbus_rtu":
        return build_modbus_read_request(
            start, end, function=int(probe.get("function", 0x03))
        )
    if probe["kind"] == "native_1511":
        return build_1511_request(
            int(probe.get("address_tag", 0xA1)),
            int(probe.get("native_function", 0x01)),
            start,
            end,
        )
    raise ValueError(f"Unsupported read-only probe kind: {probe['kind']}")


def _summarize_v5_frame(frame: bytes) -> dict[str, Any]:
    """Summarize any V5 envelope without retaining logger identity bytes."""
    try:
        if len(frame) < 13 or frame[0] != 0xA5 or frame[-1] != 0x15:
            raise TsunProtocolError("Invalid V5 frame markers or minimum length")
        expected = int.from_bytes(frame[1:3], "little") + 13
        if len(frame) != expected:
            raise TsunProtocolError("Invalid V5 frame length")
        if checksum_ap(frame[1:-2]) != frame[-2]:
            raise TsunProtocolError("Invalid V5 checksum")
    except Exception as err:
        return {"valid": False, "error": safe_error_details(err)}
    control = int.from_bytes(frame[3:5], "little")
    sequence = int.from_bytes(frame[5:7], "little")
    is_command_response = control in V5_COMMAND_RESPONSE_CONTROLS
    return {
        "valid": True,
        "control": f"0x{control:04X}",
        "control_is_command_response": is_command_response,
        "sequence": sequence,
        "sequence_low": sequence & 0xFF,
        "frame_type": frame[11] if len(frame) > 11 else None,
        "status": frame[12] if len(frame) > 12 else None,
        "envelope_payload_bytes": int.from_bytes(frame[1:3], "little"),
        "embedded_payload_bytes": max(0, len(frame) - 27) if is_command_response else None,
        "logger_identity_stored": False,
    }


def _classify_catalog_payload(
    probe: dict[str, Any], response_payload: bytes
) -> dict[str, Any]:
    """Classify one embedded response while keeping unknown payloads raw-free."""
    if response_payload in SHORT_LOGGER_MARKERS:
        return {
            "result": "short_marker_only",
            "marker": response_payload.hex(" ").upper(),
            "valid_data": False,
        }
    start = int(probe["start"])
    count = int(probe["count"])
    end = start + count - 1
    if probe["kind"] == "modbus_rtu":
        function = int(probe.get("function", 0x03))
        if len(response_payload) < 5 or response_payload[0] != 0x01:
            return {"result": "non_modbus_payload", "valid_data": False}
        if crc16_modbus(response_payload[:-2]) != response_payload[-2:]:
            return {"result": "invalid_modbus_crc", "valid_data": False}
        response_function = response_payload[1]
        if response_function == (function | 0x80):
            return {
                "result": "modbus_exception",
                "function": f"0x{response_function:02X}",
                "exception_code": response_payload[2],
                "valid_data": False,
                "transport_valid": True,
            }
        if response_function != function:
            return {
                "result": "unexpected_modbus_function",
                "function": f"0x{response_function:02X}",
                "valid_data": False,
            }
        data_length = response_payload[2]
        expected = count * 2
        valid_length = (
            data_length == expected
            and len(response_payload) == 3 + data_length + 2
        )
        return {
            "result": "valid_read_response" if valid_length else "unexpected_modbus_length",
            "function": f"0x{response_function:02X}",
            "register_count": count if valid_length else None,
            "valid_data": valid_length,
            "transport_valid": True,
        }
    if probe["kind"] == "native_1511":
        try:
            registers = parse_1511_response(
                response_payload,
                int(probe.get("address_tag", 0xA1)),
                int(probe.get("native_function", 0x01)),
                start,
                end,
            )
        except Exception as err:
            return {
                "result": "invalid_native_response",
                "error": safe_error_details(err),
                "valid_data": False,
            }
        return {
            "result": "valid_read_response",
            "register_count": len(registers),
            "valid_data": True,
            "transport_valid": True,
        }
    return {"result": "unsupported_probe_kind", "valid_data": False}


def _build_solarman_v4_read_request(logger_sn: int) -> bytes:
    """Build the historical V4 command 0x0001 (read inverter data)."""
    if not _valid_monitor_sn(logger_sn):
        raise ValueError("Monitor SN must fit the four-byte logger field")
    serial = logger_sn.to_bytes(4, "little")
    body = b"\x02\x41\xB1" + serial + serial + b"\x01\x00"
    return b"\x68" + body + bytes((sum(body) & 0xFF, 0x16))


def _recv_v4_bounded(sock: socket.socket, timeout: float) -> bytes:
    data = bytearray()
    deadline = time.monotonic() + timeout
    while len(data) < 8192 and (remaining := deadline - time.monotonic()) > 0:
        sock.settimeout(min(remaining, 0.35 if data else remaining))
        try:
            chunk = sock.recv(min(2048, 8192 - len(data)))
        except socket.timeout:
            break
        if not chunk:
            break
        data.extend(chunk)
    return bytes(data)


def _run_v4_read_probe(
    host: str, port: int, sn: int, timeout: float
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "attempted": True,
        "id": "v4_read_inverter_data",
        "envelope": "solarman_v4",
        "command": "0x0001",
        "read_only": True,
    }
    try:
        request = _build_solarman_v4_read_request(sn)
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.settimeout(timeout)
            sock.sendall(request)
            response = _recv_v4_bounded(sock, timeout)
    except Exception as err:
        result["result"] = "transport_error"
        result["error"] = safe_error_details(err)
        return result
    result["response_bytes"] = len(response)
    if not response:
        result["result"] = "no_response"
        return result
    result["looks_like_v4"] = response[:1] == b"\x68" and response[-1:] == b"\x16"
    result["result"] = "v4_response" if result["looks_like_v4"] else "unknown_response"
    result["raw_response_stored"] = False
    return result


def _read_research_v5_command_response(
    sock: socket.socket,
    timeout: float,
    sequence: _V5SequenceState,
) -> tuple[bytes, list[dict[str, Any]]]:
    """Read through bounded unsolicited/heartbeat V5 frames to a command reply."""
    deadline = time.monotonic() + timeout
    interleaved: list[dict[str, Any]] = []
    while len(interleaved) < 8:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        sock.settimeout(remaining)
        frame = read_ap_frame(sock)
        summary = _summarize_v5_frame(frame)
        if summary.get("valid") and isinstance(summary.get("sequence"), int):
            sequence.observe(int(summary["sequence"]))
        if summary.get("control_is_command_response"):
            return frame, interleaved
        interleaved.append(summary)
    raise socket.timeout("No Solarman V5 command response before timeout")


def run_research_probe_catalog(
    host: str,
    port: int,
    sn: int,
    timeout: float,
    *,
    requested: str = "auto",
    hint: str | None = None,
    full: bool = False,
) -> dict[str, Any]:
    """Run the additive read-only fallback after the local catalog failed.

    The existing zero-sequence detection path is deliberately untouched.  This
    fallback uses a single V5 session, adaptive sequence state and known bounded
    read transactions, stopping as soon as a strong candidate is found.
    """
    probes = _order_research_probes(requested, hint, full=full)
    probe_timeout = min(timeout, RESEARCH_PROBE_TIMEOUT_CAP)
    result: dict[str, Any] = {
        "attempted": bool(probes),
        "read_only": True,
        "strategy": "adaptive_v5_after_local_failure",
        "catalogs": diagnostic_probe_catalogs(full=full),
        "attempts": [],
        "passive_observation": {"attempted": False},
        "v5_transport_detected": False,
        "candidate_protocol": None,
        "matched_probe": None,
        "confidence": "none",
        "safety": {
            "configuration_write_performed": False,
            "inverter_write_performed": False,
            "cloud_access_performed": False,
            "allowed_modbus_functions": ["0x03", "0x04"],
            "same_connection": True,
            "stops_on_valid_read": True,
        },
    }
    if not probes:
        result["reason"] = "no research probe matches the requested protocol"
        return result

    sequence = _V5SequenceState()
    try:
        with socket.create_connection((host, port), timeout=probe_timeout) as sock:
            sock.settimeout(probe_timeout)
            result["passive_observation"] = {
                "attempted": True,
                "wait_seconds": RESEARCH_PASSIVE_WAIT,
                "received": False,
            }
            ready, _, _ = select.select([sock], [], [], RESEARCH_PASSIVE_WAIT)
            if ready:
                try:
                    passive_frame = read_ap_frame(sock)
                    summary = _summarize_v5_frame(passive_frame)
                    result["passive_observation"].update(
                        {"received": True, "frame": summary}
                    )
                    if summary.get("valid") and isinstance(summary.get("sequence"), int):
                        sequence.observe(int(summary["sequence"]))
                    if summary.get("control_is_command_response"):
                        result["v5_transport_detected"] = True
                except Exception as err:
                    result["passive_observation"].update(
                        {"received": True, "error": safe_error_details(err)}
                    )

            for probe in probes:
                payload = _build_catalog_payload(probe)
                sequence_value = sequence.next_send()
                request = build_ap_frame(
                    sn,
                    payload,
                    sensor_list=int(probe.get("sensor_list", 0)),
                    sequence=sequence_value,
                )
                attempt: dict[str, Any] = {
                    **_probe_descriptor(probe),
                    "sequence_sent": sequence_value,
                    "result": "pending",
                }
                if full:
                    attempt["request_payload"] = payload.hex(" ").upper()
                started = time.monotonic()
                try:
                    sock.settimeout(probe_timeout)
                    sock.sendall(request)
                    frame, interleaved = _read_research_v5_command_response(
                        sock, probe_timeout, sequence
                    )
                    if interleaved:
                        attempt["interleaved_frames"] = interleaved
                except (socket.timeout, TimeoutError):
                    attempt["result"] = "timeout"
                    attempt["latency_ms"] = round(
                        (time.monotonic() - started) * 1000, 1
                    )
                    result["attempts"].append(attempt)
                    time.sleep(RESEARCH_PROBE_DELAY)
                    continue
                except Exception as err:
                    attempt["result"] = "transport_error"
                    attempt["error"] = safe_error_details(err)
                    attempt["latency_ms"] = round(
                        (time.monotonic() - started) * 1000, 1
                    )
                    result["attempts"].append(attempt)
                    break

                attempt["latency_ms"] = round(
                    (time.monotonic() - started) * 1000, 1
                )
                summary = _summarize_v5_frame(frame)
                attempt["frame"] = summary
                if summary.get("valid") and isinstance(summary.get("sequence"), int):
                    sequence.observe(int(summary["sequence"]))
                    summary["sequence_low_echo_matches"] = (
                        int(summary["sequence"]) & 0xFF
                    ) == (sequence_value & 0xFF)
                if summary.get("control_is_command_response"):
                    result["v5_transport_detected"] = True
                try:
                    response_payload = parse_ap_frame(frame)
                except Exception as err:
                    attempt["result"] = "invalid_v5_response"
                    attempt["error"] = safe_error_details(err)
                    result["attempts"].append(attempt)
                    time.sleep(RESEARCH_PROBE_DELAY)
                    continue

                classification = _classify_catalog_payload(probe, response_payload)
                attempt["classification"] = classification
                attempt["result"] = str(classification["result"])

                # Some loggers first return a two-byte marker and then the real
                # read response on the same connection.  Keep that behavior
                # bounded and read-only rather than declaring a false failure.
                if response_payload in SHORT_LOGGER_MARKERS:
                    try:
                        sock.settimeout(min(probe_timeout, CHARACTERIZATION_MARKER_WAIT))
                        followup_frame, followup_interleaved = (
                            _read_research_v5_command_response(
                                sock,
                                min(probe_timeout, CHARACTERIZATION_MARKER_WAIT),
                                sequence,
                            )
                        )
                        if followup_interleaved:
                            attempt["followup_interleaved_frames"] = followup_interleaved
                        followup_summary = _summarize_v5_frame(followup_frame)
                        attempt["followup_frame"] = followup_summary
                        if (
                            followup_summary.get("valid")
                            and isinstance(followup_summary.get("sequence"), int)
                        ):
                            sequence.observe(int(followup_summary["sequence"]))
                        followup_payload = parse_ap_frame(followup_frame)
                        followup = _classify_catalog_payload(probe, followup_payload)
                        attempt["followup_classification"] = followup
                        if followup.get("valid_data"):
                            classification = followup
                            attempt["result"] = "valid_read_response_after_short_marker"
                    except (socket.timeout, TimeoutError):
                        attempt["followup"] = "none_before_timeout"
                    except Exception as err:
                        attempt["followup"] = "invalid"
                        attempt["followup_error"] = safe_error_details(err)

                result["attempts"].append(attempt)
                if classification.get("valid_data"):
                    result["candidate_protocol"] = str(probe["protocol"])
                    result["matched_probe"] = str(probe["id"])
                    result["confidence"] = "valid_read_response"
                    break
                time.sleep(RESEARCH_PROBE_DELAY)
    except Exception as err:
        result["session_error"] = safe_error_details(err)

    if result["candidate_protocol"] is None and result["v5_transport_detected"]:
        result["confidence"] = "v5_transport_only"

    # The historical V4 read is deliberately a full-capture fallback only, and
    # is skipped as soon as V5 transport has been established.
    result["v4_read_probe"] = (
        _run_v4_read_probe(host, port, sn, probe_timeout)
        if full
        and result["candidate_protocol"] is None
        and not result["v5_transport_detected"]
        else {
            "attempted": False,
            "read_only": True,
            "reason": "not needed" if full else "requires --full",
        }
    )
    return result


# ---------------------------------------------------------------------------
# Failure classification, logger firmware assessment, unit labels (v2.9.3)
# ---------------------------------------------------------------------------

DIAGNOSIS_SCHEMA_VERSION = 1
# Logger firmware tails observed in community reports.  The validated 1097
# reference exposes TCP 8899; the newer 05_02 build was reported without it.
LOGGER_FIRMWARE_1097_REFERENCE = (5, 0, 0, 0, 0x0A)
LOGGER_FIRMWARE_1097_TCP_8899_UNAVAILABLE = (5, 2, 0, 0, 0x0F)
_LOGGER_FIRMWARE_TAIL = re.compile(
    r"(\d{2})_(\d{2})\.(\d{2})\.(\d{2})\.([0-9A-Fa-f]{2})$"
)
HOST_LEVEL_CAUSES = frozenset(
    {
        "host_name_not_resolved",
        "network_unreachable",
        "no_response_at_address",
    }
)

_MESSAGES: dict[str, dict[str, str]] = {
    "host_name_not_resolved": {
        "en": (
            "The address could not be resolved. Enter the logger's numeric IP "
            "address (see your router's device list), without http:// or a path."
        ),
        "fr": (
            "L'adresse n'a pas pu être résolue. Saisissez l'adresse IP numérique "
            "du logger (liste des appareils de votre box), sans http:// ni chemin."
        ),
    },
    "network_unreachable": {
        "en": (
            "This address is not reachable from this computer. Use the logger's "
            "IP on the same network (no VPN, guest Wi-Fi or isolated VLAN)."
        ),
        "fr": (
            "Cette adresse n'est pas joignable depuis cet ordinateur. Utilisez l'IP "
            "du logger sur le même réseau (sans VPN, Wi-Fi invité ou VLAN isolé)."
        ),
    },
    "no_response_at_address": {
        "en": (
            "Nothing answered at this address. Check the IP in your router, that "
            "the logger is powered and connected to Wi-Fi, and that this computer "
            "is on the same network. Many loggers are powered only from the PV "
            "panels: if it is night or there is not enough sunlight, the logger "
            "may simply be off. Retry this capture during active solar production."
        ),
        "fr": (
            "Rien ne répond à cette adresse. Vérifiez l'IP dans votre box, que le "
            "logger est alimenté et connecté au Wi-Fi, et que cet ordinateur est "
            "sur le même réseau. De nombreux loggers sont alimentés uniquement par "
            "les panneaux : s'il fait nuit ou si l'ensoleillement est insuffisant, "
            "le logger peut simplement être éteint. Refaites ce test pendant une "
            "production solaire active."
        ),
    },
    "logger_firmware_blocks_8899": {
        "en": (
            "The logger reports a firmware (05_02 or newer on 1097) that has been "
            "observed without local TCP 8899, so no local read is possible yet. "
            "Do not update the logger firmware if you rely on local monitoring; "
            "sharing this report helps to add support."
        ),
        "fr": (
            "Le logger indique un firmware (05_02 ou plus récent en 1097) observé "
            "sans TCP 8899 local : aucune lecture locale n'est possible pour "
            "l'instant. Ne mettez pas à jour le firmware du logger si vous "
            "dépendez de la lecture locale ; partager ce rapport aide à ajouter "
            "la prise en charge."
        ),
    },
    "port_8899_closed_logger_web_up": {
        "en": (
            "The logger web page answers but TCP 8899 is refused. A recent logger "
            "firmware or a disabled local service is the likely cause; TSUN Local "
            "cannot read this logger yet."
        ),
        "fr": (
            "La page web du logger répond mais le TCP 8899 est refusé. Cause "
            "probable : firmware récent du logger ou service local désactivé ; "
            "TSUN Local ne peut pas encore lire ce logger."
        ),
    },
    "port_8899_closed_device_up": {
        "en": (
            "The address answers but nothing listens on TCP 8899: probably not a "
            "TSUN logger (check the IP) or a logger firmware without TCP 8899."
        ),
        "fr": (
            "L'adresse répond mais rien n'écoute sur le TCP 8899 : probablement "
            "pas un logger TSUN (vérifiez l'IP) ou un firmware de logger sans "
            "TCP 8899."
        ),
    },
    "tuya_device_not_logger": {
        "en": (
            "This address looks like a Tuya/ThingClips device, not a TSUN logger. "
            "Tuya devices are only detected, never read; use the IP of the "
            "TSUN logger."
        ),
        "fr": (
            "Cette adresse ressemble à un appareil Tuya/ThingClips, pas a un "
            "logger TSUN. Les appareils Tuya sont seulement détectés, jamais lus ; "
            "utilisez l'IP du logger TSUN."
        ),
    },
    "v5_no_reply": {
        "en": (
            "TCP 8899 accepts the connection but the logger gives no valid reply. "
            "Close other apps using the logger (TSUN app, another Home Assistant), "
            "wait one minute, then retry; check the Monitor SN if it was typed by hand."
        ),
        "fr": (
            "Le TCP 8899 accepte la connexion mais le logger ne donne aucune "
            "réponse valide. Fermez les autres applications qui utilisent le "
            "logger (appli TSUN, autre Home Assistant), attendez une minute puis "
            "réessayez ; vérifiez le SN Monitor s'il a été saisi à la main."
        ),
    },
    "connection_closed_by_logger": {
        "en": (
            "The logger accepts then closes the connection, usually because "
            "another client holds its single local session. Close the TSUN app "
            "or disable the other integration, wait one minute, then retry."
        ),
        "fr": (
            "Le logger accepte puis ferme la connexion, en général car un autre "
            "client occupe sa session locale unique. Fermez l'appli TSUN ou "
            "désactivez l'autre intégration, attendez une minute puis réessayez."
        ),
    },
    "unexpected_reply": {
        "en": (
            "The device answers on TCP 8899 with data that is not a valid TSUN "
            "reply. Check that the IP belongs to the logger and retry; share the "
            "report if it persists."
        ),
        "fr": (
            "L'appareil répond sur le TCP 8899 par des données qui ne sont pas "
            "une réponse TSUN valide. Vérifiez que l'IP est celle du logger et "
            "réessayez ; partagez le rapport si cela persiste."
        ),
    },
    "unknown": {
        "en": "The cause could not be determined; share this report so it can be analysed.",
        "fr": "La cause n'a pas pu être déterminée ; partagez ce rapport pour analyse.",
    },
}


def assess_logger_firmware(firmware: str | None) -> dict[str, Any]:
    """Assess a logger firmware string against the observed 1097 TCP 8899 change.

    Only the public firmware identifier is inspected; nothing personal is read.
    """
    text = str(firmware or "").strip()[:80]
    protocol = protocol_from_firmware(text)
    result: dict[str, Any] = {
        "firmware_protocol": protocol,
        "version_tail": None,
        "status": "unknown",
        "tcp_8899_expected": None,
        "warning": False,
    }
    if not text:
        return result
    if protocol != "1097":
        result["status"] = "not_1097" if protocol else "unknown"
        return result
    match = _LOGGER_FIRMWARE_TAIL.search(text)
    if match is None:
        result["status"] = "unknown_format"
        return result
    major, minor, third, fourth = (int(match.group(i)) for i in range(1, 5))
    build = int(match.group(5), 16)
    version = (major, minor, third, fourth, build)
    result["version_tail"] = (
        f"{major:02d}_{minor:02d}.{third:02d}.{fourth:02d}.{build:02X}"
    )
    if version >= LOGGER_FIRMWARE_1097_TCP_8899_UNAVAILABLE:
        result.update(
            status="tcp_8899_unavailable_reported",
            tcp_8899_expected=False,
            warning=True,
            exact_reported_build=(
                version == LOGGER_FIRMWARE_1097_TCP_8899_UNAVAILABLE
            ),
        )
    elif version > LOGGER_FIRMWARE_1097_REFERENCE:
        result.update(
            status="newer_than_validated_reference",
            tcp_8899_expected=None,
            warning=True,
        )
    elif version == LOGGER_FIRMWARE_1097_REFERENCE:
        result.update(status="validated_reference", tcp_8899_expected=True)
    else:
        result.update(status="older_than_validated_reference", tcp_8899_expected=True)
    return result


def _console_language() -> str:
    value = os.environ.get("TSUN_DIAGNOSTIC_LANG", "")
    if not value:
        try:
            value = locale.getlocale()[0] or ""
        except (ValueError, TypeError):
            value = ""
    if not value:
        value = os.environ.get("LC_ALL") or os.environ.get("LANG") or ""
    return "fr" if value.lower().startswith("fr") else "en"


def _error_kind(error: dict[str, Any]) -> str:
    kind = str(error.get("type", ""))
    detail = str(error.get("detail", ""))
    phase = error.get("phase")
    if kind == "gaierror":
        return "dns"
    if "unreachable" in detail:
        return "unreachable"
    if kind == "ConnectionRefusedError":
        return "refused"
    if kind in ("TimeoutError", "timeout"):
        return "connect_timeout" if phase == "connect" else "read_timeout"
    if kind == "ConnectionResetError" or "end of TCP stream" in detail:
        return "reset"
    if kind == "TsunProtocolError":
        return "invalid"
    return "other"


_SAFE_ATTEMPT_ERROR_KEYS = ("type", "detail", "phase")
_PII_STRING = re.compile(
    r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])|(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}"
    r"|[^@\s]+@[^@\s]+|(?<!\d)\d{8,}(?!\d)"
)


_KNOWN_ERROR_DETAIL = re.compile(
    r"^(?:Invalid |Unexpected |AP |Modbus exception |1511 returned |timeout |"
    r"connection |host name |network )[A-Za-z0-9 ._-]{0,60}$"
)


def _scrub_text(value: Any, limit: int = 120) -> str:
    return _PII_STRING.sub("[removed]", str(value)[:limit])


def sanitize_detection_attempts(attempts: Any) -> list[dict[str, Any]]:
    """Keep only the fixed, non-personal fields of detection attempts."""
    clean: list[dict[str, Any]] = []
    for entry in attempts if isinstance(attempts, list) else []:
        if not isinstance(entry, dict):
            continue
        item: dict[str, Any] = {
            key: _scrub_text(entry[key], 60)
            for key in ("protocol", "result", "reason")
            if key in entry
        }
        if isinstance(entry.get("attempt"), int):
            item["attempt"] = entry["attempt"]
        inner = []
        for sub in entry.get("attempts") or []:
            if not isinstance(sub, dict) or not isinstance(sub.get("error"), dict):
                continue
            error = {}
            for key in _SAFE_ATTEMPT_ERROR_KEYS:
                if key not in sub["error"]:
                    continue
                text = _scrub_text(sub["error"][key], 80)
                if key == "detail" and not _KNOWN_ERROR_DETAIL.match(text):
                    text = "other"
                elif key == "type" and not re.fullmatch(r"[A-Za-z0-9_]{1,40}", text):
                    text = "other"
                elif key == "phase" and text not in ("connect", "read"):
                    continue
                error[key] = text
            inner.append(
                {
                    "attempt": sub["attempt"] if isinstance(sub.get("attempt"), int) else None,
                    "error": error,
                }
            )
        if "attempts" in entry:
            item["attempts"] = inner
        clean.append(item)
    return clean


_SAFE_DISCOVERY_KEYS = (
    "attempted", "devices_found", "host_discovered", "monitor_sn_discovered",
    "target_index", "multi_device_scan", "firmware_version", "protocol_hint",
    "transport_kind", "tuya_tcp_6668", "tuya_udp_seen", "tuya_udp_ports",
    "tuya_framing", "tuya_evidence", "inverter_likelihood", "non_inverter_likely",
    "tsun_link_evidence", "support_status", "counts_as_inverter_compatibility",
)


def sanitize_discovery_report(discovery: Any) -> dict[str, Any]:
    """Copy only fields designed for anonymized reports; scrub free text."""
    if not isinstance(discovery, dict):
        return {}
    clean: dict[str, Any] = {}
    for key in _SAFE_DISCOVERY_KEYS:
        if key not in discovery:
            continue
        value = discovery[key]
        if isinstance(value, str):
            value = _scrub_text(value, 80)
        elif isinstance(value, (list, tuple, set)):
            value = sorted(_scrub_text(item, 40) for item in value)
        elif not isinstance(value, (bool, int, float, type(None))):
            continue
        clean[key] = value
    sources = discovery.get("sources")
    if isinstance(sources, (list, tuple, set)):
        clean["sources"] = sorted(_scrub_text(item, 40) for item in sources)
    return clean


def classify_detection_failure(
    attempts: list[dict[str, Any]] | None,
    *,
    discovery: dict[str, Any] | None = None,
    logger_web: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Explain a failed protocol detection with an actionable, anonymous cause."""
    discovery = discovery if isinstance(discovery, dict) else {}
    logger_web = logger_web if isinstance(logger_web, dict) else {}
    kinds: list[str] = []
    for entry in attempts or []:
        if not isinstance(entry, dict):
            continue
        for item in entry.get("attempts") or []:
            if isinstance(item, dict) and isinstance(item.get("error"), dict):
                kinds.append(_error_kind(item["error"]))
    counts = {kind: kinds.count(kind) for kind in sorted(set(kinds))}
    sources = {str(item).lower() for item in (discovery.get("sources") or [])}
    web_up = bool(logger_web.get("pages_found")) or "http80" in sources
    tuya_seen = bool(
        discovery.get("tuya_evidence")
        or discovery.get("tuya_tcp_6668")
        or discovery.get("tuya_udp_seen")
    )
    firmware = assess_logger_firmware(
        discovery.get("firmware_version")
        or (logger_web.get("summary") or {}).get("logger_firmware_version")
    )
    sn_by_hand = discovery.get("monitor_sn_discovered") is False

    connected_kinds = {"read_timeout", "reset", "invalid", "other"}
    host_kinds = {"dns", "unreachable", "refused", "connect_timeout"}
    present = set(kinds)
    evidence: list[str] = []
    confidence = "high"

    if not present:
        cause, confidence = "unknown", "low"
    elif present <= host_kinds or not (present & connected_kinds):
        # Every transport error happened before any frame could be exchanged.
        for kind in ("dns", "unreachable", "connect_timeout", "refused"):
            if kind in present:
                dominant = kind
                break
        if len(present) > 1:
            confidence = "medium"
        if dominant == "dns":
            cause = "host_name_not_resolved"
        elif dominant == "unreachable":
            cause = "network_unreachable"
        elif dominant == "connect_timeout":
            cause = "no_response_at_address"
            if web_up or tuya_seen:
                confidence = "medium"
        else:  # refused: the host is up, nothing listens on the port
            if firmware["warning"]:
                cause = "logger_firmware_blocks_8899"
            elif web_up:
                cause = "port_8899_closed_logger_web_up"
            elif tuya_seen:
                cause = "tuya_device_not_logger"
            else:
                cause = "port_8899_closed_device_up"
                confidence = "medium"
    else:
        if present & connected_kinds and present & host_kinds:
            evidence.append("intermittent_connectivity")
            confidence = "medium"
        if "invalid" in present:
            cause = "unexpected_reply"
        elif "reset" in present:
            cause = "connection_closed_by_logger"
        elif "read_timeout" in present:
            cause = "v5_no_reply"
        else:
            cause, confidence = "unknown", "low"
        if firmware["warning"] and cause in ("v5_no_reply", "connection_closed_by_logger"):
            cause = "logger_firmware_blocks_8899"
            confidence = "medium"
        elif tuya_seen and cause == "v5_no_reply":
            evidence.append("tuya_tcp_6668_same_address")
            confidence = "medium"
        if sn_by_hand and cause == "v5_no_reply":
            evidence.append("monitor_sn_entered_manually")

    if web_up:
        evidence.append("logger_web_page_answered")
    if tuya_seen:
        evidence.append("tuya_evidence_same_address")
    if firmware["warning"]:
        evidence.append(f"logger_firmware_{firmware['status']}")
    evidence = sorted(set(evidence))
    return {
        "schema_version": DIAGNOSIS_SCHEMA_VERSION,
        "cause": cause,
        "confidence": confidence,
        "host_level": cause in HOST_LEVEL_CAUSES,
        "error_kind_counts": counts,
        "evidence": evidence,
        "logger_firmware_assessment": firmware,
        "user_action": dict(_MESSAGES[cause]),
    }


def firmware_warning_message(assessment: dict[str, Any]) -> dict[str, str] | None:
    """Return the user-facing warning for a logger firmware assessment."""
    status = assessment.get("status")
    if status == "tcp_8899_unavailable_reported":
        return dict(_MESSAGES["logger_firmware_blocks_8899"])
    if status == "newer_than_validated_reference":
        return {
            "en": (
                "This logger firmware is newer than the validated reference "
                "(05_00.00.00.0A). A newer build has been reported without local "
                "TCP 8899: update the logger with caution."
            ),
            "fr": (
                "Ce firmware de logger est plus récent que la référence validée "
                "(05_00.00.00.0A). Une version plus récente a été signalée sans "
                "TCP 8899 local : mettez le logger à jour avec prudence."
            ),
        }
    return None


# --- Tuya: detection only -------------------------------------------------

def tuya_inverter_assessment(
    *,
    tsun_link_evidence: Iterable[str],
    user_selected_host: bool,
) -> dict[str, Any]:
    """Classify whether a Tuya device plausibly is a TSUN microinverter.

    The tool never reads Tuya status; this only prevents unrelated Tuya devices
    seen during a network scan from being counted as inverters.
    """
    evidence = sorted(set(str(item) for item in tsun_link_evidence))
    if evidence:
        likelihood = "possible_inverter"
    elif user_selected_host:
        likelihood = "unconfirmed_user_selected"
    else:
        likelihood = "probably_not_inverter"
    return {
        "inverter_likelihood": likelihood,
        "non_inverter_likely": likelihood == "probably_not_inverter",
        "tsun_link_evidence": evidence,
        "support_status": "detected_not_supported",
        "counts_as_inverter_compatibility": False,
    }


def _tsun_link_evidence(device: DiscoveryDevice) -> list[str]:
    evidence = []
    if device.tcp_8899_open:
        evidence.append("tcp_8899_open")
    if device.serial_candidates:
        evidence.append("logger_identity_found")
    if device.firmware_version:
        evidence.append("logger_firmware_found")
    if device.protocol_hint:
        evidence.append("protocol_hint")
    sources = {str(item) for item in device.sources}
    if sources & {"udp48899", "ap_identity", "http80"}:
        evidence.append("logger_discovery_source")
    return sorted(set(evidence))


# --- Local per-unit label --------------------------------------------------

UNIT_LABEL_MAX_LENGTH = 32
_UNIT_LABEL_FORBIDDEN = (
    re.compile(r"\d{1,3}(?:[.:]\d{1,3}){3}"),  # IPv4-like
    re.compile(r"(?:[0-9A-Fa-f]{2}[:-]){2,}[0-9A-Fa-f]{2}"),  # MAC-like
    re.compile(r"@"),  # e-mail-like
    re.compile(r"\d{6,}"),  # serial-like digit run
    re.compile(r"[A-Za-z0-9]{12,}"),  # long token
    re.compile(r"https?://", re.IGNORECASE),
)


def clean_unit_label(value: str) -> str:
    """Validate a user-chosen unit label (e.g. a roof name) for the report."""
    text = " ".join(str(value).split())
    if not text:
        raise ValueError("unit label is empty")
    if len(text) > UNIT_LABEL_MAX_LENGTH:
        raise ValueError(f"unit label is limited to {UNIT_LABEL_MAX_LENGTH} characters")
    if any(ord(char) < 32 or ord(char) == 127 for char in text):
        raise ValueError("unit label contains control characters")
    for pattern in _UNIT_LABEL_FORBIDDEN:
        if pattern.search(text):
            raise ValueError(
                "unit label looks like an address, serial number, e-mail or "
                "network name; use a simple name such as 'North roof'"
            )
    return text


def _unit_label_arg(value: str) -> tuple[int | None, str]:
    """Parse ``[N=]LABEL`` for --label."""
    index: int | None = None
    text = value
    head, sep, tail = value.partition("=")
    if sep and head.strip().isdigit():
        index = int(head.strip())
        text = tail
        if index < 1 or index > 99:
            raise argparse.ArgumentTypeError("label target number must be 1-99")
    try:
        return index, clean_unit_label(text)
    except ValueError as err:
        raise argparse.ArgumentTypeError(str(err)) from None


def unit_label_for_target(
    labels: Iterable[tuple[int | None, str]] | None,
    discovered_index: int,
    sequence: int,
    total: int,
) -> str | None:
    """Pick the label for one target (numbered labels first, then in order)."""
    items = list(labels or [])
    for number, text in items:
        if number == discovered_index:
            return text
    plain = [text for number, text in items if number is None]
    if total == 1 and len(plain) == 1:
        return plain[0]
    if 1 <= sequence <= len(plain) and total > 1:
        return plain[sequence - 1]
    return None


# --- 1097 PV analysis ------------------------------------------------------

def analyze_pv_inputs(decoded: dict[str, Any]) -> dict[str, Any] | None:
    """Tabulate PV inputs and detect the paired-panel current pattern."""
    count = decoded.get("detected_pv_count")
    if not isinstance(count, int) or count < 1:
        return None
    rows = []
    for number in range(1, count + 1):
        voltage = decoded.get(f"pv{number}_voltage")
        current = decoded.get(f"pv{number}_current")
        power = decoded.get(f"pv{number}_power")
        if not all(isinstance(item, (int, float)) for item in (voltage, current, power)):
            continue
        rows.append(
            {"input": number, "voltage_v": voltage, "current_a": current, "power_w": power}
        )
    result: dict[str, Any] = {"inputs": rows, "paired_current_pattern": "not_applicable"}
    if len(rows) >= 4 and len(rows) % 2 == 0:
        odd = [row["current_a"] for row in rows[0::2]]
        even = [row["current_a"] for row in rows[1::2]]
        odd_active = sum(item >= 0.05 for item in odd)
        even_active = sum(item >= 0.05 for item in even)
        if odd_active and not even_active:
            pattern = "odd_inputs_only"
        elif even_active and not odd_active:
            pattern = "even_inputs_only"
        elif odd_active or even_active:
            pattern = "all_inputs_active" if odd_active == even_active == len(odd) else "mixed"
        else:
            pattern = "no_current_low_light_or_night"
        result["paired_current_pattern"] = pattern
    return result


def register_key(protocol: str, block: tuple, address: int) -> str:
    if protocol == "1511":
        tag, function, _start, _end = block
        return f"{tag:02X}/{function:02X}:0x{address:04X}"
    return f"0x{address:04X}"


def _block_descriptor(protocol: str, block: tuple) -> dict[str, Any]:
    if protocol == "1511":
        tag, function, start, end = block
        return {
            "address_tag": f"0x{tag:02X}",
            "function": f"0x{function:02X}",
            "start": f"0x{start:04X}",
            "end": f"0x{end:04X}",
        }
    start, end = block
    return {
        "function": "0x03",
        "start": f"0x{start:04X}",
        "end": f"0x{end:04X}",
    }


def read_plan(
    protocol: str,
    host: str,
    port: int,
    sn: int,
    plan: Iterable[tuple],
    timeout: float,
) -> tuple[dict[str, int], list[dict[str, Any]], list[dict[str, Any]]]:
    registers: dict[str, int] = {}
    blocks: list[dict[str, Any]] = []
    trace: list[dict[str, Any]] = []

    for block in plan:
        record = _block_descriptor(protocol, block)
        try:
            if protocol == "1511":
                tag, function, start, end = block
                values, request_payload, response_payload = read_1511_block(
                    host,
                    port,
                    sn,
                    tag,
                    function,
                    start,
                    end,
                    timeout=timeout,
                )
            else:
                start, end = block
                sensor_list = (
                    0x02B0 if protocol == "02b0"
                    else 0x1097 if protocol == "1097"
                    else 0x3026 if protocol == "3026"
                    else 0
                )
                values, request_payload, response_payload = read_modbus_block(
                    host,
                    port,
                    sn,
                    start,
                    end,
                    sensor_list=sensor_list,
                    timeout=timeout,
                )
        except Exception as err:
            record["result"] = "failure"
            record["error"] = safe_error_details(err)
            trace.append({**record, "stage": "failure"})
        else:
            record["result"] = "success"
            record["register_count"] = len(values)
            record["registers"] = [
                {
                    "key": register_key(protocol, block, address),
                    "address": address,
                    "address_hex": f"0x{address:04X}",
                    "raw_decimal": value,
                    "raw_hex": f"0x{value:04X}",
                }
                for address, value in sorted(values.items())
            ]
            for address, value in values.items():
                registers[register_key(protocol, block, address)] = value
            trace.append(
                {
                    **record,
                    "stage": "complete",
                    "request_payload": request_payload.hex(" ").upper(),
                    "response_payload": response_payload.hex(" ").upper(),
                }
            )
        blocks.append(record)

    return registers, blocks, trace


# ---------------------------------------------------------------------------
# Analysis / established decoding
# ---------------------------------------------------------------------------

def analyze_snapshots(snapshots: list[dict[str, Any]]) -> dict[str, list[str]]:
    result = {
        "changing_registers": [],
        "stable_registers": [],
        "zero_registers": [],
        "ffff_registers": [],
        "incomplete_registers": [],
    }
    if not snapshots:
        return result

    maps = [snapshot.get("registers", {}) for snapshot in snapshots]
    all_keys = sorted(set().union(*(mapping.keys() for mapping in maps)))
    for key in all_keys:
        if not all(key in mapping for mapping in maps):
            result["incomplete_registers"].append(key)
            continue
        values = [mapping[key] for mapping in maps]
        if len(set(values)) > 1:
            result["changing_registers"].append(key)
        elif values[0] == 0:
            result["zero_registers"].append(key)
        elif values[0] == 0xFFFF:
            result["ffff_registers"].append(key)
        else:
            result["stable_registers"].append(key)
    return result


def _address_map(raw: dict[str, int]) -> dict[int, int]:
    result: dict[int, int] = {}
    for key, value in raw.items():
        try:
            address = int(key.rsplit("0x", 1)[1], 16)
        except (IndexError, ValueError):
            continue
        result[address] = value
    return result


def _u32(registers: dict[int, int], high: int) -> int | None:
    if high not in registers or high + 1 not in registers:
        return None
    return (registers[high] << 16) | registers[high + 1]


def firmware_version(value: int) -> str:
    raw = f"{value:04X}"
    return f"V{raw[0]}.{raw[1]}.{raw[2:]}"


def _detect_pv_count(protocol: str, r: dict[int, int]) -> int:
    if protocol == "1511":
        bases = (0x0E10, 0x0E17, 0x0E1E, 0x0ED8, 0x0EDF, 0x0EE6)
        totals = (0x0E28, 0x0E2A, 0x0E2C, 0x0EF0, 0x0EF2, 0x0EF4)
        detected = 1
        for number, (base, total) in enumerate(zip(bases, totals), 1):
            if any(
                0 < r.get(address, 0) < 0xFFFF
                for address in (
                    base,
                    base + 1,
                    base + 2,
                    base + 5,
                    total,
                    total + 1,
                )
            ):
                detected = number
        return detected

    if protocol == "3026":
        # Raw-only experimental capture: no PV-count inference until validated.
        return 0

    if protocol == "1097":
        detected = 0
        for number in range(1, 7):
            base = 0x1302 + (number - 1) * 7
            if any(
                0 < r.get(address, 0) < 0xFFFF
                for address in range(base, base + 7)
            ):
                detected = number
        return max(detected, 1)

    detected = 1
    for number in range(1, 5):
        base = 0x3010 + (number - 1) * 3
        energy = 0x301F + (number - 1) * 3
        if any(
            0 < r.get(address, 0) < 0xFFFF
            for address in (base, base + 1, base + 2, energy)
        ):
            detected = number
    return detected


def decode_known(protocol: str, raw: dict[str, int]) -> dict[str, Any]:
    """Decode established fields only; research candidates stay raw."""
    r = _address_map(raw)
    data: dict[str, Any] = {}
    pv_count = _detect_pv_count(protocol, r)

    if protocol == "02b0":
        mapping = {
            "inverter_status_raw": (0x3000, 1),
            "ac_voltage": (0x3009, 0.1),
            "ac_current": (0x300A, 0.01),
            "ac_frequency": (0x300B, 0.01),
            "inverter_temperature": (0x300C, 1),
            "rated_power": (0x300E, 1),
            "ac_power": (0x300F, 0.1),
            "ac_energy_today": (0x301C, 0.01),
            "max_designed_power": (0x2007, 1),
        }
        for key, (address, scale) in mapping.items():
            if address not in r:
                continue
            value: float | int = r[address] * scale
            if key == "inverter_temperature":
                value = r[address] - 40
            data[key] = round(value, 3) if isinstance(value, float) else value
        if 0x202C in r:
            data["output_coefficient"] = round(r[0x202C] * 100 / 1024, 2)
        for number in range(1, pv_count + 1):
            base = 0x3010 + (number - 1) * 3
            if all(address in r for address in (base, base + 1, base + 2)):
                data[f"pv{number}_voltage"] = round(r[base] * 0.1, 2)
                data[f"pv{number}_current"] = round(r[base + 1] * 0.01, 2)
                data[f"pv{number}_power"] = round(r[base + 2] * 0.1, 2)
        data["note_02b0_total_energy"] = (
            "Total-energy width is intentionally left raw so device variants "
            "can be validated independently."
        )

    elif protocol == "1097":
        if 0x100A in r:
            data["protocol_version"] = firmware_version(r[0x100A])
        if 0x100C in r:
            data["inverter_version"] = firmware_version(r[0x100C])
        mapping = {
            "inverter_status_raw": (0x1100, 1),
            "ac_voltage": (0x1200, 0.1),
            "ac_current": (0x1201, 0.01),
            "ac_power": (0x1202, 0.1),
            "ac_frequency": (0x1209, 0.01),
            "rated_power": (0x1210, 1),
            "ac_energy_today": (0x1212, 0.01),
        }
        for key, (address, scale) in mapping.items():
            if address in r:
                data[key] = round(r[address] * scale, 3)
        total = _u32(r, 0x1213)
        if total is not None:
            data["ac_energy_total"] = round(total * 0.01, 2)
        if 0x1216 in r:
            data["insulation_impedance_rx"] = round(r[0x1216] * 0.01, 2)
        if 0x1217 in r:
            data["insulation_impedance_ry"] = round(r[0x1217] * 0.01, 2)
        if 0x1218 in r:
            data["inverter_temperature"] = r[0x1218] - 40
        if 0x1400 in r:
            data["country_profile_raw"] = r[0x1400]
        if 0x1423 in r:
            data["output_coefficient"] = round(r[0x1423] * 100 / 1024, 2)
        if 0x1437 in r:
            data["max_designed_power"] = r[0x1437]
        for number in range(1, pv_count + 1):
            base = 0x1302 + (number - 1) * 7
            if all(address in r for address in (base, base + 1, base + 2)):
                data[f"pv{number}_voltage"] = round(r[base] * 0.1, 2)
                data[f"pv{number}_current"] = round(r[base + 1] * 0.01, 2)
                data[f"pv{number}_power"] = round(r[base + 2] * 0.1, 2)

    elif protocol == "3026":
        data.update(
            {
                "experimental_protocol": True,
                "candidate_sensor_list": "0x3026",
                "mapping_status": "raw_only_pending_hardware_validation",
            }
        )

    else:
        mapping = {
            "inverter_status_raw": (0x0BB8, 1),
            "ac_voltage": (0x0BC4, 0.1),
            "ac_current": (0x0BC5, 0.01),
            "ac_frequency": (0x0BC7, 0.01),
            "inverter_temperature": (0x0BC9, 1),
            "rated_power": (0x0BCC, 1),
            "ac_power": (0x0BCD, 0.1),
            "ac_energy_today": (0x0BCE, 0.01),
        }
        for key, (address, scale) in mapping.items():
            if address not in r:
                continue
            value = r[address] * scale
            if key == "inverter_temperature":
                value = r[address] - 40
            data[key] = round(value, 3) if isinstance(value, float) else value
        total = _u32(r, 0x0BCF)
        if total is not None:
            data["ac_energy_total"] = round(total * 0.01, 2)
        if 0x0BD4 in r:
            data["ambient_temperature"] = r[0x0BD4] - 40
        for key, address in {
            "dsp_firmware_version": 0x0BC0,
            "qcpu1_firmware_version": 0x0E26,
            "qcpu2_firmware_version": 0x0EEE,
        }.items():
            if address in r:
                data[key] = firmware_version(r[address])
        if 0x07D0 in r:
            data["country_profile_raw"] = r[0x07D0]
        if 0x07FA in r:
            data["max_designed_power"] = r[0x07FA]
        bases = (0x0E10, 0x0E17, 0x0E1E, 0x0ED8, 0x0EDF, 0x0EE6)
        for number, base in enumerate(bases[:pv_count], 1):
            if all(address in r for address in (base, base + 1, base + 2)):
                data[f"pv{number}_voltage"] = round(r[base] * 0.1, 2)
                data[f"pv{number}_current"] = round(r[base + 1] * 0.01, 2)
                data[f"pv{number}_power"] = round(r[base + 2] * 0.1, 2)

    data["detected_pv_count"] = pv_count
    return data


# ---------------------------------------------------------------------------
# Dump document / comparison / filenames
# ---------------------------------------------------------------------------

def _safe_filename_part(value: str) -> str:
    normalized = _SAFE_NAME.sub("-", value.lower()).strip("-._")
    return normalized or "unknown"


def default_output_path(
    model: str | None,
    protocol: str,
    timestamp: datetime,
    *,
    device_index: int | None = None,
) -> Path:
    stamp = timestamp.strftime("%Y%m%dT%H%M%SZ")
    device = f"device-{device_index:02d}_" if device_index is not None else ""
    return Path(
        f"tsun_{device}{_safe_filename_part(model or 'unknown')}_{protocol}_{stamp}.json"
    )


def output_path_for_target(
    requested: Path | None,
    model: str | None,
    protocol: str,
    timestamp: datetime,
    *,
    device_index: int,
    total_targets: int,
) -> Path:
    if requested is None:
        return default_output_path(
            model,
            protocol,
            timestamp,
            device_index=device_index if total_targets > 1 else None,
        )
    if total_targets == 1:
        return requested
    suffix = requested.suffix or ".json"
    stem = requested.stem if requested.suffix else requested.name
    return requested.parent / f"{stem}_device-{device_index:02d}{suffix}"


def _script_sha256() -> str | None:
    try:
        return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    except OSError:
        return None


def _flatten_raw_registers(registers: dict[str, int]) -> list[dict[str, Any]]:
    return [
        {"key": key, "raw_decimal": value, "raw_hex": f"0x{value:04X}"}
        for key, value in sorted(registers.items())
    ]


def capture_tuya_candidate(
    args: argparse.Namespace,
    host: str,
    discovery: dict[str, Any],
) -> dict[str, Any]:
    '''Capture privacy-safe evidence for a Tuya/ThingClips OEM LAN candidate.'''
    created_at = datetime.now(timezone.utc)
    tcp = _tuya_tcp_reachability(host, args.tcp_scan_timeout)
    udp_seen = bool(discovery.get("tuya_udp_seen"))
    framing = list(discovery.get("tuya_framing") or [])
    ports = list(discovery.get("tuya_udp_ports") or [])
    confirmed = bool(tcp.get("reachable") or udp_seen)

    return {
        "format": DUMP_FORMAT,
        "schema_version": SCHEMA_VERSION,
        "metadata": {
            "timestamp_utc": created_at.isoformat(),
            "tool": "TSUN Local Hardware Validation Dump Tool",
            "tool_version": TOOL_VERSION,
            "tool_sha256": _script_sha256(),
            "tool_source": SOURCE_URL,
            "standalone": True,
            "python_required": ">=3.10",
            "read_only": True,
            "capture_mode": "full" if args.full else "standard",
            "capture_status": (
                "partial_success" if confirmed else "transport_unconfirmed"
            ),
            "detected_protocol": "tuya-lan",
            "protocol_validation_status": (
                "transport_detected" if confirmed else "transport_unconfirmed"
            ),
            "capture_limitation": "encrypted_status_requires_local_key",
            "inverter_likelihood": discovery.get("inverter_likelihood"),
            "non_inverter_likely": bool(discovery.get("non_inverter_likely")),
            "support_status": "detected_not_supported",
            "measurements_available": False,
            "device_reachable": confirmed,
            "requires_local_key_for_status": True,
            "model_family": "Tuya / ThingClips OEM candidate",
            "model_supplied_by_user": args.model,
            "pv_count": None,
            "port": TUYA_TCP_PORT,
            "privacy": {
                "host_in_output": False,
                "logger_sn_in_output": False,
                "inverter_serial_in_output": False,
                "ap_envelope_in_output": False,
                "udp_discovery_payload_in_output": False,
                "tuya_device_id_in_output": False,
                "tuya_local_key_in_output": False,
            },
        },
        "discovery": discovery,
        "tuya_lan": {
            "candidate_confirmed": confirmed,
            "transport_detected": confirmed,
            "tcp_6668": tcp,
            "udp_seen": udp_seen,
            "udp_ports": sorted(int(port) for port in ports),
            "udp_framing": sorted(str(item) for item in framing),
            "status_read_attempted": False,
            "status_read_blocked_by": "missing_local_key",
            "status_read_reason": (
                "Tuya LAN status is encrypted and requires the device-specific "
                "local key; the diagnostic does not request or store that secret."
            ),
            "device_id_requested": False,
            "local_key_requested": False,
            "local_key_stored": False,
            "configuration_write_performed": False,
            "application_payload_sent": False,
        },
        "protocol_detection": {
            "requested": args.protocol,
            "selected": "tuya-lan",
            "confidence": (
                "Tuya TCP 6668 reachable and/or Tuya UDP LAN framing observed"
            ),
            "attempts": [],
        },
        "decoded_known_measurements": {},
        "capture_summary": {
            "snapshots": 0,
            "snapshot_interval_seconds": args.interval,
            "coherent_snapshots": 0,
            "decoded_snapshot_index": None,
            "successful_block_reads": 0,
            "failed_block_reads": 0,
            "unique_raw_registers": 0,
        },
        "raw_registers": [],
        "snapshots": [],
        "analysis": analyze_snapshots([]),
        "blocks": [],
        "protocol_trace": [],
        "logger_dns_probe": {
            "attempted": False,
            "read_only": True,
            "reason": "not a TSUN logger transport",
        },
    }



def _capture_failed_protocol_observations(
    host: str,
    port: int,
    sn: int,
    timeout: float,
) -> list[dict[str, Any]]:
    """Keep one bounded raw observation for each Modbus candidate family."""
    cases = (
        ("02b0", 0x02B0, 0x3000),
        ("1097", 0x1097, 0x1100),
        ("3026", 0x3026, 0x0000),
    )
    observations: list[dict[str, Any]] = []
    probe_timeout = min(timeout, CHARACTERIZATION_TIMEOUT_CAP)
    for protocol, sensor_list, start in cases:
        try:
            observation = _observe_02b0_read(
                host,
                port,
                sn,
                start,
                start,
                sensor_list=sensor_list,
                timeout=probe_timeout,
            )
        except Exception as err:
            observation = {
                "result": "transport_error",
                "error": safe_error_details(err),
            }
        observation.update(
            {
                "protocol_candidate": protocol,
                "sensor_list": f"0x{sensor_list:04X}",
                "start": f"0x{start:04X}",
                "end": f"0x{start:04X}",
                "attempt": 1,
            }
        )
        observations.append(observation)
    return observations


def _confirmed_network_response(
    discovery: dict[str, Any],
    logger_web: dict[str, Any],
    research_detection: dict[str, Any],
) -> bool:
    """Distinguish an actual LAN response from a target merely being scanned.

    A DNS resolution failure (gaierror) or a manually entered hostname is not
    proof of reachability. Keep failed scans for diagnostics without claiming
    the inverter or logger was online.
    """
    sources = discovery.get("sources")
    discovered = bool(discovery.get("host_discovered") and sources)
    http_replied = bool(logger_web.get("pages_found", 0))
    v5_replied = bool(research_detection.get("v5_transport_detected"))
    return discovered or http_replied or v5_replied


class _SkipWeb(Exception):
    """Internal control flow: no logger web capture for unreachable hosts."""


def capture_protocol_detection_failure(
    args: argparse.Namespace,
    host: str,
    sn: int,
    discovery: dict[str, Any],
    error: ProtocolDetectionError,
) -> dict[str, Any]:
    """Create a privacy-safe JSON report even when no protocol is recognized."""
    created_at = datetime.now(timezone.utc)
    full = bool(args.full)
    pre_diagnosis = classify_detection_failure(
        error.attempts, discovery=discovery
    )
    unreachable = bool(pre_diagnosis["host_level"])
    raw_observations = (
        _capture_failed_protocol_observations(host, args.port, sn, args.timeout)
        if full and not unreachable
        else []
    )

    if unreachable:
        # TCP could not even connect: skip every follow-up probe (minutes of
        # timeouts) since none can succeed.
        research_detection = {
            "attempted": False,
            "read_only": True,
            "reason": "host_level_failure_confirmed",
            "v5_transport_detected": False,
            "candidate_protocol": None,
        }
    else:
        research_detection = run_research_probe_catalog(
            host,
            args.port,
            sn,
            args.timeout,
            requested=args.protocol,
            hint=discovery.get("protocol_hint"),
            full=full,
        )
    try:
        if unreachable:
            raise _SkipWeb()
        logger_web = capture_logger_web_pages(host, args.http_page_timeout)
    except _SkipWeb:
        logger_web = {
            "attempted": False,
            "pages_found": 0,
            "reason": "host_level_failure_confirmed",
            "privacy": {"raw_html_stored": False, "host_ip_stored": False},
        }
    except Exception as err:
        logger_web = {
            "attempted": True,
            "pages_found": 0,
            "error": safe_error_details(err),
            "privacy": {
                "raw_html_stored": False,
                "host_ip_stored": False,
            },
        }

    diagnosis = classify_detection_failure(
        error.attempts, discovery=discovery, logger_web=logger_web
    )
    if full and not unreachable:
        try:
            logger_dns_probe = probe_logger_dns_read_only(
                host, min(args.timeout, 2.5)
            )
        except Exception as err:
            logger_dns_probe = {
                "attempted": True,
                "read_only": True,
                "supported": False,
                "error": safe_error_details(err),
                "dns_server_address_stored": False,
            }
    else:
        logger_dns_probe = {
            "attempted": False,
            "read_only": True,
            "reason": "requires a full capture",
            "dns_server_address_stored": False,
        }

    return {
        "format": DUMP_FORMAT,
        "schema_version": SCHEMA_VERSION,
        "metadata": {
            "timestamp_utc": created_at.isoformat(),
            "tool": "TSUN Local Hardware Validation Dump Tool",
            "tool_version": TOOL_VERSION,
            "tool_sha256": _script_sha256(),
            "tool_source": SOURCE_URL,
            "standalone": True,
            "python_required": ">=3.10",
            "read_only": True,
            "capture_mode": "full" if full else "standard",
            "capture_status": "protocol_detection_failed",
            "detected_protocol": None,
            "protocol_validation_status": "undetected",
            "capture_limitation": "no_supported_local_protocol_detected",
            "failure_cause": diagnosis["cause"],
            "measurements_available": False,
            "device_reachable": _confirmed_network_response(
                discovery, logger_web, research_detection
            ),
            "model_family": "unknown / unsupported local protocol",
            "model_supplied_by_user": args.model,
            "pv_count": None,
            "port": args.port,
            "privacy": {
                "host_in_output": False,
                "logger_sn_in_output": False,
                "inverter_serial_in_output": False,
                "ap_envelope_in_output": False,
                "udp_discovery_payload_in_output": False,
                "logger_web_raw_html_in_output": False,
                "logger_web_anonymized_html_in_output": True,
                "logger_dns_address_in_output": False,
                "raw_protocol_probe_payloads_in_output": full,
                "inverter_serial_prefix_characters": 3,
            },
        },
        "logger_web": logger_web,
        "logger_dns_probe": logger_dns_probe,
        "protocol_characterization": {
            "attempted": False,
            "reason": "no supported protocol selected",
        },
        "research_detection": research_detection,
        "failure_diagnosis": diagnosis,
        "logger_firmware_assessment": diagnosis["logger_firmware_assessment"],
        "discovery": sanitize_discovery_report(discovery),
        "protocol_detection": {
            "requested": args.protocol,
            "selected": None,
            "confidence": "no supported protocol probe succeeded",
            "error": {
                "type": type(error).__name__,
                "message": str(error),
            },
            "attempts": sanitize_detection_attempts(error.attempts),
        },
        "protocol_failure_characterization": {
            "attempted": full,
            "read_only": True,
            "reason": (
                "bounded raw Modbus candidate observations collected"
                if full
                else "requires --full for raw candidate observations"
            ),
            "modbus_candidate_observations": raw_observations,
            "legacy_1511_raw_observation": {
                "attempted": False,
                "reason": (
                    "1511 uses different framing; normal bounded detection "
                    "attempts are retained in protocol_detection"
                ),
            },
            "safety": {
                "configuration_write_performed": False,
                "inverter_write_performed": False,
                "cloud_access_performed": False,
                "modbus_function": "0x03",
                "registers_per_candidate": 1,
            },
        },
        "decoded_known_measurements": {},
        "capture_summary": {
            "snapshots": 0,
            "snapshot_interval_seconds": args.interval,
            "coherent_snapshots": 0,
            "decoded_snapshot_index": None,
            "successful_block_reads": 0,
            "failed_block_reads": 0,
            "unique_raw_registers": 0,
        },
        "raw_registers": [],
        "snapshots": [],
        "analysis": analyze_snapshots([]),
        "blocks": [],
        "protocol_trace": [],
    }


def capture(
    args: argparse.Namespace,
    host: str,
    sn: int,
    discovery: dict[str, Any],
) -> dict[str, Any]:
    protocol, detection_attempts = detect_protocol(
        args.protocol,
        host,
        args.port,
        sn,
        args.timeout,
        discovery.get("protocol_hint"),
    )
    print(f"Protocol detected: {protocol}")

    dynamic_plan, supplemental_plan = capture_plans(protocol, args.full)
    supplemental_registers, supplemental_blocks, supplemental_trace = read_plan(
        protocol,
        host,
        args.port,
        sn,
        supplemental_plan,
        args.timeout,
    )

    snapshots: list[dict[str, Any]] = []
    snapshot_blocks: list[dict[str, Any]] = []
    protocol_trace = list(supplemental_trace)
    for index in range(args.snapshots):
        registers, blocks, trace = read_plan(
            protocol,
            host,
            args.port,
            sn,
            dynamic_plan,
            args.timeout,
        )
        successful_snapshot_blocks = sum(
            block["result"] == "success" for block in blocks
        )
        snapshots.append(
            {
                "index": index + 1,
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "registers": registers,
                "coherent": successful_snapshot_blocks == len(blocks),
                "successful_blocks": successful_snapshot_blocks,
                "failed_blocks": len(blocks) - successful_snapshot_blocks,
            }
        )
        for block in blocks:
            block["snapshot"] = index + 1
            block["scope"] = "dynamic"
            snapshot_blocks.append(block)
        protocol_trace.extend(trace)
        if index + 1 < args.snapshots and args.interval:
            time.sleep(args.interval)

    coherent_snapshots = [
        snapshot for snapshot in snapshots if snapshot.get("coherent") is True
    ]
    decoded_snapshot = coherent_snapshots[-1] if coherent_snapshots else None
    latest = decoded_snapshot["registers"] if decoded_snapshot is not None else {}
    merged = {**supplemental_registers, **latest}
    supplemental_blocks = [
        {**block, "snapshot": None, "scope": "supplemental"}
        for block in supplemental_blocks
    ]
    all_blocks = [*supplemental_blocks, *snapshot_blocks]
    successful = sum(block["result"] == "success" for block in all_blocks)
    failed = len(all_blocks) - successful
    created_at = datetime.now(timezone.utc)
    family = {
        "1511": "TITAN",
        "02b0": "GEN3 / GEN3 PLUS",
        "1097": "GEN4",
        "3026": "GEN3 / GEN3 PLUS (3026 candidate)",
    }[protocol]
    logger_web = capture_logger_web_pages(host, args.http_page_timeout)
    logger_dns_probe = (
        probe_logger_dns_read_only(host, min(args.timeout, 2.5))
        if args.full
        else {
            "attempted": False,
            "read_only": True,
            "reason": "requires a full capture",
            "dns_server_address_stored": False,
        }
    )
    protocol_characterization = (
        characterize_02b0(host, args.port, sn, args.timeout)
        if protocol == "02b0" and args.full
        else {
            "attempted": False,
            "reason": (
                "02B0 characterization only applies to 02B0 captures"
                if protocol != "02b0"
                else "requires a full capture"
            ),
        }
    )
    decoded = decode_known(protocol, merged)
    firmware = assess_logger_firmware(
        discovery.get("firmware_version")
        or logger_web.get("summary", {}).get("logger_firmware_version")
    )

    return {
        "format": DUMP_FORMAT,
        "schema_version": SCHEMA_VERSION,
        "metadata": {
            "timestamp_utc": created_at.isoformat(),
            "tool": "TSUN Local Hardware Validation Dump Tool",
            "tool_version": TOOL_VERSION,
            "tool_sha256": _script_sha256(),
            "tool_source": SOURCE_URL,
            "standalone": True,
            "python_required": ">=3.10",
            "read_only": True,
            "capture_mode": "full" if args.full else "standard",
            "detected_protocol": protocol,
            "protocol_validation_status": (
                "experimental_candidate" if protocol == "3026" else "validated"
            ),
            "model_family": family,
            "model_supplied_by_user": args.model,
            "pv_count": _detect_pv_count(protocol, _address_map(merged)),
            "port": args.port,
            "privacy": {
                "host_in_output": False,
                "logger_sn_in_output": False,
                "inverter_serial_in_output": False,
                "ap_envelope_in_output": False,
                "udp_discovery_payload_in_output": False,
                "logger_web_raw_html_in_output": False,
                "logger_web_anonymized_html_in_output": True,
                "logger_dns_address_in_output": False,
                "inverter_serial_prefix_characters": 3,
            },
        },
        "logger_web": logger_web,
        "logger_dns_probe": logger_dns_probe,
        "protocol_characterization": protocol_characterization,
        "discovery": discovery,
        "protocol_detection": {
            "requested": args.protocol,
            "selected": protocol,
            "confidence": (
                "direct successful experimental 3026 read"
                if protocol == "3026"
                else "direct successful protocol read"
            ),
            "attempts": detection_attempts,
        },
        "decoded_known_measurements": decoded,
        "pv_analysis": analyze_pv_inputs(decoded) if protocol == "1097" else None,
        "logger_firmware_assessment": firmware,
        "capture_summary": {
            "snapshots": len(snapshots),
            "snapshot_interval_seconds": args.interval,
            "coherent_snapshots": len(coherent_snapshots),
            "decoded_snapshot_index": (
                decoded_snapshot["index"] if decoded_snapshot is not None else None
            ),
            "successful_block_reads": successful,
            "failed_block_reads": failed,
            "unique_raw_registers": len(merged),
        },
        "raw_registers": _flatten_raw_registers(merged),
        "snapshots": snapshots,
        "analysis": analyze_snapshots(snapshots),
        "blocks": all_blocks,
        "protocol_trace": protocol_trace,
    }


def _raw_map(document: dict[str, Any]) -> dict[str, int]:
    result: dict[str, int] = {}
    for item in document.get("raw_registers", []):
        if isinstance(item, dict) and "key" in item and "raw_decimal" in item:
            result[str(item["key"])] = int(item["raw_decimal"])
    return result


def compare_documents(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    before_map = _raw_map(before)
    after_map = _raw_map(after)
    common = sorted(before_map.keys() & after_map.keys())
    changed = [
        {
            "key": key,
            "before": before_map[key],
            "before_hex": f"0x{before_map[key]:04X}",
            "after": after_map[key],
            "after_hex": f"0x{after_map[key]:04X}",
        }
        for key in common
        if before_map[key] != after_map[key]
    ]
    return {
        "format": "tsun-local-dump-comparison",
        "schema_version": 1,
        "before_protocol": before.get("metadata", {}).get("detected_protocol"),
        "after_protocol": after.get("metadata", {}).get("detected_protocol"),
        "changed_registers": changed,
        "added_registers": sorted(after_map.keys() - before_map.keys()),
        "removed_registers": sorted(before_map.keys() - after_map.keys()),
        "unchanged_register_count": sum(
            before_map[key] == after_map[key] for key in common
        ),
    }


class ReportUploadError(RuntimeError):
    """Raised when a generated diagnostic cannot be safely submitted."""


def _clean_profile_text(value: str, label: str, max_length: int = 80) -> str:
    """Validate one human-entered report-profile field."""
    cleaned = value.strip()
    if len(cleaned) > max_length:
        raise ReportUploadError(f"{label} is too long")
    return cleaned


def _normalize_declared_devices(
    declared_devices: Iterable[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Validate and merge the inverter inventory sent with a report."""
    merged: dict[str, dict[str, Any]] = {}
    for item in declared_devices:
        model = _clean_profile_text(str(item.get("model", "")), "device model")
        if not model:
            raise ReportUploadError("device model cannot be empty")
        quantity = int(item.get("quantity", 1))
        if not 1 <= quantity <= 99:
            raise ReportUploadError("device quantity must be between 1 and 99")
        key = model.casefold()
        if key in merged:
            quantity += int(merged[key]["quantity"])
            if quantity > 99:
                raise ReportUploadError(f"device quantity exceeds 99 for {model}")
            merged[key]["quantity"] = quantity
        else:
            merged[key] = {"model": model, "quantity": quantity}
    return list(merged.values())


def _declared_device_arg(value: str) -> dict[str, Any]:
    """Parse --device MODEL[:QTY], with quantity defaulting to one."""
    text = value.strip()
    if not text:
        raise argparse.ArgumentTypeError("device model cannot be empty")
    model, quantity = text, 1
    if ":" in text:
        candidate_model, candidate_quantity = text.rsplit(":", 1)
        if candidate_quantity.strip().isdigit():
            model = candidate_model.strip()
            quantity = int(candidate_quantity.strip())
    if not model or not 1 <= quantity <= 99:
        raise argparse.ArgumentTypeError("invalid device model or quantity")
    return {"model": model, "quantity": quantity}


def upload_profile_path() -> Path:
    """Return the same local profile path used by the desktop diagnostic."""
    appdata = os.environ.get("APPDATA")
    if appdata:
        root = Path(appdata)
    else:
        xdg = os.environ.get("XDG_CONFIG_HOME")
        root = Path(xdg) if xdg else Path.home() / ".config"
    return root / PROFILE_DIR_NAME / PROFILE_FILE_NAME


def load_upload_profile(path: Path | None = None) -> dict[str, Any]:
    """Load only remembered tester identity and inverter inventory."""
    target = path or upload_profile_path()
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {"tester_name": "", "declared_devices": []}
    if not isinstance(raw, dict):
        return {"tester_name": "", "declared_devices": []}
    name = raw.get("tester_name", "")
    if not isinstance(name, str):
        name = ""
    devices: list[dict[str, Any]] = []
    source = raw.get("declared_devices", [])
    if isinstance(source, list):
        for item in source:
            if not isinstance(item, dict):
                continue
            model = str(item.get("model", "")).strip()[:80]
            if not model:
                continue
            try:
                quantity = int(item.get("quantity", 1))
            except (TypeError, ValueError):
                continue
            if 1 <= quantity <= 99:
                devices.append({"model": model, "quantity": quantity})
    return {"tester_name": name.strip()[:80], "declared_devices": devices}


def save_upload_profile(
    tester_name: str,
    devices: list[dict[str, Any]],
    path: Path | None = None,
) -> None:
    """Remember profile only; consent and diagnostics are never stored here."""
    target = path or upload_profile_path()
    payload = {
        "tester_name": tester_name.strip()[:80],
        "declared_devices": devices,
    }
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    except OSError:
        pass


def _expanded_profile_models(profile: dict[str, Any]) -> list[str]:
    result: list[str] = []
    for item in profile.get("declared_devices", []):
        if not isinstance(item, dict):
            continue
        model = str(item.get("model", "")).strip()
        try:
            quantity = int(item.get("quantity", 1))
        except (TypeError, ValueError):
            continue
        result.extend([model] * max(0, min(quantity, 50 - len(result))))
        if len(result) >= 50:
            break
    return result


def _print_inverter_catalogue() -> None:
    print("\n=== Known inverter models ===")
    number = 1
    for group, models in TSUN_INVERTER_GROUPS:
        print(f"{group}:")
        for model in models:
            print(f"  {number:>2}) {model}")
            number += 1
    print("   0) Other / unknown model")
    print("Type ? at any model prompt to show this list again.")


def _select_inverter_model(index: int, total: int, default: str = "") -> str:
    while True:
        suffix = f" [{default}]" if default else ""
        choice = input(
            f"Inverter model {index}/{total} (number, 0=Other/unknown){suffix}: "
        ).strip()
        if not choice and default:
            return default
        if choice == "?":
            _print_inverter_catalogue()
            continue
        try:
            number = int(choice)
        except ValueError:
            print("Please select a model number from the list, or 0 for Other / unknown.")
            continue
        if number == 0:
            while True:
                custom = _clean_profile_text(
                    input("Exact model / label text: "), "device model"
                )
                if custom:
                    return custom
                print("Please enter the model or the text shown on the inverter label.")
        if 1 <= number <= len(TSUN_INVERTER_MODELS):
            return TSUN_INVERTER_MODELS[number - 1]
        print("Unknown selection. Type ? to show the model list again.")


def _prompt_upload_profile() -> tuple[str, list[dict[str, Any]]]:
    """Collect required identity and exactly one model choice per inverter."""
    profile = load_upload_profile()
    saved_name = str(profile.get("tester_name", "")).strip()
    saved_models = _expanded_profile_models(profile)

    print("\n=== Tester / inverter information ===")
    while True:
        name_suffix = f" [{saved_name}]" if saved_name else ""
        entered = _clean_profile_text(
            input(f"Name or pseudonym (required){name_suffix}: "), "tester name"
        )
        tester_name = entered or saved_name
        if tester_name:
            break
        print("A name or pseudonym is required so the report can be linked to the correct tester.")

    while True:
        count_suffix = f" [{len(saved_models)}]" if saved_models else ""
        raw_count = input(f"Number of inverters{count_suffix}: ").strip()
        if not raw_count and saved_models:
            inverter_count = len(saved_models)
        else:
            try:
                inverter_count = int(raw_count)
            except ValueError:
                print("Please enter a whole number.")
                continue
        if not 1 <= inverter_count <= 50:
            print("Number of inverters must be between 1 and 50.")
            continue
        print(f"You entered {inverter_count} inverter(s).")
        confirm = input("Confirm inverter count? [Y/n]: ").strip().lower()
        if confirm in ("", "y", "yes"):
            break

    _print_inverter_catalogue()
    devices: list[dict[str, Any]] = []
    for index in range(1, inverter_count + 1):
        default = saved_models[index - 1] if index <= len(saved_models) else ""
        model = _select_inverter_model(index, inverter_count, default)
        devices.append({"model": model, "quantity": 1})

    normalized = _normalize_declared_devices(devices)
    save_upload_profile(tester_name, normalized)
    return tester_name, normalized


def _find_forbidden_upload_key(
    value: Any, path: str = "$", depth: int = 0
) -> str | None:
    """Return the first forbidden privacy field in a diagnostic tree."""
    if depth > 40:
        raise ReportUploadError("diagnostic nesting is too deep")
    if isinstance(value, list):
        for index, child in enumerate(value):
            found = _find_forbidden_upload_key(
                child, f"{path}[{index}]", depth + 1
            )
            if found is not None:
                return found
        return None
    if not isinstance(value, dict):
        return None
    for key, child in value.items():
        key_text = str(key)
        if key_text.lower() in REPORT_UPLOAD_FORBIDDEN_KEYS:
            return f"{path}.{key_text}"
        found = _find_forbidden_upload_key(child, f"{path}.{key_text}", depth + 1)
        if found is not None:
            return found
    return None


def validate_diagnostic_for_upload(diagnostic: Any) -> dict[str, Any]:
    """Apply the local privacy gate before any report transmission."""
    if not isinstance(diagnostic, dict):
        raise ReportUploadError("diagnostic JSON must contain an object")
    forbidden = _find_forbidden_upload_key(diagnostic)
    if forbidden is not None:
        raise ReportUploadError(
            f"diagnostic contains a forbidden privacy field: {forbidden}"
        )
    return diagnostic


def load_diagnostic_for_upload(path: Path) -> dict[str, Any]:
    """Load and privacy-check one generated diagnostic from disk."""
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise ReportUploadError(f"cannot read diagnostic file: {path.name}") from exc
    if size <= 0:
        raise ReportUploadError(f"diagnostic file is empty: {path.name}")
    if size > REPORT_UPLOAD_MAX_BYTES:
        raise ReportUploadError(f"diagnostic file is too large: {path.name}")
    try:
        diagnostic = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ReportUploadError(
            f"diagnostic file is not valid JSON: {path.name}"
        ) from exc
    return validate_diagnostic_for_upload(diagnostic)


def _upload_server_error_message(exc: urllib.error.HTTPError) -> str:
    """Return a bounded server error without exposing response internals."""
    try:
        raw = exc.read(4096)
        body = json.loads(raw.decode("utf-8", errors="replace"))
        message = body.get("error") if isinstance(body, dict) else None
    except (OSError, ValueError, UnicodeError):
        message = None
    if isinstance(message, str) and message.strip():
        return message.strip()
    return f"HTTP {exc.code}"


def upload_diagnostic_report(
    diagnostic: dict[str, Any],
    *,
    consent: bool,
    tester_name: str = "",
    declared_devices: Iterable[dict[str, Any]] = (),
    endpoint: str = REPORT_UPLOAD_URL,
    timeout: float = REPORT_UPLOAD_TIMEOUT,
) -> dict[str, Any]:
    """Submit one anonymized diagnostic after explicit user consent."""
    if consent is not True:
        raise ReportUploadError("explicit consent is required")
    diagnostic = validate_diagnostic_for_upload(diagnostic)
    name = _clean_profile_text(tester_name, "tester name")
    devices = _normalize_declared_devices(declared_devices)
    if not name:
        raise ReportUploadError("tester name or pseudonym is required")
    if not devices:
        raise ReportUploadError("at least one inverter model is required")
    payload = {
        "schema_version": 1,
        "consent": True,
        "tester_profile": {
            "name": name,
            "declared_devices": devices,
        },
        "diagnostic": diagnostic,
    }
    body = json.dumps(
        payload, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    if len(body) > REPORT_UPLOAD_MAX_BYTES:
        raise ReportUploadError("report is too large after adding upload metadata")

    request = urllib.request.Request(
        endpoint,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": f"TSUN-Local-Diagnostic-Python/{TOOL_VERSION}",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            response_body = response.read(REPORT_UPLOAD_MAX_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise ReportUploadError(
            f"upload rejected: {_upload_server_error_message(exc)}"
        ) from exc
    except (urllib.error.URLError, TimeoutError, socket.timeout, OSError) as exc:
        raise ReportUploadError("upload service is unreachable") from exc

    if len(response_body) > REPORT_UPLOAD_MAX_BYTES:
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


def _submit_completed_reports(
    paths: list[Path],
    *,
    tester_name: str = "",
    declared_devices: Iterable[dict[str, Any]] = (),
) -> None:
    """Validate every report first, then transmit them one by one."""
    validated = [(path, load_diagnostic_for_upload(path)) for path in paths]
    print("\nSending anonymized report(s) securely to TSUN Local...")
    for path, diagnostic in validated:
        result = upload_diagnostic_report(
            diagnostic,
            consent=True,
            tester_name=tester_name,
            declared_devices=declared_devices,
        )
        report_id = result["report_id"]
        print(f"  {path.name}: sent successfully · report ID {report_id}")
        view_url = result.get("view_url")
        if isinstance(view_url, str) and view_url.strip():
            print(f"    Secure report link: {view_url.strip()}")


def _print_email_report_instructions(paths: list[Path]) -> None:
    """Show the same manual email fallback offered by the desktop app."""
    print("\nManual email fallback")
    print(f"Email: {REPORT_EMAIL}")
    print("Attach the generated JSON file(s):")
    for path in paths:
        print(f"  {path}")
    print("No report was transmitted automatically.")


def _handle_report_delivery(paths: list[Path], args: argparse.Namespace) -> int:
    """Offer secure upload, email fallback or local-only retention."""
    profile_args_available = hasattr(args, "tester_name") or hasattr(args, "device")
    tester_name = getattr(args, "tester_name", "")
    declared_devices = getattr(args, "device", [])
    if args.submit:
        choice = "1"
    elif args.no_submit:
        print("No report was transmitted. Generated JSON remains local.")
        return 0
    elif sys.stdin is None or not sys.stdin.isatty():
        print("No report was transmitted because this is a non-interactive session.")
        print("Use --submit for explicit secure upload, or send the JSON manually to " + REPORT_EMAIL + ".")
        return 0
    else:
        print("\n=== Share diagnostic report ===")
        print("1) Send securely to TSUN Local (I consent to transmit the anonymized JSON)")
        print("2) Send manually by email")
        print("3) Keep the report locally / do not send")
        try:
            choice = input("Choice [1/2/3]: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nNo report was transmitted.")
            return 0

    if choice == "1":
        if args.submit and profile_args_available:
            if not tester_name.strip():
                print(
                    "Secure upload requires --tester-name NAME_OR_PSEUDONYM.",
                    file=sys.stderr,
                )
                return 2
            if not declared_devices:
                print(
                    "Secure upload requires at least one --device MODEL[:QTY].",
                    file=sys.stderr,
                )
                return 2
        elif not args.submit:
            try:
                tester_name, declared_devices = _prompt_upload_profile()
            except (EOFError, KeyboardInterrupt):
                print("\nNo report was transmitted.")
                return 0
        try:
            if profile_args_available or not args.submit:
                _submit_completed_reports(
                    paths,
                    tester_name=tester_name,
                    declared_devices=declared_devices,
                )
            else:
                _submit_completed_reports(paths)
        except ReportUploadError as exc:
            print(f"Secure upload failed: {exc}", file=sys.stderr)
            _print_email_report_instructions(paths)
            return 1 if args.submit else 0
        return 0
    if choice == "2":
        _print_email_report_instructions(paths)
        return 0

    print("No report was transmitted. Generated JSON remains local.")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _positive_port(value: str) -> int:
    port = int(value)
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be between 1 and 65535")
    return port


def _positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("value must be at least 1")
    return number


def _monitor_sn_arg(value: str) -> int:
    try:
        number = int(value)
    except ValueError as err:
        raise argparse.ArgumentTypeError("Monitor SN must be numeric") from err
    if not _valid_monitor_sn(number):
        raise argparse.ArgumentTypeError(
            "Monitor SN must be between 1 and 4294967295"
        )
    return number


def _non_negative_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise argparse.ArgumentTypeError("value must be a finite number >= 0")
    return number


def _positive_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("value must be a finite number > 0")
    return number


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Standalone, privacy-safe, strictly read-only TSUN hardware dump for "
            "1511, 02B0, 1097 and experimental 3026, with experimental "
            "Tuya/ThingClips OEM LAN detection. Discovery combines UDP, TCP 8899, "
            "HTTP, AP identity and Tuya TCP 6668."
        )
    )
    parser.add_argument(
        "--host",
        help="logger IP address; when omitted, every discovered logger is captured",
    )
    parser.add_argument(
        "--serial",
        "--monitor-sn",
        dest="serial",
        type=_monitor_sn_arg,
        help=(
            "numeric Monitor SN for single-target use; --monitor-sn is an alias; "
            "normally auto-resolved"
        ),
    )
    parser.add_argument("--port", type=_positive_port, default=DEFAULT_PORT)
    parser.add_argument(
        "--protocol",
        choices=("auto", *SUPPORTED_PROTOCOLS),
        default="auto",
        help="force a protocol or detect automatically",
    )
    parser.add_argument("--model", help="exact physical model for metadata/file name")
    parser.add_argument(
        "--label",
        action="append",
        default=[],
        type=_unit_label_arg,
        metavar="[N=]NAME",
        help=(
            "local unit label such as 'North roof' (max 32 chars, no IP, serial, "
            "e-mail or Wi-Fi name); use N=NAME to target discovered unit N; "
            "may be repeated"
        ),
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="read additional known-safe research ranges",
    )
    parser.add_argument("--snapshots", type=_positive_int, default=DEFAULT_SNAPSHOTS)
    parser.add_argument(
        "--interval",
        type=_non_negative_float,
        default=DEFAULT_SNAPSHOT_INTERVAL,
    )
    parser.add_argument("--timeout", type=_positive_float, default=DEFAULT_TIMEOUT)
    parser.add_argument(
        "--discovery-timeout",
        type=_non_negative_float,
        default=DEFAULT_DISCOVERY_TIMEOUT,
    )
    parser.add_argument(
        "--tcp-scan-timeout",
        type=_positive_float,
        default=DEFAULT_TCP_SCAN_TIMEOUT,
        help="TCP 8899 connect timeout used by bounded discovery",
    )
    parser.add_argument(
        "--http-scan-timeout",
        type=_positive_float,
        default=DEFAULT_HTTP_SCAN_TIMEOUT,
        help="HTTP port-80 connect timeout used by bounded discovery",
    )
    parser.add_argument(
        "--http-page-timeout",
        type=_positive_float,
        default=DEFAULT_HTTP_PAGE_TIMEOUT,
        help="timeout for local logger status-page identity reads",
    )
    parser.add_argument(
        "--network",
        action="append",
        default=[],
        metavar="CIDR",
        help=(
            "additional IPv4 /24-or-smaller network to scan, e.g. "
            "10.89.10.0/24; may be repeated"
        ),
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="output JSON path; multi-device scans add _device-NN automatically",
    )
    parser.add_argument(
        "--compare",
        nargs=2,
        metavar=("BEFORE_JSON", "AFTER_JSON"),
        help="compare two existing dump files without connecting to an inverter",
    )
    parser.add_argument(
        "--no-update",
        action="store_true",
        help="skip the automatic diagnostic-tool update check for this run",
    )
    parser.add_argument(
        "--check-update",
        action="store_true",
        help="check diagnostic-latest for a newer tsun_dump.py and exit",
    )
    delivery = parser.add_mutually_exclusive_group()
    delivery.add_argument(
        "--submit",
        "--upload",
        dest="submit",
        action="store_true",
        help=(
            "explicitly consent to upload generated anonymized JSON report(s) "
            "through the TSUN Local secure report service"
        ),
    )
    delivery.add_argument(
        "--no-submit",
        action="store_true",
        help="keep generated report(s) local and skip the end-of-run sharing prompt",
    )
    parser.add_argument(
        "--tester-name",
        default="",
        help="tester name or pseudonym; required with --submit",
    )
    parser.add_argument(
        "--device",
        action="append",
        type=_declared_device_arg,
        default=[],
        metavar="MODEL[:QTY]",
        help="declare an inverter model for --submit; may be repeated",
    )
    return parser


def _print_actionable_diagnosis(document: dict[str, Any]) -> None:
    """Print the one-line user action for failures and firmware warnings."""
    lang = _console_language()
    diagnosis = document.get("failure_diagnosis")
    if isinstance(diagnosis, dict):
        message = diagnosis["user_action"].get(lang) or diagnosis["user_action"]["en"]
        print(f"Diagnosis: {diagnosis['cause']} ({diagnosis['confidence']})")
        print(f"Action   : {message}")
    assessment = document.get("logger_firmware_assessment")
    if isinstance(assessment, dict) and not (
        isinstance(diagnosis, dict) and diagnosis.get("cause") == "logger_firmware_blocks_8899"
    ):
        warning = firmware_warning_message(assessment)
        if warning:
            print(f"Warning  : {warning.get(lang) or warning['en']}")
    lan = document.get("discovery") or {}
    if lan.get("non_inverter_likely"):
        print(
            "Note     : Tuya device without any TSUN logger link - probably not "
            "an inverter; detection only, not supported."
        )


def _print_dump_summary(document: dict[str, Any], output: Path) -> None:
    summary = document["capture_summary"]
    privacy = document["metadata"]["privacy"]
    print("Dump completed.")
    print(f"Protocol : {document['metadata'].get('detected_protocol') or 'undetected'}")
    capture_status = document["metadata"].get("capture_status")
    if capture_status:
        print(f"Status   : {capture_status}")
    if document["metadata"].get("detected_protocol") == "tuya-lan":
        print("Measures : unavailable (encrypted status requires local key)")
    elif not document["metadata"].get("detected_protocol"):
        print("Measures : unavailable (no supported local protocol detected)")
    print(
        f"Blocks   : {summary['successful_block_reads']} successful / "
        f"{summary['failed_block_reads']} failed"
    )
    print(f"Registers: {summary['unique_raw_registers']} unique raw registers")
    print(f"Snapshots: {summary['snapshots']}")
    dns_probe = document.get("logger_dns_probe", {})
    if dns_probe.get("attempted"):
        if dns_probe.get("supported"):
            print("DNS read : AT+WSDNS supported (address kept private)")
        else:
            print("DNS read : AT+WSDNS not confirmed")
    print("Writes   : 0")
    print(
        "Privacy  : host={}, Monitor SN={}, inverter SN={}".format(
            "excluded" if not privacy["host_in_output"] else "included",
            "excluded" if not privacy["logger_sn_in_output"] else "included",
            "excluded" if not privacy["inverter_serial_in_output"] else "included",
        )
    )
    print(f"Output   : {output}")


def main() -> int:
    if sys.version_info < (3, 10):
        print("ERROR: Python 3.10 or newer is required. Use python3.", file=sys.stderr)
        return 2

    args = build_parser().parse_args()

    if args.check_update:
        try:
            update = check_for_update(UPDATE_COMPONENT_DUMP, TOOL_VERSION)
        except Exception as err:
            print(f"Update check failed: {type(err).__name__}: {err}", file=sys.stderr)
            return 1
        if update is None:
            print(f"tsun_dump.py v{TOOL_VERSION} is up to date.")
        else:
            print(
                f"tsun_dump.py v{update['version']} is available "
                f"(current v{TOOL_VERSION})."
            )
        return 0

    if not args.no_update and not getattr(sys, "frozen", False):
        try:
            update_result = update_python_script_if_available()
        except Exception as err:
            print(
                f"Update check unavailable; continuing with v{TOOL_VERSION}: "
                f"{type(err).__name__}: {err}",
                file=sys.stderr,
            )
        else:
            if update_result.get("status") == "updated":
                print(
                    f"Updated tsun_dump.py to v{update_result['version']}; restarting..."
                )
                target = update_result.get("target", str(Path(__file__).resolve()))
                os.execv(
                    sys.executable,
                    [sys.executable, target, *sys.argv[1:]],
                )

    if args.compare:
        before_path, after_path = map(Path, args.compare)
        try:
            before = json.loads(before_path.read_text(encoding="utf-8"))
            after = json.loads(after_path.read_text(encoding="utf-8"))
            result = compare_documents(before, after)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(
                    json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )
        except (OSError, TypeError, ValueError) as err:
            print(f"ERROR: could not compare dump files: {err}", file=sys.stderr)
            return 2
        print(f"Changed raw registers: {len(result['changed_registers'])}")
        for item in result["changed_registers"]:
            print(f"  {item['key']}: {item['before']} -> {item['after']}")
        if args.output:
            print(f"Comparison JSON: {args.output}")
        return 0

    print(
        "IMPORTANT: run this while the inverter is actively producing solar power "
        "(daytime, enough sunlight), not at night or before sunrise. Many loggers "
        "are powered only from the PV panels and are unreachable on the network "
        "once production stops, which can look like an unsupported or undetected "
        "device even when it is not.\n"
    )
    print("TSUN Local Hardware Validation Dump Tool")
    print(f"Standalone v{TOOL_VERSION} · READ-ONLY · Python standard library only")
    print("At the end, choose secure upload, email fallback, or keep the report local.")
    print("No inverter configuration write operation is implemented.\n")

    try:
        targets, resolution = resolve_targets(args)
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.")
        return 130
    except Exception as err:
        print(f"ERROR: {type(err).__name__}: {err}", file=sys.stderr)
        return 1

    total = len(targets)
    completed: list[Path] = []
    failed = 0
    if total > 1 and args.model:
        print(
            "Warning: --model is not applied to all devices in a multi-device "
            "scan; network discovery does not establish model identity."
        )
    capture_args = (
        argparse.Namespace(**{**vars(args), "model": None})
        if total > 1 and args.model
        else args
    )

    for sequence, (host, sn, discovery) in enumerate(targets, 1):
        discovered_index = int(discovery.get("target_index", sequence))
        print(f"\n=== Device {sequence}/{total} (discovery #{discovered_index}) ===")
        print(f"Logger   : {host}")
        if discovery.get("firmware_version"):
            print(f"Firmware : {discovery['firmware_version']}")
        try:
            if discovery.get("transport_kind") == "tuya_oem_candidate":
                document = capture_tuya_candidate(capture_args, host, discovery)
                evidence = document["metadata"]["protocol_validation_status"]
                print(f"Tuya/ThingClips candidate: {evidence}")
            else:
                document = capture(capture_args, host, sn, discovery)
        except (KeyboardInterrupt, EOFError):
            print("\nCancelled.")
            return 130
        except ProtocolDetectionError as err:
            print(
                "No supported local protocol detected; generating a bounded "
                "read-only failure report.",
                file=sys.stderr,
            )
            try:
                document = capture_protocol_detection_failure(
                    capture_args, host, sn, discovery, err
                )
            except Exception as report_err:
                failed += 1
                print(
                    f"ERROR: device {sequence}/{total}: failure report could not "
                    f"be created: {type(report_err).__name__}: {report_err}",
                    file=sys.stderr,
                )
                continue
        except Exception as err:
            failed += 1
            print(
                f"ERROR: device {sequence}/{total}: {type(err).__name__}: {err}",
                file=sys.stderr,
            )
            continue

        label = unit_label_for_target(
            getattr(args, "label", None), discovered_index, sequence, total
        )
        document["metadata"]["unit_label"] = label
        document["metadata"]["privacy"]["unit_label_user_supplied"] = bool(label)
        document["metadata"]["target_index"] = discovered_index
        _print_actionable_diagnosis(document)

        timestamp = datetime.fromisoformat(document["metadata"]["timestamp_utc"])
        output = output_path_for_target(
            args.output,
            capture_args.model,
            document["metadata"].get("detected_protocol") or "undetected",
            timestamp,
            device_index=discovered_index,
            total_targets=total,
        )
        try:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(
                json.dumps(document, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        except OSError as err:
            failed += 1
            print(f"ERROR: could not write {output}: {err}", file=sys.stderr)
            continue
        completed.append(output)
        _print_dump_summary(document, output)

    print("\n=== Scan summary ===")
    print(f"Discovered: {resolution['devices_found']}")
    print(f"Resolved  : {resolution['targets_resolved']}")
    print(f"Skipped   : {resolution['targets_skipped']}")
    print(f"Captured  : {len(completed)}")
    print(f"Failed    : {failed}")
    if completed:
        print("Generated files:")
        for output in completed:
            print(f"  {output}")
        delivery_result = _handle_report_delivery(completed, args)
        if failed:
            return 1
        return delivery_result
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
