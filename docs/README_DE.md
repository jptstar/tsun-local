# TSUN Local

Überwache deinen Solarertrag lokal in Home Assistant. TSUN Local liest die Messwerte deines Mikrowechselrichters über dein Netzwerk.

**Home Assistant 2026.3.0+** · TSUN Local <strong>1.6.2</strong>

## Kompatibilität

| Protokoll | In Home Assistant getestet | Nur Hardwarediagnose |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2, TSOL-MS800, TSOL-MS2000, TSOL-MX450, TSOL-MX500 | TSOL-MS300, Sunology GO¹, TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4), TSOL-MX3000D | — |

Die 02B0-Register wurden ausgelesen. Der Betrieb dieser Modelle in Home Assistant muss noch bestätigt werden. ¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html) (Modellzuordnung vorläufig).

## Messwerte und Alarme

Leistung und Energie auf der AC-Seite und je PV-Eingang, aktive Alarmnamen und Verbindungsstatus. Firmware- und Netzschutzdiagnosen hängen vom Protokoll ab und sind standardmäßig deaktiviert. [Entitäten](https://jptstar.github.io/tsun-local/entities.html)

**[Mit HACS installieren](https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration)** · Starte Home Assistant neu und füge TSUN Local unter Einstellungen → Geräte & Dienste hinzu.

## Weiteres Modell testen

Deaktiviere die Integration für den getesteten Logger, starte die schreibgeschützte Diagnose unter Windows oder mit Python und aktiviere die Integration anschließend wieder. Der anonymisierte Bericht wird nur mit deiner Zustimmung übermittelt. [Wechselrichter testen](https://jptstar.github.io/tsun-local/test-your-inverter.html)

---

Unabhängiges Gemeinschaftsprojekt von Jean-Philippe TESTART und Mitwirkenden. [Projekt](https://jptstar.github.io/tsun-local/) · [Mitwirkende und Hardwaretester](https://jptstar.github.io/tsun-local/contributors.html)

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
