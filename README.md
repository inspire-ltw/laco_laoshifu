<p align="center">
  <img src="docs/images/laco-laoshifu-logo-v1.png" alt="拉可老师傅 Logo：蓝色鸟师傅手持技术手册并点赞" width="320">
</p>

# 拉可老师傅

**让 AI 听懂你的行话，查资料有依据，交文件更省事。**

面向拉普拉斯光伏业务，为 **Lapdex** 配备专业知识、内部术语和工作方法。安装“拉可老师傅”技能包后，在对话里查清概念、审阅技术材料、编写报告、批量统一 Office 格式。

**[下载技能包](dist/laco-laoshifu-lapdex-0.4.1.zip) · [立即试用](#quick-start) · [老师傅表情包](#stickers) · [看真实效果](#results) · [Lapdex 用户手册](docs/usage.md)**

## 能力总览

光伏工艺与设备专题取材于 **38 份互联网公开文献**，所用公开文本合计约 **39.2 万 tokens**。知识库还从拉普拉斯招股书与公开专利资料中整理出 **709 篇境内专利文献的索引**，可按题名或编号查回出处。 [知识库资料目录](source/references/README.md) · [逐篇 token 统计](docs/overview-source-counts.tsv)

知识库参考了 `ref_docs/` 中的 **8 部专业书籍和 1 项光伏标准**。硅片制绒可查《晶体硅太阳电池制造工艺原理》第 5 章，异质结可从《硅基异质结太阳电池物理与器件》第 2 章读起。钙钛矿产业化和光伏系统运维也有对应的书目与章节。 [专业书籍与标准目录](source/references/photovoltaics/README.md)

遇到行话，可以从 **84 条专业术语**中查到解释、适用范围和出处。同一个技能包内置 **100 张表情**，覆盖 **52 组表情**，输入 `【表情包】` 就能按对话语境选图。 [术语表](source/glossary.json) · [表情索引](skills/laoshifu-stickers/references/catalog.md)

- **懂黑话**：从业务资料和工作交流中理解网上查不到的内部用语，经确认持续积累，越用越懂你的工作语言。
- **懂专业**：内置光伏知识库，结合工艺、设备与数据背景查资料、做分析，让判断与产出更贴近实际业务。
- **爱学习**：按你的明确指令保存工作约定、个人偏好与私有知识，并在适用任务中复用。
- **办杂事**：按指令批量整理 Office 文档、对齐模板和添加 Logo，另存处理结果。
- **慧表达**，内置海量拉可可表情包，智慧灵动，能按场景和语气选出贴切的一张，让工作交流更有趣。

**v0.4.1 只需安装一次。** 一个 `laco-laoshifu` 入口就能查光伏知识、调用 100 张老师傅表情和处理 Office 文档。Windows 上装有对应桌面应用时，还能套用模板、添加 Logo 并导出 PDF。[下载一体安装包](dist/laco-laoshifu-lapdex-0.4.1.zip)

[![懂黑话、懂专业、爱学习、办杂事、慧表达五项能力都围绕光伏知识库展开。互联网公开文档约 39.2 万 tokens，参考专业书籍 8 部，整理专业术语 84 条，内置拉可可表情包 100 张，索引公开专利文献 709 篇。](docs/images/laco-laoshifu-overview.webp)](docs/images/laco-laoshifu-overview.webp)

<a id="explicit-actions"></a>

## 如何使用

### 日常提问时自动使用

安装并启用主技能后，直接提问或交代任务即可。拉可老师傅会根据任务按需查阅光伏知识库、术语表和当前项目适用的已保存约定。[浏览知识库](source/README.md)

| 能力 | 会怎么帮你 | 可以这样说 |
|---|---|---|
| 查光伏知识 | 检索工艺和设备资料，说明出处与适用范围 | 「TOPCon 硼扩散时，炉管各温区有什么作用？请附出处」 |
| 理解业务简称 | 结合设备、工艺和数据来源解释简称，有歧义时列出可能含义 | 「这份管式炉工艺记录里的 PE 指什么？」 |
| 分析业务数据 | 检查字段、单位和统计口径，指出缺少的数据 | 「看看这份批次表能否比较不同炉管的方阻均匀性」 |
| 编写技术文档 | 结合资料和项目已有约定整理技术报告，标明待确认事项 | 「按本项目的写作约定，把这些现场记录整理成一页设备验收报告」 |

### 按指令执行

拉可老师傅会按任务主动邀请你确认是否沉淀知识或对齐模板。你明确提出操作，或明确接受对应邀约后，才会保存知识或套用模板。

| 功能 | 可以这样说 |
|---|---|
| 知识沉淀 | 「记住本项目报告先写结论」或「把这条已确认术语录入知识库」 |
| Office 轻体检 | 「帮我检查这批 Word、Excel、PPT 的页眉、表头和 Logo，把问题逐个列出来」 |
| 设置模板 | 「把这份 Word 样例设为本项目的『设备验收报告』模板，我确认后再存入模板库」 |
| 对齐模板 | 「把这份 Word 报告对齐到公司模板，另存副本」 |
| 表情包 | 「【表情包】谢谢老板」 |

<a id="stickers"></a>

## 🔥 最新上线拉可老师傅表情包

输入 `【表情包】`，从 100 张表情中选出最贴切的一张。单发 `【表情包】` 或 `表情包` 时按最近的对话匹配，没有可用语境时用「收到」。也可以指定文案、场景或版本。 [表情索引](skills/laoshifu-stickers/references/catalog.md)

| 输入 | 匹配结果 |
|---|---|
| `【表情包】收到反馈，马上修改` | 收到马上改 |
| `【表情包】送一朵花` | 玫瑰 |
| `【表情包】催大家吃饭` | 干饭提醒小助手 |
| `太棒了【表情包】` | 特别棒 |
| `表情包：为你骄傲` | 你是拉普的骄傲（GIF） |

[![老师傅表情包合订本，100 张表情组成的 10×10 方形矩阵](docs/images/laoshifu-stickers-grid.png)](docs/images/laoshifu-stickers-grid.png)

**v0.4.1 新增 25 张**，包括「爱岗敬业」「收到马上改」、合十、握手、送花和「心平气和」莲花版。点击查看大图。合订本中的 GIF 使用首帧。

安装并启用 `laco-laoshifu` 后即可发送 `【表情包】`。首次搜图时，Python 3.10+ 会把图片解包到本机缓存，之后直接复用。随包的 99 张静态图保留原像素尺寸，另 1 张保留 GIF 动画。[安装步骤](#quick-start) · [原始图片](skills/laoshifu-stickers/assets/)

## 知识库覆盖范围

随包索引可检索 **49 份知识库文档**，包括工艺参考、专题解读和工作流。内容覆盖硅材料与器件、TOPCon 与其他电池路线、管式设备与自动化、测试与质量、组件与叠层、并网运维和设备综合效率（OEE）。 [随包文档索引](source/catalog.json)

| 资料 | 收录规模 |
|---|---:|
| 光伏与相关设备期刊论文 | 5 篇拉普拉斯相关专题论文 |
| 会议资料 | 1 份摘要、1 份报告 |
| 专利正文专题 | 31 件公开文本，按技术问题整理权利要求与实施例 |
| 公开专利资料索引 | 索引覆盖 709 篇境内专利文献，按申请号去重，每项计一篇。另列 19 件 PCT 或境外公开文献 |
| 图书、标准与工艺参考 | 8 部图书、1 项标准、16 份工艺参考快照 |

逐项记录、正文入口与统计口径见[知识库资料目录](source/references/README.md)。按主题浏览见 [KD 知识体系树](source/knowledge/knowledge-tree.md)。

海报中的 **391,861 tokens** 按 `o200k_base` 对公开文本统一空白后逐篇计数。5 篇期刊论文的公开摘要计 1,620 tokens，2 份会议资料的指定摘要与报告文字计 3,073 tokens，31 件专利的公开摘要、说明书和权利要求计 387,168 tokens。 [逐篇计数与公开来源](docs/overview-source-counts.tsv)

<a id="quick-start"></a>

## 在 Lapdex 中开始

选择下面任一种方式安装。

### 1. 在 Lapdex 对话中从 GitHub 安装 ⭐ 最推荐

直接在 Lapdex 对话里输入：

```text
请按 https://github.com/inspire-ltw/laco_laoshifu 的 README 下载并安装当前 Lapdex 技能包。
```

![在 Lapdex 对话输入框中发起从 GitHub 安装的示意](docs/images/lapdex-install-from-github.png)

需要当前会话可访问 GitHub、下载文件并执行安装操作。当前发行 ZIP 在 `dist/` 目录中。

### 2. 用随包安装器安装

下载并解压[一体安装包](dist/laco-laoshifu-lapdex-0.4.1.zip)，在解压目录运行 `python install.py`。Windows 已关联 Python 3.10+ 时也可双击 `install.py`。安装器校验文件后，将主技能和全部资源一次安装到当前 Lapdex profile。升级时保留用户新增文件并备份原目录。

### 3. 在 Lapdex 对话中安装本地文件

把 ZIP 解压到一个空目录，在 Lapdex 中将该目录选为工作目录，然后输入：

```text
请将当前目录的拉可老师傅安装到我的 Lapdex。运行随包 install.py，并核对安装结果。
```

### 4. 手动安装

在当前 Lapdex 的 `skills` 下新建 `laco-laoshifu`，把 ZIP 内容直接解压进去。Windows 桌面版默认位于 `%LOCALAPPDATA%\lapdex\skills`。确认 `laco-laoshifu/SKILL.md` 与 `references/` 同级。升级已有安装可使用随包安装器保留备份。

### 5. 使用源码中的 Python 安装器

获取本仓库源码，在仓库根目录用 Python 3.10+ 执行：

```powershell
python scripts/package_lapdex.py --check dist/laco-laoshifu-lapdex-0.4.1.zip
python scripts/package_lapdex.py --install dist/laco-laoshifu-lapdex-0.4.1.zip --dry-run
python scripts/package_lapdex.py --install dist/laco-laoshifu-lapdex-0.4.1.zip
```

自定义技能目录时，在安装命令后添加 `--skills-dir "<目标技能目录>"`（相对路径以执行安装命令时的工作目录为基准）。安装器会校验归档，目标目录已存在时拒绝覆盖。

### 安装后启用

等待技能列表刷新，必要时重新打开 Lapdex，再按图中编号操作。

1. 点击左侧的 **“技能与工具”**。
2. 在“技能”列表中找到 **`laco-laoshifu`（拉可老师傅）**，打开该行右侧的开关。**蓝色且圆点在右侧**表示已启用。

![Lapdex 技能启用位置，编号 1 为左侧技能与工具入口，2 为技能所在行及右侧启用开关](docs/images/lapdex-enable-skill-hd.png)

[查看原生分辨率截图](docs/images/lapdex-enable-skill-hd.png)

*截图来自虚拟机中的旧版安装，技能名显示为 `lapu-laoshifu`；当前版本请查找 `laco-laoshifu`，点击位置见图中编号。*

已有同名安装时，先按[升级与备份](docs/usage.md#upgrade)处理。

在 Lapdex 对话中先试一句：“用拉可老师傅查询硼扩散有哪些简称，说明出处和适用范围。”

接着给出工作文件路径。相对路径以当前 Lapdex 工作目录为基准。下面的材料名称请替换为实际文件路径：

```text
用拉可老师傅审阅“用户选定的材料（设备说明.docx）”。
统一术语和单位，检查关键参数与结论的依据，
保留需要确认的地方，给我修订稿和修改摘要。
输出到“用户选定的材料（老师傅输出）”，保留原文件。
```

你可以先检查内容，再追加“按选定模板统一格式、加 Logo，另存副本”。日常材料留在自己的工作目录中，Lapdex 从安装目录读取知识与工具。内容编写与审阅由助手按工作流完成，Office 工具负责样式与批量处理，输出经复核后交付。

也可以从这些小任务试起：

| 你手头的工作 | 直接这样说 | 可以得到什么 |
|---|---|---|
| 看不懂资料或数据里的简称 | “用拉可老师傅解释‘用户选定的材料（字段说明.md）’里的 BK、PE、OD，结合来源判断，拿不准的列出来。” | 名称解释、适用范围、出处与待确认项 |
| 一批文档需要整理格式 | “用拉可老师傅规范化‘用户选定的材料（待处理）’，按选定模板统一格式、加 Logo，输出到‘用户选定的材料（规范化输出）’，保留原件。” | 规范化文件、逐文件处理与检查报告 |
| 数据口径需要核对 | “用拉可老师傅检查‘用户选定的材料（批次数据.csv）’的字段、单位、粒度和缺失项，列出可分析内容与待确认口径。” | 数据检查结果、分析边界与依据 |

**运行条件：**需已有 Lapdex，当前会话可读取技能与工作文件。随包资料可直接阅读。运行检索脚本需要 Python 3.10+。Office 批量处理需要完整安装包、Windows 和对应的 Microsoft Office 桌面应用。完整包已内置 COM 运行库。详细步骤见[安装与启用](docs/usage.md#install)。

<a id="results"></a>

## 先看两个使用案例

知识案例对比同一问题的两次回答，Office 案例展示按草案模板处理前后的文件。准确率与工时收益仍需通过试点衡量。 [Lapdex 验证范围](docs/usage.md#version)

### 看懂数据里的行话，避免把检测位置当成温区

**实际问题：**Longji OD 数据中的 `ZoneID` 是加热温区吗？

查阅项目资料后，助手将这个来源中的 OD 解释为方阻检测数据，并指出 `ZoneID` 对应硅片检测位置，不能直接等同于炉管加热温区。这个解释保留来源范围，后续分析可以据此核对对象关系。

![同一输入的实际回答：结合本地资料，解释 OD 含义及检测位置与温区的区别](docs/images/compare-name-disambiguation.svg)

[查看完整输入、两次回答和出处](docs/examples/agent-comparison.md#names)

### 把已有 Word 整理成统一样式，保留正文内容

**实际文件：**`technical-note.docx`。工具按草案配置统一标题、正文字体和页眉 Logo；主正文内容检查通过，输出了可编辑副本及 PDF 复核材料。

![实际 Word 处理前后：统一标题、正文与页眉，保留主正文内容](docs/images/compare-office-style.svg)

[原稿 PDF](docs/examples/office/before/technical-note.before.pdf) · [处理后 PDF](docs/examples/office/after/technical-note.review.pdf) · [处理后 Word](docs/examples/office/after/technical-note.docx)

同一批次还处理了 Excel 和 PPT，共 3 份示例文件，均有逐文件检查记录。程序检查与视觉复核分别记录，复杂版式仍需实际查看。

原始回答、示例文件及出处可在案例页查看。 [查看全部十组案例](docs/examples/README.md)

<a id="workflow"></a>

## 从材料到交付，怎样配合你工作

以整理一份设备技术说明为例，现有知识、工作流和工具可以组合成下面的处理过程：

1. **明确用途。** 结合材料确认读者、设备或工序范围、文档要求。
2. **查清依据。** 检索术语与专业资料，核对来源、单位和适用条件。
3. **编写与修订。** 沿用原有风格，给出修改摘要，保留冲突与待确认项。
4. **按指令整理格式。** 收到明确的对齐指令或用户接受邀约后，对文档副本应用选定模板、样式与 Logo。
5. **复核交付。** 核对业务内容、处理报告和实际版式，再采用输出。

涉及重要含义不明的术语时，先确认相关解释；其他独立检查可以继续。行业典型参数保留参考性质，现场配方、报警限和质量判定以适用的批准资料为准。

[查看处理流程图](docs/images/task-workflow.svg) · [查看 Office 处理与保真范围](docs/usage.md#office)

<a id="capabilities"></a>

## 哪些工作可以交给它

| 工作方向 | 当前支持 | 你可以继续查看 |
|---|---|---|
| **查知识、懂简称** | 本地知识检索、多名称查询、结合来源消歧，给出依据与适用范围 | [知识与术语入口](source/README.md) |
| **写文档、审材料** | 按业务工作流编写与修订，核对术语、单位、结论依据及待确认事项 | [文档工作流](skills/kd-document-writing/SKILL.md) |
| **看数据、核口径** | 检查字段、单位、粒度和缺失项，辅助分析与说明计算边界 | [数据分析工作流](skills/kd-data-analysis/SKILL.md) |
| **写程序、查规则** | 将已确认的业务规则转为数据契约、实现和验证条件 | [程序工作流](skills/kd-software-development/SKILL.md) |
| **批量处理 Office** | 单文件或文件夹处理、模板样式与 Logo、另存副本、逐文件检查 | [格式与保真约定](skills/laplace-office-standardize/references/format-contract.md) |
| **复用工作约定** | 经授权保存和复用本机私有记忆，按项目或数据源范围读取 | [源码用法](docs/maintenance.md#memory) · [版本范围](docs/usage.md#memory) |
| **积累团队知识** | 用户要求维护时，整理来源、版本和适用范围，更新术语与知识索引 | [知识维护工作流](skills/kd-knowledge-maintenance/SKILL.md) |

Lapdex 通过一个 `laco-laoshifu` 入口，按任务调用六类业务工作流和随包工具。数据、文档与程序任务由助手按工作流执行；Office 已有独立批量脚本。源码中的[光伏知识体系](source/knowledge/pv-knowledge-map.md)串联材料与器件、制造与设备、测试与诊断、组件产业化及系统运维，并提供[工艺冲突核查与现场确认清单](source/knowledge/gaps-and-conflicts.md)。知识库保留 16 份原始工艺参考快照及术语、数据集说明。

**使用时需要了解的范围：**

- 当前公司样式及 Word、Excel、PPT 模板是可审阅草案，正式模板可按版本替换。
- Office 工具保留原有结构；任意 Excel 布局转换、PPT 自由布局重排需要另外处理，复杂版式需复核。
- 私有记忆保存在本机用户目录，跨会话复用需要助手加载技能并能访问该目录。
- 当前已有工具与示例；真实岗位的持续使用效果、净节省工时及质量改善仍需试点验证。
- v0.4.1 从同一 ZIP 安装后，已在本机 Lapdex 验证技能发现、知识检索和表情资源。Word、Excel、PowerPoint 各生成了一份带 Logo 的副本和一份 PDF，三份原件的哈希保持一致。[验证范围](docs/lapdex.md#verification)

[了解六类工作流](docs/usage.md#version) · [浏览专业知识范围](docs/maintenance.md#knowledge)

<a id="next"></a>

## 下一步：让真实工作验证价值

建议选择一个使用团队、一类高频任务，验证从资料核对到文档交付的实际效果。重点记录业务同事能否独立使用、输出是否采用，以及达到同等交付质量所需的总人工时间。

计时包括准备、交代任务、核对、修改和失败返工；试点中的稳定处理步骤再沉淀为可复用技能。试点团队、任务和验收目标待结合实际需求确定。

<a id="navigation"></a>

## 按需要继续

| 我想了解 | 从这里进入 |
|---|---|
| 看更多真实效果、检查原始产物 | [全部案例与素材](docs/examples/README.md) |
| 安装、启用、提供文件、检查结果和排障 | [Lapdex 用户手册](docs/usage.md) |
| 找工艺、设备、测试和术语资料 | [知识库导航](source/README.md) |
| 理解源码技能、目录和维护方法 | [源码维护参考](docs/maintenance.md) |
| 查看当前发行包范围和升级方法 | [版本说明](docs/usage.md#version) · [升级与备份](docs/usage.md#upgrade) |
