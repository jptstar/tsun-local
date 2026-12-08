# Copyright (C) 2026 Jean-Philippe TESTART (jptstar)
# SPDX-License-Identifier: GPL-3.0-or-later

"""Sensors for TSUN Local."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from functools import cached_property
from typing import Any, override

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    CONF_UNIT_OF_MEASUREMENT,
    EntityCategory,
    PERCENTAGE,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfFrequency,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import EnergyConverter

from . import TsunConfigEntry
from .alarm_catalog import active_alarm_state, alarm_state_attributes
from .const import CONF_LOGGER_SN, DOMAIN, MANUFACTURER
from .coordinator import TsunCoordinator
from .country_profiles import country_profile_raw_value, country_profile_state
from .daily_energy import (
    DailyEnergyTracker,
    LifetimeEnergyTracker,
    energy_value,
    repair_legacy_daily_state,
    restored_epoch_candidate,
    restored_tracking_date,
)


def _restored_energy_kwh(state: Any) -> float | None:
    """Return a restored Home Assistant energy state normalized to native kWh.

    Home Assistant stores the entity state in the user-selected display unit.
    TSUN Local decoders and the daily tracker use kWh internally, so restoring
    the numeric state without its unit can introduce a x1000 Wh/kWh error.
    """
    value = energy_value(state.state)
    if value is None:
        return None
    unit = state.attributes.get("unit_of_measurement")
    if unit in (None, UnitOfEnergy.KILO_WATT_HOUR):
        return value
    try:
        return float(
            EnergyConverter.convert(
                value, unit, UnitOfEnergy.KILO_WATT_HOUR
            )
        )
    except (HomeAssistantError, TypeError, ValueError):
        # An unknown historic unit is safer to ignore than to reinterpret.
        return None


@dataclass(frozen=True, kw_only=True)
class TsunSensorDescription(SensorEntityDescription):
    """Describe a TSUN sensor."""

    suggested_object_id: str | None = None
    register_address: str | None = None


def _measurement(
    key: str,
    translation_key: str,
    device_class: SensorDeviceClass,
    unit: str,
    precision: int,
    state_class: SensorStateClass = SensorStateClass.MEASUREMENT,
) -> TsunSensorDescription:
    return TsunSensorDescription(
        key=key,
        suggested_object_id=key,
        translation_key=translation_key,
        device_class=device_class,
        native_unit_of_measurement=unit,
        state_class=state_class,
        suggested_display_precision=precision,
    )


def _raw_alarm(
    key: str, translation_key: str, register_address: str
) -> TsunSensorDescription:
    """Describe one read-only raw alarm register."""
    return TsunSensorDescription(
        key=key,
        suggested_object_id=key,
        translation_key=translation_key,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        entity_registry_visible_default=False,
        register_address=register_address,
    )


def _raw_register(
    key: str,
    translation_key: str,
    register_address: str,
    *,
    chartable: bool = False,
) -> TsunSensorDescription:
    """Describe one read-only raw diagnostic register."""
    return TsunSensorDescription(
        key=key,
        suggested_object_id=key,
        translation_key=translation_key,
        state_class=SensorStateClass.MEASUREMENT if chartable else None,
        suggested_display_precision=0 if chartable else None,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_visible_default=False,
        register_address=register_address,
    )


def _diagnostic_power(key: str, translation_key: str) -> TsunSensorDescription:
    """Describe one read-only power rating diagnostic."""
    return TsunSensorDescription(
        key=key,
        suggested_object_id=key,
        translation_key=translation_key,
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        entity_category=EntityCategory.DIAGNOSTIC,
    )


def _advanced_diagnostic(
    key: str,
    translation_key: str,
    *,
    device_class: SensorDeviceClass | None = None,
    unit: str | None = None,
    precision: int | None = None,
    state_class: SensorStateClass | None = SensorStateClass.MEASUREMENT,
) -> TsunSensorDescription:
    """Describe an advanced read-only diagnostic disabled by default."""
    return TsunSensorDescription(
        key=key,
        suggested_object_id=key,
        translation_key=translation_key,
        device_class=device_class,
        native_unit_of_measurement=unit,
        state_class=state_class,
        suggested_display_precision=precision,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        entity_registry_visible_default=not key.endswith("_raw"),
    )


def _field_validation_diagnostic(
    key: str,
    translation_key: str,
    *,
    device_class: SensorDeviceClass | None = None,
    unit: str | None = None,
    precision: int | None = None,
    state_class: SensorStateClass | None = SensorStateClass.MEASUREMENT,
) -> TsunSensorDescription:
    """Describe a named MP3000 diagnostic awaiting physical validation."""
    return TsunSensorDescription(
        key=key,
        suggested_object_id=key,
        translation_key=translation_key,
        device_class=device_class,
        native_unit_of_measurement=unit,
        state_class=state_class,
        suggested_display_precision=precision,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    )


COMMUNICATION_SENSOR_KEYS = frozenset(
    {
        "communication_last_success",
        "communication_duration",
        "communication_blocks",
        "communication_failures",
        "communication_successes_consecutive",
        "adaptive_polling_state",
        "adaptive_polling_reason",
        "adaptive_polling_interval",
        "adaptive_backoff_events",
    }
)
LOGGER_METADATA_SENSOR_KEYS = frozenset(
    {
        "label_serial_number",
        "inverter_serial_number",
        "logger_firmware_version",
        "logger_mac_address",
        "logger_wifi_signal",
    }
)
DIAGNOSTIC_SENSOR_KEYS = (
    COMMUNICATION_SENSOR_KEYS
    | LOGGER_METADATA_SENSOR_KEYS
    | frozenset({"country_profile"})
)

GRID_TIMING_SENSOR_KEYS = frozenset(
    {
        "grid_undervoltage_time_1",
        "grid_undervoltage_time_2",
        "grid_undervoltage_time_3",
        "grid_overvoltage_time_1",
        "grid_overvoltage_time_2",
        "grid_underfrequency_time_1",
        "grid_underfrequency_time_2",
        "grid_overfrequency_time_1",
        "grid_overfrequency_time_2",
    }
)

PROTOCOL_REGISTER_ADDRESSES: dict[str, dict[str, str]] = {
    "1511": {
        "inverter_status_raw": "3000 (0x0BB8)",
        "country_profile": "2000 (0x07D0)",
        "country_profile_raw": "2000 (0x07D0)",
        "rated_power": "3020 (0x0BCC)",
        "max_designed_power": "2042 (0x07FA)",
        "dsp_firmware_version": "3008 (0x0BC0)",
        "qcpu1_firmware_version": "3622 (0x0E26)",
        "qcpu2_firmware_version": "3822 (0x0EEE)",
        "grid_recovery_rate": "2003 (0x07D3) — field validation",
        "grid_overvoltage_recovery_voltage": "0x07D4",
        "grid_undervoltage_recovery_voltage": "0x07D5",
        "grid_overfrequency_recovery_frequency": "0x07D6",
        "grid_underfrequency_recovery_frequency": "0x07D7",
        "grid_undervoltage_level_1": "0x07D9",
        "grid_undervoltage_level_2": "0x07DA",
        "grid_undervoltage_time_1": "0x07DB",
        "grid_undervoltage_time_2": "0x07DC",
        "grid_overvoltage_level_1": "0x07DD",
        "grid_overvoltage_level_2": "0x07DE",
        "grid_overvoltage_time_1": "0x07DF",
        "grid_overvoltage_time_2": "0x07E0",
        "grid_overvoltage_10min": "2017 (0x07E1) — field validation",
        "grid_underfrequency_level_1": "0x07E2",
        "grid_underfrequency_level_2": "0x07E3",
        "grid_underfrequency_time_1": "0x07E4",
        "grid_underfrequency_time_2": "0x07E5",
        "grid_overfrequency_level_1": "0x07E6",
        "grid_overfrequency_level_2": "0x07E7",
        "grid_overfrequency_time_1": "0x07E8",
        "grid_overfrequency_time_2": "0x07E9",
        "grid_undervoltage_level_3": "0x07EA",
        "grid_undervoltage_time_3": "0x07EB",
        "grid_overfrequency_reduction_frequency": "2030 (0x07EE) — field validation",
        "grid_overfrequency_reduction_coefficient": "2031 (0x07EF) — field validation",
        "overtemperature_protection_temperature": "2032 (0x07F0) — field validation",
        "grid_start_upper_voltage_limit": "2043 (0x07FB) — field validation",
        "grid_start_lower_voltage_limit": "2044 (0x07FC) — field validation",
        "grid_start_upper_frequency_limit": "2045 (0x07FD) — field validation",
        "grid_start_lower_frequency_limit": "2046 (0x07FE) — field validation",
        "grid_qp_voltage_threshold": "2048 (0x0800) — field validation",
    },
    "02b0": {
        "boot_status_raw": "0x2000",
        "dsp_status_raw": "0x2001",
        "work_mode_raw": "0x2003",
        "output_shutdown_raw": "0x2006",
        "max_designed_power": "0x2007",
        "rated_level_raw": "0x2008",
        "input_coefficient": "0x2009",
        "product_compliance_type_raw": "0x2010",
        "country_profile": "0x2010",
        "inverter_status_raw": "0x3000",
        "inverter_firmware_version": "0x3008",
        "inverter_temperature": "0x300C",
        "rated_power": "0x300E",
        "grid_overvoltage_recovery_voltage": "0x2014",
        "grid_undervoltage_recovery_voltage": "0x2015",
        "grid_overfrequency_recovery_frequency": "0x2016",
        "grid_underfrequency_recovery_frequency": "0x2017",
        "grid_undervoltage_level_1": "0x2019",
        "grid_undervoltage_level_2": "0x201A",
        "grid_undervoltage_time_1": "0x201B",
        "grid_undervoltage_time_2": "0x201C",
        "grid_overvoltage_level_1": "0x201D",
        "grid_overvoltage_level_2": "0x201E",
        "grid_overvoltage_time_1": "0x201F",
        "grid_overvoltage_time_2": "0x2020",
        "grid_underfrequency_level_1": "0x2022",
        "grid_underfrequency_level_2": "0x2023",
        "grid_underfrequency_time_1": "0x2024",
        "grid_underfrequency_time_2": "0x2025",
        "grid_overfrequency_level_1": "0x2026",
        "grid_overfrequency_level_2": "0x2027",
        "grid_overfrequency_time_1": "0x2028",
        "grid_overfrequency_time_2": "0x2029",
        "grid_undervoltage_level_3": "0x202A",
        "grid_undervoltage_time_3": "0x202B",
        "output_coefficient": "0x202C",
    },
    "1097": {
        "inverter_status_raw": "0x1100",
        "rated_power": "0x1210",
        "max_designed_power": "0x1437",
        "protocol_version": "0x100A",
        "inverter_version": "0x100C",
        "insulation_impedance_rx": "0x1216",
        "insulation_impedance_ry": "0x1217",
        "inverter_temperature": "0x1218",
        "country_profile_raw": "0x1400",
        "country_profile": "0x1400",
        "output_coefficient": "0x1423 — field validation",
    },
}


ADVANCED_DIAGNOSTIC_SENSORS: tuple[TsunSensorDescription, ...] = (
    _advanced_diagnostic(
        "grid_overvoltage_recovery_voltage",
        "grid_overvoltage_recovery_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        unit=UnitOfElectricPotential.VOLT,
        precision=1,
    ),
    _advanced_diagnostic(
        "grid_undervoltage_recovery_voltage",
        "grid_undervoltage_recovery_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        unit=UnitOfElectricPotential.VOLT,
        precision=1,
    ),
    _advanced_diagnostic(
        "grid_overfrequency_recovery_frequency",
        "grid_overfrequency_recovery_frequency",
        device_class=SensorDeviceClass.FREQUENCY,
        unit=UnitOfFrequency.HERTZ,
        precision=2,
    ),
    _advanced_diagnostic(
        "grid_underfrequency_recovery_frequency",
        "grid_underfrequency_recovery_frequency",
        device_class=SensorDeviceClass.FREQUENCY,
        unit=UnitOfFrequency.HERTZ,
        precision=2,
    ),
    _advanced_diagnostic(
        "grid_undervoltage_level_1",
        "grid_undervoltage_level_1",
        device_class=SensorDeviceClass.VOLTAGE,
        unit=UnitOfElectricPotential.VOLT,
        precision=1,
    ),
    _advanced_diagnostic(
        "grid_undervoltage_level_2",
        "grid_undervoltage_level_2",
        device_class=SensorDeviceClass.VOLTAGE,
        unit=UnitOfElectricPotential.VOLT,
        precision=1,
    ),
    _advanced_diagnostic(
        "grid_undervoltage_time_1",
        "grid_undervoltage_time_1",
        device_class=SensorDeviceClass.DURATION,
        unit=UnitOfTime.SECONDS,
        precision=2,
    ),
    _advanced_diagnostic(
        "grid_undervoltage_time_2",
        "grid_undervoltage_time_2",
        device_class=SensorDeviceClass.DURATION,
        unit=UnitOfTime.SECONDS,
        precision=2,
    ),
    _advanced_diagnostic(
        "grid_overvoltage_level_1",
        "grid_overvoltage_level_1",
        device_class=SensorDeviceClass.VOLTAGE,
        unit=UnitOfElectricPotential.VOLT,
        precision=1,
    ),
    _advanced_diagnostic(
        "grid_overvoltage_level_2",
        "grid_overvoltage_level_2",
        device_class=SensorDeviceClass.VOLTAGE,
        unit=UnitOfElectricPotential.VOLT,
        precision=1,
    ),
    _advanced_diagnostic(
        "grid_overvoltage_time_1",
        "grid_overvoltage_time_1",
        device_class=SensorDeviceClass.DURATION,
        unit=UnitOfTime.SECONDS,
        precision=2,
    ),
    _advanced_diagnostic(
        "grid_overvoltage_time_2",
        "grid_overvoltage_time_2",
        device_class=SensorDeviceClass.DURATION,
        unit=UnitOfTime.SECONDS,
        precision=2,
    ),
    _advanced_diagnostic(
        "grid_underfrequency_level_1",
        "grid_underfrequency_level_1",
        device_class=SensorDeviceClass.FREQUENCY,
        unit=UnitOfFrequency.HERTZ,
        precision=2,
    ),
    _advanced_diagnostic(
        "grid_underfrequency_level_2",
        "grid_underfrequency_level_2",
        device_class=SensorDeviceClass.FREQUENCY,
        unit=UnitOfFrequency.HERTZ,
        precision=2,
    ),
    _advanced_diagnostic(
        "grid_underfrequency_time_1",
        "grid_underfrequency_time_1",
        device_class=SensorDeviceClass.DURATION,
        unit=UnitOfTime.SECONDS,
        precision=2,
    ),
    _advanced_diagnostic(
        "grid_underfrequency_time_2",
        "grid_underfrequency_time_2",
        device_class=SensorDeviceClass.DURATION,
        unit=UnitOfTime.SECONDS,
        precision=2,
    ),
    _advanced_diagnostic(
        "grid_overfrequency_level_1",
        "grid_overfrequency_level_1",
        device_class=SensorDeviceClass.FREQUENCY,
        unit=UnitOfFrequency.HERTZ,
        precision=2,
    ),
    _advanced_diagnostic(
        "grid_overfrequency_level_2",
        "grid_overfrequency_level_2",
        device_class=SensorDeviceClass.FREQUENCY,
        unit=UnitOfFrequency.HERTZ,
        precision=2,
    ),
    _advanced_diagnostic(
        "grid_overfrequency_time_1",
        "grid_overfrequency_time_1",
        device_class=SensorDeviceClass.DURATION,
        unit=UnitOfTime.SECONDS,
        precision=2,
    ),
    _advanced_diagnostic(
        "grid_overfrequency_time_2",
        "grid_overfrequency_time_2",
        device_class=SensorDeviceClass.DURATION,
        unit=UnitOfTime.SECONDS,
        precision=2,
    ),
    _advanced_diagnostic(
        "grid_undervoltage_level_3",
        "grid_undervoltage_level_3",
        device_class=SensorDeviceClass.VOLTAGE,
        unit=UnitOfElectricPotential.VOLT,
        precision=1,
    ),
    _advanced_diagnostic(
        "grid_undervoltage_time_3",
        "grid_undervoltage_time_3",
        device_class=SensorDeviceClass.DURATION,
        unit=UnitOfTime.SECONDS,
        precision=2,
    ),
    _field_validation_diagnostic(
        "grid_qp_voltage_threshold",
        "grid_qp_voltage_threshold",
        device_class=SensorDeviceClass.VOLTAGE,
        unit=UnitOfElectricPotential.VOLT,
        precision=0,
    ),
    _field_validation_diagnostic(
        "grid_recovery_rate",
        "grid_recovery_rate",
        device_class=SensorDeviceClass.DURATION,
        unit=UnitOfTime.SECONDS,
        precision=1,
    ),
    _field_validation_diagnostic(
        "grid_overvoltage_10min",
        "grid_overvoltage_10min",
        device_class=SensorDeviceClass.VOLTAGE,
        unit=UnitOfElectricPotential.VOLT,
        precision=1,
    ),
    _field_validation_diagnostic(
        "grid_overfrequency_reduction_frequency",
        "grid_overfrequency_reduction_frequency",
        device_class=SensorDeviceClass.FREQUENCY,
        unit=UnitOfFrequency.HERTZ,
        precision=2,
    ),
    _field_validation_diagnostic(
        "grid_overfrequency_reduction_coefficient",
        "grid_overfrequency_reduction_coefficient",
        unit="%/Hz",
        precision=2,
        state_class=None,
    ),
    _field_validation_diagnostic(
        "overtemperature_protection_temperature",
        "overtemperature_protection_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        unit=UnitOfTemperature.CELSIUS,
        precision=0,
    ),
    _field_validation_diagnostic(
        "grid_start_upper_voltage_limit",
        "grid_start_upper_voltage_limit",
        device_class=SensorDeviceClass.VOLTAGE,
        unit=UnitOfElectricPotential.VOLT,
        precision=1,
    ),
    _field_validation_diagnostic(
        "grid_start_lower_voltage_limit",
        "grid_start_lower_voltage_limit",
        device_class=SensorDeviceClass.VOLTAGE,
        unit=UnitOfElectricPotential.VOLT,
        precision=1,
    ),
    _field_validation_diagnostic(
        "grid_start_upper_frequency_limit",
        "grid_start_upper_frequency_limit",
        device_class=SensorDeviceClass.FREQUENCY,
        unit=UnitOfFrequency.HERTZ,
        precision=2,
    ),
    _field_validation_diagnostic(
        "grid_start_lower_frequency_limit",
        "grid_start_lower_frequency_limit",
        device_class=SensorDeviceClass.FREQUENCY,
        unit=UnitOfFrequency.HERTZ,
        precision=2,
    ),
    _advanced_diagnostic(
        "output_coefficient",
        "output_coefficient",
        unit=PERCENTAGE,
        precision=1,
    ),
    _advanced_diagnostic(
        "protocol_version",
        "protocol_version",
        state_class=None,
    ),
    _advanced_diagnostic(
        "inverter_version",
        "inverter_version",
        state_class=None,
    ),
    _advanced_diagnostic(
        "insulation_impedance_rx",
        "insulation_impedance_rx",
        unit="MΩ",
        precision=2,
    ),
    _advanced_diagnostic(
        "insulation_impedance_ry",
        "insulation_impedance_ry",
        unit="MΩ",
        precision=2,
    ),
    _advanced_diagnostic(
        "inverter_temperature",
        "inverter_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        unit=UnitOfTemperature.CELSIUS,
        precision=0,
    ),
    _advanced_diagnostic(
        "ambient_temperature",
        "ambient_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        unit=UnitOfTemperature.CELSIUS,
        precision=0,
    ),
    _advanced_diagnostic(
        "country_profile_raw",
        "country_profile_raw",
        state_class=None,
    ),
    _advanced_diagnostic(
        "boot_status_raw",
        "boot_status_raw",
        state_class=None,
    ),
    _advanced_diagnostic(
        "dsp_status_raw",
        "dsp_status_raw",
        state_class=None,
    ),
    _advanced_diagnostic(
        "work_mode_raw",
        "work_mode_raw",
        state_class=None,
    ),
    _advanced_diagnostic(
        "output_shutdown_raw",
        "output_shutdown_raw",
        state_class=None,
    ),
    _advanced_diagnostic(
        "rated_level_raw",
        "rated_level_raw",
        state_class=None,
    ),
    _advanced_diagnostic(
        "input_coefficient",
        "input_coefficient",
        unit=PERCENTAGE,
        precision=2,
    ),
    _advanced_diagnostic(
        "product_compliance_type_raw",
        "product_compliance_type_raw",
        state_class=None,
    ),
)

SENSORS: tuple[TsunSensorDescription, ...] = (
    _measurement(
        "ac_voltage",
        "ac_voltage",
        SensorDeviceClass.VOLTAGE,
        UnitOfElectricPotential.VOLT,
        1,
    ),
    _measurement(
        "ac_current",
        "ac_current",
        SensorDeviceClass.CURRENT,
        UnitOfElectricCurrent.AMPERE,
        2,
    ),
    _measurement(
        "ac_frequency",
        "ac_frequency",
        SensorDeviceClass.FREQUENCY,
        UnitOfFrequency.HERTZ,
        2,
    ),
    _measurement("ac_power", "ac_power", SensorDeviceClass.POWER, UnitOfPower.WATT, 1),
    _measurement(
        "ac_energy_today",
        "ac_energy_today",
        SensorDeviceClass.ENERGY,
        UnitOfEnergy.KILO_WATT_HOUR,
        2,
        SensorStateClass.TOTAL_INCREASING,
    ),
    _measurement(
        "ac_energy_total",
        "ac_energy_total",
        SensorDeviceClass.ENERGY,
        UnitOfEnergy.KILO_WATT_HOUR,
        2,
        SensorStateClass.TOTAL_INCREASING,
    ),
    _measurement(
        "dc_power_total",
        "dc_power_total",
        SensorDeviceClass.POWER,
        UnitOfPower.WATT,
        1,
    ),
    _raw_register(
        "inverter_status_raw",
        "inverter_status_raw",
        "3000 (0x0BB8)",
    ),
    TsunSensorDescription(
        key="country_profile",
        suggested_object_id="country_profile",
        translation_key="country_profile",
        icon="mdi:earth",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    TsunSensorDescription(
        key="inverter_operating_state",
        suggested_object_id="inverter_operating_state",
        translation_key="inverter_operating_state",
        device_class=SensorDeviceClass.ENUM,
        options=["active", "standby", "standby_low_solar", "fault"],
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    _raw_register(
        "register_3017_raw",
        "register_3017_raw",
        "3017 (0x0BC9)",
        chartable=True,
    ),
    _raw_register(
        "register_3018_raw",
        "register_3018_raw",
        "3018 (0x0BCA)",
    ),
    _raw_register(
        "register_3028_raw",
        "register_3028_raw",
        "3028 (0x0BD4)",
        chartable=True,
    ),
    _diagnostic_power("rated_power", "rated_power"),
    _diagnostic_power("max_designed_power", "max_designed_power"),
    *ADVANCED_DIAGNOSTIC_SENSORS,
    TsunSensorDescription(
        key="communication_last_success",
        suggested_object_id="communication_last_success",
        translation_key="communication_last_success",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_visible_default=False,
    ),
    TsunSensorDescription(
        key="communication_duration",
        suggested_object_id="communication_duration",
        translation_key="communication_duration",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MILLISECONDS,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    TsunSensorDescription(
        key="communication_blocks",
        suggested_object_id="communication_blocks",
        translation_key="communication_blocks",
        native_unit_of_measurement="blocks",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    TsunSensorDescription(
        key="communication_failures",
        suggested_object_id="communication_failures",
        translation_key="communication_failures",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    TsunSensorDescription(
        key="communication_successes_consecutive",
        suggested_object_id="communication_successes_consecutive",
        translation_key="communication_successes_consecutive",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    TsunSensorDescription(
        key="adaptive_polling_interval",
        suggested_object_id="adaptive_polling_interval",
        translation_key="adaptive_polling_interval",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    TsunSensorDescription(
        key="adaptive_backoff_events",
        suggested_object_id="adaptive_backoff_events",
        translation_key="adaptive_backoff_events",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    TsunSensorDescription(
        key="adaptive_polling_state",
        suggested_object_id="adaptive_polling_state",
        translation_key="adaptive_polling_state",
        device_class=SensorDeviceClass.ENUM,
        options=["disabled", "normal", "degraded", "recovery", "offline"],
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    TsunSensorDescription(
        key="adaptive_polling_reason",
        suggested_object_id="adaptive_polling_reason",
        translation_key="adaptive_polling_reason",
        device_class=SensorDeviceClass.ENUM,
        options=[
            "disabled",
            "normal",
            "communication_failure",
            "wifi_signal_zero",
            "recovery",
        ],
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    TsunSensorDescription(
        key="label_serial_number",
        suggested_object_id="label_serial_number",
        translation_key="label_serial_number",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    TsunSensorDescription(
        key="inverter_serial_number",
        suggested_object_id="inverter_serial_number",
        translation_key="inverter_serial_number",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    TsunSensorDescription(
        key="logger_firmware_version",
        suggested_object_id="logger_firmware_version",
        translation_key="logger_firmware_version",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    TsunSensorDescription(
        key="inverter_firmware_version",
        suggested_object_id="inverter_firmware_version",
        translation_key="inverter_firmware_version",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    TsunSensorDescription(
        key="dsp_firmware_version",
        suggested_object_id="dsp_firmware_version",
        translation_key="dsp_firmware_version",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    TsunSensorDescription(
        key="qcpu1_firmware_version",
        suggested_object_id="qcpu1_firmware_version",
        translation_key="qcpu1_firmware_version",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    TsunSensorDescription(
        key="qcpu2_firmware_version",
        suggested_object_id="qcpu2_firmware_version",
        translation_key="qcpu2_firmware_version",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    TsunSensorDescription(
        key="logger_mac_address",
        suggested_object_id="logger_mac_address",
        translation_key="logger_mac_address",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    TsunSensorDescription(
        key="logger_wifi_signal",
        suggested_object_id="logger_wifi_signal",
        translation_key="logger_wifi_signal",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    TsunSensorDescription(
        key="alarm_active_count",
        suggested_object_id="alarm_active_count",
        translation_key="alarm_active_count",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:alert-circle-outline",
    ),
    TsunSensorDescription(
        key="active_alarm_names",
        suggested_object_id="active_alarm_names",
        translation_key="active_alarm_names",
        icon="mdi:alert-circle",
    ),
    *(
        _raw_alarm(
            f"alarm_global_{index}_raw",
            f"alarm_global_{index}_raw",
            f"0x{0x0BBB + index:04X}",
        )
        for index in range(4)
    ),
    *(
        _raw_alarm(
            f"alarm_secondary_{index}_raw",
            f"alarm_secondary_{index}_raw",
            f"0x{0x0CE4 + index:04X}",
        )
        for index in range(4)
    ),
    *(
        _raw_alarm(
            f"alarm_code_{index}_raw",
            f"alarm_code_{index}_raw",
            f"0x{0x3002 + index:04X}",
        )
        for index in range(1, 5)
    ),
)

PV_ALARM_REGISTERS = (0x0E16, 0x0E1D, 0x0E24, 0x0EDE, 0x0EE5, 0x0EEC)

PV_SENSORS: tuple[TsunSensorDescription, ...] = tuple(
    description
    for number in range(1, 7)
    for description in (
        _measurement(
            f"pv{number}_voltage",
            f"pv{number}_voltage",
            SensorDeviceClass.VOLTAGE,
            UnitOfElectricPotential.VOLT,
            1,
        ),
        _measurement(
            f"pv{number}_current",
            f"pv{number}_current",
            SensorDeviceClass.CURRENT,
            UnitOfElectricCurrent.AMPERE,
            2,
        ),
        _measurement(
            f"pv{number}_power",
            f"pv{number}_power",
            SensorDeviceClass.POWER,
            UnitOfPower.WATT,
            1,
        ),
        _measurement(
            f"pv{number}_energy_today",
            f"pv{number}_energy_today",
            SensorDeviceClass.ENERGY,
            UnitOfEnergy.KILO_WATT_HOUR,
            2,
            SensorStateClass.TOTAL_INCREASING,
        ),
        _measurement(
            f"pv{number}_energy_total",
            f"pv{number}_energy_total",
            SensorDeviceClass.ENERGY,
            UnitOfEnergy.KILO_WATT_HOUR,
            2,
            SensorStateClass.TOTAL_INCREASING,
        ),
        _raw_alarm(
            f"pv{number}_alarm_raw",
            f"pv{number}_alarm_raw",
            f"0x{PV_ALARM_REGISTERS[number - 1]:04X}",
        ),
    )
)


@callback
def _migrate_legacy_sensor_units(
    hass: HomeAssistant, entry: TsunConfigEntry
) -> None:
    """Migrate automatic beta-era display units without overriding user choices."""
    registry = er.async_get(hass)
    logger_sn = str(entry.data[CONF_LOGGER_SN])

    def _registry_entry(key: str) -> er.RegistryEntry | None:
        entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, f"{logger_sn}_{key}"
        )
        return registry.async_get(entity_id) if entity_id is not None else None

    for key in GRID_TIMING_SENSOR_KEYS:
        registry_entry = _registry_entry(key)
        if registry_entry is None:
            continue
        sensor_options = registry_entry.options.get("sensor", {})
        if CONF_UNIT_OF_MEASUREMENT in sensor_options:
            continue

        if registry_entry.unit_of_measurement == UnitOfTime.MILLISECONDS:
            registry_entry = registry.async_update_entity(
                registry_entry.entity_id,
                unit_of_measurement=UnitOfTime.SECONDS,
            )

        private_options = registry_entry.options.get("sensor.private", {})
        if (
            private_options.get("suggested_unit_of_measurement")
            == UnitOfTime.MILLISECONDS
        ):
            registry.async_update_entity_options(
                registry_entry.entity_id, "sensor.private", None
            )

    output_entry = _registry_entry("output_coefficient")
    if output_entry is None:
        return
    sensor_options = output_entry.options.get("sensor", {})
    if CONF_UNIT_OF_MEASUREMENT in sensor_options:
        return

    if output_entry.unit_of_measurement == PERCENTAGE:
        output_entry = registry.async_update_entity(
            output_entry.entity_id,
            unit_of_measurement=None,
        )

    private_options = output_entry.options.get("sensor.private", {})
    if private_options.get("suggested_unit_of_measurement") == PERCENTAGE:
        registry.async_update_entity_options(
            output_entry.entity_id, "sensor.private", None
        )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TsunConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors supported by this device protocol."""
    _migrate_legacy_sensor_units(hass, entry)
    coordinator = entry.runtime_data
    added_keys: set[str] = set()

    @callback
    def async_add_discovered_entities() -> None:
        """Add sensors when protocol or PV-input discovery exposes new keys."""
        protocol_name = str(getattr(coordinator.client, "protocol_name", ""))
        descriptions = [
            description
            for description in SENSORS + PV_SENSORS
            if description.key not in added_keys
            and (
                description.key in DIAGNOSTIC_SENSOR_KEYS
                or description.key in coordinator.client.measurement_keys
                or (
                    protocol_name == "1511"
                    and description.key.startswith("pv")
                )
                or (
                    description.key == "active_alarm_names"
                    and protocol_name == "1511"
                    and "alarm_active" in coordinator.client.measurement_keys
                )
            )
        ]
        if not descriptions:
            return
        added_keys.update(description.key for description in descriptions)
        async_add_entities(
            TsunSensor(coordinator, entry, description)
            for description in descriptions
        )

    async_add_discovered_entities()
    entry.async_on_unload(
        coordinator.async_add_listener(async_add_discovered_entities)
    )


class TsunSensor(CoordinatorEntity[TsunCoordinator], RestoreEntity, SensorEntity):
    """A sensor belonging to one locally connected TSUN device."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: TsunCoordinator,
        entry: TsunConfigEntry,
        description: TsunSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._daily_tracker = (
            DailyEnergyTracker(dt_util.now().date())
            if self._is_daily_energy
            else None
        )
        self._lifetime_tracker = (
            LifetimeEnergyTracker() if description.key.endswith("_energy_total") else None
        )
        logger_sn = str(entry.data[CONF_LOGGER_SN])
        self._label_serial_number = logger_sn
        self._attr_unique_id = f"{logger_sn}_{description.key}"
        firmware_version = coordinator.data.get("logger_firmware_version")
        inverter_serial_number = coordinator.data.get("inverter_serial_number")
        raw_profile = coordinator.data.get("logger_raw_profile")
        self._attr_device_info = DeviceInfo(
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
                str(firmware_version)
                if firmware_version is not None
                else None
            ),
        )

    @cached_property
    def _is_energy(self) -> bool:
        return self.entity_description.device_class == SensorDeviceClass.ENERGY

    @cached_property
    def _is_daily_energy(self) -> bool:
        return self._is_energy and self.entity_description.key.endswith("_energy_today")

    @cached_property
    def _daily_total_key(self) -> str | None:
        if not self._is_daily_energy:
            return None
        return self.entity_description.key.removesuffix("_today") + "_total"

    def _current_daily_inputs(self) -> tuple[float | None, float | None]:
        """Return current raw daily and total values for this channel."""
        if not bool(
            self.coordinator.data.get("communication_online", False)
        ):
            return None, None
        raw_daily = energy_value(
            self.coordinator.data.get(self.entity_description.key)
        )
        total_key = self._daily_total_key
        total_energy = (
            energy_value(self.coordinator.data.get(total_key))
            if total_key is not None
            else None
        )
        return raw_daily, total_energy

    def _has_daily_reading(self, now: datetime) -> bool:
        """Check that the latest values came from a successful poll today."""
        last_poll = self.coordinator.last_successful_poll
        return (
            last_poll is not None
            and dt_util.as_local(last_poll).date() == now.date()
            and self.coordinator.data.get("communication_blocks", 0) > 0
        )

    @override
    async def async_added_to_hass(self) -> None:
        """Restore energy counters and register the local midnight rollover."""
        await super().async_added_to_hass()
        if not self._is_energy:
            return

        if self._daily_tracker is not None:
            self.async_on_remove(
                async_track_time_change(
                    self.hass,
                    self._async_midnight_rollover,
                    hour=0,
                    minute=0,
                    second=0,
                )
            )

            last_state = await self.async_get_last_state()
            state_value: float | None = None
            state_date = None
            restored_raw = None
            restored_total = None
            restored_pending_reset = None
            if last_state is not None and last_state.state not in (
                STATE_UNKNOWN,
                STATE_UNAVAILABLE,
            ):
                state_value = _restored_energy_kwh(last_state)
                state_date = restored_tracking_date(
                    last_state.attributes.get("tracking_date"),
                    dt_util.as_local(last_state.last_updated).date(),
                )
                restored_raw = energy_value(
                    last_state.attributes.get("raw_daily_energy")
                )
                restored_total = energy_value(
                    last_state.attributes.get("tracking_total_energy")
                )
                restored_pending_reset = last_state.attributes.get(
                    "tracking_pending_reset"
                )

            now = dt_util.now()
            current_online = self._has_daily_reading(now)
            current_raw, current_total = self._current_daily_inputs()
            if (
                state_value is not None
                and last_state is not None
                and last_state.attributes.get("tracking_source")
                == "total_delta_with_daily_fallback"
                and "tracking_version" not in last_state.attributes
            ):
                state_value = repair_legacy_daily_state(
                    state_value,
                    current_total_energy=current_total,
                    restored_total_energy=restored_total,
                )
            self._daily_tracker.restore(
                current_date=now.date(),
                state_value=state_value,
                state_date=state_date,
                restored_raw_daily=restored_raw,
                restored_total_energy=restored_total,
                restored_pending_reset=restored_pending_reset,
                current_raw_daily=current_raw,
                current_total_energy=current_total,
                current_online=current_online,
            )
            return

        if self._lifetime_tracker is not None:
            last_state = await self.async_get_last_state()
            if last_state is not None and last_state.state not in (
                STATE_UNKNOWN, STATE_UNAVAILABLE,
            ):
                self._lifetime_tracker.value = _restored_energy_kwh(last_state)
                pending = restored_epoch_candidate(
                    last_state.attributes.get("tracking_pending_reset")
                )
                if pending is None and energy_value(
                    last_state.attributes.get("tracking_daily_at_zero_total")
                ) is not None:
                    pending = (0.0, 0)  # 1.6.3 development metadata
                self._lifetime_tracker.pending = pending
            self._update_lifetime_energy()

    def _update_lifetime_energy(self) -> None:
        if self._lifetime_tracker is None or not self.coordinator.data.get("communication_blocks"):
            return
        key = self.entity_description.key
        daily_key = key.removesuffix("_total") + "_today"
        self._lifetime_tracker.update(
            energy_value(self.coordinator.data.get(key)),
            energy_value(self.coordinator.data.get(daily_key)),
        )

    @callback
    def _async_midnight_rollover(self, scheduled_at: datetime) -> None:
        """Reset daily energy at Home Assistant local midnight only."""
        if self._daily_tracker is None:
            return
        now = dt_util.as_local(scheduled_at)
        last_poll = self.coordinator.last_successful_poll
        interval = self.coordinator.update_interval
        if self._daily_tracker.local_date == now.date():
            return
        tracker = self._daily_tracker
        raw_now, total_now = self._current_daily_inputs()
        # A frame that disagrees with the references the tracker accepted
        # (zero-filled, replayed, stale) must never seed the new day.
        frame_consistent = (
            raw_now is not None
            and (
                tracker.total_energy is None
                or (total_now is not None and total_now >= tracker.total_energy)
            )
        )
        if self._has_daily_reading(now) and frame_consistent:
            raw_daily, total_energy = raw_now, total_now
            self._daily_tracker.update(
                current_date=now.date(),
                raw_daily=raw_daily,
                total_energy=total_energy,
                online=True,
            )
        elif (
            last_poll is not None
            and interval is not None
            and 0
            <= now.timestamp() - last_poll.timestamp()
            <= interval.total_seconds()
            and self.coordinator.data.get("communication_blocks", 0) > 0
            and frame_consistent
        ):
            raw_daily, total_energy = self._current_daily_inputs()
            self._daily_tracker.reset_for_date(
                now.date(), raw_daily=raw_daily, total_energy=total_energy
            )
        else:
            # No reading today. Publish 0.0 with the last known hardware
            # references (as 1.6.2 did): an unavailable state would leave
            # yesterday's final value as the Recorder's previous state, and a
            # first reading of the day within 10 % of it would be recorded
            # as a negative statistics step instead of a new cycle.
            # Use the references the tracker itself accepted, never raw
            # coordinator data (rejected frames or empty data would poison
            # the first reading of the new day).
            self._daily_tracker.reset_for_date(
                now.date(),
                raw_daily=self._daily_tracker.raw_daily,
                total_energy=self._daily_tracker.total_energy,
            )
        self.async_write_ha_state()

    @callback
    @override
    def _handle_coordinator_update(self) -> None:
        """Advance one shared daily-energy policy for every protocol."""
        if self._daily_tracker is not None:
            now = dt_util.now()
            raw_daily, total_energy = self._current_daily_inputs()
            self._daily_tracker.update(
                current_date=now.date(),
                raw_daily=raw_daily,
                total_energy=total_energy,
                online=self._has_daily_reading(now),
            )
        elif self._lifetime_tracker is not None:
            self._update_lifetime_energy()
        super()._handle_coordinator_update()

    @property
    @override
    def suggested_object_id(self) -> str | None:
        """Return a stable English identifier independent of the UI language."""
        return self.entity_description.suggested_object_id

    @property
    def native_value(self) -> Any:
        """Return the latest decoded value or a safely restored energy value."""
        if self.entity_description.key == "label_serial_number":
            return self._label_serial_number
        if self.entity_description.key == "active_alarm_names":
            return active_alarm_state(
                self.coordinator.data,
                self.coordinator.hass.config.language,
            )
        if self.entity_description.key == "country_profile":
            protocol_name = str(
                getattr(self.coordinator.client, "protocol_name", "")
            )
            return country_profile_state(protocol_name, self.coordinator.data)
        key = self.entity_description.key
        if self._daily_tracker is not None:
            return self._daily_tracker.value
        if self._lifetime_tracker is not None:
            return self._lifetime_tracker.value
        if key in self.coordinator.data:
            return self.coordinator.data[key]
        return None

    def _source_register_address(self) -> str | None:
        """Return the register address used by the active protocol."""
        protocol_name = str(getattr(self.coordinator.client, "protocol_name", ""))
        return PROTOCOL_REGISTER_ADDRESSES.get(protocol_name, {}).get(
            self.entity_description.key, self.entity_description.register_address
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Expose active alarm names or compact raw diagnostics."""
        if self._daily_tracker is not None:
            return self._daily_tracker.state_attributes()
        if self._lifetime_tracker is not None and self._lifetime_tracker.pending is not None:
            return {"tracking_pending_reset": list(self._lifetime_tracker.pending)}
        if self.entity_description.key == "active_alarm_names":
            attributes = alarm_state_attributes(
                self.coordinator.data,
                self.coordinator.hass.config.language,
            )
            return {"active_alarm_names": attributes["active_alarm_names"]}
        if self.entity_description.key == "alarm_active_count":
            return alarm_state_attributes(
                self.coordinator.data,
                self.coordinator.hass.config.language,
            )
        if self.entity_description.key == "country_profile":
            protocol_name = str(
                getattr(self.coordinator.client, "protocol_name", "")
            )
            raw_code = country_profile_raw_value(
                protocol_name, self.coordinator.data
            )
            if raw_code is None:
                return None
            return {
                "raw_code": raw_code,
                "register_address": self._source_register_address(),
            }
        address = self._source_register_address()
        value = self.native_value
        if address is None or not isinstance(value, int):
            return None
        key = self.entity_description.key
        if (
            key.startswith("alarm_") and key.endswith("_raw")
            or key.startswith("pv") and key.endswith("_alarm_raw")
        ):
            return {"raw_value_hex": f"0x{value:04X}"}
        return {
            "register_address": address,
            "raw_value_hex": f"0x{value:04X}",
        }

    @property
    def available(self) -> bool:
        """Keep valid diagnostics and energy counters available while offline."""
        key = self.entity_description.key
        if key == "country_profile":
            protocol_name = str(
                getattr(self.coordinator.client, "protocol_name", "")
            )
            return (
                super().available
                and country_profile_raw_value(
                    protocol_name, self.coordinator.data
                )
                is not None
            )
        if self._source_register_address() is not None:
            return (
                super().available
                and bool(self.coordinator.data.get("communication_online", False))
                and key in self.coordinator.data
            )
        if self._is_energy:
            if self._daily_tracker is not None:
                return super().available and self._daily_tracker.value is not None
            return super().available and (
                self._lifetime_tracker is not None and self._lifetime_tracker.value is not None
            )
        if key == "logger_wifi_signal":
            return super().available and key in self.coordinator.data
        if key in DIAGNOSTIC_SENSOR_KEYS:
            return super().available
        return super().available and bool(
            self.coordinator.data.get("communication_online", False)
        )
