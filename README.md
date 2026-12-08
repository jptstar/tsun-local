# TSUN Local

Monitor your solar production locally in Home Assistant. TSUN Local reads your microinverter over your network.

**Home Assistant 2026.3.0+** · TSUN Local <strong>1.6.2</strong>

## Compatibility

| Protocol | Tested in Home Assistant | Hardware diagnostics only |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2, TSOL-MS800, TSOL-MS2000, TSOL-MX450, TSOL-MX500 | TSOL-MS300, Sunology GO¹, TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4), TSOL-MX3000D | — |

02B0 registers confirmed. Home Assistant operation still needs confirmation for these models. ¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html) (probable model).

## Measurements and alarms

See AC and per-input PV power and energy, active alarm names and communication status. Firmware and grid diagnostics vary by protocol and are disabled by default. [Entity reference](https://jptstar.github.io/tsun-local/entities.html)

**[Install with HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration)** · Restart Home Assistant, then add TSUN Local under Settings → Devices & services.

## Test another model

Disable the integration for the logger under test, run the read-only Windows or Python diagnostic, then re-enable it. You can share an anonymized report with your consent. [Test your inverter](https://jptstar.github.io/tsun-local/test-your-inverter.html)

---

Independent community project by Jean-Philippe TESTART and contributors. [Project](https://jptstar.github.io/tsun-local/) · [Contributors and hardware testers](https://jptstar.github.io/tsun-local/contributors.html)

© 2026 Jean-Philippe TESTART · [GPL-3.0-or-later](https://github.com/jptstar/tsun-local/blob/main/LICENSE)

<p align="center">
  <a href="https://github.com/jptstar/tsun-local/blob/main/README.md">English</a> ·
  <a href="https://github.com/jptstar/tsun-local/blob/main/docs/README_FR.md">Français</a> ·
  <a href="https://github.com/jptstar/tsun-local/blob/main/docs/README_DE.md">Deutsch</a> ·
  <a href="https://github.com/jptstar/tsun-local/blob/main/docs/README_NL.md">Nederlands</a> ·
  <a href="https://github.com/jptstar/tsun-local/blob/main/docs/README_IT.md">Italiano</a> ·
  <a href="https://github.com/jptstar/tsun-local/blob/main/docs/README_ES.md">Español</a> ·
  <a href="https://github.com/jptstar/tsun-local/blob/main/docs/README_PL.md">Polski</a> ·
  <a href="https://github.com/jptstar/tsun-local/blob/main/docs/README_ZH.md">简体中文</a>
</p>
