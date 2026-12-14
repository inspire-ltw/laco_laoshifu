"""Native Word, Excel and PowerPoint automation for the full Windows package."""
import csv
import ctypes
from ctypes import wintypes
from contextlib import ExitStack, contextmanager
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback


WHEEL = Path(__file__).resolve().parents[1] / 'vendor' / 'comtypes-1.5.0-py3-none-any.whl'
WHEEL_SHA256 = 'c648ed3b243b1eb3b7cb893a873d1b35104ca1c8922061f4b1efafeb255bacb5'
CLIENT_SHA256 = 'b07ea7631cbf8b53cae63ea3f06bc20970cf59545deccc6e6d3659bc5b144c8b'
LOGO = 'LaplaceDocs.CompanyLogo'
APPLICATIONS = {'word': ('Word.Application', 'WINWORD.EXE', 'Documents'),
                'excel': ('Excel.Application', 'EXCEL.EXE', 'Workbooks'),
                'powerpoint': ('PowerPoint.Application', 'POWERPNT.EXE', 'Presentations')}
COM_ACCESS_ERRORS = (AttributeError, NameError, OSError)
if sys.platform == 'win32':
    from _ctypes import COMError
    COM_ACCESS_ERRORS += (COMError,)


def load_com():
    if sys.platform != 'win32':
        raise ValueError('Office COM requires Windows.')
    vendor = WHEEL.parent
    client = vendor / 'comtypes'
    if client.is_dir():
        # The release contains the original Python client modules as files. Check their names and bytes.
        paths = sorted((p.relative_to(vendor).as_posix(), p) for p in client.rglob('*.py'))
        checksum = hashlib.sha256()
        for name, path in paths:
            checksum.update(name.encode('utf-8') + b'\0' + hashlib.sha256(path.read_bytes()).digest())
        if checksum.hexdigest() != CLIENT_SHA256:
            raise ValueError('Bundled Office COM source checksum mismatch. Reinstall the unified package.')
        library = vendor
    elif WHEEL.is_file() and hashlib.sha256(WHEEL.read_bytes()).hexdigest() == WHEEL_SHA256:
        library = WHEEL  # Source checkout.
    else:
        raise ValueError('Bundled comtypes checksum mismatch. Reinstall the full package.')
    sys.path.insert(0, str(library))
    from comtypes import CLSCTX_LOCAL_SERVER
    from comtypes.client import CreateObject
    return lambda prog_id: CreateObject(prog_id, clsctx=CLSCTX_LOCAL_SERVER, dynamic=True)


def items(collection):
    for index in range(1, collection.Count + 1):
        yield collection.Item(index)


def office_pids(image_name):
    # Some older Office versions do not expose Application.Hwnd.
    tasklist = Path(os.environ['SystemRoot']) / 'System32' / 'tasklist.exe'
    try:
        listing = subprocess.run([str(tasklist), '/fi', 'IMAGENAME eq ' + image_name, '/fo', 'csv', '/nh'],
                                 capture_output=True, text=True, errors='replace', timeout=8,
                                 creationflags=subprocess.CREATE_NO_WINDOW, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return {int(row[1]) for row in csv.reader(listing.stdout.splitlines())
            if len(row) > 1 and row[0].casefold() == image_name.casefold() and row[1].isdigit()}


def new_instance(app, image_name, previous, documents):
    if previous is None or documents.Count:
        return False
    try:
        pid = wintypes.DWORD()
        ctypes.windll.user32.GetWindowThreadProcessId(wintypes.HWND(app.Hwnd), ctypes.byref(pid))
        if pid.value:
            return pid.value not in previous
    except COM_ACCESS_ERRORS:
        pass
    current = office_pids(image_name) if not previous else None
    return current is not None and len(current) == 1


@contextmanager
def application(kind, create, notes):
    prog_id, image_name, collection_name = APPLICATIONS[kind]
    previous = office_pids(image_name)
    app = create(prog_id)
    docs = getattr(app, collection_name)
    owned = new_instance(app, image_name, previous, docs)
    changed = []

    def setting(obj, name, value, required=False):
        try:
            old = getattr(obj, name)
            if old != value:
                setattr(obj, name, value)
                changed.append((obj, name, old))
        except COM_ACCESS_ERRORS:
            if required:
                raise

    try:
        setting(app, 'AutomationSecurity', 3, required=True)  # msoAutomationSecurityForceDisable
        setting(app, 'DisplayAlerts', 1 if kind == 'powerpoint' else 0)
        if kind == 'word':
            setting(app.Options, 'UpdateLinksAtOpen', False, required=True)
        if kind == 'excel':
            setting(app, 'EnableEvents', False, required=True)
            setting(app, 'Calculation', -4135)  # xlCalculationManual, when available
        yield app
    finally:
        for obj, name, old in reversed(changed):
            try:
                setattr(obj, name, old)
            except COM_ACCESS_ERRORS as exc:
                notes.append(f'Could not restore {name}: {exc}')
        if owned:
            try:
                if docs.Count == 0:
                    app.Quit()
            except COM_ACCESS_ERRORS as exc:
                notes.append(f'Could not confirm that the Office instance closed: {exc}')


def remove_logos(shapes):
    for index in range(shapes.Count, 0, -1):
        shape = shapes.Item(index)
        if shape.AlternativeText == LOGO:
            shape.Delete()


def logo_size(job):
    width = job['profile']['logo_width_pt']
    return width, width * job['logo_height'] / job['logo_width']


def word_styles(doc, profile):
    cfg = profile['word']
    styles = [(-1, cfg['body_size_pt']), (-63, cfg['title_size_pt'])]
    styles.extend(zip((-2, -3, -4), cfg['heading_sizes_pt']))
    for style_id, size in styles:
        style = doc.Styles.Item(style_id)
        style.Font.Name = profile['font']
        style.Font.NameFarEast = profile['font']
        style.Font.Size = size
        style.Font.Color = 0
        para = style.ParagraphFormat
        para.SpaceAfter = cfg['paragraph_after_pt']
        para.LineSpacingRule = 5
        para.LineSpacing = 12 * cfg['line_spacing_multiple']
        if style_id != -1:
            style.Font.Bold = -1
            para.KeepWithNext = -1


def word_headers(doc, job):
    profile = job['profile']
    remove_logos(doc.Shapes)
    for section in items(doc.Sections):
        for header in items(section.Headers):
            remove_logos(header.Shapes)
    branded = set()
    width, height = logo_size(job)
    for number, section in enumerate(items(doc.Sections), 1):
        page = section.PageSetup
        margin = profile['word']['margin_mm'] * 72 / 25.4
        for side in ('TopMargin', 'BottomMargin', 'LeftMargin', 'RightMargin'):
            setattr(page, side, margin)
        page.HeaderDistance = 12
        types = [1]
        if page.DifferentFirstPageHeaderFooter:
            types.append(2)
        if page.OddAndEvenPagesHeaderFooter:
            types.append(3)
        for header_type in types:
            owner = number
            while owner > 1 and doc.Sections.Item(owner).Headers.Item(header_type).LinkToPrevious:
                owner -= 1
            if (owner, header_type) in branded:
                continue
            branded.add((owner, header_type))
            header = doc.Sections.Item(owner).Headers.Item(header_type)
            header.Exists = -1
            picture = header.Shapes.AddPicture(profile['logo'], False, True, 0, 0, width, height, header.Range)
            picture.AlternativeText = LOGO
            picture.LockAspectRatio = -1
            picture.RelativeHorizontalPosition = 0
            picture.Left = -999996  # wdShapeRight
            picture.RelativeVerticalPosition = 2
            picture.Top = 0
            picture.WrapFormat.Type = 3


def process_word(app, job, notes, cleanup):
    cfg = job['profile']
    creating = job['mode'] == 'template'
    doc = app.Documents.Add() if creating else app.Documents.Open(job['path'], False, False, False)
    cleanup.callback(doc.Close, 0)
    if doc.ProtectionType != -1 or doc.ReadOnly:
        raise ValueError('Word document is protected or read-only.')
    if creating:
        doc.Content.Text = ('拉普拉斯技术文档\r文档标题\r1 目的与范围\r填写本文件的用途、对象和适用范围。\r'
                            '2 专业内容\r填写经过核实的技术内容、参数单位及出处。\r')
        for index, style_id in ((1, -63), (3, -2), (5, -2)):
            doc.Paragraphs.Item(index).Style = style_id
    before = doc.Content.Text
    if creating or not cfg['word'].get('template'):
        word_styles(doc, cfg)
    else:
        doc.CopyStylesFromTemplate(cfg['word']['template'])
    for paragraph in items(doc.Paragraphs):
        span = paragraph.Range
        if span.OMaths.Count or str(span.Font.Name).casefold().startswith(('symbol', 'wingdings', 'webdings')):
            notes.append('Word equation/symbol paragraph retained for visual review.')
            continue
        style = span.Style
        if isinstance(style, (str, int)):
            style = doc.Styles.Item(style)
        name, size = style.Font.Name, style.Font.Size
        if name:
            span.Font.Name = name
            span.Font.NameFarEast = name
        if size and 0 < size < 200:
            span.Font.Size = size
    word_headers(doc, job)
    if doc.Content.Text != before:
        raise ValueError('Word body content changed.')
    if creating:
        doc.SaveAs(job['path'], 14)  # wdFormatXMLTemplate
    else:
        doc.Save()
    if job['pdf']:
        doc.ExportAsFixedFormat(job['pdf'], 17)


def excel_content(workbook):
    digest = hashlib.sha256()
    for sheet in items(workbook.Worksheets):
        used = sheet.UsedRange
        record = [sheet.Name, used.Address(), used.Formula]
        digest.update(json.dumps(record, ensure_ascii=False, default=str).encode('utf-8') + b'\n')
    return digest.digest()


def excel_sheet(sheet, template, job, notes):
    profile = job['profile']
    cfg = profile['excel']
    if sheet.ProtectContents:
        raise ValueError(f'Protected worksheet: {sheet.Name}')
    used = sheet.UsedRange
    used.Font.Name = profile['font']
    used.Font.Size = cfg['body_size_pt']
    row = cfg['header_row']
    if used.Row <= row < used.Row + used.Rows.Count:
        header = sheet.Range(sheet.Cells.Item(row, used.Column),
                             sheet.Cells.Item(row, used.Column + used.Columns.Count - 1))
        header.Font.Bold = True
        header.Font.Color = 0
        header.Interior.Color = int.from_bytes(bytes.fromhex(profile['accent_color'].lstrip('#')), 'little')
        header.WrapText = True
        header.VerticalAlignment = -4108
        if template is not None:
            samples = template.Worksheets
            ref = next((s for s in items(samples) if s.Name == sheet.Name), samples.Item(1))
            body_style, header_style = ref.Range('A2').Font, ref.Range('A1').Font
            used.Font.Name = body_style.Name
            used.Font.Size = body_style.Size
            header.Font.Name = header_style.Name
            header.Font.Size = header_style.Size
            header.Font.Color = header_style.Color
            header.Interior.Color = ref.Range('A1').Interior.Color
    if used.Cells.CountLarge <= cfg['autofit_max_cells']:
        used.Columns.AutoFit()
        for column in used.Columns:
            if column.ColumnWidth > cfg['max_column_width']:
                column.ColumnWidth = cfg['max_column_width']
                column.WrapText = True
        used.Rows.AutoFit()
    else:
        notes.append(f'Large worksheet: AutoFit skipped on {sheet.Name}.')
    for chart in items(sheet.ChartObjects()):
        chart.Chart.ChartArea.Font.Name = profile['font']
    remove_logos(sheet.Shapes)
    width, height = logo_size(job)
    if cfg['sheet_logo']:
        logo = sheet.Shapes.AddPicture(profile['logo'], 0, -1, used.Left + used.Width + 12,
                                       used.Top, width, height)
        logo.AlternativeText = LOGO
        logo.LockAspectRatio = -1
        logo.Placement = 3
        logo.DrawingObject.PrintObject = False
    if cfg['print_logo']:
        page = sheet.PageSetup
        page.RightHeaderPicture.Filename = profile['logo']
        page.RightHeaderPicture.Width = width
        page.RightHeaderPicture.Height = height
        page.RightHeader = '&G'
        page.TopMargin = 48
        page.HeaderMargin = 8


def process_excel(app, job, notes, cleanup):
    cfg = job['profile']['excel']
    creating = job['mode'] == 'template'
    doc = app.Workbooks.Add() if creating else app.Workbooks.Open(job['path'], 0, False, 5, '', '', True)
    cleanup.callback(doc.Close, False)
    if doc.ReadOnly or doc.ProtectStructure:
        raise ValueError('Workbook is protected or read-only.')
    if creating:
        sheet = doc.Worksheets.Item(1)
        sheet.Name = '标准表格'
        for cell, value in (('A1', '项目'), ('B1', '数量'), ('C1', '说明'),
                            ('A2', '示例'), ('B2', 1.0), ('C2', '以实际数据替换示例')):
            sheet.Range(cell).Value2 = value
    before = excel_content(doc)
    template = None
    if not creating and cfg.get('template'):
        template = app.Workbooks.Open(cfg['template'], 0, True)
        cleanup.callback(template.Close, False)
    for sheet in items(doc.Worksheets):
        excel_sheet(sheet, template, job, notes)
    if excel_content(doc) != before:
        raise ValueError('Excel sheet names, used ranges, values or formulas changed.')
    if creating:
        doc.SaveAs(job['path'], 54)  # xlOpenXMLTemplate
    else:
        doc.Save()
    if job['pdf']:
        doc.ExportAsFixedFormat(0, job['pdf'])


def ppt_text_ranges(shape):
    if shape.Type == 6:  # msoGroup
        for child in items(shape.GroupItems):
            yield from ppt_text_ranges(child)
        return
    if shape.HasTextFrame and shape.TextFrame.HasText:
        yield shape.TextFrame.TextRange, shape
    if shape.HasTable:
        table = shape.Table
        for row in range(1, table.Rows.Count + 1):
            for col in range(1, table.Columns.Count + 1):
                yield table.Cell(row, col).Shape.TextFrame.TextRange, None


def ppt_content(doc):
    return [[tuple(span.Text for span, _ in ppt_text_ranges(shape))
             for shape in items(slide.Shapes) if shape.AlternativeText != LOGO] for slide in items(doc.Slides)]


def process_powerpoint(app, job, notes, cleanup):
    profile = job['profile']
    cfg = profile['powerpoint']
    creating = job['mode'] == 'template'
    doc = app.Presentations.Add(0) if creating else app.Presentations.Open(job['path'], 0, 0, 0)

    def close():
        doc.Saved = -1
        doc.Close()

    cleanup.callback(close)
    if doc.ReadOnly:
        raise ValueError('Presentation is read-only.')
    if creating:
        doc.PageSetup.SlideWidth = cfg['template_width_pt']
        doc.PageSetup.SlideHeight = cfg['template_height_pt']
        for index, layout, title, text in ((1, 1, '拉普拉斯演示文稿', '填写主题、部门与版本'),
                                            (2, 2, '内容页标题', '说明主题与结论\r保留数据、图表和证据出处')):
            slide = doc.Slides.Add(index, layout)
            slide.Shapes.Title.TextFrame.TextRange.Text = title
            slide.Shapes.Placeholders.Item(2).TextFrame.TextRange.Text = text
        doc.SlideMaster.Background.Fill.ForeColor.RGB = 16777215
    before = ppt_content(doc)
    width, height = doc.PageSetup.SlideWidth, doc.PageSetup.SlideHeight
    if not creating and cfg.get('template'):
        doc.ApplyTemplate(cfg['template'])
        doc.PageSetup.SlideWidth = width
        doc.PageSetup.SlideHeight = height
    w, h = logo_size(job)
    left, top = width - w - cfg['logo_margin_pt'], height - h - cfg['logo_margin_pt']
    for slide in items(doc.Slides):
        remove_logos(slide.Shapes)
        for shape in items(slide.Shapes):
            for span, owner in ppt_text_ranges(shape):
                span.Font.Name = profile['font']
                if owner is not None:
                    span.Font.NameFarEast = profile['font']
                    if owner.Type == 14:
                        placeholder = owner.PlaceholderFormat.Type
                        if placeholder in (1, 3):
                            span.Font.Size = cfg['title_size_pt']
                        elif placeholder in (2, 4, 7):
                            span.Font.Size = cfg['body_size_pt']
                    if 0 < span.Font.Size < cfg['minimum_text_pt']:
                        notes.append(f'PowerPoint small source text on slide {slide.SlideIndex}.')
            if (shape.Left < left + w and shape.Left + shape.Width > left
                    and shape.Top < top + h and shape.Top + shape.Height > top):
                notes.append(f'Logo region overlaps a shape on slide {slide.SlideIndex}; visual review required.')
        logo = slide.Shapes.AddPicture(profile['logo'], 0, -1, left, top, w, h)
        logo.AlternativeText = LOGO
        logo.LockAspectRatio = -1
    if ppt_content(doc) != before:
        raise ValueError('PowerPoint slide text changed.')
    if creating:
        doc.SaveAs(job['path'], 26)  # ppSaveAsOpenXMLTemplate
    else:
        doc.Save()
    if job['pdf']:
        doc.SaveAs(job['pdf'], 32)


def main(args):
    if args != ['--probe'] and len(args) != 2:
        print('Usage: office_com.py --probe | JOB.json RESULT.json', file=sys.stderr)
        return 2
    result = {'backend': 'python_com', 'success': False, 'content_unchanged': False, 'notes': []}
    try:
        create = load_com()
        if args == ['--probe']:
            print(json.dumps({'available': True, 'library': 'comtypes 1.5.0'}))
            return 0
        job = json.loads(Path(args[0]).read_text(encoding='utf-8'))
        kind = job['format']
        with application(kind, create, result['notes']) as app, ExitStack() as cleanup:
            process = {'word': process_word, 'excel': process_excel, 'powerpoint': process_powerpoint}[kind]
            process(app, job, result['notes'], cleanup)
        result.update(success=True, content_unchanged=True)
    except Exception as exc:
        if args == ['--probe']:
            print(json.dumps({'available': False, 'error': str(exc)}, ensure_ascii=False))
            return 1
        result['error'] = str(exc)
        frames = [frame for frame in traceback.extract_tb(exc.__traceback__) if frame.filename == __file__]
        if frames:
            result['error_location'] = f'{frames[-1].name} (line {frames[-1].lineno})'
    Path(args[1]).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return 0 if result['success'] else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
