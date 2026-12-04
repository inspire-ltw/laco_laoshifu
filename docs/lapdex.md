# Lapdex skill 插件

日常安装、启用、文件任务与排障请看 [Lapdex 用户手册](usage.md)。本页面向需要使用源码安装器、重新打包或核对适配依据的维护者。

v0.3.2 将“拉可老师傅”的六类业务工作流、私有记忆工作流、本地知识库、Office 工具和模板打包为一个独立的 `laco-laoshifu` 技能目录。知识沉淀与模板对齐保留主动邀约，收到用户明确的指令或同意后执行。

适配原理、目录映射、加载器依据及维护流程见 [拉可老师傅适配 Lapdex 的设计与实施](lapdex-adaptation.md)。

<a id="plaza"></a>

## 技能广场的发布要求

按 Lapdex 自带的 `lapdex-skill-center` v1.0.0 核对广场包格式，参照 `lapdex-agent-skill-authoring` v2.0.0 整理入口说明、作者、平台、相对路径和验证步骤。Office 工作流也对照了宿主的 `docx`、`xlsx`、`powerpoint` 技能，分别说明只读检查与桌面应用处理所需的环境。

| 广场包要求 | 本项目实现 |
|---|---|
| ZIP 根目录直接包含 `SKILL.md` | 主技能和表情包各有一个根入口，主技能的内部工作流放在 `references/kd/` |
| YAML 顶层包含 `name`、`description`、`version`，`name` 等于广场标识 | 主技能为 `laco-laoshifu` v0.3.2，表情包为 `laoshifu-stickers` v0.1.0 |
| ZIP 最多 10 MiB，解压内容最多 30 MiB，最多 200 个文件 | 构建时检查三个上限，校验文件清单，排除隐藏文件、缓存与私有记忆数据 |
| 广场曾拒收 v0.3.0 归档中的 PowerShell 脚本 | 广场构建排除 Windows 脚本、可执行文件及完整包专用的 Office COM 工具和运行库。校验器逐项检查最终 ZIP |

| 本地包 | 用途 |
|---|---|
| [主技能广场包](../dist/laco-laoshifu-plaza-0.3.2.zip) | 知识库、业务工作流、Office 只读体检和模板预演 |
| [表情包广场包](../dist/laoshifu-stickers-plaza-0.1.0.zip) | 39 种文案、75 张图，74 张静态图使用原尺寸 WebP，1 张动图沿用原 GIF |
| [完整安装包](../dist/laco-laoshifu-lapdex-0.3.2.zip) | 含 Windows 一键安装入口和 Python COM 运行库，可通过桌面版 Office 套用模板、加 Logo、另存副本和导出 PDF |

每个 ZIP 都附同名 `.sha256` 文件。宿主的 `lapdex skills plaza parse` 会向广场发送完整包做服务端扫描。本版验证使用本地打包器与隔离安装目录。

## 获取与安装

手动安装包解压后的目录结构如下。

```text
laco-laoshifu/
├─ install.bat / install.ps1   Windows 一键安装入口
├─ SKILL.md
├─ bundle-manifest.json
└─ references/kd/
   ├─ AGENTS.md
   ├─ source/                    知识库、原文快照、词典、检索脚本及校验
   └─ skills/                    业务及私有记忆工作流、Office 工具、Logo、模板
```

将整个目录放入当前 Lapdex profile 的 `skills` 目录。Windows 桌面版默认使用 `%LOCALAPPDATA%\lapdex\skills`，macOS 与 Linux 默认使用 `~/.lapdex/skills/`。设置了 `LAPDEX_HOME` 时使用其下的 `skills`。手动解压广场包时，先建立与 `name` 同名的目录，直接把 ZIP 内容解压到其中。

也可以在仓库根目录用 Python 3.10+ 安装：

```powershell
python scripts/package_lapdex.py --check dist/laco-laoshifu-lapdex-0.3.2.zip
python scripts/package_lapdex.py --install dist/laco-laoshifu-lapdex-0.3.2.zip --dry-run
python scripts/package_lapdex.py --install dist/laco-laoshifu-lapdex-0.3.2.zip
```

自定义技能目录时添加 `--skills-dir "目标技能目录"`。安装器会校验归档和路径，默认只接受新目录。需要升级时先备份并核对已修改的知识，再用 `--upgrade --keep-backup` 安装。升级会替换受包清单管理的文件，保留清单外的用户文件。

安装后等待技能缓存刷新（所核对版本约 30 秒），必要时重新打开 Lapdex，查看“技能与工具”中是否出现 `laco-laoshifu` 并启用。若没有出现，先核对活动 profile、自定义技能目录、文件层级及 `SKILL.md` 是否完整，不要改写应用内置技能。

## 使用示例与运行条件

可以直接提出任务，也可以在提问中点名“拉可老师傅”或 `laco-laoshifu`：

```text
用拉可老师傅查询硼扩散有哪些简称，说明出处和适用范围。
解释 Longji OD 数据的 ZoneID，先核对本地资料，拿不准的地方说明依据。
用拉可老师傅处理这份工艺说明，统一术语并保留待确认项。
按拉普拉斯模板规范化这个文件夹中的 Word、Excel、PPT，另存副本。
```

| 能力 | 运行条件 |
|---|---|
| 直接读取知识和工作流 | Lapdex 能读取本地技能资源 |
| `kb.py` 检索、简称查询、完整性校验 | Python 3.10+，仅标准库；不调用模型 API 或外部数据库 |
| Office 轻体检 `inspect` 和任务预演 `apply --dry-run` | Windows、macOS、Linux，Python 3.10+ 标准库 |
| Office 原生规范化 | 完整安装包、Windows、Python 3.10+ 和相应的 Microsoft Office 桌面应用 |
| Excel/Word/PPT 专业内容核对 | 按对应工作流使用本地知识和用户材料；复杂版式需要视觉复核 |

不依赖 Codex 插件、Codex 缓存中的 Python 或 `.agents/skills` 联接。原始资料清单使用文件名和哈希记录出处，脚本从自身安装位置定位本包资源。知识维护写在本地安装副本中，不会自动同步或推送回本仓库。

## 从源码重新打包

```powershell
python scripts/package_lapdex.py
python scripts/package_lapdex.py --plaza
python scripts/package_stickers.py
python scripts/package_lapdex.py --check dist/laco-laoshifu-lapdex-0.3.2.zip
python scripts/package_lapdex.py --check dist/laco-laoshifu-plaza-0.3.2.zip
python scripts/package_stickers.py --check dist/laoshifu-stickers-plaza-0.1.0.zip
python -B -m unittest discover -s tests -v
python -B -m unittest discover -s source/tests -v
python -B -m unittest discover -s skills/laplace-office-standardize/scripts -p test_office.py -v
```

`--output "发布目录"` 可指定输出位置。要重新构建已有的同版本包，添加 `--force`。只有从源码生成表情包 ZIP 时需要带 `libwebp` 的 FFmpeg。安装和使用表情技能以及运行 `--check` 只需已有的包。

完整安装包使用 `integrations/lapdex/SKILL.md`，广场包使用 `integrations/lapdex/plaza/SKILL.md`。两者将知识库与工作流放在 `references/kd/`，私有记忆数据保存在系统用户目录。`bundle-manifest.json` 记录发行类型 `full` 或 `plaza`，并逐文件记录大小和 SHA-256。广场包保留 Python 的知识检索、记忆和只读 Office 入口。

完整包内置上游发布的 `comtypes-1.5.0-py3-none-any.whl`，使用前核验 SHA-256 `c648ed3b243b1eb3b7cb893a873d1b35104ca1c8922061f4b1efafeb255bacb5`。原始 MIT 许可证位于 wheel 内的 `comtypes-1.5.0.dist-info/licenses/LICENSE.txt`。Office 处理全程使用本机 Python 和桌面 Office，用户可离线运行。[comtypes 1.5.0 发布记录与文件哈希](https://pypi.org/project/comtypes/1.5.0/#files)

Windows 桌面版随包提供 `lapdex_cli/skills_plaza.py` 和 `tools/skill_manager_tool.py`，分别用于广场包读取与技能入口校验。[官方 AppInstaller](https://llm.laplace-tech.com:8087/lapdex-releases/releases/win32/stable/stable.appinstaller)

<a id="verification"></a>

## 验证范围

v0.3.0 的本地验包漏检了 `create_smoke_inputs.ps1`、`office_worker.ps1` 和 `connect-skills.ps1`，用户反馈广场服务端拒收了该 ZIP。v0.3.1 修复了这一打包问题。v0.3.2 的主技能广场包共 81 个文件，ZIP 与清单中均无 Windows 脚本、Office COM 处理程序或其运行库。Windows 版 Lapdex `2026.7976.3444.0` 的本地打包器及入口校验可以读取新版。表情包继续使用已验证的 v0.1.0。

Office 验证使用随仓库提供的 Word、Excel 和 PowerPoint 原件。广场包的 `doctor` 报告 `office_mode: read_only`，`inspect` 逐文件发现 Logo 问题，`apply --dry-run` 列出三份处理计划。真实写入命令在创建输出目录前返回能力说明。

v0.3.1 完整包通过 PowerShell 启动 Office，用户反馈执行策略为 `Restricted`、两端读取脚本字节不一致时无法实际套用模板。v0.3.2 改为 Python 直接调用 Office COM。`doctor` 显示 `office_mode` 为 `full`、`office_backend` 为 `python_com`、`com_runtime.available` 为 `true`。

从 v0.3.1 完整包升级后，在命令搜索路径中移除 PowerShell，并使用未安装 COM 扩展的 Python 运行 `apply --pdf`。Word、Excel 和 PowerPoint 按内置 0.1 草案模板生成了三份带 Logo 的副本和三份 PDF，原件 SHA-256 保持一致，副本通过只读体检。另在新目录生成了 DOTX、XLTX、POTX 和各自的 PDF，再用新模板对齐同一批样例并重复套用。

测试机上的 Windows PowerShell 执行策略为 `Restricted`。逐页查看三个单页 PDF 后，确认 Word 页眉、Excel 打印页眉、PPT 右下角均显示 Logo。Lapdex 桌面版的 `lapdex skills list` 在两个隔离 profile 中都将主技能列为已启用。本地 67 项回归测试通过，覆盖打包与安装、知识库和 Office 工具。广场服务端扫描及审核由广场另行完成。

2026-11-02 的宿主机验证结果：

- 7 项打包/安装测试、27 项知识库测试通过；通用 skill frontmatter 校验通过。
- 从上述官方版本中抽取校验器和目录遍历函数，在隔离环境核对新技能格式，并确认安装后的目录只被发现为 1 个技能。没有启动 Lapdex 后端；这是函数级兼容检查。
- ZIP 安装到含中文和空格的新目录后，从无关工作目录运行 `verify`、`index --check`、`crosswalk --check`、简称查询及工艺检索通过。16 份原始快照保持 SHA-256；34 份索引文档及 75 个简称概念校验通过。
- `OD` 仍返回带范围的多个候选，没有因适配自动合并；独立工作流试读能按 Longji 来源区分检测位置与温区。
- Office `doctor` 读到草案配置及三类完整模板；未启动 Office，未将依赖检查计作版式验证。

## 发布前隐私检查

构建后执行 `python scripts/check_privacy.py`。要检查本次三个 ZIP，可在脚本名后依次传入这三个文件路径。检查涵盖跟踪资源、ZIP 内部资源、本机路径、文档作者和外部模板关系。来源清单只记录来源标识和文件名。包内资源相对技能安装目录定位。外部输入输出的相对路径以用户明确的工作目录为基准。
