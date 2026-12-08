# TSUN Local

在 Home Assistant 中查看太阳能发电数据。TSUN Local 通过局域网读取微型逆变器的测量值。

**Home Assistant 2026.3.0+** · TSUN Local <strong>1.6.2</strong>

## 兼容性

| 协议 | 已在 Home Assistant 中测试 | 仅完成硬件诊断 |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2, TSOL-MS800, TSOL-MS2000, TSOL-MX450, TSOL-MX500 | TSOL-MS300, Sunology GO¹, TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4), TSOL-MX3000D | — |

已确认可读取 02B0 寄存器。这些型号在 Home Assistant 中的运行情况仍待验证。 ¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html) (推测型号).

## 测量与告警

查看交流侧和各光伏输入的功率与电量、当前告警名称及通信状态。固件和电网保护诊断因协议而异，默认关闭。 [实体列表](https://jptstar.github.io/tsun-local/entities.html)

**[通过 HACS 安装](https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration)** · 重启 Home Assistant，然后在「设置 → 设备与服务」中添加 TSUN Local。

## 测试其他型号

先停用待测记录器的集成，在 Windows 上或使用 Python 运行只读诊断，完成后重新启用集成。你可以选择是否提交匿名报告。 [测试我的逆变器](https://jptstar.github.io/tsun-local/test-your-inverter.html)

---

由 Jean-Philippe TESTART 与贡献者共同维护的独立社区项目。 [项目主页](https://jptstar.github.io/tsun-local/) · [贡献者与硬件测试人员](https://jptstar.github.io/tsun-local/contributors.html)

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
