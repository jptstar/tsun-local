# Copyright (C) 2026 Jean-Philippe TESTART (jptstar)
# SPDX-License-Identifier: GPL-3.0-or-later

"""TSUN Local integration."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
import logging
from time import monotonic
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    CONF_HOST,
    CONF_PORT,
    CONF_UNIT_OF_MEASUREMENT,
    PERCENTAGE,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.event import async_track_time_interval

from .const import (
    CONF_ERROR_SCAN_INTERVAL,
    CONF_FAILURE_THRESHOLD,
    CONF_INVERTER_SERIAL_NUMBER,
    CONF_LOGGER_FIRMWARE_VERSION,
    CONF_LOGGER_MAC_ADDRESS,
    CONF_LOGGER_RAW_PROFILE,
    CONF_LOGGER_SN,
    CONF_OFFLINE_SCAN_INTERVAL,
    CONF_PROTOCOL,
    CONF_SCAN_INTERVAL,
    DEFAULT_ERROR_SCAN_INTERVAL,
    DEFAULT_FAILURE_THRESHOLD,
    DEFAULT_OFFLINE_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MANUFACTURER,
    PLATFORMS,
)
from .coordinator import TsunCoordinator, get_poll_lock
from .logger_web import (
    async_read_logger_web_data,
    async_read_logger_wifi_signal,
)
from .logger_wifi_freshness import LoggerWifiSignalFreshness
from .protocols import DEFAULT_PROTOCOL, create_protocol_client

type TsunConfigEntry = ConfigEntry[TsunCoordinator]

_LOGGER = logging.getLogger(__name__)
LOGGER_METADATA_REFRESH_INTERVAL = timedelta(minutes=5)
_ACTIVITY_VISIBILITY_VERSION_KEY = "_activity_visibility_version"
_ACTIVITY_VISIBILITY_VERSION = 1


@contextmanager
def _log_setup_phase(entry_id: str, phase: str) -> Iterator[None]:
    """Time one setup phase even when the operation does not complete."""
    started = monotonic()
    completed = False
    try:
        yield
        completed = True
    finally:
        _LOGGER.debug(
            "TSUN setup [%s]: %s %s in %.3f s",
            entry_id[-6:],
            phase,
            "completed" if completed else "interrupted",
            monotonic() - started,
        )


def _async_sync_device_info(
    hass: HomeAssistant,
    entry: TsunConfigEntry,
    coordinator: TsunCoordinator,
) -> None:
    """Create or update Home Assistant device information."""
    logger_sn = str(entry.data[CONF_LOGGER_SN])
    raw_profile = coordinator.data.get("logger_raw_profile")
    inverter_serial_number = coordinator.data.get("inverter_serial_number")
    firmware_version = coordinator.data.get("logger_firmware_version")
    dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, logger_sn)},
        manufacturer=MANUFACTURER,
        model=coordinator.client.model,
        model_id=(str(raw_profile) if raw_profile is not None else None),
        name=f"TSUN Local {logger_sn}",
        serial_number=(
            str(inverter_serial_number)
            if inverter_serial_number is not None
            else None
        ),
        sw_version=(
            str(firmware_version) if firmware_version is not None else None
        ),
    )


def _async_remove_removed_beta_entities(
    hass: HomeAssistant, logger_sn: str
) -> None:
    """Remove beta-only entities that are no longer exposed."""
    entity_registry = er.async_get(hass)
    for key in ("output_coefficient_candidate",):
        unique_id = f"{logger_sn}_{key}"
        if entity_id := entity_registry.async_get_entity_id(
            "sensor", DOMAIN, unique_id
        ):
            entity_registry.async_remove(entity_id)


def _async_remove_legacy_raw_profile_entity(
    hass: HomeAssistant, logger_sn: str
) -> None:
    """Remove the obsolete raw-profile diagnostic entity from beta.4."""
    entity_registry = er.async_get(hass)
    legacy_unique_id = f"{logger_sn}_logger_raw_profile"
    if entity_id := entity_registry.async_get_entity_id(
        "sensor", DOMAIN, legacy_unique_id
    ):
        entity_registry.async_remove(entity_id)


def _async_migrate_activity_visibility(
    hass: HomeAssistant, entry: TsunConfigEntry, logger_sn: str
) -> None:
    """Hide high-churn/raw diagnostics once without disabling recording."""
    if (
        int(entry.data.get(_ACTIVITY_VISIBILITY_VERSION_KEY, 0))
        >= _ACTIVITY_VISIBILITY_VERSION
    ):
        return

    registry = er.async_get(hass)
    unique_prefix = f"{logger_sn}_"
    for registry_entry in er.async_entries_for_config_entry(
        registry, entry.entry_id
    ):
        if not registry_entry.entity_id.startswith("sensor."):
            continue
        if not registry_entry.unique_id.startswith(unique_prefix):
            continue
        key = registry_entry.unique_id[len(unique_prefix) :]
        if key != "communication_last_success" and not key.endswith("_raw"):
            continue
        if registry_entry.hidden_by is not None:
            continue
        registry.async_update_entity(
            registry_entry.entity_id,
            hidden_by=er.RegistryEntryHider.INTEGRATION,
        )

    data = dict(entry.data)
    data[_ACTIVITY_VISIBILITY_VERSION_KEY] = _ACTIVITY_VISIBILITY_VERSION
    hass.config_entries.async_update_entry(entry, data=data)


def _async_migrate_141_entity_registry(
    hass: HomeAssistant, logger_sn: str
) -> None:
    """Finalize 1.4.1 temperature and percentage entity semantics."""
    entity_registry = er.async_get(hass)

    # 3017 and 3028 are now established temperature entities. Remove the
    # temporary raw comparison entities used during field validation.
    for key in ("register_3017_raw", "register_3028_raw"):
        unique_id = f"{logger_sn}_{key}"
        if entity_id := entity_registry.async_get_entity_id(
            "sensor", DOMAIN, unique_id
        ):
            entity_registry.async_remove(entity_id)

    # 1.4.0 temporarily exposed output_coefficient without a percentage unit.
    # 1.4.1 restores its confirmed percentage semantics. Preserve any explicit
    # user-selected sensor unit, otherwise repair the registry override so a
    # decoded value of 100 is displayed as 100% rather than inheriting stale
    # unit metadata from the earlier raw diagnostic.
    output_unique_id = f"{logger_sn}_output_coefficient"
    output_entity_id = entity_registry.async_get_entity_id(
        "sensor", DOMAIN, output_unique_id
    )
    if output_entity_id is None:
        return
    output_entry = entity_registry.async_get(output_entity_id)
    if output_entry is None:
        return
    sensor_options = dict(output_entry.options.get("sensor", {}))
    if CONF_UNIT_OF_MEASUREMENT in sensor_options:
        return
    sensor_options[CONF_UNIT_OF_MEASUREMENT] = PERCENTAGE
    entity_registry.async_update_entity_options(
        output_entity_id, "sensor", sensor_options
    )
    entity_registry.async_update_entity(
        output_entity_id,
        unit_of_measurement=PERCENTAGE,
    )


async def async_setup_entry(
    hass: HomeAssistant, entry: TsunConfigEntry
) -> bool:
    """Set up one locally connected TSUN device from a config entry."""
    started = monotonic()
    logger_sn = str(entry.data[CONF_LOGGER_SN])
    _async_remove_removed_beta_entities(hass, logger_sn)
    _async_remove_legacy_raw_profile_entity(hass, logger_sn)
    _async_migrate_141_entity_registry(hass, logger_sn)
    _async_migrate_activity_visibility(hass, entry, logger_sn)
    logger_firmware_version = entry.data.get(CONF_LOGGER_FIRMWARE_VERSION)
    logger_mac_address = entry.data.get(CONF_LOGGER_MAC_ADDRESS)
    logger_raw_profile = entry.data.get(CONF_LOGGER_RAW_PROFILE)
    inverter_serial_number = entry.data.get(CONF_INVERTER_SERIAL_NUMBER)
    host = str(entry.data[CONF_HOST])
    with _log_setup_phase(entry.entry_id, "HTTP metadata"):
        logger_data = await async_read_logger_web_data(hass, host)
    logger_firmware_version = (
        logger_data.firmware_version or logger_firmware_version
    )
    logger_mac_address = logger_data.mac_address or logger_mac_address
    logger_raw_profile = logger_data.raw_profile or logger_raw_profile
    inverter_serial_number = (
        logger_data.inverter_serial_number or inverter_serial_number
    )
    data_updates = dict(entry.data)
    if logger_firmware_version is not None:
        data_updates[CONF_LOGGER_FIRMWARE_VERSION] = logger_firmware_version
    if logger_mac_address is not None:
        data_updates[CONF_LOGGER_MAC_ADDRESS] = logger_mac_address
    if logger_raw_profile is not None:
        data_updates[CONF_LOGGER_RAW_PROFILE] = logger_raw_profile
    if inverter_serial_number is not None:
        data_updates[CONF_INVERTER_SERIAL_NUMBER] = inverter_serial_number
    if data_updates != entry.data:
        hass.config_entries.async_update_entry(entry, data=data_updates)

    client = create_protocol_client(
        entry.data.get(CONF_PROTOCOL, DEFAULT_PROTOCOL),
        entry.data[CONF_HOST],
        entry.data[CONF_PORT],
        entry.data[CONF_LOGGER_SN],
    )
    interval = int(
        entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
    )
    error_interval = int(
        entry.options.get(
            CONF_ERROR_SCAN_INTERVAL, DEFAULT_ERROR_SCAN_INTERVAL
        )
    )
    offline_interval = int(
        entry.options.get(
            CONF_OFFLINE_SCAN_INTERVAL, DEFAULT_OFFLINE_SCAN_INTERVAL
        )
    )
    failure_threshold = int(
        entry.options.get(CONF_FAILURE_THRESHOLD, DEFAULT_FAILURE_THRESHOLD)
    )
    coordinator = TsunCoordinator(
        hass,
        entry,
        client,
        interval,
        error_interval,
        offline_interval,
        failure_threshold,
        get_poll_lock(hass, entry.data[CONF_LOGGER_SN]),
        logger_firmware_version,
        logger_mac_address,
        inverter_serial_number,
        logger_raw_profile,
        logger_data.wifi_signal,
    )
    with _log_setup_phase(entry.entry_id, "first coordinator refresh"):
        await coordinator.async_config_entry_first_refresh()
    _LOGGER.debug(
        "TSUN setup [%s]: inverter online after first refresh: %s",
        entry.entry_id[-6:],
        bool(coordinator.data.get("communication_online")),
    )

    # Some TITAN/1511 logger firmwares can be briefly busy serving the local
    # inverter protocol during Home Assistant startup. If the initial HTTP
    # metadata read did not expose RSSI, retry once after the first successful
    # protocol refresh so the Wi-Fi entity does not remain unknown until the
    # periodic five-minute metadata refresh.
    if logger_data.wifi_signal is None:
        with _log_setup_phase(entry.entry_id, "HTTP Wi-Fi retry"):
            signal = await async_read_logger_wifi_signal(hass, host)
        if signal is not None:
            coordinator.async_update_logger_metadata(
                {"logger_wifi_signal": signal}
            )

    _async_sync_device_info(hass, entry, coordinator)
    wifi_signal_freshness = LoggerWifiSignalFreshness()

    async def _async_refresh_logger_metadata(_now: datetime) -> None:
        """Refresh logger web data through the same per-logger FIFO queue."""
        updates: dict[str, Any] = {}
        signal: int | None = None
        async with coordinator.poll_lock:
            if coordinator.data.get("logger_raw_profile") is None:
                refreshed = await async_read_logger_web_data(hass, host)
                for key, value in (
                    ("logger_firmware_version", refreshed.firmware_version),
                    ("logger_mac_address", refreshed.mac_address),
                    ("inverter_serial_number", refreshed.inverter_serial_number),
                    ("logger_raw_profile", refreshed.raw_profile),
                ):
                    if value is not None:
                        updates[key] = value
                signal = refreshed.wifi_signal
            else:
                signal = await async_read_logger_wifi_signal(hass, host)

        wifi_stale_changed = False
        if signal is None:
            if wifi_signal_freshness.observe(None):
                wifi_stale_changed = coordinator.async_remove_logger_metadata(
                    "logger_wifi_signal"
                )
        else:
            wifi_signal_freshness.observe(signal)
            updates["logger_wifi_signal"] = signal

        metadata_changed = (
            coordinator.async_update_logger_metadata(updates)
            if updates
            else False
        )
        if not metadata_changed and not wifi_stale_changed:
            return

        config_updates = dict(entry.data)
        for key, config_key in (
            ("logger_firmware_version", CONF_LOGGER_FIRMWARE_VERSION),
            ("logger_mac_address", CONF_LOGGER_MAC_ADDRESS),
            ("inverter_serial_number", CONF_INVERTER_SERIAL_NUMBER),
            ("logger_raw_profile", CONF_LOGGER_RAW_PROFILE),
        ):
            value = updates.get(key)
            if value is not None:
                config_updates[config_key] = value
        if config_updates != entry.data:
            hass.config_entries.async_update_entry(
                entry, data=config_updates
            )

        if updates.get("logger_raw_profile") is not None:
            _async_sync_device_info(hass, entry, coordinator)

    entry.runtime_data = coordinator
    with _log_setup_phase(entry.entry_id, "platform setup"):
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Sensor setup still contains the legacy 1.4.0 unit migration. Re-apply
    # the final 1.4.1 registry semantics afterwards so Power level is `%` and
    # the temporary 3017/3028 raw entities cannot survive an upgrade.
    _async_migrate_141_entity_registry(hass, logger_sn)
    entry.async_on_unload(
        async_track_time_interval(
            hass,
            _async_refresh_logger_metadata,
            LOGGER_METADATA_REFRESH_INTERVAL,
        )
    )
    _LOGGER.debug(
        "TSUN setup [%s]: entry ready in %.3f s",
        entry.entry_id[-6:],
        monotonic() - started,
    )
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: TsunConfigEntry
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
