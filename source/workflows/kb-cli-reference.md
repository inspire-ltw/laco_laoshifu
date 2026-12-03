# `kb.py` 检索、简称与维护命令参考

下面的命令从包含 `source/` 的项目根目录运行（Python 3.10+，仅用标准库）。工具按脚本真实路径定位知识库。

## 常用检索与校验命令

```powershell
python source/tools/kb.py search "硼扩散 炉管" --limit 5
python source/tools/kb.py search "OEE 状态 分母" --category workflows --json
python source/tools/kb.py search "氮化硅" --category references
python source/tools/kb.py abbr BK PE PK --json
python source/tools/kb.py abbr "硼扩散"
python source/tools/kb.py abbr --category testing --limit 10
python source/tools/kb.py index --check
python source/tools/kb.py verify
```

Windows 上可按已安装的 Python 运行方式选择命令。以下示例使用 Python 启动器。

```powershell
py -3 source/tools/kb.py search "LPCVD 压力"
py -3 -m unittest discover -s source/tests -v
```

## 检索与简称规则说明

- 检索按标题、关键词、中文双字片段和已确认简称评分；命中 Markdown 表格数据行时自动保留表头。支持 `--category references|knowledge|workflows|templates|evidence` 与 `--limit 1..50`。索引异常时改用 `rg -n "关键词" source` 查证。
- `abbr` 支持单词、多词批量查询及省略查询列清单。`short_names` 记录 `kind`（`chinese_short|english_short|dataset_code|symbol`）、`status`（`user_confirmed|dataset_explicit|dataset_inferred|knowledge_explicit|curated`）、`scope` 与 `sources`。候选不自动扩同义，不按拼音猜 LP/TX，局部证据不自动升格为全厂规则。
- 一词多义按 [名称消歧工作流](name-disambiguation.md) 结合上下文判断；仍不足时向用户确认。

## 更新快照与维护索引

用户明确要求更新知识库或明确接受入库邀约后，优先编辑 `knowledge/` 与 `workflows/`，保留 `references/kd/` 只读原文。使用 `snapshot` 前确认用户已授权导入或更新原文快照。

```powershell
python source/tools/kb.py snapshot --source "用户指定的原始资料目录"
# 原文变化时审阅差异后加 --update
python source/tools/kb.py crosswalk
python source/tools/kb.py index
python source/tools/kb.py verify
python source/tools/kb.py crosswalk --check
```

Windows 移动/复制工作区后，如 `.agents/skills/` 目录联接指向旧路径，确认移除旧联接后运行 `& .\source\tools\connect-skills.ps1` 重建。
