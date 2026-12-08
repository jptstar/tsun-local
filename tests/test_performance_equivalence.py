# Copyright (C) 2026 Jean-Philippe TESTART (jptstar)
# SPDX-License-Identifier: GPL-3.0-or-later

"""Pin the optimized hot paths to their original reference behaviour."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import random
import sys
import unittest


PROTOCOLS_PATH = (
    Path(__file__).parents[1] / "custom_components" / "tsun_local" / "protocols"
)
SPEC = importlib.util.spec_from_file_location(
    "tsun_local_perf_equivalence",
    PROTOCOLS_PATH / "__init__.py",
    submodule_search_locations=[str(PROTOCOLS_PATH)],
)
assert SPEC is not None and SPEC.loader is not None
PROTOCOLS = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = PROTOCOLS
SPEC.loader.exec_module(PROTOCOLS)

from tsun_local_perf_equivalence import ap, protocol_02b0, protocol_1097, protocol_1511  # noqa: E402


def _reference_crc16(data: bytes) -> int:
    """Original bitwise CRC-16 implementation."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


class PerformanceEquivalenceTests(unittest.TestCase):
    def test_table_crc_matches_bitwise_reference(self) -> None:
        rng = random.Random(1630)
        samples = [b"", b"\x00", b"\xff" * 300]
        samples += [
            bytes(rng.randrange(256) for _ in range(rng.randrange(0, 200)))
            for _ in range(500)
        ]
        for data in samples:
            expected = _reference_crc16(data)
            self.assertEqual(ap.crc16_value(data), expected)
            self.assertEqual(
                protocol_1511.crc16_1511(data), expected.to_bytes(2, "big")
            )
            self.assertEqual(
                protocol_02b0.crc16_modbus(data), expected.to_bytes(2, "little")
            )
            self.assertEqual(
                protocol_1097.crc16_modbus(data), expected.to_bytes(2, "little")
            )

    def test_register_parsers_keep_original_word_order_and_keys(self) -> None:
        words = [0x0102, 0xFFFE, 0x0000, 0x8001]
        modbus_body = bytes((1, 3, len(words) * 2)) + b"".join(
            word.to_bytes(2, "big") for word in words
        )
        modbus = modbus_body + protocol_02b0.crc16_modbus(modbus_body)
        expected = {0x3008 + index: word for index, word in enumerate(words)}
        self.assertEqual(
            protocol_02b0.parse_modbus_response(modbus, 3, 0x3008, 0x300B), expected
        )
        modbus = modbus_body + protocol_1097.crc16_modbus(modbus_body)
        expected = {0x1100 + index: word for index, word in enumerate(words)}
        self.assertEqual(
            protocol_1097.parse_modbus_response(modbus, 3, 0x1100, 0x1103), expected
        )
        body = bytes((0xA1, 0x81, 0x01)) + (0x0BB8).to_bytes(2, "big")
        body += (len(words) * 2).to_bytes(2, "big")
        body += b"".join(word.to_bytes(2, "little") for word in words)
        frame = b"\x7e" + body + protocol_1511.crc16_1511(body)
        expected = {0x0BB8 + index: word for index, word in enumerate(words)}
        self.assertEqual(
            protocol_1511.parse_1511_response(frame, 0xA1, 0x01, 0x0BB8, 0x0BBB),
            expected,
        )

    def test_measurement_keys_are_cached_but_immutable(self) -> None:
        for module in (protocol_1511, protocol_02b0, protocol_1097):
            first = module._measurement_keys(2)
            self.assertIsInstance(first, frozenset)
            self.assertIs(first, module._measurement_keys(2))
            self.assertIn("pv2_power", first)
            self.assertNotIn("pv3_power", first)

    def test_trace_snapshots_stay_detached(self) -> None:
        trace = ap.ProtocolTrace("1511")
        trace.record(
            function=3,
            start=1,
            end=2,
            stage="validation",
            request_payload=b"\x01",
            error=ap.TsunProtocolError("bad"),
        )
        snapshot = trace.events
        snapshot[0]["stage"] = "mutated"
        snapshot[0]["error"]["detail"] = "mutated"
        fresh = trace.events
        self.assertEqual(fresh[0]["stage"], "validation")
        self.assertEqual(fresh[0]["error"]["detail"], "bad")


if __name__ == "__main__":
    unittest.main()
