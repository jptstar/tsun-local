#!/usr/bin/env python3
# Copyright (C) 2026 Jean-Philippe TESTART (jptstar)
# SPDX-License-Identifier: GPL-3.0-or-later

"""Long-running, privacy-safe, read-only stability observer for 1097 (GEN4).

Counterpart of ``tsun_observe_02b0.py`` for 1097 loggers (for example the
TSOL-MX3000D).  Every round reads the production 1097 dynamic blocks with one
fresh connection each and records per-block outcome, error class and latency.
Reports contain no IP address and no serial number; each unit may carry a local
user label (``--label "North roof"``) so two inverters can be compared.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
import time
from typing import Any

import tsun_dump
import tsun_observe_02b0 as base
import tsun_report_upload as report_upload
import tsun_report_upload_retry as report_upload_retry

OBSERVER_VERSION = "1.0.0"
REPORT_FORMAT = "tsun-local-1097-observation"
SENSOR_LIST = 0x1097
DEFAULT_OBSERVE_MINUTES = 30.0
DEFAULT_INTERVAL_SECONDS = 30.0
MIN_INTERVAL_SECONDS = 5.0
MAX_OBSERVE_MINUTES = 24 * 60.0


def observation_plan() -> list[tuple[str, int, int]]:
    """Return (id, start, end): one minimal read plus the dynamic 1097 blocks."""
    dynamic, _supplemental = tsun_dump.capture_plans("1097", False)
    plan = [("minimal_1", 0x1100, 0x1100)]
    plan.extend((f"block_{start:04X}_{end:04X}", start, end) for start, end in dynamic)
    return plan


def classify_observation(observation: dict[str, Any]) -> str:
    """Return one stable outcome class for a compact observation."""
    result = observation.get("result")
    if result in ("success", "success_after_short_marker"):
        return "ok" if result == "success" else "ok_after_short_marker"
    if result == "short_marker_only":
        return "short_marker_only"
    error = observation.get("error") or {}
    detail = str(error.get("detail", "")).lower()
    kind = tsun_dump._error_kind(error) if error else "other"
    if "crc" in detail:
        return "crc"
    if "data length" in detail:
        return "length"
    if "invalid modbus frame" in detail or "frame" in detail:
        return "frame"
    if kind in ("connect_timeout",):
        return "connect_timeout"
    if kind == "read_timeout":
        return "timeout"
    if kind in ("refused", "dns", "unreachable", "reset"):
        return kind
    return "other"


def _percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, math.ceil(fraction * len(ordered)) - 1))
    return round(ordered[index], 1)


def health_score(success_rate: float, p95_ms: float | None, timeouts: int, total: int) -> int:
    """0-100 score: success rate, minus latency and timeout penalties."""
    score = 100.0 * success_rate
    if p95_ms is not None and p95_ms > 1500:
        score -= min(15.0, (p95_ms - 1500) / 200)
    if total:
        score -= min(15.0, 30.0 * timeouts / total)
    return int(max(0, min(100, round(score))))


def health_status(score: int) -> str:
    return "stable" if score >= 95 else "degraded" if score >= 70 else "unstable"


def summarize_rounds(
    public_targets: list[dict[str, Any]], rounds: list[dict[str, Any]]
) -> dict[str, Any]:
    devices: list[dict[str, Any]] = []
    for target in public_targets:
        index = int(target["device_index"])
        if target.get("protocol") != "1097":
            devices.append(
                {
                    "device_index": index,
                    "unit_label": target.get("unit_label"),
                    "protocol": target.get("protocol"),
                    "observed_rounds": 0,
                    "reason": "observer targets 1097 only",
                }
            )
            continue
        per_block: dict[str, dict[str, Any]] = {}
        latencies: list[float] = []
        outcomes: dict[str, int] = {}
        reads = ok = 0
        failed_rounds = 0
        observed = 0
        for round_item in rounds:
            for device in round_item.get("devices", []):
                if device.get("device_index") != index:
                    continue
                observed += 1
                round_failed = False
                for block_id, observation in (device.get("blocks") or {}).items():
                    outcome = observation.get("outcome", "other")
                    entry = per_block.setdefault(
                        block_id, {"reads": 0, "ok": 0, "outcomes": {}}
                    )
                    entry["reads"] += 1
                    entry["outcomes"][outcome] = entry["outcomes"].get(outcome, 0) + 1
                    outcomes[outcome] = outcomes.get(outcome, 0) + 1
                    reads += 1
                    if outcome.startswith("ok"):
                        ok += 1
                        entry["ok"] += 1
                    else:
                        round_failed = True
                    latency = observation.get("latency_ms")
                    if isinstance(latency, (int, float)):
                        latencies.append(float(latency))
                failed_rounds += round_failed
        rate = ok / reads if reads else 0.0
        p95 = _percentile(latencies, 0.95)
        timeouts = outcomes.get("timeout", 0) + outcomes.get("connect_timeout", 0)
        score = health_score(rate, p95, timeouts, reads)
        devices.append(
            {
                "device_index": index,
                "unit_label": target.get("unit_label"),
                "protocol": "1097",
                "observed_rounds": observed,
                "failed_rounds": failed_rounds,
                "block_reads": reads,
                "block_success_rate": round(rate, 4),
                "outcome_counts": dict(sorted(outcomes.items())),
                "crc_errors": outcomes.get("crc", 0),
                "length_errors": outcomes.get("length", 0),
                "timeouts": timeouts,
                "latency_ms": {
                    "p50": _percentile(latencies, 0.5),
                    "p95": p95,
                    "max": round(max(latencies), 1) if latencies else None,
                },
                "blocks": {
                    key: {
                        **value,
                        "success_rate": round(value["ok"] / value["reads"], 4),
                    }
                    for key, value in sorted(per_block.items())
                },
                "health_score": score,
                "health_status": health_status(score),
            }
        )

    simultaneous = []
    for round_item in rounds:
        failed = [
            int(item["device_index"])
            for item in round_item.get("devices", [])
            if any(
                not str(obs.get("outcome", "")).startswith("ok")
                for obs in (item.get("blocks") or {}).values()
            )
        ]
        if len(failed) >= 2:
            simultaneous.append(
                {"round": round_item.get("round"), "failed_device_indexes": failed}
            )
    comparison = None
    scored = [item for item in devices if "health_score" in item]
    if len(scored) >= 2:
        comparison = {
            "health_score_spread": max(i["health_score"] for i in scored)
            - min(i["health_score"] for i in scored),
            "units": [
                {
                    "device_index": i["device_index"],
                    "unit_label": i.get("unit_label"),
                    "health_score": i["health_score"],
                    "block_success_rate": i["block_success_rate"],
                }
                for i in scored
            ],
        }
    return {
        "devices": devices,
        "simultaneous_failure_rounds": simultaneous,
        "unit_comparison": comparison,
    }


def _positive_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("value must be a finite number > 0")
    return number


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Read-only long-duration stability observer for TSUN 1097 (GEN4) "
            "loggers. No inverter configuration write operation is implemented."
        )
    )
    parser.add_argument("--observe", type=_positive_float, default=DEFAULT_OBSERVE_MINUTES,
                        metavar="MINUTES", help="duration in minutes (default 30, max 1440)")
    parser.add_argument("--interval", type=_positive_float, default=DEFAULT_INTERVAL_SECONDS,
                        metavar="SECONDS", help="round interval (minimum 5 s; default 30)")
    parser.add_argument("--host", help="optional single logger IP; otherwise discover all")
    parser.add_argument("--serial", "--monitor-sn", dest="serial",
                        type=tsun_dump._monitor_sn_arg)
    parser.add_argument("--port", type=tsun_dump._positive_port, default=tsun_dump.DEFAULT_PORT)
    parser.add_argument("--network", action="append", default=[], metavar="CIDR")
    parser.add_argument("--timeout", type=_positive_float, default=tsun_dump.DEFAULT_TIMEOUT)
    parser.add_argument("--discovery-timeout", type=tsun_dump._non_negative_float,
                        default=tsun_dump.DEFAULT_DISCOVERY_TIMEOUT)
    parser.add_argument("--tcp-scan-timeout", type=_positive_float,
                        default=tsun_dump.DEFAULT_TCP_SCAN_TIMEOUT)
    parser.add_argument("--http-scan-timeout", type=_positive_float,
                        default=tsun_dump.DEFAULT_HTTP_SCAN_TIMEOUT)
    parser.add_argument("--http-page-timeout", type=_positive_float,
                        default=tsun_dump.DEFAULT_HTTP_PAGE_TIMEOUT)
    parser.add_argument("--label", action="append", default=[],
                        type=tsun_dump._unit_label_arg, metavar="[N=]NAME",
                        help="local unit label, e.g. 'North roof' or '2=South roof'")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--submit", action="store_true")
    parser.add_argument("--tester-name", default="")
    parser.add_argument("--device", action="append", type=tsun_dump._declared_device_arg,
                        default=[], metavar="MODEL[:QTY]")
    return parser


def validate_args(args: argparse.Namespace) -> None:
    if args.observe > MAX_OBSERVE_MINUTES:
        raise ValueError("observation duration is limited to 1440 minutes")
    if args.interval < MIN_INTERVAL_SECONDS:
        raise ValueError(f"interval must be at least {MIN_INTERVAL_SECONDS:g} seconds")


def _read_block(host: str, port: int, sn: int, start: int, end: int, timeout: float) -> dict[str, Any]:
    compact = base._read_case(host, port, sn, start, end, SENSOR_LIST, timeout)
    return {
        "outcome": classify_observation(compact),
        "latency_ms": compact.get("latency_ms"),
    }


def _detect_targets(args: argparse.Namespace):
    resolved, resolution = tsun_dump.resolve_targets(args)
    private: list[dict[str, Any]] = []
    public: list[dict[str, Any]] = []
    total = len(resolved)
    for ordinal, (host, sn, discovery) in enumerate(resolved, 1):
        index = int(discovery.get("target_index", ordinal))
        label = tsun_dump.unit_label_for_target(args.label, index, ordinal, total)
        entry = {
            "device_index": index,
            "unit_label": label,
            "protocol": None,
            "firmware_hint": discovery.get("firmware_version"),
            "logger_firmware_assessment": tsun_dump.assess_logger_firmware(
                discovery.get("firmware_version")
            ),
            "private_network_identity_stored": False,
        }
        if discovery.get("transport_kind") == "tuya_oem_candidate":
            entry["protocol"] = "tuya-lan"
            public.append(entry)
            continue
        try:
            protocol, _ = tsun_dump.detect_protocol(
                "auto", host, args.port, sn, args.timeout, discovery.get("protocol_hint")
            )
        except tsun_dump.ProtocolDetectionError as exc:
            entry["detection_diagnosis"] = tsun_dump.classify_detection_failure(
                exc.attempts, discovery=discovery
            )
            public.append(entry)
            continue
        except Exception as exc:
            entry["initial_detection_error"] = tsun_dump.safe_error_details(exc)
            public.append(entry)
            continue
        entry["protocol"] = protocol
        public.append(entry)
        if protocol == "1097":
            private.append({"device_index": index, "host": host, "sn": sn})
    return private, public, resolution


def observe(args: argparse.Namespace) -> dict[str, Any]:
    validate_args(args)
    private, public, resolution = _detect_targets(args)
    if not private:
        raise RuntimeError("No 1097 logger was resolved for observation")
    plan = observation_plan()
    started_utc = datetime.now(timezone.utc)
    deadline = time.monotonic() + args.observe * 60.0
    rounds: list[dict[str, Any]] = []
    interrupted = False
    number = 0
    print(f"Observing {len(private)} 1097 unit(s) for {args.observe:g} min, every {args.interval:g} s.")
    print("No IP address or Monitor SN will be written to the report.")
    try:
        while True:
            if number > 0 and time.monotonic() >= deadline:
                break
            number += 1
            round_started = time.monotonic()
            item: dict[str, Any] = {
                "round": number,
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "devices": [],
            }
            for target in private:
                blocks = {
                    block_id: _read_block(
                        target["host"], args.port, target["sn"], start, end, args.timeout
                    )
                    for block_id, start, end in plan
                }
                item["devices"].append(
                    {
                        "device_index": target["device_index"],
                        "tcp": base._tcp_probe(target["host"], args.port, min(args.timeout, 3.0)),
                        "blocks": blocks,
                    }
                )
            rounds.append(item)
            bad = [
                d["device_index"]
                for d in item["devices"]
                if any(not b["outcome"].startswith("ok") for b in d["blocks"].values())
            ]
            if bad:
                print(f"Round {number}: failure on unit(s) " + ", ".join(f"#{i}" for i in bad))
            elif number == 1 or number % 10 == 0:
                print(f"Round {number}: all observed 1097 units answered")
            if time.monotonic() >= deadline:
                break
            remaining = round_started + args.interval - time.monotonic()
            if remaining > 0:
                time.sleep(min(remaining, max(0.0, deadline - time.monotonic())))
    except KeyboardInterrupt:
        interrupted = True
        print("\nObservation interrupted; saving the evidence collected so far.")
    return {
        "format": REPORT_FORMAT,
        "schema_version": 1,
        "metadata": {
            "observer_version": OBSERVER_VERSION,
            "tsun_dump_version": tsun_dump.TOOL_VERSION,
            "started_utc": started_utc.isoformat(),
            "ended_utc": datetime.now(timezone.utc).isoformat(),
            "requested_duration_minutes": args.observe,
            "interval_seconds": args.interval,
            "interrupted": interrupted,
            "read_only": True,
            "privacy": {
                "host_in_output": False,
                "logger_sn_in_output": False,
                "full_inverter_serial_in_output": False,
                "unit_label_user_supplied": any(t.get("unit_label") for t in public),
            },
        },
        "test_plan": {
            "sensor_list": f"0x{SENSOR_LIST:04X}",
            "function": "0x03",
            "blocks": [
                {"id": i, "start": f"0x{s:04X}", "end": f"0x{e:04X}", "register_count": e - s + 1}
                for i, s, e in plan
            ],
            "fresh_connection_per_read": True,
        },
        "discovery_summary": resolution,
        "devices": public,
        "rounds": rounds,
        "summary": summarize_rounds(public, rounds),
    }


def _upload(path: Path, args: argparse.Namespace) -> None:
    if not args.tester_name.strip() or not args.device:
        raise report_upload.ReportUploadError(
            "--submit requires --tester-name and at least one --device MODEL[:QTY]"
        )
    receipt = report_upload_retry.upload_file_with_retry(
        path,
        consent=True,
        tester_name=args.tester_name,
        declared_devices=args.device,
        user_agent=f"TSUN-Local-1097-Observer/{OBSERVER_VERSION}",
        on_retry=lambda attempt, attempts, delay: print(
            f"Upload attempt {attempt}/{attempts} failed transiently; retrying in {delay:g} s..."
        ),
    )
    print(f"Upload accepted · report ID {receipt.get('report_id', '?')}")


def main() -> int:
    if sys.version_info < (3, 10):
        print("ERROR: Python 3.10 or newer is required.", file=sys.stderr)
        return 2
    args = build_parser().parse_args()
    try:
        report = observe(args)
    except (EOFError, ValueError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = args.output or Path(f"tsun_1097_observation_{stamp}.json")
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except OSError as exc:
        print(f"ERROR: could not save observation: {exc}", file=sys.stderr)
        return 1
    print(f"Observation report saved: {output}")
    for item in report["summary"]["devices"]:
        if "health_score" in item:
            name = item.get("unit_label") or f"unit #{item['device_index']}"
            print(f"  {name}: health {item['health_score']}/100 ({item['health_status']})")
    if args.submit:
        try:
            _upload(output, args)
        except report_upload.ReportUploadError as exc:
            print(f"Secure upload failed: {exc}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
