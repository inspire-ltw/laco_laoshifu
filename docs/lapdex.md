# Lapdex skill 插件

日常安装、启用、文件任务与排障请看 [Lapdex 用户手册](usage.md)。本页面向需要使用源码安装器、重新打包或核对适配依据的维护者。

v0.4.1 用一个 ZIP 发布 KD 知识库、六类业务工作流、私有记忆、100 张表情和 Office 工具。Lapdex 只需发现 `laco-laoshifu` 一个入口。知识沉淀与模板对齐保留主动邀约，收到用户明确指令或同意后执行。

适配原理、目录映射、加载器依据及维护流程见 [拉可老师傅适配 Lapdex 的设计与实施](lapdex-adaptation.md)。

<a id="plaza"></a>

## 技能广场的发布要求

按 Lapdex 自带的 `lapdex-skill-center` v1.0.0 核对广场包格式，参照 `lapdex-agent-skill-authoring` v2.0.0 整理入口说明、作者、平台、相对路径和验证步骤。Office 工作流也对照了宿主的 `docx`、`xlsx`、`powerpoint` 技能，分别说明只读检查与桌面应用处理所需的环境。

| 广场包要求 | 本项目实现 |
|---|---|
| ZIP 根目录直接包含 `SKILL.md` | 一体包自带一个根入口，所有内部工作流放在 `references/kd/` |
| YAML 顶层包含 `name`、`description`、`version`，`name` 等于广场标识 | `laco-laoshifu` v0.4.1 的描述包含业务知识、Office 和 `【表情包】` 触发词 |
| ZIP 最多 10 MiB，解压最多 30 MiB，最多 200 个文件 | 构建时逐项检查，并验证文件清单、图片索引和原文快照 |
| 根目录可直接加载技能 | 知识、模板、Office COM 客户端源码和 100 张可独立显示的表情均在 `references/kd/` 中。安装器在根目录 |

GitHub Release 仅附[一体安装包](../dist/laco-laoshifu-lapdex-0.4.1.zip)，整包 SHA-256 写在发布说明里。宿主的 `lapdex skills plaza parse` 会向广场发送完整包，本版本采用本地打包器和隔离安装目录验证。

## 获取与安装

ZIP 根目录与解压后的技能目录结构一致。

```text
SKILL.md
install.py
bundle-manifest.json
references/kd/
├─ AGENTS.md
├─ source/                         知识库、原文快照、术语与检索工具
└─ skills/
   ├─ laoshifu-stickers/           表情索引、图片资源文件与首次解包工具
   ├─ laplace-office-standardize/  Office 工具、Logo、模板、COM 客户端源码及许可证
   └─ …                            其余业务工作流与私有记忆工具
```

在解压目录运行 `python install.py` 可离线安装到当前 profile。已有同名技能时，安装器校验新包、保留用户新增文件，并将旧目录完整备份到技能目录中的隐藏备份文件夹。手动安装时，在当前 profile 的 `skills` 下新建 `laco-laoshifu`，把 ZIP 内容解压到其中。Windows 默认技能目录为 `%LOCALAPPDATA%\lapdex\skills`，设置了 `LAPDEX_HOME` 时使用其下的 `skills`。

维护者也可从仓库安装 ZIP。

```powershell
python scripts/package_lapdex.py --check dist/laco-laoshifu-lapdex-0.4.1.zip
python scripts/package_lapdex.py --install dist/laco-laoshifu-lapdex-0.4.1.zip --dry-run
python scripts/package_lapdex.py --install dist/laco-laoshifu-lapdex-0.4.1.zip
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
python scripts/package_lapdex.py --check dist/laco-laoshifu-lapdex-0.4.1.zip
python -B -m unittest discover -s tests -v
python -B -m unittest discover -s source/tests -v
python -B -m unittest discover -s skills/laplace-office-standardize/scripts -p test_office.py -v
```

构建机需要 Python 3.10+ 和带 `libwebp` 的 FFmpeg，用于从源码的 99 张 PNG 生成同尺寸 WebP。GIF 逐字节保留。99 张 WebP 和原 GIF 集中存放在一个 stickers.bin 中。首次调用时按内容摘要解包到本机用户目录，后续仅核验所选文件。`--output` 指定 ZIP 输出目录，`--force` 重建已有文件。构建命令输出整包 SHA-256。`bundle-manifest.json` 记录源码提交、发行类型 `unified` 和逐文件的大小与 SHA-256。

Office 客户端来自 `comtypes` 1.5.0 官方 wheel，构建时核验其 SHA-256 `c648ed3b243b1eb3b7cb893a873d1b35104ca1c8922061f4b1efafeb255bacb5`。客户端所需的 Python 源码和原始 MIT 许可证以普通文件放在 Office 技能的 `vendor/` 下。运行时核验源码摘要，直接调用本机桌面 Office。[上游发布记录和哈希](https://pypi.org/project/comtypes/1.5.0/#files)

Windows 桌面版随包提供 `lapdex_cli/skills_plaza.py` 和 `tools/skill_manager_tool.py`，分别用于广场包读取与技能入口校验。[官方 AppInstaller](https://llm.laplace-tech.com:8087/lapdex-releases/releases/win32/stable/stable.appinstaller)

<a id="verification"></a>

## 验证范围

v0.4.1 使用同一个 ZIP 验证了以下操作。广场格式验证均在本地完成。

- Windows 版 Lapdex `2026.7976.3444.0` 的本地广场打包器可读取根入口。将该包安装到隔离 profile 后，`lapdex skills list` 将 `laco-laoshifu` 列为已启用。主入口可直接读取表情索引和 Office 工作流。
- 安装后的知识库通过 `verify`。表情索引的 52 组表情对应 100 张图，静态图保留原尺寸，动图与原 GIF 的 SHA-256 一致。
- 在 Windows 桌面 Office 上，用同一安装目录的 `apply --pdf` 处理三种格式。Word、Excel、PowerPoint 各生成一份带 Logo 的副本和一份 PDF，原件哈希保持一致。旧版完整包和只读广场包均可升级，用户新增文件及原目录备份已验证。

### 早期版本验证记录

2026-11-02 的宿主机验证结果：

- 7 项打包/安装测试、27 项知识库测试通过；通用 skill frontmatter 校验通过。
- 从上述官方版本中抽取校验器和目录遍历函数，在隔离环境核对新技能格式，并确认安装后的目录只被发现为 1 个技能。没有启动 Lapdex 后端；这是函数级兼容检查。
- ZIP 安装到含中文和空格的新目录后，从无关工作目录运行 `verify`、`index --check`、`crosswalk --check`、简称查询及工艺检索通过。16 份原始快照保持 SHA-256；34 份索引文档及 75 个简称概念校验通过。
- `OD` 仍返回带范围的多个候选，没有因适配自动合并；独立工作流试读能按 Longji 来源区分检测位置与温区。
- Office `doctor` 读到草案配置及三类完整模板；未启动 Office，未将依赖检查计作版式验证。

## 发布前隐私检查

构建后执行 `python scripts/check_privacy.py`。检查当前发布包时传入 `dist/laco-laoshifu-lapdex-0.4.1.zip`。检查涵盖跟踪资源、ZIP 内部资源、本机路径、文档作者和外部模板关系。

来源清单只记录来源标识和文件名。包内资源相对技能安装目录定位。外部输入输出的相对路径以用户明确的工作目录为基准。
