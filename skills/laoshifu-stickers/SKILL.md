---
name: laoshifu-stickers
description: 用「【表情包】」或「表情包」搜图，按指定文案或对话语境显示一张老师傅表情.
version: 0.4.1
author: inspire-ltw
platforms: [linux, macos, windows]
metadata:
  lapdex:
    category: creative
    tags: [stickers, images, chinese]
    related_skills: [laco-laoshifu]
---

# 老师傅表情包

用户可以单独发送 `【表情包】` 或 `表情包`，也可以带上想表达的意思，例如 `【表情包】催大家吃饭`、`太棒了【表情包】` 或 `表情包：为你骄傲`。识别用户本轮发起的搜图指令。

1. 优先匹配本轮指定的文案、编号、版本或场景。只有触发词时，结合触发前最近的有效对话和语气。没有可用语境时用「收到」。
2. 查随技能的[表情索引](references/catalog.md)。明确指定的文案或编号优先，其余情况按用途和语气匹配。默认用首选文件。用户指定版本时选对应变体，描述画面时查看命中文案的候选原图再选。
3. 在本工作流文件所在目录运行 `python scripts/sticker.py "<索引中的文件名>"`，首次使用自动解包并返回绝对路径。源码目录也可直接取 `assets/` 中的原图，再用绝对路径在最终回复中显示一张原图。只请求表情包时直接发图。若本轮还有其他任务，完成任务后附上图片。

## 回复格式

- 在拉可老师傅一体包内，Lapdex 用 `skill_view` 读取 `laco-laoshifu` 的 `references/kd/skills/laoshifu-stickers/references/catalog.md`。在回复中独立一行写 `MEDIA:<原图绝对路径>`，用实际绝对路径替换占位内容。
- Codex 用 Markdown 图片语法内嵌原图，图片地址填选中文件的绝对路径。含空格的路径用尖括号括起来。

## 核验

从当前安装的索引取文件名。源码目录提供 PNG，Lapdex 发行包提供相同像素尺寸的 WebP，两种安装都保留原 GIF。试发 `【表情包】催大家吃饭` 时应显示「干饭提醒小助手」，试发 `【表情包】为你骄傲` 时应显示「你是拉普的骄傲」动图。
