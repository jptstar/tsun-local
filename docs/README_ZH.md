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
<h3 align="center">您的逆变器。您的网络。您的数据。</h3>
<p align="center"><strong>⚡ 本地 · 🔒 只读 · ☁️ 无云 · 🚫 无代理</strong></p>

<p align="center">
  <a href="https://github.com/jptstar/tsun-local/releases"><img alt="Release" src="https://img.shields.io/github/v/release/jptstar/tsun-local?color=2ea44f"></a>
  <a href="https://github.com/hacs/integration"><img alt="HACS" src="https://img.shields.io/badge/HACS-Custom-41BDF5"></a>
  <img alt="Home Assistant" src="https://img.shields.io/badge/Home%20Assistant-2026.3.0%2B-18bcf2?logo=homeassistant&logoColor=white">
  <a href="https://github.com/jptstar/tsun-local"><img alt="Stars" src="https://img.shields.io/github/stars/jptstar/tsun-local?style=flat&logo=github&label=Stars&color=f5b301"></a>
  <a href="LICENSE"><img alt="GPL-3.0-or-later" src="https://img.shields.io/badge/License-GPL--3.0--or--later-blue"></a>
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration"><img alt="通过 HACS 安装" src="https://img.shields.io/badge/%E2%AC%87%EF%B8%8F%20%E9%80%9A%E8%BF%87%20HACS%20%E5%AE%89%E8%A3%85-41BDF5?style=for-the-badge"></a>
  <a href="https://jptstar.github.io/tsun-local/"><img alt="项目网站" src="https://img.shields.io/badge/%F0%9F%8C%90%20%E9%A1%B9%E7%9B%AE%E7%BD%91%E7%AB%99-2ea44f?style=for-the-badge"></a>
</p>

在 Home Assistant 中查看您的太阳能发电情况，数据直接通过您自己的网络从微型逆变器获取。 **TSUN Local 1.6.3**

## ✅ 兼容性

| 协议 | ✅ 已在 Home Assistant 中测试 | 🧪 仅硬件诊断 |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2, TSOL-MS800, TSOL-MS2000, TSOL-MX450, TSOL-MX500 | TSOL-MS300, Sunology GO¹, TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4), TSOL-MX3000D, TSOL-MX500 | — |

已确认 02B0 寄存器。这些型号在 Home Assistant 中的运行仍有待确认。¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html)（可能的型号）。

> ⚠️ **提示：**较新的 GEN4 / 1097 采集器固件可能会关闭本地 TCP 端口 8899。请谨慎更新采集器。Tuya 设备仅用于诊断检测（不支持 Tuya）。

## 📊 您将获得

☀️ 交流侧及各 PV 输入的功率与电量 · 🚨 可读的告警名称 · 📡 通信状态。固件和电网诊断默认禁用。[实体参考](https://jptstar.github.io/tsun-local/entities.html)

## 🚀 安装

使用上方的 **通过 HACS 安装** 按钮添加 TSUN Local，重启 Home Assistant，然后进入 **设置 → 设备与服务**。

## 🔬 测试其他型号

对要测试的采集器停用该集成，运行只读的 Windows 或 Python 诊断工具，然后重新启用。经您同意，您可以分享匿名化报告。[测试您的逆变器](https://jptstar.github.io/tsun-local/test-your-inverter.html)

---

由 Jean-Philippe TESTART 及贡献者发起的独立社区项目。[项目](https://jptstar.github.io/tsun-local/) · [贡献者与硬件测试者](https://jptstar.github.io/tsun-local/contributors.html)

© 2026 Jean-Philippe TESTART · [GPL-3.0-or-later](https://github.com/jptstar/tsun-local/blob/main/LICENSE)
