from __future__ import annotations

import argparse
import errno
import json
from pathlib import Path
import socket
import sys
import unittest
from unittest import mock

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import tsun_dump as T  # noqa: E402
import tsun_diagnostic_app as app  # noqa: E402
import tsun_observe_1097 as obs  # noqa: E402


def attempts_of(*errors):
    return [{"protocol": "02b0", "result": "failure",
             "attempts": [{"attempt": i, "error": e} for i, e in enumerate(errors, 1)]}]


class CatalogueTests(unittest.TestCase):
    def group_of(self, catalogue, model):
        return next(g for g, models in catalogue if model in models)

    def test_mx3000d_is_gen4_in_both_catalogues(self) -> None:
        for catalogue in (T.TSUN_INVERTER_GROUPS, app.TSUN_MICROINVERTER_GROUPS):
            for model in ("TSOL-MX3000D", "TSOL-MX3000D-T", "TSOL-MX500"):
                self.assertIn("GEN4", self.group_of(catalogue, model))
            self.assertNotIn("GEN3", self.group_of(catalogue, "TSOL-MX2400D"))

    def test_catalogues_agree_and_have_no_duplicates(self) -> None:
        models = T.TSUN_INVERTER_MODELS
        self.assertEqual(len(models), len(set(models)))
        for model in app.TSUN_MICROINVERTER_MODELS:
            if model != "Sunology PLAY 2":
                self.assertIn(model, models)


class ClassificationTests(unittest.TestCase):
    def cause(self, *errors, **kw):
        return T.classify_detection_failure(attempts_of(*errors), **kw)["cause"]

    def test_causes(self) -> None:
        gai = {"type": "gaierror", "detail": "host name could not be resolved"}
        ref = {"type": "ConnectionRefusedError"}
        cto = {"type": "TimeoutError", "phase": "connect"}
        rto = {"type": "TimeoutError", "phase": "read"}
        unr = {"type": "OSError", "detail": "network or host unreachable"}
        rst = {"type": "ConnectionResetError"}
        bad = {"type": "TsunProtocolError", "detail": "Invalid AP start marker"}
        self.assertEqual(self.cause(gai, gai), "host_name_not_resolved")
        self.assertEqual(self.cause(unr), "network_unreachable")
        self.assertEqual(self.cause(cto, cto, cto), "no_response_at_address")
        self.assertEqual(self.cause(ref, ref), "port_8899_closed_device_up")
        self.assertEqual(self.cause(rto, rto), "v5_no_reply")
        self.assertEqual(self.cause(rst), "connection_closed_by_logger")
        self.assertEqual(self.cause(bad), "unexpected_reply")
        self.assertEqual(self.cause(), "unknown")
        web = {"sources": ["http80"]}
        self.assertEqual(self.cause(ref, discovery=web), "port_8899_closed_logger_web_up")
        self.assertEqual(self.cause(ref, discovery={"tuya_evidence": True}), "tuya_device_not_logger")
        fw = {"firmware_version": "LSW5_01_1097_SS_05_02.00.00.0F"}
        self.assertEqual(self.cause(ref, discovery=fw), "logger_firmware_blocks_8899")
        self.assertEqual(self.cause(rto, discovery=fw), "logger_firmware_blocks_8899")

    def test_messages_exist_in_both_languages_and_hold_no_address(self) -> None:
        for key, texts in T._MESSAGES.items():
            self.assertEqual(set(texts), {"en", "fr"}, key)
            self.assertNotRegex(texts["en"], r"\d+\.\d+\.\d+\.\d+")

    def test_safe_error_details_tags_phase_and_errno(self) -> None:
        err = TimeoutError()
        T._tag_phase(err, "connect")
        self.assertEqual(T.safe_error_details(err)["phase"], "connect")
        unreachable = OSError(errno.EHOSTUNREACH, "x 192.0.2.1")
        details = T.safe_error_details(unreachable)
        self.assertNotIn("192", json.dumps(details))
        self.assertEqual(details["detail"], "network or host unreachable")
        self.assertEqual(
            T.safe_error_details(socket.gaierror(8, "name 192.0.2.1"))["detail"],
            "host name could not be resolved",
        )


class FastFailTests(unittest.TestCase):
    def run_detect(self, exc):
        calls = []

        def probe(*a, **k):
            calls.append(a[0])
            raise exc

        with mock.patch.object(T, "_probe_protocol", probe), mock.patch.object(T, "PROTOCOL_RETRY_DELAY", 0):
            with self.assertRaises(T.ProtocolDetectionError) as ctx:
                T.detect_protocol("auto", "192.0.2.1", 8899, 1, 0.01)
        return calls, ctx.exception

    def test_refused_stops_after_two_attempts_and_skips_other_protocols(self) -> None:
        calls, error = self.run_detect(ConnectionRefusedError())
        self.assertEqual(len(calls), 2)
        self.assertEqual(error.host_level_failure, "refused")
        self.assertEqual(sum(a["result"] == "skipped" for a in error.attempts), 3)
        self.assertTrue(str(error).startswith("No supported TSUN local protocol detected"))

    def test_connect_timeout_gets_three_attempts(self) -> None:
        exc = TimeoutError()
        T._tag_phase(exc, "connect")
        calls, error = self.run_detect(exc)
        self.assertEqual(len(calls), 3)
        self.assertEqual(error.host_level_failure, "connect_timeout")

    def test_read_timeout_keeps_full_protocol_coverage(self) -> None:
        exc = TimeoutError()
        T._tag_phase(exc, "read")
        calls, error = self.run_detect(exc)
        self.assertEqual(len(calls), 12)
        self.assertIsNone(error.host_level_failure)

    def test_success_after_flaky_refusal_is_not_skipped(self) -> None:
        state = {"n": 0}

        def probe(*a, **k):
            state["n"] += 1
            if state["n"] == 1:
                raise ConnectionRefusedError()

        with mock.patch.object(T, "_probe_protocol", probe), mock.patch.object(T, "PROTOCOL_RETRY_DELAY", 0):
            self.assertEqual(T.detect_protocol("auto", "h", 8899, 1, 0.01)[0], "1511")


class FirmwareTests(unittest.TestCase):
    def test_statuses(self) -> None:
        a = T.assess_logger_firmware
        self.assertEqual(a("LSW5_01_1097_SS_05_00.00.00.0A")["status"], "validated_reference")
        r = a("LSW5_01_1097_SS_05_02.00.00.0F")
        self.assertEqual(r["status"], "tcp_8899_unavailable_reported")
        self.assertTrue(r["warning"] and r["exact_reported_build"])
        self.assertEqual(a("LSW5_01_1097_SS_05_01.00.00.01")["status"], "newer_than_validated_reference")
        self.assertEqual(a("LSW5_01_02B0_SS_01.00")["status"], "not_1097")
        self.assertEqual(a(None)["status"], "unknown")
        self.assertEqual(a("x_1097_garbage")["status"], "unknown_format")
        self.assertIsNotNone(T.firmware_warning_message(r))


class TuyaTests(unittest.TestCase):
    def test_scan_tuya_without_link_is_probably_not_inverter(self) -> None:
        d = T.DiscoveryDevice(host="192.0.2.5", tuya_6668_open=True)
        meta = T._tuya_candidate_metadata(d)
        self.assertTrue(meta["non_inverter_likely"])
        self.assertFalse(meta["counts_as_inverter_compatibility"])
        self.assertEqual(meta["support_status"], "detected_not_supported")

    def test_user_selected_or_linked_tuya_is_not_dismissed(self) -> None:
        d = T.DiscoveryDevice(host="192.0.2.5", tuya_6668_open=True)
        self.assertFalse(T._tuya_candidate_metadata(d, user_selected_host=True)["non_inverter_likely"])
        d.tcp_8899_open = True
        self.assertEqual(T._tuya_candidate_metadata(d)["inverter_likelihood"], "possible_inverter")


class LabelTests(unittest.TestCase):
    def test_accepts_simple_names(self) -> None:
        self.assertEqual(T.clean_unit_label("  Toit   nord "), "Toit nord")

    def test_rejects_personal_looking_labels(self) -> None:
        for bad in ("", "192.168.1.10", "aa:bb:cc:dd:ee:ff", "me@example.com",
                    "1234567890", "x" * 33, "http://x", "AbCdEf123456789", "a\x00b"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                T.clean_unit_label(bad)

    def test_label_targeting(self) -> None:
        labels = [(2, "Sud"), (None, "Nord")]
        self.assertEqual(T.unit_label_for_target(labels, 2, 2, 2), "Sud")
        self.assertEqual(T.unit_label_for_target(labels, 1, 1, 2), "Nord")
        self.assertIsNone(T.unit_label_for_target(None, 1, 1, 1))
        parser = T.build_parser()
        self.assertEqual(parser.parse_args(["--label", "1=Toit"]).label, [(1, "Toit")])


class PvAnalysisTests(unittest.TestCase):
    def decoded(self, currents):
        d = {"detected_pv_count": len(currents)}
        for i, c in enumerate(currents, 1):
            d.update({f"pv{i}_voltage": 27.0, f"pv{i}_current": c, f"pv{i}_power": 1.0})
        return d

    def test_patterns(self) -> None:
        f = lambda c: T.analyze_pv_inputs(self.decoded(c))["paired_current_pattern"]
        self.assertEqual(f([0.35, 0, 0.35, 0, 0.35, 0]), "odd_inputs_only")
        self.assertEqual(f([0, 0, 0, 0, 0, 0]), "no_current_low_light_or_night")
        self.assertEqual(f([1] * 6), "all_inputs_active")
        self.assertIsNone(T.analyze_pv_inputs({}))


class DiscoveryParallelTests(unittest.TestCase):
    def test_shared_pool_returns_per_port_hosts(self) -> None:
        net = T._parse_scan_network("192.0.2.0/30")
        with mock.patch.object(T, "_tcp_port_open", lambda h, p, t: p == 8899 and h.endswith(".1")):
            r = T.scan_tcp_ports_parallel([net], {8899: 0.1, 80: 0.1, 6668: 0.1})
        self.assertEqual(r, {8899: ["192.0.2.1"], 80: [], 6668: []})


class FailureDocumentTests(unittest.TestCase):
    def test_host_level_failure_skips_followup_probes_and_leaks_nothing(self) -> None:
        args = argparse.Namespace(full=True, port=8899, timeout=0.1, protocol="auto",
                                  http_page_timeout=0.1, interval=0.0, model=None)
        err = T.ProtocolDetectionError("No supported TSUN local protocol detected",
                                       attempts_of({"type": "gaierror"}, {"type": "gaierror"}))
        with mock.patch.object(T, "run_research_probe_catalog") as research, \
                mock.patch.object(T, "capture_logger_web_pages") as web:
            doc = T.capture_protocol_detection_failure(args, "bad.host.invalid", 1, {"attempted": True}, err)
        research.assert_not_called()
        web.assert_not_called()
        self.assertEqual(doc["failure_diagnosis"]["cause"], "host_name_not_resolved")
        self.assertEqual(doc["metadata"]["failure_cause"], "host_name_not_resolved")
        self.assertNotIn("bad.host.invalid", json.dumps(doc))
        T.validate_diagnostic_for_upload(doc)


class SanitizerTests(unittest.TestCase):
    def test_firmware_strings_survive_but_addresses_do_not(self) -> None:
        for fw in ("LSW5_01_1097_SS_05_02.00.00.0F", "LSW5_32_5406_SS_04_00.00.00.11"):
            out = T.sanitize_discovery_report({"firmware_version": fw, "sources": ["http80", "10.0.0.5"]})
            self.assertEqual(out["firmware_version"], fw)
            self.assertNotIn("10.0.0.5", json.dumps(out))
        self.assertNotIn("Dupont", json.dumps(T.sanitize_detection_attempts(
            attempts_of({"type": "TimeoutError", "detail": "Dupont_5G 192.168.1.2"}))))
        self.assertEqual(T.sanitize_discovery_report("x"), {})


class ObserverTests(unittest.TestCase):
    def test_classify_and_score(self) -> None:
        c = obs.classify_observation
        self.assertEqual(c({"result": "success"}), "ok")
        self.assertEqual(c({"result": "short_marker_only"}), "short_marker_only")
        self.assertEqual(c({"result": "failure", "error": {"type": "TsunProtocolError", "detail": "Invalid Modbus CRC"}}), "crc")
        self.assertEqual(c({"result": "failure", "error": {"type": "TimeoutError", "phase": "read"}}), "timeout")
        self.assertEqual(obs.health_status(obs.health_score(1.0, 100.0, 0, 10)), "stable")
        self.assertEqual(obs.health_status(obs.health_score(0.5, 100.0, 5, 10)), "unstable")

    def test_plan_matches_1097_dynamic_blocks(self) -> None:
        plan = obs.observation_plan()
        self.assertEqual(plan[0][1:], (0x1100, 0x1100))
        self.assertEqual(len(plan), 1 + len(T.capture_plans("1097", False)[0]))

    def test_summary_compares_units_and_keeps_labels(self) -> None:
        ok = {"outcome": "ok", "latency_ms": 20.0}
        bad = {"outcome": "timeout", "latency_ms": 900.0}
        targets = [{"device_index": 1, "protocol": "1097", "unit_label": "Nord"},
                   {"device_index": 2, "protocol": "1097", "unit_label": "Sud"}]
        rounds = [{"round": 1, "devices": [
            {"device_index": 1, "blocks": {"a": ok, "b": ok}},
            {"device_index": 2, "blocks": {"a": ok, "b": bad}}]}]
        s = obs.summarize_rounds(targets, rounds)
        by = {d["device_index"]: d for d in s["devices"]}
        self.assertEqual(by[1]["health_status"], "stable")
        self.assertEqual(by[2]["timeouts"], 1)
        self.assertEqual(by[2]["unit_label"], "Sud")
        self.assertGreater(s["unit_comparison"]["health_score_spread"], 0)
        json.dumps(s)

    def test_parser_rejects_fast_polling(self) -> None:
        args = obs.build_parser().parse_args(["--interval", "1"])
        with self.assertRaises(ValueError):
            obs.validate_args(args)


if __name__ == "__main__":
    unittest.main()
