# TSUN Local

Suivez votre production solaire dans Home Assistant. TSUN Local lit les mesures du micro-onduleur sur votre réseau local.

**Home Assistant 2026.3.0+** · TSUN Local <strong>1.6.2</strong>

## Compatibilité

| Protocole | Testés dans Home Assistant | Diagnostic matériel uniquement |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2, TSOL-MS800, TSOL-MS2000, TSOL-MX450, TSOL-MX500 | TSOL-MS300, Sunology GO¹, TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4), TSOL-MX3000D | — |

La lecture des registres 02B0 est confirmée. Le fonctionnement dans Home Assistant reste à confirmer pour ces modèles. ¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html) (modèle probable).

## Mesures et alarmes

Consultez la puissance et l’énergie côté AC et par entrée PV, le nom des alarmes actives et l’état de la communication. Les diagnostics de firmware et de protection réseau dépendent du protocole et sont désactivés par défaut. [Liste des entités](https://jptstar.github.io/tsun-local/entities.html)

**[Installer avec HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration)** · Redémarrez Home Assistant, puis ajoutez TSUN Local dans Paramètres → Appareils et services.

## Tester un autre modèle

Désactivez l’intégration pour le logger testé, lancez le diagnostic en lecture seule sous Windows ou avec Python, puis réactivez-la. Vous pouvez transmettre le rapport anonymisé avec votre accord. [Tester mon onduleur](https://jptstar.github.io/tsun-local/test-your-inverter.html)

---

Projet communautaire indépendant de Jean-Philippe TESTART et des contributeurs. [Projet](https://jptstar.github.io/tsun-local/) · [Contributeurs et testeurs](https://jptstar.github.io/tsun-local/contributors.html)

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
