# Changelog

All notable changes to this project are documented here. The project follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.6.3] - 2026-12-08

### Fixed

- Energy counters and Recorder: a counter reset is now confirmed only after two consecutive lower, strictly increasing frames within the day total plus 0.1 kWh. An isolated zero followed by a replayed old measurement can no longer inflate totals (previously up to +101 kWh); a genuine reset without an observed zero is no longer lost. A reset is recognised one frame later. Pending state is stored in `tracking_pending_reset` and stays readable by 1.6.2.
- Validation: 10/10 Home Assistant + Recorder + SQLite update / restart / rollback scenarios (110 of 110 runs, no mismatch; v1.6.2 passes 3/10 on the same checks); 140 million synthetic counter sequences (7 million, all in the known frozen-lifetime-total category below, are expected to lag one frame). Known limitation inherited from 1.6.2: when the lifetime total stays frozen while the daily counter rises, the displayed total lags by one frame and then catches up; no permanent loss observed.

### Changed

- Behaviour notes: if the midnight callback is missed, the daily counters restart at 0.0 (not `unavailable`) so Home Assistant statistics never see a false negative step; a first reading of the day within 90% of yesterday's value now starts a new day; an implausible lifetime-total jump (more than 100 kWh) is ignored in favour of the daily register delta; `*_energy_total` sensors publish a lower value only after two confirming frames. Diagnostic distribution: `APP_VERSION` 1.5.24 so existing 1.5.23 users see the update.

- Performance: precomputed CRC-16 table (about 8x), cached struct decoders (about 5-6x), cached measurement keys and cheaper trace snapshots. Simulated CPU per full poll drops from 184-234 µs to 71-89 µs (2.2-2.9x). Output identical on 49,298,464 compared cases (corrupted and truncated frames included). Real-world gain is small in absolute terms (~0.1 ms per poll).
- Diagnostic tool 2.9.3: MX3000D / MX3000D-T / MX500 classified GEN4 / 1097; precise causes and actions for "not detected" (unresolved host, closed port 8899, no V5 answer, firmware blocking 8899); faster failure on unreachable hosts (27 s to 7 s in simulation); new 1097 observation mode (`tools/tsun_observe_1097.py`) with health score; per-unit `--label`; Tuya devices flagged `non_inverter_likely` when found by anonymous sweeps (detection only); stricter report sanitising; fixed an import error in `tools/replay_diagnostic.py`. 7 million fuzz cases: 0 exceptions, 0 personal-data leaks; 24 new tests.
- Energy safety (red-team): a replayed old frame (higher daily register, lower non-epoch lifetime total) is ignored; a lifetime rebase above the daily register is accepted only after four consecutive coherent frames; at midnight, daily references come from frames the tracker already accepted; after a missed midnight a stale daily register starts the day at 0.0. Design choice: production made while Home Assistant is stopped may be only partly credited rather than risk phantom energy in the history.
- Full test suite: 424 tests, all passing except 11 that need `_tkinter` (run in CI).

### Documentation

- Compatibility tables and the Marketplace page are aligned with community evidence: 02B0 (PLAY2, MS300, MS800, MS2000, MX450), 1097 / GEN4 (MX3000D, MX500, PLAY2) and 1511 / TITAN (3000 W, six PV; exact commercial model not specified).
- TSOL-MS600 and TSOL-MS400 are listed as not verified. Tuya LAN devices are detected for diagnostics only; no Tuya support is provided.
- Warning added: a recent GEN4 / 1097 logger firmware (…_05_02.00.00.0F, three reports from one tester) can disable local TCP port 8899.

- Correct the Marketplace-visible root README and seven localized READMEs: distinguish current v1.6.2 software from October hardware validation, update PLAY2 dual 02B0/1097 coverage, localize provisional GO/Balcony status, and remove stale rolling-diagnostic version claims.

- Present each tested microinverter on its own line in GitHub/Marketplace and localized README protocol tables, sorted by model name and natural model number; keep MX3000D validated and upgrade MX450 to user-validated 02B0 compatibility.
- Publish dedicated TSOL-MX450 / GEN3 02B0 and TSOL-MX3000D / GEN4 1097 hardware pages using the exact visual system of the existing TSOL-MS300 page.
- Update homepage compatibility cards, sitemap, Marketplace-visible GitHub README, and all seven localized README files; recognize TSOL-MS300 under verified 02B0 hardware instead of the speculative GEN4 list.
- Publish owner-confirmed MX450 / 02B0 Home Assistant validation and correct the older Wi-Fi-related communication caveat throughout the documentation.
- Add the October 2026 800 W / two-PV 02B0 diagnostic (firmware `LSW5_SSL_02B0_1.05`, 144 registers, 15/15 block reads) as protocol-only evidence because the exact commercial model was not declared.
- Thank real-device contributors on the homepage, individual device pages and contributor directory, without publishing private contact addresses.
- Distinguish protocol-level evidence from verified sustained Home Assistant operation: MX450 is user-confirmed working after a Wi-Fi connectivity issue; MX3000D is confirmed working in Home Assistant with all telemetry values available, as reported by its hardware owner; two complete GEN4 / 1097 diagnostics independently document the six PV inputs.

- Improve standalone `tsun_dump.py` report identification: require a tester name/pseudonym and inverter inventory for secure uploads, offer a numbered known-model catalogue with an `Other / unknown` fallback, and remember the tester/inverter profile locally using the same profile file as the desktop diagnostic.

## [1.6.2] - 2026-09-12

### Fixed

- Normalize restored Home Assistant energy states from their stored display unit to TSUN Local's native kWh before reusing them, preventing Wh/kWh scale corruption after an update or restart.
- Apply the same restore-unit protection to AC and PV energy entities across 1511, 02B0 and 1097.
- Repair only clearly impossible 1.6.1 daily-energy states already contaminated by the x1000 restore regression; plausible values are left untouched and normal midnight rollover remains authoritative.

### Changed

- Map MP3000 / 1511 `alarm_global_1_raw = 8192` (`0x2000`, bit 13) to the localized alarm **Low solar input** with stable code `1511-A030`. Keep the existing non-fault handling when this low-solar status is the only active bit.
- Add a protocol-aware `country_profile` diagnostic that keeps the numeric code and appends a native country/grid-profile name when known, including 1511 evidence for `2 (Deutschland)`, `6 (Polska)` and `8 (France)`.
- Reduce Home Assistant Activity noise across 1511, 02B0 and 1097 by publishing the visible `communication_last_success` timestamp at most every five minutes, hiding it and raw `*_raw` diagnostics from normal UI visibility while keeping exact last-success timing in diagnostics; existing entries are migrated once and user unhide choices are respected afterwards.

### Validation

- Add regression coverage for restored Wh/kWh energy states, clearly contaminated 1.6.1 daily states, plausible legacy values, and tracker metadata versioning.
- Run the complete unit-test suite, HACS validation and Home Assistant Hassfest on the final stable source before publication.

## [1.6.1] - 2026-09-10

### Fixed

- Reuse one TCP session across a healthy polling cycle on 1511, 02B0 and 1097 and retry one failed protocol block once on a fresh connection before declaring the cycle failed.
- Keep requests sequential through the existing per-logger FIFO and keep alarm/advanced diagnostic reads best effort so non-critical failures do not unnecessarily invalidate otherwise valid telemetry.
- Restore the latest valid AC/PV energy states across temporary communication loss and Home Assistant restarts, including startup while a logger is already offline or sleeping.
- Make Home Assistant local midnight the only displayed daily-energy boundary for 1511, 02B0 and 1097.
- Advance daily AC/PV energy primarily from monotonic total-energy deltas and ignore hardware daily-counter resets at sunrise or other times, including the PLAY2 / 1097 reset observed around 18:00.
- Persist daily tracking references so a same-day Home Assistant restart can recover missed production when the total-energy reference is available.
- Preserve one transient logger RSSI HTTP miss, then mark `logger_wifi_signal` unavailable after two consecutive five-minute misses instead of retaining a stale value indefinitely.
- Restore the real logger Wi-Fi signal immediately on the next successful metadata read and never synthesize `0%` for a failed RSSI read.

### Retained

- Keep validated 1511, 02B0 and 1097 protocol register maps, decoders, entity keys, adaptive polling and offline/failure thresholds unchanged.
- Keep all inverter access local and strictly read-only; no configuration, protection-setting or control write is added.

### Validation

- Promote the validated 1.6.1-beta.6 source to stable without functional code changes.
- Run the complete unit-test suite, HACS validation and Home Assistant Hassfest on the stable release source before publication.

## [1.6.1-beta.6] - 2026-09-09

### Fixed

- Preserve one transient logger RSSI HTTP miss, then mark `logger_wifi_signal` unavailable after two consecutive five-minute misses instead of retaining a stale value indefinitely.
- Restore the real logger Wi-Fi signal immediately on the next successful metadata read and never synthesize `0%` for a failed read.
- Apply the RSSI freshness policy in the shared logger metadata layer for 1511, 02B0 and 1097.

### Retained

- Keep beta.5 daily-energy rollover and total-delta tracking unchanged.
- Keep protocol register maps, adaptive polling, communication resilience and strictly read-only device access unchanged.

## [1.6.1-beta.5] - 2026-09-08

### Fixed

- Make Home Assistant local midnight the only daily-energy day boundary for 1511, 02B0 and 1097.
- Ignore logger/micro-inverter daily-counter resets at other times, including the PLAY2 / 1097 reset observed around 18:00.
- Prefer monotonic `*_energy_total` deltas to keep `*_energy_today` continuous; use the raw daily counter only as a fallback.
- Persist daily tracking references in Home Assistant state attributes so same-day HA restarts can recover production missed during the restart.
- Preserve the 1511 / 02B0 behavior where yesterday's daily value can remain in hardware overnight and reset only when the inverter wakes.
- Remove the 1097-specific "second lower sample means a real reset" heuristic.

### Recovery behavior

- A restart a few minutes after midnight can recover from the total-energy reference written by the midnight rollover.
- A same-day restart can recover missed energy from the monotonic total counter when beta.5 tracking metadata already exists.
- A long HA outage spanning midnight cannot always be split mathematically between the two days; beta.5 uses the first fresh hardware daily value as a best-effort fallback instead of inventing a split.

### Validation

- Add regression tests for 1511/02B0 sunrise reset, PLAY2/1097 18:00 reset, same-day HA restart, restart just after midnight and total-counter fallback.
- Keep protocol register maps, read-only access, communication resilience, adaptive polling and logger Wi-Fi corrections unchanged.

## [1.6.1-beta.4] - 2026-09-07

### Fixed

- Preserve the last valid logger Wi-Fi signal when a periodic local HTTP read temporarily fails instead of publishing a false 0%.
- Retry logger RSSI once after the first successful protocol refresh when startup metadata did not expose a signal.
- Accept logger RSSI firmware variants in strict priority order: cover_sta_rssi, sta_rssi, wifi_rssi, then wifi_signal.

### Retained

- Keep 1511, 02B0 and 1097 persistent-session communication resilience, bounded reconnect/retry, per-logger FIFO and adaptive polling unchanged.
- Keep beta.3 daily-energy restoration and local midnight rollover behavior unchanged.
- Keep all validated register coverage unchanged and remain local/read-only.

### Validation

- Run the complete unit-test suite, HACS validation and Home Assistant Hassfest before publication.

## [1.6.0] - 2026-09-04

### Added

- Add **adaptive polling**, enabled by default for entries without an explicit stored choice.
- Add chartable communication diagnostics for adaptive state, effective polling interval, consecutive successes/failures, adaptation reason and slowdown events.
- Add a per-logger FIFO request queue so one slow or unavailable logger does not block unrelated TSUN devices.

### Changed

- Use default polling limits of **20 s normal**, **30 s after an error** and **300 s offline/night**, with offline state after **3 consecutive protocol failures**.
- Keep an explicitly saved adaptive-polling choice, including an existing explicit disabled setting.
- Report logger Wi-Fi signal as **0%** when the periodic local HTTP refresh cannot obtain a current value instead of retaining a stale percentage.
- Group communication entities under full localized **Communication** labels; the four everyday entities remain enabled by default while duration, blocks, successes, reason and slowdown count remain advanced diagnostics.
- Harmonize the visible country/profile diagnostic wording across protocol families while keeping protocol-specific internal keys stable.

### Fixed

- Bound TCP writer shutdown on 02B0, 1097 and 1511 so a hanging stream close cannot stall integration cleanup.
- Keep adaptive availability based on actual protocol polling failures; logger Wi-Fi remains diagnostic only.
- Mark a micro-inverter online on the first successful protocol poll after an offline period, then recover the polling cadence progressively toward the configured normal interval.

### Validation

- Validate all eight interface languages: English, French, German, Spanish, Italian, Dutch, Polish and Simplified Chinese.
- Run the complete unit-test suite, HACS repository validation and Home Assistant Hassfest before publication.

## [1.5.4] - 2026-08-27

### Added

- Extend protocol 02B0 with inverter temperature from register `0x300C` (`raw - 40 °C`) and the inverter firmware version from `0x3008`.
- Add read-only 02B0 operating/configuration diagnostics: boot status, DSP status, work mode, output shutdown status, rated level, input coefficient and raw product compliance type.
- Decode the 02B0 input coefficient as `raw × 100 / 1024 %`.

### Changed

- Expose `product_compliance_type_raw` without assigning a country/grid-profile meaning until independent hardware correlation validates the semantic mapping.
- Refresh the entity reference, public website version/highlights and all eight README languages for 1.5.4.

### Safety

- All new 02B0 access uses Modbus function 03 and remains strictly read-only.
- Existing 02B0 PV/AC energy scaling and 32-bit total-energy decoding are unchanged.
- No inverter configuration, country/profile, protection-setting or control write is added.

## [1.5.3] - 2026-08-27

### Added

- Extend the compact clear-text alarm interface to all supported local protocol families: 1511, 02B0 and 1097, with localized functional descriptions and stable protocol-position codes.
- Add a public **Test your microinverter** page so owners of unlisted TSUN/OEM models can try automatic discovery and report hardware tests.
- Add a **Contributors & credits** page documenting concrete community contributions to TSUN Local.

### Validated

- Promote **Sunology PLAY2** to validated 02B0 hardware after an independent direct TSUN Local / Home Assistant installation automatically discovered the device and completed setup successfully.

### Changed

- Publish readable alarm names for 1511, 02B0 and 1097 while preserving raw alarm words as optional advanced diagnostics.
- Restore a TSUN-first public website around easy installation and automatic discovery while preserving **Your inverter. Your network. Your data.**
- Present compatibility by protocol family first, with real-hardware-tested microinverters listed underneath and a prominent reminder that unlisted models may already be compatible.
- Refresh the README, localized READMEs, entity references, SEO metadata and sitemap for stable 1.5.3.
- Use the same project footer across every public web page.

### Community

- Credit **TheSmartGerman** for the real-world installation that unexpectedly revealed TSUN Local detection of protocol 1097.
- Credit **Stefan Allius** for public TSUN GEN3 / 1097 protocol research and country/profile research used as a reference for country-code/profile interpretation and validation.
- Credit **dca31** for independent Sunology PLAY2 validation through the normal Home Assistant integration flow.

### Safety

- All protocol interpretation, alarm decoding and compatibility validation remain local and read-only.
- No inverter configuration, protection-setting, provisioning, country/profile write or control write is added.

## [1.5.3-beta.2] - 2026-08-26

### Validated

- Promote **Sunology PLAY2** to validated 02B0 hardware after an independent direct TSUN Local / Home Assistant installation automatically discovered the device and completed setup successfully.
- Keep the tested PLAY2 transport documented as Solarman V5 over TCP 8899 with the explicit `0x02B0` sensor-list selector.

### Communication and alarms

- Advertise Sunology PLAY2 compatibility explicitly in the README, localized documentation, public website, entity pages and search metadata.
- Clarify that the 1.5.3 alarm interface exposes **clear-text localized active alarm names** for 1511, 02B0 and 1097 while retaining stable protocol-position codes such as `02B0-A014`.
- Document that PLAY2 / 02B0 users receive the same compact Home Assistant alarm interface: **Inverter alarm**, **Active alarms**, and **Active alarm names**; raw ERR1–ERR4 words remain optional advanced diagnostics.

### Web / SEO

- Add `Sunology PLAY2`, `Sunology Play 2`, `Home Assistant`, `02B0`, `local monitoring` and related terms to public page metadata and structured data.
- Refresh the public compatibility and entity pages so they no longer present 1.5.1-era compatibility or alarm wording.

### Safety

- No new inverter write operation is introduced. PLAY2 compatibility and alarm decoding remain local and read-only.

## [1.5.3-beta.1] - 2026-08-26

### Added

- Add protocol-aware alarm catalogues for all three supported local protocols: 224 stable positions for 1511 and 64 stable positions each for 02B0 and 1097.
- Add known GEN3 / GEN3 PLUS event and fault descriptions for 02B0 and 1097 while preserving neutral wording for every unknown or reserved position.
- Expose the same compact alarm interface on 02B0 and 1097 as on 1511: **Inverter alarm**, **Active alarms**, **Active alarm names**, and disabled raw alarm words.

### Changed

- Use one public alarm-code format across all protocols: `1511-Axxx`, `02B0-Axxx`, and `1097-Axxx`.
- Always append the stable protocol-position code to the localized alarm description, for example `Grid undervoltage (02B0-A014)` or `Unidentified inverter alarm (1097-A041)`.
- Keep Home Assistant technical entity IDs and object IDs stable in English while alarm descriptions remain localized in English, French, German, Spanish, Italian, Dutch, Polish and Simplified Chinese.
- Keep complete raw alarm words available for diagnostics without creating one Home Assistant entity per alarm bit.

### Safety

- Alarm decoding remains entirely local and read-only.
- Unknown alarm positions are not assigned invented functional meanings.
- No inverter configuration, protection-setting or control write is added.

## [1.5.2] - 2026-08-25

### Added

- Add a privacy-safe three-character micro-inverter serial prefix to common communication logs and diagnostics, for example `Y47`, so multiple devices can be distinguished without exposing the complete inverter serial number.
- Cover the serial-prefix logging path at the protocol-independent coordinator level, so it applies equally to 1511, 02B0 and 1097 devices whenever the local logger exposes `webdata_sn`.

### Fixed

- Send the explicit Solarman sensor-list selector `0x02B0` in every 02B0 AP request instead of relying on the previous `0x0000` default. A Sunology PLAY2 / LSW5BLE field probe returned a valid Modbus RTU FC03 response only with the real Monitoring SN and this explicit 02B0 selector.

### Changed

- Update the PLAY2 research status: firmware `LSW5BLE_17_02B0_1.08-D1` and a valid Solarman V5 `0x1510` response carrying Modbus RTU confirm the local protocol path as 02B0. Full Home Assistant integration validation on PLAY2 remains pending.
- Keep the complete inverter serial number redacted from exported diagnostics while exposing only its short prefix when available.

### Safety

- All PLAY2/02B0 validation and integration traffic remains local and read-only.
- No inverter configuration, protection-setting, provisioning, cloud request or control write is added.

## [1.5.1] - 2026-08-19

### Added

- Publish the complete MP3000/1511 alarm interface from 1.5.0: all 224 source positions remain covered without creating 224 permanent Home Assistant entities.
- Keep 12 alarm mappings based on direct physical observations for PV input undervoltage and PV DSP faults across PV1–PV6; all other positions remain neutral until independently confirmed.
- Add a dedicated localized `active_alarm_names` sensor while keeping stable A001–A224 identifiers internal/diagnostic.
- Add ten read-only MP3000/TITAN A1/21 field-validation diagnostics plus the raw 1511 country/profile candidate.
- Add local MP3000 firmware sensors for DSP (`V1.1.72`), QCPU1 (`V1.1.54`) and QCPU2 (`V1.1.54`). FCPU remains intentionally unexposed until a local register is identified.

### Fixed

- Fix logger Wi-Fi RSSI fallback so a valid page without RSSI no longer prevents reading `/status.html`.
- Correct MP3000 `0x07EF` raw `4000` to candidate `40.00 %/Hz` (`×0.01`).
- Remove the discarded MP3000 `output_coefficient_candidate` / Power level candidate entity and clean its beta registry entry.
- Keep unknown user-facing alarm text free of internal Axxx codes while retaining those identifiers for diagnostics.

### Changed

- Keep technical entity IDs stable in English and provide display-name coverage in English, French, German, Spanish, Italian, Dutch, Polish and Simplified Chinese.
- Refresh the main README, all seven localized READMEs, technical entity reference, public website and visual entity page for the stable 1.5.1 feature set.
- Keep reactive-mode, GFCI, calibration, anti-reflux/zero-export, reduction-signal and insulation correlations in the research backlog only; they are not promoted to semantic Home Assistant entities without independent validation.
- MP3000 maximum presentation with six detected PV inputs is 108 entities: 59 enabled by default and 49 advanced/disabled by default.

### HACS / branding

- Keep HACS metadata aligned with Home Assistant 2026.3.0 or later.
- Verify local `brand/icon.png`, `brand/icon@2x.png`, `brand/logo.png`, `brand/logo@2x.png` assets and keep the website favicon synchronized with the integration icon.

### Safety

- All inverter diagnostics, alarm data and firmware reads remain local and read-only.
- No inverter configuration, protection-setting, country/profile or control write is added.

## [1.5.1-beta.4] - 2026-08-19

### Added

- Add MP3000/1511 DSP, QCPU1 and QCPU2 firmware-version diagnostics from local packed 16-bit words.
- Add the reusable `firmware_version()` decoder for TSUN packed firmware values.

### Changed

- Keep FCPU unexposed until its local 1511 source register is identified.
- Refine the research backlog after a new low-power dump: keep reactive mode, GFCI, K1/K2/K3 and anti-reflux candidates out of semantic entities; promote `0x07ED` to the leading overfrequency-reduction signal candidate; track `0x0BD2` as a dynamic insulation-measurement candidate rather than a fixed 60 MΩ setting.
- Refresh MP3000 documentation to 108 maximum entities, 59 enabled by default and 49 advanced/disabled by default.

### Safety

- All new firmware reads reuse existing local 1511 telemetry blocks and remain read-only.
- No inverter configuration or control write is added.

## [1.5.1-beta.3] - 2026-08-19

### Added

- Add a dedicated MP3000/1511 `active_alarm_names` sensor so localized active alarm text is directly visible and usable.

### Fixed

- Decode MP3000/1511 `0x07EF` raw `4000` with candidate factor `0.01`, exposing `40.00 %/Hz`.
- Keep stable `A001`–`A224` identifiers internal/diagnostic and remove them from user-facing unknown alarm text.
- Refresh web/entity counts to 105 maximum, 56 enabled by default and 49 advanced/disabled by default.
- Remove stale public references to the discarded MP3000 power-level candidate.

### Changed

- Keep technical entity IDs stable in English while display names and alarm text remain localized in all eight supported languages.
- Preserve beta1 logger RSSI/A1/21 diagnostics and beta2 localization/removal fixes.
- Keep newly observed reactive-mode, GFCI, calibration and anti-reflux correlations in the research backlog only.
- Verify HACS metadata and Home Assistant local icon/logo assets.

### Safety

- All MP3000 alarm and diagnostic access remains local and read-only.
- No inverter configuration, protection, country/profile or control write is added.

## [1.5.1-beta.2] - 2026-08-19

### Fixed

- Remove the unvalidated MP3000/1511 `output_coefficient_candidate` entity (`0x07EC`) instead of presenting it as **Power level (candidate)**.
- Use Home Assistant translation keys for the ten 1.5.1 MP3000 field-validation entity names while keeping their technical entity IDs stable in English.
- Enforce complete entity-name coverage in English, French, German, Spanish, Italian, Dutch, Polish and Simplified Chinese.
- Keep the complete 224-position MP3000 alarm catalogue localized in the same eight languages.
- Remove the discarded candidate from the entity reference and clean the obsolete beta entity from the Home Assistant entity registry on upgrade.

### Safety

- No inverter write or configuration command is added.
- Alarm and diagnostic access remains local and read-only.

## [1.5.1-beta.1] - 2026-08-19

### Added

- Expose ten additional read-only MP3000 / TITAN A1/21 field-validation diagnostics, disabled by default in Home Assistant.
- Expose the raw 1511 country/profile candidate from decimal register `2000` (`0x07D0`); the live France-configured MP3000 reports raw value `8`.
- Document `0x07D1 = 80` and `0x07D2 = 80` as the leading candidate pair for the two 40.0 s grid connection/reconnection settings using a candidate `×0.5 s` scale, without assigning their individual semantic order yet.
- Add beta-release automation for `1.5.1-beta.N` prereleases from the `beta-1097` branch.

### Fixed

- Fix **Logger Wi-Fi signal** remaining unknown when an earlier valid logger page does not contain RSSI; the parser now continues to `/status.html` and other configured status paths until `cover_sta_rssi` is found.
- Stop treating the TSUN/Talent exported country `raw_value` `1008` as the local country enumeration in validation documentation. The live 1511 dump shows that `1008` can independently occur at `0x0BCE` as the AC daily-energy counter.

### Changed

- Keep the complete 1.5.0 MP3000 alarm architecture unchanged: all 224 positions remain covered, the fourteen source words remain optional diagnostics, and no 224-entity wall is created.
- Update the README, entity reference, field-validation documentation and project website while preserving the existing 1.5.0 presentation and layout.
- Explicitly credit **Stefan Allius / `s-allius/tsun-gen3-proxy`** for the public 1097 country/profile research and country enumeration where France is code `8`.
- Keep all new 1511 semantic candidates at evidence status **LIVE DEVICE READ CONFIRMED; CONFIGURATION CHANGE VALIDATION PENDING** until independently distinguished.

### Safety

- All added MP3000 diagnostics are local and read-only.
- Logger metadata remains HTTP GET only.
- No inverter configuration, country/profile, grid-protection or control write has been added.

## [1.5.0] - 2026-08-18

### Added

- Add a complete, stable local catalogue for all 224 MP3000 alarm positions exposed by the fourteen 16-bit alarm words.
- Add localized active-alarm names and stable local codes in English, French, German, Dutch, Italian, Spanish, Polish and Simplified Chinese.
- Add an **Active alarms** sensor with the current count and compact active-alarm details.
- Add twelve hardware-validated functional mappings covering low PV input voltage and PV DSP faults for PV1 through PV6.

### Changed

- Keep the remaining 212 alarm positions fully visible with neutral local wording until their functional meaning is physically validated.
- Count the observed MP3000 `8192` position while retaining **Standby — low solar input** as the operating state when it is the only non-fault observation.
- Disable the fourteen complete raw MP3000 alarm-word sensors by default while keeping them available for advanced diagnostics.
- Refresh the README, HACS presentation, entity reference, localized documentation and project website for the 1.5.0 alarm interface.

### Safety

- Alarm decoding is entirely local and read-only.
- No inverter configuration, protection-setting or control write has been added.

## [1.4.1] - 2026-08-17

### Changed

- Rename the user-facing output coefficient to **Power level** across supported protocol families.
- Decode the confirmed 02B0 `0x202C` 1024 full-scale value as a percentage and repair legacy Home Assistant percentage metadata from the temporary raw representation.
- Decode 1511 registers 3017 and 3028 as final inverter and inverter-ambient temperature entities using the `-40 °C` offset, removing the temporary raw 3017/3028 comparison entities.
- Keep 1511 register 3018 raw because its meaning remains unconfirmed.
- Expose 1511 decimal register 2028 (`0x07EC`) as **Power level (candidate)** for field validation.
- Expose the 1097 power-level diagnostic as a field-validation candidate.
- Refresh entity documentation, translations and project pages for the new field semantics.

## [1.4.0] - 2026-08-17

### Added

- stable support for the 1511, 02B0 and 1097 protocol families;
- firmware-guided protocol identification with explicit protocol probing for compatibility testing;
- progressive / dynamic PV-input detection across supported protocol families;
- expanded read-only inverter, logger, alarm and advanced grid-protection diagnostics;
- raw TITAN diagnostic registers 3017, 3018 and 3028 for continued hardware observation;
- a clear 1511 inverter operating-state sensor separating active, standby, observed low-solar standby and fault states;
- eight Home Assistant translation sets and a protocol-oriented entity reference.

### Fixed

- expose all advanced grid-protection timing diagnostics in **seconds** for both 1511 and 02B0, using the existing `0.02` register scaling;
- align the entity reference with the seconds-based timing metadata and remove the provisional unit/scaling markers;
- correct 1511 per-PV daily-energy register offsets and use the corrected positions for PV detection;
- keep optional TITAN raw register 3018 from breaking devices or fixtures where that register is absent;
- preserve logger metadata and device discovery state across temporary communication failures;
- migrate beta-era automatic grid-timing display units from `ms` to `s` while preserving explicit user unit choices;
- stop treating the MP3000-observed `0x2000` / `8192` low-solar status bit as a fault by itself while preserving the raw alarm word;
- stop presenting the unconfirmed 02B0 `0x202C` output-coefficient encoding as a percentage.

### Changed

- advanced diagnostics remain disabled by default so normal Home Assistant device pages stay uncluttered;
- TITAN registers 3017 and 3028 remain unscaled raw decimal measurement sensors so their Home Assistant history can be charted during temperature-mapping validation; no temperature offset is applied yet;
- version 1.4 moves TSUN Local from individual known models toward protocol-family compatibility;
- the 1097 implementation continues to credit the public `s-allius/tsun-gen3-proxy` protocol research by Stefan Allius.

### Safety

- all inverter access remains read-only;
- no inverter configuration, protection-setting or control write has been added;
- no cloud or proxy is required in the local Home Assistant data path.

## [1.4.0-beta.8] - 2026-08-17

### Added

- complete read-only advanced grid-protection diagnostics for the 1511 and 02B0 protocol families;
- read-only 02B0 output coefficient diagnostic;
- 1097 diagnostics for protocol/inverter versions, inverter temperature, insulation impedance RX/RY and raw country/profile code;
- advanced diagnostic entity names in English, French, German, Dutch, Italian, Spanish, Polish and Simplified Chinese;
- a concise 1.4-ready README focused on local access and protocol-family compatibility.

### Fixed

- correct 1511 per-PV daily-energy register offsets from `base + 4` to `base + 5` for PV1 through PV6;
- use the corrected daily-energy positions when detecting populated 1511 PV inputs.

### Changed

- advanced diagnostics are categorized as diagnostic entities and disabled by default so normal installations stay uncluttered;
- the 1097 diagnostics continue to credit the public `s-allius/tsun-gen3-proxy` protocol research by Stefan Allius.

### Safety

- all newly added diagnostics are read-only;
- the 02B0 output coefficient is read but never written;
- no inverter configuration or control write has been added.

## [1.4.0-beta.7] - 2026-08-16

### Added

- firmware-guided protocol selection for logger firmware names containing `1511`, `02B0`, or `1097`;
- a manual **Force protocol probing** mode that deliberately ignores firmware hints and tries the supported adapters, plus direct `1511`, `1097`, and `02B0` choices for controlled compatibility testing;
- diagnostics showing the firmware protocol hint and whether it matches the selected adapter.

### Changed

- automatic network discovery now filters generic port-8899 devices and proposes only candidates whose local logger firmware contains a supported TSUN protocol token;
- 1511 PV inputs are added progressively from observed live or accumulated telemetry instead of assuming six inputs for every TITAN device;
- 1097 PV detection keeps the highest observed input and no longer defaults an all-zero device to six active PV inputs;
- manual setup remains available when a logger firmware is unknown or its local web page is unavailable.

### Safety

- discovery and firmware identification use read-only HTTP GET requests only;
- no inverter control or configuration write has been added.

## [1.3.3] - 2026-08-12

### Changed

- republish the HACS release metadata with the generic **TSUN Local** project name;
- align the integration manifest and all localized documentation with version 1.3.3.

## [1.3.2] - 2026-08-12

### Added

- expose the numeric **SN** used for local communication as a translated diagnostic entity alongside the alphanumeric **Micro-inverter SN**.

### Changed

- simplify the device setup documentation in every supported language while retaining the essential automatic discovery, manual fallback, VLAN, and multi-device guidance;
- use the alphanumeric micro-inverter SN as the Home Assistant device serial number while retaining the numeric SN as the stable device-registry identifier;
- keep the logger MAC address as a text diagnostic without registering it as a clickable network connection;
- fix the automatic transition to the next device search so Home Assistant does not display `Invalid flow specified` after adding a discovered micro-inverter.

## [1.3.1] - 2026-08-12

### Added

- expose the alphanumeric micro-inverter serial number from `webdata_sn` as a translated diagnostic entity, separate from the numeric Monitor SN / Logger SN.
- add read-only UDP logger discovery on port 48899, with mandatory TCP validation before a device is proposed;
- add a privacy-safe standalone UDP discovery diagnostic for hardware and routed-network testing.

### Fixed

- read the complete streamed logger status page before parsing metadata;
- use `cover_mid` as the numeric Monitor SN / Logger SN and never confuse it with the inverter serial stored in `webdata_sn`;
- try the unauthenticated status page before the factory HTTP credentials and retain automatic AP-envelope detection as a fallback;
- continue multi-device discovery only after the current config entry has been created, preventing the `already_in_progress` abort shown after adding a device.

### Changed

- network discovery automatically reuses the `/24` subnet of every configured TSUN device, including devices on routed VLANs that are not exposed as Home Assistant adapters.

## [1.3.0] - 2026-08-12

### Added

- setup now detects the Monitor SN / Logger SN automatically from the logger's local `index_cn.html` or `status.html` page;
- logger firmware version and MAC address are exposed as translated diagnostic sensors and added to Home Assistant device information;
- if the page or serial number cannot be read, the same form exposes the Monitor SN field for manual entry.

### Changed

- all README compatibility sections now focus exclusively on TSUN micro-inverters.

### Security

- the factory logger Web credentials are used only for the local detection request and are never stored;
- automatic extraction distinguishes **Device serial number** from the alphanumeric **Inverter serial number**.

## [1.2.1] - 2026-08-11

### Changed

- the connectivity binary sensor is now clearly named **Micro-inverter online** while retaining its stable technical identifier `communication_online`;
- per-device polling now has separate normal, error-retry, and offline/night intervals, defaulting to 20, 20, and 300 seconds;
- the number of consecutive communication failures before offline status is configurable from 1 to 20 and defaults to 3;

### Fixed

- adding a device from network search now automatically starts a fresh search for the next micro-inverter;
- the chained search reuses the same networks and TCP port, excludes the device being saved, and stops when no unconfigured device remains;
- each discovered micro-inverter still creates its own independent Home Assistant config entry and requires its own Monitor SN / Logger SN;
- temporary communication failures retain the latest values until the configured threshold is reached, and a successful response immediately resets the counter.

## [1.2.0] - 2026-08-11

### Added

- protocol-specific inverter alarm polling;
- TITAN/1511 raw global, secondary, and per-PV alarm diagnostics;
- GEN3/GEN3 PLUS/02B0 raw ERR1 to ERR4 diagnostics;
- a global Home Assistant inverter-alarm binary sensor;
- a translated per-device button for an immediate complete manual refresh;
- decimal value, hexadecimal value, and register address for every raw alarm entity;
- translated alarm entities in all eight supported Home Assistant languages;
- tests for alarm requests, protocol-specific entity exposure, raw decoding, and incomplete alarm blocks.
- a privacy-safe Home Assistant diagnostics download with recent protocol transactions;
- a standalone anonymized capture tool for devices that cannot complete setup;
- an offline replay tool for reproducing parser and decoder behavior without the device;
- a guided GitHub form for community compatibility reports.

### Changed

- the global alarm state becomes unavailable when the device is offline or a complete alarm block cannot be read;
- optional alarm reads no longer make the main telemetry update fail;
- compatibility documentation now identifies TSOL-MP3000 and TSOL-MX500 as validated on real hardware;
- the main README is now English, with separate French and German editions;
- compatibility tables distinguish test-ready adapters from models that still require additional register maps;
- setup documentation now reflects automatic protocol detection and no longer asks users to select a device family.
- communication warnings and exported errors no longer include raw network exception text.
- TITAN always exposes the six PV inputs defined by its validated register map, including after a night-time restart;
- polls for multiple configured devices are serialized, and repeated discovery omits devices already configured;
- newly created technical entity IDs explicitly use stable English measurement keys.

### Safety

- raw alarm values are not assigned unverified human-readable fault descriptions;
- no write or control command has been added.
- exported protocol traces exclude the IP address, Monitor SN, and AP envelope.

## [1.1.4] - 2026-08-11

### Added

- automatic local protocol detection;
- the first GEN3 / GEN3 PLUS 02B0 adapter;
- progressive PV-input detection, up to PV6 for TITAN and PV4 for GEN3 / GEN3 PLUS;
- automatic local network search with a manual subnet fallback;
- support for several independently configured micro-inverters;
- configurable normal and offline/night polling intervals;
- Home Assistant translations in English, French, German, Spanish, Italian, Dutch, Polish, and Simplified Chinese;
- privacy-safe protocol diagnostics and unit tests.

### Changed

- daily and total energy counters retain their latest value while the device is offline;
- instantaneous measurements become unavailable while offline;
- total DC power uses only the detected PV inputs;
- the local TCP port defaults to 8899 and remains editable;
- technical entity identifiers remain stable and use English names.

## [1.0.0] - 2026-08-10

### Added

- first public release of TSUN Local;
- stable `tsun_local` Home Assistant domain;
- independent local 1511 implementation for TSOL-MP3000;
- AC and PV1 to PV6 measurements;
- calculated total DC power;
- communication diagnostics and night/offline handling;
- GPL-3.0-or-later licensing and copyright attribution to Jean-Philippe TESTART (jptstar).

[1.5.3-beta.1]: https://github.com/jptstar/tsun-local/releases/tag/v1.5.3-beta.1
[1.5.2]: https://github.com/jptstar/tsun-local/releases/tag/v1.5.2
[1.5.1-beta.1]: https://github.com/jptstar/tsun-local/releases/tag/v1.5.1-beta.1
[1.5.0]: https://github.com/jptstar/tsun-local/releases/tag/v1.5.0
[1.4.1]: https://github.com/jptstar/tsun-local/releases/tag/v1.4.1
[1.4.0]: https://github.com/jptstar/tsun-local/releases/tag/v1.4.0
[1.4.0-beta.8]: https://github.com/jptstar/tsun-local/releases/tag/v1.4.0-beta.8
[1.4.0-beta.7]: https://github.com/jptstar/tsun-local/releases/tag/v1.4.0-beta.7
[1.4.0-beta.6]: https://github.com/jptstar/tsun-local/releases/tag/v1.4.0-beta.6
[1.4.0-beta.5]: https://github.com/jptstar/tsun-local/releases/tag/v1.4.0-beta.5
[1.4.0-beta.4]: https://github.com/jptstar/tsun-local/releases/tag/v1.4.0-beta.4
[1.4.0-beta.3]: https://github.com/jptstar/tsun-local/releases/tag/v1.4.0-beta.3
[1.3.3]: https://github.com/jptstar/tsun-local/releases/tag/v1.3.3
[1.3.2]: https://github.com/jptstar/tsun-local/releases/tag/v1.3.2
[1.3.1]: https://github.com/jptstar/tsun-local/releases/tag/v1.3.1
[1.3.0]: https://github.com/jptstar/tsun-local/releases/tag/v1.3.0
[1.2.1]: https://github.com/jptstar/tsun-local/releases/tag/v1.2.1
[1.2.0]: https://github.com/jptstar/tsun-local/releases/tag/v1.2.0
[1.1.4]: https://github.com/jptstar/tsun-local/releases/tag/v1.1.4
[1.0.0]: https://github.com/jptstar/tsun-local/releases/tag/v1.0.0
[1.6.1-beta.6]: https://github.com/jptstar/tsun-local/releases/tag/v1.6.1-beta.6
[1.6.1]: https://github.com/jptstar/tsun-local/releases/tag/v1.6.1
