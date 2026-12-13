# 使用 KiCad 引导布线

[English](README.md)

这个插件让 Codex、Claude Code 和 `dsh` 使用同一份布线指南。适用于已经完成器件摆放的 KiCad 板，也适用于从 Altium 导入的项目。助手按网络选择铜层、拐点和过孔，在铺铜前后分别检查 DRC、未连接项和分区地网。实际编辑需要可用的 KiCad 编辑器或板级 API。随包的四个 Python 工具可单独用于只读验证。

## 安装

| 工具 | 在终端运行 | 在会话中使用 |
| --- | --- | --- |
| Codex | `codex plugin marketplace add Magica-Chen/kicad-guided-routing`<br>`codex plugin add kicad-routing@kicad-guided-routing` | `$kicad-guided-routing` |
| Claude Code | `claude plugin marketplace add Magica-Chen/kicad-guided-routing`<br>`claude plugin install kicad-routing@kicad-guided-routing` | `/kicad-routing:kicad-guided-routing` |
| `dsh` | `dsh plugin --profile web add https://github.com/Magica-Chen/kicad-guided-routing/archive/refs/tags/v0.2.0.tar.gz` | 启动 `dsh web`，告诉助手“请使用 kicad-guided-routing 技能”。 |

安装后开启新会话。`dsh` 也可以通过可视化界面的 **Discover** 安装。在 Plugins 中启用 **Custom plugin indexes**，选择 **Add index source**，粘贴下方索引链接，再选择插件。安装和启动应使用同一个 profile。[dsh 插件索引](https://raw.githubusercontent.com/Magica-Chen/kicad-guided-routing/main/marketplace/dsh.json) · [安装手册](docs/installation.md)

## 试一下

仓库附有一块原创的双测试点示例板。两个焊盘属于同一个网络，布线前有 1 个未连接项，布线后为 0。从仓库根目录运行以下命令，用普通 Python 3 即可查看随包报告。

```sh
python3 plugin/skills/kicad-guided-routing/scripts/drc_summary.py --require-all examples/two-pads/placed.json
python3 plugin/skills/kicad-guided-routing/scripts/drc_summary.py --require-all examples/two-pads/routed.json
```

第一条命令退出码为 1，第二条为 0。要自己生成 DRC 报告和比较前后板文件，可按[示例教程](docs/walkthrough.md)操作。

在自己的板子上，可以给助手一段具体的任务说明。

> 请备份原始文件，在 KiCad 副本上布线，保持器件位置。禁止自动布线。本板信号线宽 0.254 mm，电源线宽 0.508 mm，最小间距 0.254 mm。铺铜前先告诉我 DRC 结果及未连接项数量，并等我确认。主板双面铺 GND，隔离接口区域留空。

线宽、电源网络及铜区范围请按自己的板子填写。另附[布线方法](plugin/skills/kicad-guided-routing/references/routing.md)、[Live KiCad、Altium 和 STEP 交付说明](plugin/skills/kicad-guided-routing/references/handoffs.md)及 [MIT 许可证](LICENSE)。

## 将 KiCad 布线结果交回 Altium

> 请将已布线的 KiCad 板导出为新的可编辑 `.PcbDoc` 文件。尽量沿用原 Altium 板的器件和库关联。核对焊盘倒角、过孔盖油、阻焊开窗、禁布区和实际铺铜，报告文件中保存的设计规则，以及重新铺铜前后的 DRC 结果。

[导出指南](plugin/skills/kicad-guided-routing/references/altium-export.md)介绍如何在原 Altium 板副本上更新布线、从 KiCad 项目生成新板，或使用 Altium 导入向导。插件提供操作指南和只读检查工具。生成新文件需要兼容的写入程序或 Altium Designer。核对已有文件无需安装 pcbferry 或 Fenolite。

- [原生记录检查](plugin/skills/kicad-guided-routing/references/altium-binary-format.md)使用 Python 和 `olefile` 读取支持的 V6 格式记录，检查网络类、线宽和间距规则、铜区归属及过孔盖油标志。
- [独立验证](plugin/skills/kicad-guided-routing/references/conversion-verification.md)使用 KiCad 10 的 `pcbnew` 模块比较原板与回读板，覆盖焊盘、阻焊、走线、封装内禁布区和实际铺铜。回读结果与 Altium Designer 原生 DRC 分开报告。[命令示例](docs/walkthrough.md#check-an-altium-return)
