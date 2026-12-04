---
name: laplace-office-standardize
description: 体检 Word、Excel 和 PPT 版式并预演对齐，完整安装包可套用模板和添加 Logo.
platforms: [linux, macos, windows]
---

# 拉普拉斯 Office 文档规范化

使用本目录的 `scripts/office.py` 检查文档并预演对齐任务。广场包提供这两项能力。完整安装包还可用 Windows 桌面 Office 处理副本、嵌入 Logo，交付规范化文件和报告。

## 触发时机与轻体检

- 文档交付时，用户尚未选择可主动询问是否对齐到公司模板或做轻体检。用户明确要求对齐，或明确接受对齐邀约后，才执行 `apply`。选择轻体检时运行只读的 `inspect`，交付逐文件发现。分页、溢出与遮挡需要查看实际版式。
- 新文档不属于当前[模板库](assets/company-profile.json)时，可主动询问是否加入。收到明确登记指令或用户明确接受登记邀约后，在完整安装包中登记。
  1. 根据文件内容自动拟定**模板名称**（如“客户技术方案 Word 模板”）与**适用范围**（适用文档类型、受众、典型章节/表格特征）；
  2. 展示给用户确认后，再复制为新配置版本并登记模板路径、来源与 `approval_status=draft`，不覆盖已有模板。

## 模板与输入约定

- 默认配置：[company-profile.json](assets/company-profile.json)（`approval_status=draft` 为可审阅草案，不称作已批准标准）。
- 默认另存副本，脚本拒绝覆盖输入和已有输出。`.doc/.xls/.ppt` 旧格式需先转为现代格式；加密、受保护、含宏或数字签名文件单独处理，不静默移除保护或宏。

## 执行

用 Lapdex 的 `terminal`，以本文件所在的实际技能目录为工作目录。先从用户的工作目录解析输入和输出的绝对路径。Python 3.10+ 标准库支持依赖检查、只读体检和预演。完整安装包自带 Python COM 运行库。实际套用模板、加 Logo 和导出 PDF 时，Python 直接调用对应文件类型的 Windows 桌面版 Microsoft Office。

```powershell
python scripts/office.py doctor
python scripts/office.py inspect "<输入文件或目录的绝对路径>" --recursive
python scripts/office.py apply "<输入目录的绝对路径>" --output "<新输出目录的绝对路径>" --recursive --dry-run
```

根据 `doctor` 的 `office_mode` 判断安装能力。`read_only` 表示当前安装支持体检、预演，实际对齐需使用完整安装包。`full` 表示安装包含原生处理工具。用户明确要求或接受邀约且运行条件就绪后，完整安装包可执行下面的命令。

```powershell
python scripts/office.py apply "<输入目录的绝对路径>" --output "<新输出目录的绝对路径>" --recursive --pdf
```

其他配置在子命令前加 `--profile "配置路径"`。完整安装包中，对齐已获明确同意且所用模板缺失，或用户要求生成模板时，可运行 `templates`。复杂表格、PPT 画布及对象边界见 [格式与保真约定](references/format-contract.md)。

Windows 完整安装包的 `doctor` 应显示 `office_backend` 为 `python_com`、`com_runtime.available` 为 `true`，并在 `office` 中列出已注册的桌面应用。若运行库加载失败，查看 `com_runtime.error`。若某种文件处理失败，查看报告中该文件的 `error` 和复核提示。

## 检查与交付

- `inspect` 将 JSON 打印到标准输出。Word 查各节页边距和页眉 Logo，Excel 查配置指定的表头行和常规打印右页眉图片占位，PPT 查逐页受管 Logo 和显式过小字号。逐项报告 `findings`，`checked` 表示这些结构检查通过。若文件损坏或不受支持，保留该文件的 `failed` 原因，继续检查同批文件。
- 核对 `standardization-report.json`（成功/失败、配置版本、保真检查、哈希与复核提示）；失败文件不作为成功结果交付。
- `processed_needs_visual_review` 仅表示程序检查通过，需人工或借 `--pdf` 副本复核分页、表格、公式、文字溢出及 Logo 遮挡；仅实际视觉检查后才表述为已检查版式。
- Logo 按原图比例使用，仅替换 `LaplaceDocs.CompanyLogo` 标记对象，避免重复叠加。交付时说明采用的是草案还是批准模板。
