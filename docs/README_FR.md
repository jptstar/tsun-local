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

<p align="center">
  <img src="https://raw.githubusercontent.com/jptstar/tsun-local/main/custom_components/tsun_local/brand/icon%402x.png" width="140" alt="TSUN Local">
</p>

<h1 align="center">TSUN Local</h1>
<h3 align="center">Votre onduleur. Votre réseau. Vos données.</h3>
<p align="center"><strong>⚡ Local · 🔒 Lecture seule · ☁️ Sans cloud · 🚫 Sans proxy</strong></p>

<p align="center">
  <a href="https://github.com/jptstar/tsun-local/releases"><img alt="Release" src="https://img.shields.io/github/v/release/jptstar/tsun-local?color=2ea44f"></a>
  <a href="https://github.com/hacs/integration"><img alt="HACS" src="https://img.shields.io/badge/HACS-Custom-41BDF5"></a>
  <img alt="Home Assistant" src="https://img.shields.io/badge/Home%20Assistant-2026.3.0%2B-18bcf2?logo=homeassistant&logoColor=white">
  <a href="https://github.com/jptstar/tsun-local"><img alt="Stars" src="https://img.shields.io/github/stars/jptstar/tsun-local?style=flat&logo=github&label=Stars&color=f5b301"></a>
  <a href="LICENSE"><img alt="GPL-3.0-or-later" src="https://img.shields.io/badge/License-GPL--3.0--or--later-blue"></a>
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration"><img alt="Installer avec HACS" src="https://img.shields.io/badge/%E2%AC%87%EF%B8%8F%20Installer%20avec%20HACS-41BDF5?style=for-the-badge"></a>
  <a href="https://jptstar.github.io/tsun-local/"><img alt="Site du projet" src="https://img.shields.io/badge/%F0%9F%8C%90%20Site%20du%20projet-2ea44f?style=for-the-badge"></a>
</p>

Suivez votre production solaire dans Home Assistant, directement depuis votre micro-onduleur, sur votre propre réseau. **TSUN Local 1.6.3**

## ✅ Compatibilité

| Protocole | ✅ Testés dans Home Assistant | 🧪 Diagnostic matériel uniquement |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2, TSOL-MS800, TSOL-MS2000, TSOL-MX450, TSOL-MX500 | TSOL-MS300, Sunology GO¹, TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4), TSOL-MX3000D, TSOL-MX500 | — |

Lecture des registres 02B0 confirmée. Le fonctionnement dans Home Assistant reste à confirmer pour ces modèles. ¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html) (modèle probable).

> ⚠️ **Attention :** un firmware récent du logger GEN4 / 1097 peut fermer le port TCP local 8899. Mettez à jour votre logger avec prudence. Les appareils Tuya sont détectés pour le diagnostic uniquement (Tuya n’est pas pris en charge).

## 📊 Ce que vous obtenez

☀️ Puissance et énergie AC et par entrée PV · 🚨 noms d’alarmes lisibles · 📡 état de la communication. Les diagnostics firmware et réseau sont désactivés par défaut. [Liste des entités](https://jptstar.github.io/tsun-local/entities.html)

## 🚀 Installation

Ajoutez TSUN Local avec le bouton **Installer avec HACS** ci-dessus, redémarrez Home Assistant, puis allez dans **Paramètres → Appareils et services**.

## 🔬 Tester un autre modèle

Désactivez l’intégration du logger testé, lancez le diagnostic en lecture seule sous Windows ou avec Python, puis réactivez-la. Vous pouvez partager un rapport anonymisé avec votre accord. [Tester mon onduleur](https://jptstar.github.io/tsun-local/test-your-inverter.html)

---

Projet communautaire indépendant de Jean-Philippe TESTART et des contributeurs. [Projet](https://jptstar.github.io/tsun-local/) · [Contributeurs et testeurs de matériel](https://jptstar.github.io/tsun-local/contributors.html)

© 2026 Jean-Philippe TESTART · [GPL-3.0-or-later](https://github.com/jptstar/tsun-local/blob/main/LICENSE)
