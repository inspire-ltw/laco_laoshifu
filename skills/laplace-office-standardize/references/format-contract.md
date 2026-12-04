# 模板与保真约定

完整安装包通过 Python 和随包的 comtypes 直接调用 Windows 桌面 Office 的 COM 接口。Word、Excel 和 PowerPoint 各自读取、保存文档副本并导出 PDF。只读体检与预演使用 Python 标准库。

## 资源与状态

`assets/company-logo.png` 是用户本次提供的75×67像素原图，按原比例嵌入，不重绘或裁切。`company-profile.json` 为样式草案，绿色取自所给 Logo 的主色；字体、字号、边距和位置是本次拟定的默认值，后续以正式模板及公司规则替换。

`assets/templates/word.dotx`、`excel.xltx`、`powerpoint.potx` 为本工具创建的原生模板草案。PDF 文件供审阅。修改配置不自动改写这些模板；需要新版本时使用新的模板路径，避免配置与模板版本混用。

## Word

通过原生 `CopyStylesFromTemplate` 更新同名样式；按段落现有样式统一字体与字号，保留正文文字和直接加粗/斜体等强调。按配置统一各节页边距，在普通、首页和偶数页页眉放置原比例 Logo；保留原有页眉文字与其他图片。

正文未使用语义标题样式、存在大量文本框、复杂分节或宽表时，样式更新不能自动推断所有设计意图；核对标题、分页、表格和页眉区域。脚本只核对主正文文本，脚注、域、图片和链接另做视觉复核。

## Excel

保留工作表名称、数据单元格位置、常量、公式及数字格式。各工作表的已用区域采用配置/模板正文样式；模板优先选同名工作表，否则用首张表的A1表头与A2正文样式。以配置的 `header_row` 指定表头，不凭数据内容猜测；不同布局应使用各自配置或分批处理。

当前套用范围是字体、表头、列宽/行高及品牌元素，保留现有工作簿结构，**不把任意表格重排成另一套单元格布局**。Logo 在屏幕视图放在已用区域右侧空白区，避免压住数值；此屏幕图形不参与打印。打印 Logo 放在右页眉，在页面布局/打印预览/PDF中查看。已有右页眉按公司 Logo 规则替换；其他页眉页脚保留。超大表跳过自动行列适配并在报告中说明。

## PowerPoint

通过原生 `ApplyTemplate` 应用设计模板，保留原画布尺寸。统一文本字体，对可识别的标题/正文占位符使用配置字号；普通文本框保留原字号，表格统一字体。逐页在右下角放置 Logo，重叠包围框列为复核提示。

模板套用不重排任意自由布局，不自动修改图表数据。需进一步匹配特定公司版式时，按内容语义选择布局并逐页调整；不能只因原生接口保存成功就宣称所有页面完全对齐。检查文本框、组合对象、图表和 Logo 周边。

## 处理与校验

- 输入 `.docx/.xlsx/.pptx`，输出同格式副本，支持递归目录并保留相对路径。
- 原文件哈希保持不变；报告记录原文件、输出文件及配置版本。
- 原生内容检查：Word主正文文本、Excel常量/公式/工作表范围、PPT逐页文字；另检查ZIP/XML可解析性、图表数量与嵌入对象字节。
- 宏、数字签名、加密、受保护文件或检测到内容变化时停止该文件，不交付为成功。
- PDF复核失败会在该文件报告中显示，不能以缺失预览作为已完成视觉检查的依据。

实现依据：[Word复制模板样式](https://learn.microsoft.com/en-us/office/vba/api/word.document.copystylesfromtemplate)、[PowerPoint应用模板](https://learn.microsoft.com/en-us/office/vba/api/powerpoint.presentation.applytemplate)、[Excel页眉图片](https://learn.microsoft.com/en-us/office/vba/api/excel.pagesetup.rightheaderpicture)。
