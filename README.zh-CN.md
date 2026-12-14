<p align="center">
  <a href="https://www.npmjs.com/package/@gauss_world/dsh-plugin-kicad-guided-routing"><img src="https://img.shields.io/npm/v/@gauss_world/dsh-plugin-kicad-guided-routing?logo=npm" height="20" alt="npm 最新版本"></a>
  <!-- npm 提供月下载量数据后启用：
  <a href="https://www.npmjs.com/package/@gauss_world/dsh-plugin-kicad-guided-routing"><img src="https://img.shields.io/npm/dm/@gauss_world/dsh-plugin-kicad-guided-routing" height="20" alt="npm 月下载量"></a>
  -->
  <a href="https://github.com/Magica-Chen/kicad-guided-routing/stargazers"><img src="https://img.shields.io/github/stars/Magica-Chen/kicad-guided-routing?style=flat&amp;logo=github" height="20" alt="GitHub 星标数"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/Magica-Chen/kicad-guided-routing" height="20" alt="项目许可证"></a>
  <a href="docs/installation.md"><img src="docs/images/kicad.png" height="20" alt="已在 KiCad 10.0.8 测试"></a>
  <a href="docs/walkthrough.md"><img src="docs/images/python.png" height="20" alt="Python 3"></a>
  <a href="#学术引用"><img src="docs/images/preprint.png" height="20" alt="预印本即将发布"></a>
</p>

![KiCad Guided Routing：通过过孔连接的顶层与底层铜箔](docs/images/cover.webp)

<p align="center">
  <a href="README.md">English</a> · <strong>简体中文</strong> &nbsp; | &nbsp;
  <a href="#快速开始">快速开始</a> · <a href="#安装">安装</a> · <a href="#研究方法">研究方法</a> · <a href="#复现实验">复现实验</a> · <a href="#面板案例">面板案例</a> · <a href="#学术引用">学术引用</a> · <a href="docs/development.md">开发指南</a>
</p>

# KiCad 引导式布线

把已完成器件布局的电路板和布线规则交给 **Codex、Claude Code 或 DeepSeek Harness**。助手逐段指定走线和过孔，你可以分别核查两件事：**落盘的走线是否与计划一致？这块板是否符合设计规则？** 支持原生 KiCad 项目和从 Altium 导入的板。

## 快速开始

使用 **DeepSeek Harness** 时，在 `web` 配置中安装[本项目的 npm 包](https://www.npmjs.com/package/@gauss_world/dsh-plugin-kicad-guided-routing)。如果已经安装 `@magica-chen` 旧包，请先[按指南迁移](docs/installation.md#migrate-from-the-old-package)，避免重复注册同一技能。

```sh
dsh plugin --profile web add @gauss_world/dsh-plugin-kicad-guided-routing
```

重启同一配置的 DSH，在电路板所在目录开启新会话，先试一次只读检查：

> 请使用 `kicad-guided-routing` 检查这块板，列出铜层和未连接的网络。不要修改任何文件。

[Codex 安装](#codex) · [Claude Code 安装](#claude-code) · [通过 Discover 安装](docs/installation.md#install-in-the-web-interface) · [环境要求](docs/installation.md)

## 研究方法

**拐点移错了，DRC 也可能通过。** KiCad 知道两条线至少要隔多远，却不知道助手原本要求在哪个坐标转弯。保留写入前的计划，才能在写入后检查这个差别。

![助手指定路径，写入器生成副本，回读后核对计划，再运行 KiCad DRC。几何不符时停查，规则报错时从同一基线修订。](docs/images/method-zh.webp)

- **几何核对**：重新打开保存的板，检查板上的走线和过孔是否恰好等于原板已有的内容加上[显式计划](plugin/skills/kicad-guided-routing/references/explicit-plans.md)。即使铜箔外观不变，把一条直线拆成两段也能查出来。
- **设计规则检查（DRC）**：用 KiCad 原生工具检查保存的板。如果几何一致但规则报错，就把冲突对象和诊断交回助手。保留失败记录，从同一块基线板重新写入修订稿。

在禁止自动布线的模式下，助手必须先确定完整路径。写入器只向**新文件**添加指定的顶层或底层线段和通孔过孔，不寻路、不推线、不自行绕障。两项检查都不能证明路径由谁设计，技能本身也不是运行时沙箱。

## 复现实验

在这块 38 × 28 mm 的双层示例板上，`DATA` 靠近电源线 `PWR`。初稿的每段走线都与计划一致，但 KiCad 报出 **3 个间距错误**：中间的水平段以及两端的斜线都离电源线太近。设计要求的最小间距是 **0.254 mm**。

![同一比例下，初稿 A 的间距为 0.219 mm，参考修订 R 为 0.419 mm，论文模型修订 T 为 0.319 mm。只有初稿报错。](docs/images/crossing.webp)

**A 和 R** 是[仓库自带的两份固定计划](examples/crossing/README.md)。参考修订只移动了两个拐点。修订后的板通过了 DRC，但如果拿初稿去核对，就会发现走线不一致。**T** 来自论文中另一次独立实验：只允许模型修改同样的两个拐点，记录它一次回答的结果。下方命令不生成 T。这个实验检验的是计划能否被准确执行，不衡量通用布线能力。

在能导入 KiCad 10 `pcbnew` 且可调用 `kicad-cli` 的终端中运行，输出目录须尚不存在：

```sh
git clone https://github.com/Magica-Chen/kicad-guided-routing.git
cd kicad-guided-routing
python3 -B examples/crossing/replay.py crossing-run
```

查看 `crossing-run/summary.json`。从基线、初稿到参考修订，未连接项应为 **5 → 0 → 0**，规则错误应为 **0 → 3 → 0**。回放不调用模型或布线引擎。还没安装 KiCad？只用 Python 3 也能[查看双测试点示例报告](docs/walkthrough.md)。

## 面板案例

这块按键显示面板从 Altium 导入，布线前后 **436 个封装**的位置、面别和旋转角度保持不变。左图从铺铜前保存的板文件绘制，右图是 KiCad 装配渲染，部分器件使用近似模型。

![按键显示面板：左侧为铺铜前的 3,233 段走线和 635 个过孔，右侧为装有按键和数码管的顶视图。](docs/images/panel.webp)

| KiCad 10.0.8 检查阶段 | 规则错误 | 未连接项 | 警告 |
| --- | ---: | ---: | ---: |
| 原板导入 | 52 | 499 | 486 |
| 完成布线，尚未铺铜 | 0 | 0 | 397 |
| 铺铜、保存并重新打开 | 0 | 0 | 397 |

项目还修正了部分焊盘和孔位，不能把全部变化归因于布线。剩余警告涉及丝印、文字和封装库引用。该项目未做原理图一致性检查，结果不代表生产验收或通用性能。仓库不附面板设计源文件。

## 安装

选择一种使用环境，安装后开启新会话。依赖、升级和常见问题见[安装手册](docs/installation.md)。

### Codex

```sh
codex plugin marketplace add Magica-Chen/kicad-guided-routing
codex plugin add kicad-routing@kicad-guided-routing
```

在电路板所在目录的会话中输入 `$kicad-guided-routing`。

### Claude Code

```sh
claude plugin marketplace add Magica-Chen/kicad-guided-routing
claude plugin install kicad-routing@kicad-guided-routing
```

在会话中输入 `/kicad-routing:kicad-guided-routing`。

### DeepSeek Harness

按[快速开始](#快速开始)中的命令安装 npm 包，或[通过 Discover 安装](docs/installation.md#install-in-the-web-interface)。如需从本地源码安装、使用 `headless` 配置或更新插件，请参阅[终端安装指南](docs/installation.md#install-in-a-terminal)。

## 在自己的板上使用

下面是一条示例指令。请把线宽、网络名和铺铜区域换成你的实际要求：

> 先备份原板，在 KiCad 副本上布线。保持器件位置，禁止自动布线。信号线宽 0.254 mm，电源线宽 0.508 mm，最小间距 0.254 mm。保存显式计划并回读核对。铺铜前报告错误、警告和未连接项，等我确认。确认后在主板双面铺 GND，隔离接口区留空，保存并重新运行 DRC。

如需交回可编辑的 Altium 板，另需兼容的写入程序或 Altium Designer。插件提供[导出指南](plugin/skills/kicad-guided-routing/references/altium-export.md)和[只读核查工具](plugin/skills/kicad-guided-routing/references/conversion-verification.md)。KiCad 回读不能替代 Altium 原生验证。

[导入与布线](plugin/skills/kicad-guided-routing/references/routing.md) · [实时编辑与 STEP](plugin/skills/kicad-guided-routing/references/handoffs.md) · [Altium 核查示例](docs/walkthrough.md#check-an-altium-return) · [开发指南](docs/development.md)

## 学术引用

如果在研究中使用本软件，请引用 [KiCad Guided Routing 仓库](https://github.com/Magica-Chen/kicad-guided-routing)，并注明实际使用的版本标签或提交哈希。例如，[首个 npm 版本](https://github.com/Magica-Chen/kicad-guided-routing/tree/npm-v0.3.0)对应的标签是 `npm-v0.3.0`。

**预印本即将发布：** *LLM-Directed Explicit Geometry Routing with Closed-Loop DRC Feedback*。预印本公开后，我们会在这里补充论文链接和 BibTeX 引用条目。

## 致谢与许可

规划与反馈思路借鉴了 [PCBWorld](https://github.com/LGAI-Research/PCBWorld) 和 [PCBRouteAgent](https://github.com/chip-ai-agent/PCBRouteAgent)。项目采用 [MIT 许可证](LICENSE)。
