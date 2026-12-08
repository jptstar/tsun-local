# Copyright (C) 2026 Jean-Philippe TESTART (jptstar)
# SPDX-License-Identifier: GPL-3.0-or-later

"""Regression tests for harmonized daily-energy tracking."""

from __future__ import annotations

from datetime import date
import importlib.util
from pathlib import Path
import sys
import unittest

MODULE_PATH = (
    Path(__file__).parents[1]
    / "custom_components"
    / "tsun_local"
    / "daily_energy.py"
)
SPEC = importlib.util.spec_from_file_location("tsun_daily_energy_tests", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)
DailyEnergyTracker = MODULE.DailyEnergyTracker
repair_legacy_daily_state = MODULE.repair_legacy_daily_state
restored_tracking_date = MODULE.restored_tracking_date


class DailyEnergyTrackerTests(unittest.TestCase):
    def test_partial_and_reordered_reports_cannot_recredit_energy(self) -> None:
        day = date(2026, 12, 8)
        cases = (
            (((0.50, 100.50), (0.75, 100.75), (1.50, 101.50)), (1.5, 1.5, 1.5)),
            (((1.25, None), (1.50, 101.50)), (1.5, 1.5)),
            (((1.50, 101.25), (1.50, 101.50)), (1.5, 1.5)),
            (((1.75, None), (1.75, 101.75)), (1.75, 1.75)),
            (((1.75, 1.0), (1.75, 101.75)), (1.75, 1.75)),
        )
        for samples, expected in cases:
            with self.subTest(samples=samples):
                tracker = DailyEnergyTracker(day, value=1.5, raw_daily=1.5, total_energy=101.5)
                for (raw, total), value in zip(samples, expected, strict=True):
                    self.assertEqual(tracker.update(
                        current_date=day, raw_daily=raw, total_energy=total, online=True,
                    ), value)

    def test_lifetime_rejects_replays_and_confirms_real_reset(self) -> None:
        tracker = MODULE.LifetimeEnergyTracker()
        cases = (
            (101.5, None, 101.5),
            (30.25, 0.25, 101.5),
            (31.75, 0.41, 101.5),
            (101.5, None, 101.5),
            (0.0, 0.0, 101.5),
            (None, None, 101.5),
            (101.6, 1.6, 101.6),
            (0.0, 0.0, 101.6),
            (0.12, None, 101.6),
            (0.26, 0.26, 101.6),  # first fresh-epoch frame: held
            (0.31, 0.31, 0.31),  # second consecutive frame confirms
        )
        for total, daily, expected in cases:
            with self.subTest(total=total, daily=daily):
                tracker.update(total, daily)
                self.assertEqual(tracker.value, expected)

    def test_isolated_older_sample_does_not_inflate_energy(self) -> None:
        day = date(2026, 12, 8)
        tracker = DailyEnergyTracker(day)
        readings = (
            (1.0, 100.0),
            (1.2, 100.2),
            (1.0, 100.0),
            (1.0, 100.0),
            (1.2, 100.2),
            (1.3, 100.3),
        )
        values = [
            tracker.update(current_date=day, raw_daily=raw, total_energy=total, online=True)
            for raw, total in readings
        ]
        self.assertEqual(values, [1.0, 1.2, 1.2, 1.2, 1.2, 1.3])

    def test_replayed_old_frame_with_higher_daily_register_is_not_production(self) -> None:
        day = date(2026, 12, 8)
        tracker = DailyEnergyTracker(day, value=0.17, raw_daily=0.17, total_energy=250.17)
        # Frame replayed from an earlier day: higher daily register, lower total.
        value = tracker.update(current_date=day, raw_daily=7.4, total_energy=180.4, online=True)
        self.assertEqual(value, 0.17)
        self.assertEqual(tracker.total_energy, 250.17)
        value = tracker.update(current_date=day, raw_daily=0.30, total_energy=250.30, online=True)
        self.assertAlmostEqual(value, 0.30)

    def test_genuine_lifetime_rebase_above_daily_register_is_confirmed(self) -> None:
        day = date(2026, 12, 8)
        tracker = DailyEnergyTracker(day, value=5.0, raw_daily=5.0, total_energy=4000.0)
        frames = (
            (5.5, 4000.5), (6.0, 50.0), (6.5, 50.5), (7.0, 51.0),
            (7.5, 51.5), (8.0, 52.0), (8.5, 52.5),
        )
        values = [
            tracker.update(current_date=day, raw_daily=r, total_energy=t, online=True)
            for r, t in frames
        ]
        # Lower frames are held back until four coherent ones confirm a real
        # rebase; counting then resumes with no phantom energy.
        self.assertEqual(values, [5.5, 5.5, 5.5, 5.5, 6.0, 6.5, 7.0])

    def test_two_replayed_frames_with_incoherent_progress_are_not_a_rebase(self) -> None:
        day = date(2026, 12, 8)
        tracker = DailyEnergyTracker(day, value=0.67, raw_daily=0.67, total_energy=250.67)
        for raw, total in ((7.4, 180.0), (7.5, 181.0)):
            value = tracker.update(current_date=day, raw_daily=raw, total_energy=total, online=True)
            self.assertEqual(value, 0.67)

    def test_midnight_reset_keeps_accepted_references_not_rejected_frames(self) -> None:
        day = date(2026, 12, 8)
        tracker = DailyEnergyTracker(day, value=9.0, raw_daily=9.0, total_energy=300.0)
        tracker.update(current_date=day, raw_daily=0.0, total_energy=0.0, online=True)
        tracker.reset_for_date(
            date(2026, 12, 9), raw_daily=tracker.raw_daily, total_energy=tracker.total_energy
        )
        value = tracker.update(
            current_date=date(2026, 12, 9), raw_daily=0.2, total_energy=300.2, online=True
        )
        self.assertAlmostEqual(value, 0.2)

    def test_progress_after_both_counters_reset_is_counted(self) -> None:
        day = date(2026, 12, 8)
        tracker = DailyEnergyTracker(
            day, value=1.2, raw_daily=1.2, total_energy=100.2
        )
        readings = ((0.0, 0.0), (0.0, 0.0), (0.1, 0.1), (0.2, 0.2))
        values = [
            tracker.update(current_date=day, raw_daily=raw, total_energy=total, online=True)
            for raw, total in readings
        ]
        self.assertEqual(values, [1.2, 1.2, 1.3, 1.4])

    def test_same_day_restart_preserves_pending_counter_reset(self) -> None:
        day = date(2026, 12, 8)
        tracker = DailyEnergyTracker(day, value=2.98, raw_daily=2.98, total_energy=102.98)
        tracker.update(current_date=day, raw_daily=0, total_energy=0, online=True)
        saved = tracker.state_attributes()
        self.assertEqual(saved["tracking_pending_reset"], [0, 0])
        for initially_online in (False, True):
            with self.subTest(initially_online=initially_online):
                restored = DailyEnergyTracker(day)
                restored.restore(
                    current_date=day,
                    state_value=tracker.value,
                    state_date=day,
                    restored_raw_daily=saved["raw_daily_energy"],
                    restored_total_energy=saved["tracking_total_energy"],
                    restored_pending_reset=saved["tracking_pending_reset"],
                    current_raw_daily=0.12 if initially_online else None,
                    current_total_energy=0.12 if initially_online else None,
                    current_online=initially_online,
                )
                if not initially_online:
                    # One zero plus one small frame is ambiguous (replay_zero).
                    self.assertEqual(restored.update(
                        current_date=day, raw_daily=0.12, total_energy=0.12, online=True,
                    ), 2.98)
                self.assertEqual(
                    restored.update(current_date=day, raw_daily=0.26, total_energy=0.26, online=True),
                    3.24,
                )
                self.assertNotIn("tracking_pending_reset", restored.state_attributes())

    def test_invalid_or_previous_day_pending_reset_is_ignored(self) -> None:
        day = date(2026, 12, 8)
        for previous_day, pending in (
            (True, [0, 0]), (False, [2.98, 0]), (False, [0, 200]),
            (False, [-1, 0]), (False, [float("nan"), 0]),
            (False, [None, 0]), (False, [False, 0]), (False, [0]), (False, None),
        ):
            with self.subTest(previous_day=previous_day, pending=pending):
                restored = DailyEnergyTracker(day)
                restored.restore(
                    current_date=day,
                    state_value=2.98,
                    state_date=date(2026, 12, 7) if previous_day else day,
                    restored_raw_daily=2.98,
                    restored_total_energy=102.98,
                    restored_pending_reset=pending,
                    current_raw_daily=None,
                    current_total_energy=None,
                    current_online=False,
                )
                self.assertNotIn("tracking_pending_reset", restored.state_attributes())

    def test_state_written_after_midnight_does_not_restore_yesterday(self) -> None:
        today = date(2026, 10, 25)
        tracker = DailyEnergyTracker(today)
        self.assertEqual(
            tracker.restore(
                current_date=today,
                state_value=3.0,
                state_date=restored_tracking_date("2026-10-24", today),
                restored_raw_daily=3.0,
                restored_total_energy=1000.0,
                current_raw_daily=None,
                current_total_energy=None,
                current_online=False,
            ),
            0.0,
        )
        self.assertEqual(
            tracker.update(
                current_date=today, raw_daily=None, total_energy=None, online=False
            ),
            0.0,
        )
        self.assertEqual(
            tracker.update(
                current_date=today, raw_daily=0.25, total_energy=1000.25, online=True
            ),
            0.25,
        )

    def test_first_reading_within_recorder_dip_tolerance_starts_at_zero(self) -> None:
        """Red team: a first reading >= 90 % of yesterday's final state would
        be a negative Recorder sum step (dip tolerated, no new cycle)."""
        today = date(2026, 10, 25)
        # missed midnight callback, fresh reading close to yesterday's value
        tracker = DailyEnergyTracker(
            date(2026, 10, 24), value=11.81, raw_daily=10.72, total_energy=4861.98
        )
        self.assertEqual(
            tracker.update(current_date=today, raw_daily=11.22, total_energy=4862.48, online=True),
            0.0,
        )
        self.assertAlmostEqual(
            tracker.update(current_date=today, raw_daily=11.72, total_energy=4862.98, online=True),
            0.5,
        )
        # restart across midnight, stale register equal to yesterday's final
        restarted = DailyEnergyTracker(today)
        self.assertEqual(
            restarted.restore(
                current_date=today, state_value=8.0, state_date=date(2026, 10, 24),
                restored_raw_daily=8.0, restored_total_energy=1008.0,
                current_raw_daily=8.0, current_total_energy=1008.0, current_online=True,
            ),
            0.0,
        )
        # a genuinely new day (value far below the 90 % tolerance) is adopted
        far = DailyEnergyTracker(today)
        self.assertEqual(
            far.restore(
                current_date=today, state_value=8.0, state_date=date(2026, 10, 24),
                restored_raw_daily=8.0, restored_total_energy=1008.0,
                current_raw_daily=1.5, current_total_energy=1009.5, current_online=True,
            ),
            1.5,
        )

    def test_poisoned_zero_total_reference_cannot_credit_impossible_energy(self) -> None:
        day = date(2026, 10, 25)
        tracker = DailyEnergyTracker(day)
        tracker.update(current_date=day, raw_daily=0.0, total_energy=0.0, online=True)
        tracker.update(current_date=day, raw_daily=1.76, total_energy=None, online=True)
        value = tracker.update(
            current_date=day, raw_daily=1.76, total_energy=2815.62, online=True
        )
        self.assertAlmostEqual(value, 1.76)
        self.assertAlmostEqual(
            tracker.update(current_date=day, raw_daily=2.0, total_energy=2815.86, online=True),
            2.0,
        )

    def test_energy_value_rejects_non_finite_and_bool_on_every_path(self) -> None:
        energy_value = MODULE.energy_value
        for bad in (float("nan"), float("inf"), float("-inf"), True, False, None, "nan", "inf", "x", [], object()):
            with self.subTest(value=repr(bad)):
                self.assertIsNone(energy_value(bad))
        self.assertEqual(energy_value(1.5), 1.5)
        self.assertEqual(energy_value(2), 2.0)
        self.assertEqual(energy_value("3.5"), 3.5)

    def test_lifetime_tracker_ignores_negative_and_non_finite_totals(self) -> None:
        tracker = MODULE.LifetimeEnergyTracker()
        tracker.update(-5.0, 1.0)
        self.assertIsNone(tracker.value)
        tracker.update(100.0, 1.0)
        tracker.update(-1.0, 0.0)
        self.assertEqual(tracker.value, 100.0)

    def test_tracking_date_falls_back_for_legacy_or_invalid_metadata(self) -> None:
        today = date(2026, 10, 25)
        for value in (None, "invalid", "2026-02-30", 123):
            with self.subTest(value=value):
                self.assertEqual(restored_tracking_date(value, today), today)

    def test_stale_register_after_missed_midnight_is_not_production(self) -> None:
        tracker = DailyEnergyTracker(
            date(2026, 10, 24), value=8.58, raw_daily=8.58, total_energy=1000.0
        )
        value = tracker.update(
            current_date=date(2026, 10, 25),
            raw_daily=5.83,
            total_energy=1000.0,
            online=True,
        )
        self.assertEqual(value, 0.0)
        value = tracker.update(
            current_date=date(2026, 10, 25),
            raw_daily=0.2,
            total_energy=1000.2,
            online=True,
        )
        self.assertAlmostEqual(value, 0.2)

    def test_first_fresh_reading_after_missed_midnight_is_kept(self) -> None:
        for initially_offline in (False, True):
            with self.subTest(initially_offline=initially_offline):
                today = date(2026, 10, 25)
                tracker = DailyEnergyTracker(
                    date(2026, 10, 24), value=3.0, raw_daily=3.0, total_energy=1000.0
                )
                if initially_offline:
                    self.assertEqual(
                        tracker.update(
                            current_date=today,
                            raw_daily=3.0,
                            total_energy=1000.0,
                            online=False,
                        ),
                        0.0,
                    )
                self.assertEqual(
                    tracker.update(
                        current_date=today,
                        raw_daily=0.25,
                        total_energy=1000.75,
                        online=True,
                    ),
                    0.25,
                )

    def test_1511_or_02b0_sunrise_reset_does_not_create_new_day(self) -> None:
        day = date(2026, 9, 8)
        tracker = DailyEnergyTracker(date(2026, 9, 7), value=1.9)
        tracker.reset_for_date(day, raw_daily=1.9, total_energy=100.0)
        self.assertEqual(
            tracker.update(current_date=day, raw_daily=1.9, total_energy=100.0, online=True),
            0.0,
        )
        self.assertEqual(
            tracker.update(current_date=day, raw_daily=0.0, total_energy=100.0, online=True),
            0.0,
        )
        self.assertAlmostEqual(
            tracker.update(current_date=day, raw_daily=0.2, total_energy=100.2, online=True),
            0.2,
        )

    def test_1097_18h_reset_is_ignored_while_total_continues(self) -> None:
        day = date(2026, 9, 8)
        tracker = DailyEnergyTracker(
            day, value=3.2, raw_daily=3.2, total_energy=1003.2
        )
        self.assertAlmostEqual(
            tracker.update(current_date=day, raw_daily=0.0, total_energy=1003.2, online=True),
            3.2,
        )
        self.assertAlmostEqual(
            tracker.update(current_date=day, raw_daily=0.25, total_energy=1003.45, online=True),
            3.45,
        )

    def test_same_day_restart_recovers_missed_total_delta(self) -> None:
        day = date(2026, 9, 8)
        tracker = DailyEnergyTracker(day)
        value = tracker.restore(
            current_date=day,
            state_value=3.2,
            state_date=day,
            restored_raw_daily=3.2,
            restored_total_energy=1003.2,
            current_raw_daily=0.25,
            current_total_energy=1003.45,
            current_online=True,
        )
        self.assertAlmostEqual(value, 3.45)

    def test_restart_after_midnight_uses_midnight_total_reference(self) -> None:
        day = date(2026, 9, 8)
        tracker = DailyEnergyTracker(day)
        value = tracker.restore(
            current_date=day,
            state_value=0.0,
            state_date=day,
            restored_raw_daily=0.40,
            restored_total_energy=1003.60,
            current_raw_daily=0.42,
            current_total_energy=1003.62,
            current_online=True,
        )
        self.assertAlmostEqual(value, 0.02)

    def test_long_cross_midnight_outage_uses_fresh_daily_best_effort(self) -> None:
        yesterday = date(2026, 9, 7)
        today = date(2026, 9, 8)
        tracker = DailyEnergyTracker(today)
        value = tracker.restore(
            current_date=today,
            state_value=3.0,
            state_date=yesterday,
            restored_raw_daily=3.0,
            restored_total_energy=1000.0,
            current_raw_daily=1.5,
            current_total_energy=1001.9,
            current_online=True,
        )
        self.assertEqual(value, 1.5)

    def test_total_reset_falls_back_to_raw_daily_delta(self) -> None:
        day = date(2026, 9, 8)
        tracker = DailyEnergyTracker(
            day, value=2.0, raw_daily=2.0, total_energy=500.0
        )
        value = tracker.update(
            current_date=day,
            raw_daily=2.1,
            total_energy=1.0,
            online=True,
        )
        self.assertAlmostEqual(value, 2.1)

    def test_repairs_gross_161_wh_kwh_contamination(self) -> None:
        self.assertAlmostEqual(
            repair_legacy_daily_state(
                190.27,
                current_total_energy=42.0,
                restored_total_energy=41.99,
            ),
            0.19027,
        )

    def test_repairs_legacy_daily_value_that_exceeds_lifetime_total(self) -> None:
        self.assertAlmostEqual(
            repair_legacy_daily_state(
                50.0,
                current_total_energy=12.0,
                restored_total_energy=11.99,
            ),
            0.05,
        )

    def test_keeps_plausible_legacy_daily_value(self) -> None:
        self.assertEqual(
            repair_legacy_daily_state(
                5.0,
                current_total_energy=120.0,
                restored_total_energy=119.9,
            ),
            5.0,
        )

    def test_tracker_metadata_marks_normalized_restore_version(self) -> None:
        tracker = DailyEnergyTracker(date(2026, 9, 12), value=1.25)
        self.assertEqual(tracker.state_attributes()["tracking_version"], 2)


class AmbiguousZeroRegressionTests(unittest.TestCase):
    """1.6.3: a lone zero or small old frame must never inflate the sums."""

    day = date(2026, 12, 8)

    def _daily(self, frames, start=(1.5, 101.5)):
        tracker = DailyEnergyTracker(
            self.day, value=start[0], raw_daily=start[0], total_energy=start[1]
        )
        return tracker, [
            tracker.update(current_date=self.day, raw_daily=r, total_energy=t, online=True)
            for r, t in frames
        ]

    def test_zero_then_small_then_replay_counts_nothing(self) -> None:
        _, values = self._daily(((0, 0), (0.03, 0.03), (1.5, 101.5), (1.6, 101.6)))
        self.assertEqual(values, [1.5, 1.5, 1.5, 1.6])

    def test_unobserved_reset_is_counted_once_confirmed(self) -> None:
        tracker, values = self._daily(((0.03, 0.03), (0.10, 0.10), (0.25, 0.25)))
        self.assertEqual(values, [1.5, 1.6, 1.75])
        self.assertNotIn("tracking_pending_reset", tracker.state_attributes())

    def test_observed_zero_reset_is_counted_without_loss(self) -> None:
        _, values = self._daily(((0, 0), (0.03, 0.03), (0.10, 0.10)))
        self.assertEqual(values, [1.5, 1.5, 1.6])

    def test_duplicate_frames_never_confirm_a_reset(self) -> None:
        _, values = self._daily(((0.03, 0.03), (0.03, 0.03), (1.5, 101.5)))
        self.assertEqual(values, [1.5, 1.5, 1.5])

    def test_decreasing_low_frames_restart_confirmation(self) -> None:
        _, values = self._daily(((0.10, 0.10), (0.05, 0.05), (0.06, 0.06)))
        self.assertEqual(values, [1.5, 1.5, 1.56])

    def test_large_old_frames_are_never_a_fresh_epoch(self) -> None:
        _, values = self._daily(((1.0, 100.0), (1.2, 100.2), (1.5, 101.5)))
        self.assertEqual(values, [1.5, 1.5, 1.5])

    def test_pending_candidate_survives_restart_and_rejects_garbage(self) -> None:
        tracker, _ = self._daily(((0.03, 0.03),))
        saved = tracker.state_attributes()
        self.assertEqual(saved["tracking_pending_reset"], [0.03, 1])
        restored = DailyEnergyTracker(self.day)
        restored.restore(
            current_date=self.day, state_value=1.5, state_date=self.day,
            restored_raw_daily=1.5, restored_total_energy=101.5,
            restored_pending_reset=saved["tracking_pending_reset"],
            current_raw_daily=None, current_total_energy=None, current_online=False,
        )
        self.assertEqual(restored.update(
            current_date=self.day, raw_daily=0.10, total_energy=0.10, online=True,
        ), 1.6)
        for bad in ([0.03, 2], [0.03, 0], [0, 2], [200.0, 1], "x", [True, 1]):
            with self.subTest(bad=bad):
                again = DailyEnergyTracker(self.day)
                again.restore(
                    current_date=self.day, state_value=1.5, state_date=self.day,
                    restored_raw_daily=1.5, restored_total_energy=101.5,
                    restored_pending_reset=bad, current_raw_daily=None,
                    current_total_energy=None, current_online=False,
                )
                self.assertNotIn("tracking_pending_reset", again.state_attributes())

    def test_lifetime_zero_small_replay_publishes_nothing(self) -> None:
        tracker = MODULE.LifetimeEnergyTracker(value=101.5)
        for total, daily in ((0.0, 0.0), (0.03, 0.03), (101.5, 1.5), (101.6, 1.6)):
            tracker.update(total, daily)
        self.assertEqual(tracker.value, 101.6)
        self.assertIsNone(tracker.pending)

    def test_lifetime_unobserved_reset_confirmed_on_second_frame(self) -> None:
        tracker = MODULE.LifetimeEnergyTracker(value=101.5)
        tracker.update(0.03, 0.03)
        self.assertEqual(tracker.value, 101.5)
        tracker.update(0.10, 0.10)
        self.assertEqual(tracker.value, 0.10)

    def test_lifetime_old_pair_with_large_total_never_resets(self) -> None:
        tracker = MODULE.LifetimeEnergyTracker(value=101.5)
        for total, daily in ((30.25, 0.25), (31.75, 0.41), (31.8, 0.5)):
            tracker.update(total, daily)
        self.assertEqual(tracker.value, 101.5)


if __name__ == "__main__":
    unittest.main()
