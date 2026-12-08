# Copyright (C) 2026 Jean-Philippe TESTART (jptstar)
# SPDX-License-Identifier: GPL-3.0-or-later

"""Shared daily-energy tracking for all TSUN Local protocol families."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
import math
from typing import Any


def energy_value(value: object) -> float | None:
    """Return one finite numeric energy value, otherwise None."""
    if type(value) is float:  # hot path: decoded values are plain floats
        return value if math.isfinite(value) else None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        result = float(value)
    else:
        try:
            result = float(value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return None
    return result if math.isfinite(result) else None


def restored_tracking_date(value: object, fallback: date) -> date:
    """Prefer the saved tracker day to the time HA last wrote the state."""
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    return fallback


def _would_dip_below_recorder_tolerance(previous: float | None, new: float) -> bool:
    """True when ``new`` follows ``previous`` without Home Assistant seeing a
    new total_increasing cycle (a drop of more than 10 %), which would book a
    negative statistics step or lose the energy already produced today."""
    return previous is not None and previous > 0 and new >= 0.9 * previous


# Supported TSUN Local micro-inverters cannot physically produce 100 kWh in
# one local day. This conservative ceiling is used only to repair clearly
# impossible 1.6.1 states that were already contaminated by the Wh/kWh
# restore regression. Plausible values are never guessed or rewritten.
LEGACY_DAILY_SANITY_LIMIT_KWH = 100.0


def repair_legacy_daily_state(
    state_value: float,
    *,
    current_total_energy: float | None,
    restored_total_energy: float | None,
) -> float:
    """Repair only unambiguous 1.6.1 x1000 daily-energy contamination."""
    if state_value < 0:
        return 0.0
    candidate = state_value / 1000.0

    # A daily value above this ceiling is impossible for supported hardware.
    if (
        state_value >= LEGACY_DAILY_SANITY_LIMIT_KWH
        and candidate < LEGACY_DAILY_SANITY_LIMIT_KWH
    ):
        return candidate

    # Daily energy can never exceed the lifetime total. If only the /1000
    # candidate satisfies that invariant, the legacy scale error is certain.
    for total in (current_total_energy, restored_total_energy):
        if total is None or total < 0:
            continue
        if state_value > total + 1e-6 and candidate <= total + 1e-6:
            return candidate

    return state_value


# A fresh counter epoch (real logger/inverter reset) has a lifetime total made
# only of the energy produced since the reset, so it cannot exceed the daily
# register by more than the lifetime counter quantisation. A replayed old
# frame keeps its large historic total and never satisfies this.
EPOCH_TOTAL_TOLERANCE_KWH = 0.1

# Consecutive coherent frames needed to accept a lifetime rebase that is not
# a fresh epoch: a replay is a short burst, a real rebase persists.
REBASE_CONFIRMATIONS = 4

# (last candidate total, confirmations). A lone observed zero is not evidence
# (zero-filled frames precede replays); a new epoch needs two confirmations.
EpochCandidate = tuple[float, int]


def observe_epoch_candidate(
    candidate: EpochCandidate | None, raw_daily: float, total: float
) -> tuple[EpochCandidate | None, bool]:
    """Advance the unconfirmed counter-reset candidate with one lower frame.

    Return the new candidate (None when the frame is not a plausible fresh
    epoch) and whether the new epoch is now confirmed. Confirmation needs two
    consecutive, strictly progressing fresh-epoch frames; a lone leading zero
    does not count, but repeated zeros do. Duplicate frames never confirm.
    """
    if total == 0.0:
        if raw_daily != 0.0:
            return None, False
        if candidate is not None and candidate[0] == 0.0:
            return (0.0, min(candidate[1] + 1, 2)), False
        return (0.0, 0), False
    if total < 0.0 or raw_daily <= 0.0 or total > raw_daily + EPOCH_TOTAL_TOLERANCE_KWH:
        return None, False
    if candidate is None or total < candidate[0]:
        return (total, 1), False
    if total == candidate[0]:
        return candidate, False
    confirmations = candidate[1] + 1
    if confirmations >= 2:
        return None, True
    return (total, confirmations), False


def restored_epoch_candidate(value: object) -> EpochCandidate | None:
    """Validate saved reset-candidate metadata; unknown shapes are ignored."""
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        return None
    last = energy_value(value[0])
    count = energy_value(value[1])
    if last is None or count is None or last < 0 or count != int(count):
        return None
    count = int(count)
    if (last == 0 and count in (0, 1)) or (last > 0 and count == 1):
        return (last, count)
    return None


@dataclass(slots=True)
class DailyEnergyTracker:
    """Keep a Home Assistant day continuous across logger counter resets.

    The hardware daily counter is an input, not the clock. Home Assistant
    local midnight is the only day boundary. Between boundaries the
    monotonic total-energy counter is preferred for deltas; the raw daily
    counter is only a fallback when a total value cannot be used.
    """

    local_date: date
    value: float | None = None
    raw_daily: float | None = None
    total_energy: float | None = None
    reset_pending: bool = False
    _pending_counter_reset: EpochCandidate | None = field(
        default=None, init=False, repr=False
    )
    # (total, raw_daily, confirmations) of a lower, non-epoch lifetime total.
    _pending_rebase: tuple[float, float, int] | None = field(
        default=None, init=False, repr=False
    )

    def reset_for_date(
        self,
        new_date: date,
        *,
        raw_daily: float | None,
        total_energy: float | None,
    ) -> float:
        """Start a new HA-local day while retaining hardware references."""
        self.local_date = new_date
        self.value = 0.0
        self.raw_daily = raw_daily
        self.total_energy = total_energy
        self.reset_pending = True
        self._pending_counter_reset = None
        self._pending_rebase = None
        return 0.0

    def restore(
        self,
        *,
        current_date: date,
        state_value: float | None,
        state_date: date | None,
        restored_raw_daily: float | None,
        restored_total_energy: float | None,
        current_raw_daily: float | None,
        current_total_energy: float | None,
        current_online: bool,
        restored_pending_reset: object = None,
    ) -> float | None:
        """Restore state and recover a same-day HA restart when possible."""
        self.local_date = current_date
        self._pending_counter_reset = None

        if state_value is None:
            if current_online and current_raw_daily is not None:
                self.value = current_raw_daily
                self.raw_daily = current_raw_daily
                self.total_energy = current_total_energy
                self.reset_pending = False
            else:
                self.value = None
                self.raw_daily = restored_raw_daily
                self.total_energy = restored_total_energy
                self.reset_pending = False
            return self.value

        if state_date == current_date:
            self.value = max(0.0, state_value)
            self.raw_daily = restored_raw_daily
            self.total_energy = restored_total_energy
            self.reset_pending = False

            if restored_raw_daily is not None and restored_total_energy is not None:
                candidate = restored_epoch_candidate(restored_pending_reset)
                if (
                    candidate is not None
                    and restored_raw_daily >= 0
                    and restored_total_energy > 0
                    and candidate[0] < restored_total_energy
                ):
                    self._pending_counter_reset = candidate

            # Migration from beta.4 and older: no tracker metadata exists.
            # Keep the restored value if the raw counter has fallen; accept
            # a newer raw value when it is already greater or equal.
            if (
                restored_raw_daily is None
                and restored_total_energy is None
                and current_online
                and current_raw_daily is not None
            ):
                if current_raw_daily >= self.value:
                    self.value = current_raw_daily
                self.raw_daily = current_raw_daily
                self.total_energy = current_total_energy
                return self.value

            if current_online and current_raw_daily is not None:
                self.update(
                    current_date=current_date,
                    raw_daily=current_raw_daily,
                    total_energy=current_total_energy,
                    online=True,
                )
            return self.value

        # HA was absent across a day boundary. Without an observation at
        # midnight, an energy increase cannot always be allocated exactly
        # between yesterday and today. Use the first fresh hardware daily
        # value as a best-effort fallback rather than fabricating a split.
        if current_online and current_raw_daily is not None:
            if _would_dip_below_recorder_tolerance(state_value, current_raw_daily):
                # Adopting this value would follow yesterday's final state
                # within the Recorder's 10 % dip tolerance (no new cycle
                # detected, negative sum step). Start at 0.0 from this frame.
                self.local_date = current_date
                return self.reset_for_date(
                    current_date,
                    raw_daily=current_raw_daily,
                    total_energy=current_total_energy,
                )
            self.value = current_raw_daily
            self.raw_daily = current_raw_daily
            self.total_energy = current_total_energy
            self.reset_pending = False
        else:
            # Start the new day at 0.0 (not unavailable): the Recorder keeps
            # yesterday's final value as the previous state across an
            # unavailable gap, so a first reading of the day within 10 % of it
            # would be booked as a negative statistics step. The first fresh
            # hardware daily value then replaces this placeholder.
            self.value = 0.0
            self.raw_daily = None
            self.total_energy = None
            self.reset_pending = True
        return self.value

    def update(
        self,
        *,
        current_date: date,
        raw_daily: float | None,
        total_energy: float | None,
        online: bool,
    ) -> float | None:
        """Advance the displayed daily value without accepting false resets."""
        if current_date != self.local_date:
            # A missed midnight callback leaves no reliable midnight baseline.
            if (
                online
                and raw_daily is not None
                and total_energy is not None
                and self.total_energy is not None
                and total_energy >= self.total_energy
                and raw_daily
                > (total_energy - self.total_energy) + EPOCH_TOTAL_TOLERANCE_KWH
            ):
                # The daily register claims more production than the lifetime
                # counter gained since the last accepted frame: it is a stale
                # or replayed register, not a fresh start: start the day at
                # 0.0 and count only lifetime-proven progress from here on.
                return self.reset_for_date(
                    current_date, raw_daily=raw_daily, total_energy=total_energy
                )
            if (
                online
                and raw_daily is not None
                and _would_dip_below_recorder_tolerance(self.value, raw_daily)
            ):
                return self.reset_for_date(
                    current_date, raw_daily=raw_daily, total_energy=total_energy
                )
            restored = self.restore(
                current_date=current_date,
                state_value=None,
                state_date=None,
                restored_raw_daily=None,
                restored_total_energy=None,
                current_raw_daily=raw_daily,
                current_total_energy=total_energy,
                current_online=online,
            )
            if restored is None:
                # No fresh reading: start at 0.0 like a normal midnight, never
                # leave yesterday's final value as the Recorder's last state.
                return self.reset_for_date(
                    current_date, raw_daily=None, total_energy=None
                )
            return restored

        if not online or raw_daily is None:
            return self.value

        if self.raw_daily is not None:
            if total_energy is None and raw_daily < self.raw_daily:
                # A partial older read must not lower our raw fallback reference.
                return self.value
            if (
                total_energy is not None
                and self.total_energy is not None
                and total_energy < self.total_energy
            ):
                self._pending_counter_reset, confirmed = observe_epoch_candidate(
                    self._pending_counter_reset, raw_daily, total_energy
                )
                if confirmed:
                    # Two consecutive fresh-epoch frames: a genuine counter
                    # reset. Count the new epoch from zero; nothing is lost.
                    self.raw_daily = self.total_energy = 0.0
                elif raw_daily <= self.raw_daily:
                    # Zero-filled, replayed or still unconfirmed frame: keep
                    # the reference (and any candidate) untouched.
                    return self.value
                elif total_energy > raw_daily + EPOCH_TOTAL_TOLERANCE_KWH:
                    # Lower lifetime total that is not a fresh epoch while the
                    # daily register is higher: a replayed old frame, unless
                    # the lower total persists and progresses (a genuine
                    # counter rebase). Two consecutive progressing frames
                    # confirm it; a lone frame never counts as production.
                    pend = self._pending_rebase
                    if (
                        pend is not None
                        and total_energy > pend[0]
                        and raw_daily >= pend[1]
                        and abs(
                            (raw_daily - pend[1]) - (total_energy - pend[0])
                        )
                        <= EPOCH_TOTAL_TOLERANCE_KWH
                    ):
                        if pend[2] + 1 >= REBASE_CONFIRMATIONS:
                            self._pending_rebase = None
                            self._pending_counter_reset = None
                            # Count only the progress since the previous
                            # frame (both counters advanced together), then
                            # adopt the new lifetime baseline.
                            self.raw_daily = pend[1]
                            self.total_energy = None
                        else:
                            self._pending_rebase = (
                                total_energy,
                                raw_daily,
                                pend[2] + 1,
                            )
                            return self.value
                    else:
                        self._pending_rebase = (total_energy, raw_daily, 1)
                        return self.value
                else:
                    # The daily register progressed independently. Keep the
                    # lifetime reference so a replay cannot count the rebound.
                    self._pending_counter_reset = None
                    total_energy = None
        self._pending_counter_reset = None
        self._pending_rebase = None

        if self.value is None:
            self.value = raw_daily
        elif (
            self.reset_pending
            and self.raw_daily is None
            and self.total_energy is None
        ):
            self.value = raw_daily
        else:
            delta: float | None = None
            if total_energy is not None and self.total_energy is not None:
                if total_energy >= self.total_energy:
                    delta = total_energy - self.total_energy
                    if delta > LEGACY_DAILY_SANITY_LIMIT_KWH:
                        # Impossible within one local day: the reference was
                        # poisoned (e.g. a zero-filled first frame). Use the
                        # daily register instead of crediting it.
                        delta = None
            if delta is None and self.raw_daily is not None:
                # A lower raw daily value is a hardware/logger reset, not
                # a new HA day. A negative delta therefore becomes zero.
                delta = max(0.0, raw_daily - self.raw_daily)
            if delta is not None:
                self.value += delta
                if total_energy is None and self.total_energy is not None:
                    # Production credited via the daily register must not be
                    # credited again when lifetime readings return.
                    total_energy = self.total_energy + delta

        self.value = round(max(0.0, self.value), 6)
        self.raw_daily = raw_daily
        self.total_energy = total_energy
        self.reset_pending = False
        return self.value

    def state_attributes(self) -> dict[str, Any]:
        """Return compact restore metadata stored with the HA state."""
        attributes: dict[str, Any] = {
            "tracking_date": self.local_date.isoformat(),
            "tracking_source": "total_delta_with_daily_fallback",
            "tracking_version": 2,
        }
        if self.raw_daily is not None:
            attributes["raw_daily_energy"] = self.raw_daily
        if self.total_energy is not None:
            attributes["tracking_total_energy"] = self.total_energy
        if self._pending_counter_reset is not None:
            attributes["tracking_pending_reset"] = list(self._pending_counter_reset)
        return attributes


@dataclass(slots=True)
class LifetimeEnergyTracker:
    """Expose hardware lifetime totals without publishing old lower readings."""

    value: float | None = None
    pending: EpochCandidate | None = None

    def update(self, total: float | None, daily: float | None) -> None:
        if total is None or total < 0:
            return
        if self.value is None or total >= self.value:
            self.value = total
            self.pending = None
            return
        if daily is None or daily < 0:
            # Without the daily register a lower total proves nothing.
            return
        self.pending, confirmed = observe_epoch_candidate(
            self.pending, daily, total
        )
        if confirmed:
            self.value = total
