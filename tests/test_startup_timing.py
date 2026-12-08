# Copyright (C) 2026 Jean-Philippe TESTART (jptstar)
# SPDX-License-Identifier: GPL-3.0-or-later

"""Verify startup phase logs and ordering without a Home Assistant install."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch


def _load_integration() -> ModuleType:
    package = "tsun_local_startup_tests"
    path = Path(__file__).parents[1] / "custom_components/tsun_local/__init__.py"
    spec = importlib.util.spec_from_file_location(package, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    fake_modules = {
        package: module,
        "homeassistant": ModuleType("homeassistant"),
        "homeassistant.config_entries": SimpleNamespace(ConfigEntry=object),
        "homeassistant.const": SimpleNamespace(
            CONF_HOST="host",
            CONF_PORT="port",
            CONF_UNIT_OF_MEASUREMENT="unit",
            PERCENTAGE="%",
        ),
        "homeassistant.core": SimpleNamespace(HomeAssistant=object),
        "homeassistant.helpers": SimpleNamespace(
            device_registry=Mock(), entity_registry=Mock()
        ),
        "homeassistant.helpers.event": SimpleNamespace(
            async_track_time_interval=Mock()
        ),
        f"{package}.coordinator": SimpleNamespace(
            TsunCoordinator=Mock(), get_poll_lock=Mock()
        ),
        f"{package}.logger_web": SimpleNamespace(
            async_read_logger_web_data=AsyncMock(),
            async_read_logger_wifi_signal=AsyncMock(),
        ),
        f"{package}.protocols": SimpleNamespace(
            DEFAULT_PROTOCOL="1511", create_protocol_client=Mock()
        ),
    }
    with patch.dict(sys.modules, fake_modules):
        spec.loader.exec_module(module)
    return module


class StartupTimingTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.integration = _load_integration()
        for name in (
            "_async_remove_removed_beta_entities",
            "_async_remove_legacy_raw_profile_entity",
            "_async_migrate_141_entity_registry",
            "_async_migrate_activity_visibility",
            "_async_sync_device_info",
        ):
            setattr(self.integration, name, Mock())
        self.entry = SimpleNamespace(
            entry_id="full-config-entry-41f0cd",
            data={"host": "192.0.2.1", "port": 8899, "logger_sn": 1234567890},
            options={},
            async_on_unload=Mock(),
        )
        self.hass = SimpleNamespace(config_entries=Mock())
        self.metadata = SimpleNamespace(
            firmware_version=None,
            mac_address=None,
            raw_profile=None,
            inverter_serial_number=None,
            wifi_signal=None,
        )
        self.integration.async_read_logger_web_data.return_value = self.metadata
        self.integration.async_read_logger_wifi_signal.return_value = 57
        self.coordinator = self.integration.TsunCoordinator.return_value
        self.coordinator.data = {"communication_online": False}
        self.coordinator.async_config_entry_first_refresh = AsyncMock()
        self.hass.config_entries.async_forward_entry_setups = AsyncMock()

    async def test_logs_all_setup_phases_in_order_for_offline_initial_read(self) -> None:
        with self.assertLogs(self.integration.__name__, level="DEBUG") as messages:
            self.assertTrue(
                await self.integration.async_setup_entry(self.hass, self.entry)
            )

        expected = (
            "HTTP metadata completed",
            "first coordinator refresh completed",
            "inverter online after first refresh: False",
            "HTTP Wi-Fi retry completed",
            "platform setup completed",
            "entry ready",
        )
        self.assertEqual(len(messages.output), len(expected))
        for line, phase in zip(messages.output, expected, strict=True):
            self.assertIn(f"[41f0cd]: {phase}", line)
            for private_value in ("full-config-entry", "192.0.2.1", "1234567890"):
                self.assertNotIn(private_value, line)
        self.coordinator.async_update_logger_metadata.assert_called_once_with(
            {"logger_wifi_signal": 57}
        )

    async def test_does_not_retry_wifi_when_first_http_read_has_signal(self) -> None:
        self.metadata.wifi_signal = 0
        self.coordinator.data["communication_online"] = True
        with self.assertLogs(self.integration.__name__, level="DEBUG") as messages:
            await self.integration.async_setup_entry(self.hass, self.entry)

        self.integration.async_read_logger_wifi_signal.assert_not_awaited()
        output = "\n".join(messages.output)
        self.assertNotIn("HTTP Wi-Fi retry", output)
        self.assertIn("inverter online after first refresh: True", output)

    async def test_logs_failed_phase_without_swallowing_failure(self) -> None:
        self.hass.config_entries.async_forward_entry_setups.side_effect = RuntimeError(
            "failed"
        )
        with self.assertLogs(self.integration.__name__, level="DEBUG") as messages:
            with self.assertRaisesRegex(RuntimeError, "failed"):
                await self.integration.async_setup_entry(self.hass, self.entry)

        self.assertIn("platform setup interrupted", messages.output[-1])
        self.entry.async_on_unload.assert_not_called()
