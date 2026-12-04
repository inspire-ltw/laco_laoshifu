#!/usr/bin/env python3
"""Inspect Office files locally or standardize copies with native Microsoft Office."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import posixpath
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
from xml.etree import ElementTree as ET

SKILL = Path(__file__).resolve().parents[1]
NATIVE_WORKER = SKILL / 'scripts/office_com.py'
READ_ONLY_NOTICE = '当前安装仅提供 Office 轻体检和对齐预演。生成副本、Logo 或 PDF 请使用 Windows 完整安装包。'
SUPPORTED = {'.docx': 'word', '.xlsx': 'excel', '.pptx': 'powerpoint'}
OTHER_OFFICE = {'.doc', '.xls', '.ppt', '.docm', '.xlsm', '.pptm', '.xlsb'}
TEMPLATES = {'word': ('word.dotx', '.dotx'), 'excel': ('excel.xltx', '.xltx'),
             'powerpoint': ('powerpoint.potx', '.potx')}


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def digest(path):
    with Path(path).open('rb') as stream:
        result = hashlib.file_digest(stream, 'sha256') if hasattr(hashlib, 'file_digest') else None
        if result is not None:
            return result.hexdigest()
        return hashlib.sha256(stream.read()).hexdigest()


def png_size(path):
    with Path(path).open('rb') as stream:
        header = stream.read(24)
    if len(header) != 24 or header[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('Logo must be a PNG file; retain the original aspect ratio.')
    return struct.unpack('>II', header[16:24])


def load_profile(path, require_templates=True):
    path = Path(path).resolve(strict=True)
    profile = read_json(path)
    if profile.get('schema_version') != 1 or profile.get('approval_status') not in {'draft', 'approved'}:
        raise ValueError('Profile needs schema_version=1 and approval_status=draft or approved.')
    profile['logo'] = str((path.parent / profile['logo']).resolve(strict=True))
    width, height = png_size(profile['logo'])
    if not width or not height or not 8 <= float(profile['logo_width_pt']) <= 144:
        raise ValueError('Invalid logo dimensions or logo_width_pt (8..144).')
    for kind, (_, extension) in TEMPLATES.items():
        raw = profile[kind].get('template')
        if raw:
            target = (path.parent / raw).resolve()
            modern_extension = next(ext for ext, format_name in SUPPORTED.items() if format_name == kind)
            if target.suffix.lower() not in {extension, modern_extension}:
                raise ValueError(f'Unsupported template file: {target}')
            if require_templates and not target.is_file():
                raise ValueError(f'Template missing: {target}; run templates first or select a complete profile.')
            profile[kind]['template'] = str(target)
    profile['_path'] = str(path)
    return profile, width, height


def office_mode():
    # The distribution marker takes precedence over leftovers from earlier installations.
    resource_root = SKILL.parent.parent
    if resource_root.name == 'kd' and resource_root.parent.name == 'references':
        manifest = resource_root.parent.parent / 'bundle-manifest.json'
        if manifest.is_file():
            distribution = read_json(manifest).get('distribution')
            if distribution in {'plaza', 'full', 'unified'}:
                return 'read_only' if distribution == 'plaza' else 'full'
    return 'full' if NATIVE_WORKER.is_file() else 'read_only'


def com_command(*arguments):
    return [sys.executable, '-I', '-B', '-X', 'utf8', str(NATIVE_WORKER), *map(str, arguments)]


def probe_com():
    if not NATIVE_WORKER.is_file():
        return {'available': False, 'error': 'Full installation is missing the Office COM worker.'}
    try:
        result = subprocess.run(com_command('--probe'), capture_output=True, encoding='utf-8',
                                errors='replace', timeout=15)
        response = json.loads(result.stdout)
        if isinstance(response, dict) and isinstance(response.get('available'), bool):
            if result.returncode == 0 or not response['available']:
                return response
        raise ValueError('Unexpected COM probe response')
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        return {'available': False, 'error': str(exc)}


def doctor(profile_path):
    profile, width, height = load_profile(profile_path, False)
    result = {'platform': sys.platform, 'profile': profile['_path'],
              'approval_status': profile['approval_status'], 'logo_pixels': [width, height],
              'logo_sha256': digest(profile['logo']), 'office': {}, 'office_mode': office_mode(),
              'office_backend': None, 'com_runtime': None,
              'powershell': None, 'powershell_execution_policy': None, 'worker_file_view': None}
    if sys.platform == 'win32' and result['office_mode'] == 'full':
        import winreg
        result['office_backend'] = 'python_com'
        result['com_runtime'] = probe_com()
        for kind, prog_id in [('word', 'Word.Application'), ('excel', 'Excel.Application'), ('powerpoint', 'PowerPoint.Application')]:
            try:
                with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, prog_id):
                    result['office'][kind] = True
            except OSError:
                result['office'][kind] = False
    result['templates'] = {kind: bool(profile[kind].get('template') and Path(profile[kind]['template']).is_file())
                           for kind in TEMPLATES}
    return result


def check_native_host(profile_path):
    info = doctor(profile_path)
    if info['office_mode'] == 'read_only':
        raise ValueError(READ_ONLY_NOTICE)
    if sys.platform != 'win32':
        raise ValueError('Native Office automation requires Windows and the corresponding desktop Office app.')
    if not info['com_runtime']['available']:
        raise ValueError('Office COM runtime unavailable: ' + info['com_runtime']['error'])


def validate_package(path):
    with zipfile.ZipFile(path) as package:
        if package.testzip() is not None:
            raise ValueError('Corrupt Office ZIP package.')
        names = package.namelist()
        if '[Content_Types].xml' not in names:
            raise ValueError('Not a valid Office Open XML package.')
        for name in names:
            if name.endswith(('.xml', '.rels')):
                ET.fromstring(package.read(name))
        if any('vbaProject' in name or '_xmlsignatures/' in name for name in names):
            raise ValueError('Macro-bearing or digitally signed documents require a separate preservation workflow.')
        if 'xl/connections.xml' in names or any(name.startswith('xl/externalLinks/') for name in names):
            raise ValueError('External-data workbooks require a separate refresh/preservation workflow.')
        return {'parts': len(names), 'charts': sum(name.startswith(('word/charts/', 'xl/charts/', 'ppt/charts/'))
                                                 and name.endswith('.xml') for name in names),
                'embeddings': {name: hashlib.sha256(package.read(name)).hexdigest()
                               for name in names if '/embeddings/' in name}}


def validate_word_logo(path):
    """Every active header story must have exactly one of this tool's logos."""
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
          'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
          'wp': 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'}
    def enabled(node):
        return node is not None and node.get('{'+ns['w']+'}val', 'true') not in {'0','false','off'}
    with zipfile.ZipFile(path) as package:
        relpath = 'word/_rels/document.xml.rels'
        rels = ET.fromstring(package.read(relpath)) if relpath in package.namelist() else []
        targets = {node.get('Id'): posixpath.normpath(posixpath.join('word', node.get('Target', ''))).lstrip('/')
                   for node in rels if node.get('TargetMode') != 'External'}
        settings = ET.fromstring(package.read('word/settings.xml')) if 'word/settings.xml' in package.namelist() else None
        even = settings is not None and enabled(settings.find('w:evenAndOddHeaders', ns))
        document = ET.fromstring(package.read('word/document.xml'))
        if any(node.get('descr') == 'LaplaceDocs.CompanyLogo' for node in document.findall('.//wp:docPr', ns)):
            raise ValueError('Word logo is anchored in the body instead of a header.')
        active_refs = {}
        for section in document.findall('.//w:sectPr', ns):
            for ref in section.findall('w:headerReference', ns):
                active_refs[ref.get('{'+ns['w']+'}type')] = targets.get(ref.get('{'+ns['r']+'}id'))
            required = ['default'] + (['first'] if enabled(section.find('w:titlePg', ns)) else []) + (['even'] if even else [])
            for kind in required:
                target = active_refs.get(kind)
                if not target or target not in package.namelist():
                    raise ValueError(f'Word {kind} header missing for company logo.')
                header = ET.fromstring(package.read(target))
                count = sum(node.get('descr') == 'LaplaceDocs.CompanyLogo' for node in header.findall('.//wp:docPr', ns))
                if count != 1:
                    raise ValueError(f'Word {kind} header must contain exactly one managed company logo; got {count}.')


def input_files(inputs, recursive=False, exclude=None):
    for value in inputs:
        source = Path(value).resolve()
        if not source.exists():
            yield source, source
            continue
        files = sorted(source.rglob('*') if recursive else source.glob('*')) if source.is_dir() else [source]
        for path in files:
            if not path.is_file() or path.name.startswith('~$'):
                continue
            if source.is_dir() and exclude is not None and path.is_relative_to(exclude):
                continue
            yield path, source


def collect_inputs(inputs, output, recursive=False):
    """Retain folder structure and reject overwrites/collisions before starting Office."""
    output = Path(output).resolve()
    jobs, seen = [], set()
    for path, source in input_files(inputs, recursive, output):
        if not path.is_file():
            raise FileNotFoundError(f'Input file not found: {path}')
        if path.suffix.lower() not in SUPPORTED:
            if not source.is_dir():
                raise ValueError(f'Unsupported file: {path}; supported: .docx .xlsx .pptx. Convert legacy files with Office first.')
            continue
        rel = path.relative_to(source) if source.is_dir() else Path(path.name)
        target = output / rel
        if path == target or target.exists():
            raise ValueError(f'Output would overwrite an existing file: {target}')
        key = str(target).casefold()
        if key in seen:
            raise ValueError(f'Colliding output paths: {target}; use separate output folders.')
        seen.add(key)
        jobs.append((path, target, SUPPORTED[path.suffix.lower()]))
    if not jobs:
        raise ValueError('No .docx/.xlsx/.pptx inputs found.')
    return jobs


def inspect_file(path, kind, profile):
    """Inspect explicit OOXML properties without opening a desktop application."""
    validate_package(path)
    findings = []
    with zipfile.ZipFile(path) as archive:
        if kind == 'word':
            ns = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
            document = ET.fromstring(archive.read('word/document.xml'))
            margins = round(profile['word']['margin_mm'] * 1440 / 25.4)
            sections = document.findall(f'.//{ns}sectPr')
            if not sections:
                findings.append('缺少显式分节设置，请复核页边距和页眉。')
            for index, section in enumerate(sections, 1):
                page = section.find(ns + 'pgMar')
                if page is None or any(page.get(ns + side) != str(margins)
                                       for side in ('top', 'bottom', 'left', 'right')):
                    findings.append(f'第 {index} 节的页边距需要对照配置复核。')
            try:
                validate_word_logo(path)
            except ValueError as error:
                findings.append(str(error))
            return findings

        content_types = ET.fromstring(archive.read('[Content_Types].xml'))
        part_type = 'worksheet' if kind == 'excel' else 'slide'
        parts = [node.get('PartName').lstrip('/') for node in content_types
                 if node.get('ContentType', '').endswith('.' + part_type + '+xml') and node.get('PartName')]
        if not parts:
            raise ValueError(f'No {part_type} parts found in {path.name}')
        for part in parts:
            root = ET.fromstring(archive.read(part))
            if kind == 'excel':
                row_number = profile['excel']['header_row']
                rows = root.findall('{*}sheetData/{*}row')
                header = next((row for n, row in enumerate(rows, 1) if row.get('r', str(n)) == str(row_number)), None)
                if header is None or not any(child.tag.rsplit('}', 1)[-1] in {'v', 'f', 'is'}
                                             for cell in header.findall('{*}c') for child in cell):
                    findings.append(f'{part} 第 {row_number} 行未找到表头内容。')
                right = root.findtext('{*}headerFooter/{*}oddHeader', '').partition('&R')[2]
                if profile['excel'].get('print_logo') and '&G' not in right.split('&L')[0].split('&C')[0]:
                    findings.append(f'{part} 常规打印右页眉缺少图片占位。')
            else:
                logos = [node for node in root.findall('.//{*}pic/{*}nvPicPr/{*}cNvPr')
                         if node.get('descr') == 'LaplaceDocs.CompanyLogo']
                if len(logos) != 1:
                    findings.append(f'{part} 检出 {len(logos)} 个带公司标记的 Logo，预期为 1。')
                sizes = [int(node.get('sz')) / 100 for node in root.findall('.//{*}rPr') if node.get('sz')]
                if sizes and min(sizes) < profile['powerpoint']['minimum_text_pt']:
                    findings.append(f'{part} 显式文字字号最小为 {min(sizes):g} pt，请复核可读性。')
    return findings


def inspect_inputs(inputs, profile_path, recursive=False):
    profile, _, _ = load_profile(profile_path, require_templates=False)
    files = []
    for path, source in input_files(inputs, recursive):
        kind = SUPPORTED.get(path.suffix.lower())
        if not kind and source.is_dir() and path.suffix.lower() not in OTHER_OFFICE:
            continue
        record = {'input': str(path), 'format': kind, 'findings': []}
        try:
            if not kind:
                raise ValueError('Read-only inspection supports .docx, .xlsx and .pptx.')
            record['findings'] = inspect_file(path, kind, profile)
            record['status'] = 'findings' if record['findings'] else 'checked'
        except (OSError, ValueError, KeyError, zipfile.BadZipFile, ET.ParseError) as error:
            record.update(status='failed', error=str(error))
        files.append(record)
    if not files:
        raise ValueError('No Office inputs found.')
    return {'read_only': True, 'profile_version': profile['version'],
            'approval_status': profile['approval_status'], 'files': files}


def worker(profile, path, kind, temp, width, height, mode='apply', pdf=None, timeout=180):
    job_path = temp / 'job.json'
    result_path = temp / 'result.json'
    write_json(job_path, {'mode': mode, 'path': str(path), 'format': kind, 'profile': profile,
                          'logo_width': width, 'logo_height': height, 'pdf': str(pdf) if pdf else None})
    completed = subprocess.run(com_command(job_path, result_path), capture_output=True, encoding='utf-8',
                               errors='replace', timeout=timeout)
    if result_path.exists():
        result = read_json(result_path)
        if completed.returncode != 0:
            result['success'] = False
        return result
    return {'success': False, 'content_unchanged': False,
            'error': (completed.stderr or completed.stdout or 'Office worker returned no result.')[-2000:], 'notes': []}


def create_templates(profile_path):
    if office_mode() == 'read_only':
        raise ValueError(READ_ONLY_NOTICE)
    profile, width, height = load_profile(profile_path, False)
    results = []
    for kind, (_, extension) in TEMPLATES.items():
        destination = Path(profile[kind]['template'])
        if destination.exists():
            validate_package(destination)
        if destination.suffix.lower() != extension:
            raise ValueError(f'Template generation requires {extension}: {destination}')
    for kind in TEMPLATES:
        destination = Path(profile[kind]['template'])
        if destination.exists():
            results.append({'format': kind, 'path': str(destination), 'success': True, 'status': 'existing_template_kept'})
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='laplace-template-') as folder:
            temp = Path(folder)
            draft = temp / destination.name
            result = worker(profile, draft, kind, temp, width, height, mode='template', pdf=draft.with_suffix('.pdf'))
            if not result['success']:
                raise ValueError(f'{kind}: {result.get("error")}')
            validate_package(draft)
            preview = draft.with_suffix('.pdf')
            if not preview.is_file():
                raise ValueError(f'{kind}: Office did not create the requested template preview.')
            deliver_copies([(draft, destination), (preview, destination.with_suffix('.pdf'))])
            results.append({'format': kind, 'path': str(destination), **result})
    return results


def deliver_copies(files):
    created = []
    try:
        for source, target in files:
            with source.open('rb') as incoming, target.open('xb') as stream:
                created.append(target)
                shutil.copyfileobj(incoming, stream)
    except OSError:
        for target in created:
            target.unlink(missing_ok=True)
        raise


def apply(inputs, output, profile_path, recursive=False, dry_run=False, pdf=False):
    if not dry_run and office_mode() == 'read_only':
        raise ValueError(READ_ONLY_NOTICE)
    profile, width, height = load_profile(profile_path)
    output = Path(output).resolve()
    jobs = collect_inputs(inputs, output, recursive)
    if pdf:
        for _, destination, _ in jobs:
            preview = destination.with_name(destination.name + '.review.pdf')
            if preview.exists():
                raise ValueError(f'PDF preview would overwrite an existing file: {preview}')
    report = {'schema_version': 1, 'created_at_utc': datetime.now(timezone.utc).isoformat(),
              'profile': profile['_path'], 'profile_version': profile['version'],
              'approval_status': profile['approval_status'], 'dry_run': dry_run, 'files': []}
    # Never silently omit legacy/macro files from an otherwise supported batch.
    for item, _ in input_files(inputs, recursive, output):
        if item.suffix.lower() in OTHER_OFFICE:
            report['files'].append({'input': str(item), 'status': 'unsupported_conversion_required',
                                    'error': 'Convert legacy files or use a macro-preserving workflow first.'})
    if dry_run:
        report['files'].extend({'input': str(src), 'output': str(dst), 'format': kind, 'status': 'planned'}
                               for src, dst, kind in jobs)
        return report
    output.mkdir(parents=True, exist_ok=True)
    report_path = output / 'standardization-report.json'
    if report_path.exists():
        raise ValueError(f'Report exists; choose a new output folder: {report_path}')
    for source, destination, kind in jobs:
        record = {'input': str(source), 'output': str(destination), 'format': kind, 'status': 'failed'}
        try:
            original_hash = digest(source)
            before = validate_package(source)
            with tempfile.TemporaryDirectory(prefix='laplace-office-') as folder:
                temp = Path(folder)
                working = temp / source.name
                shutil.copy2(source, working)
                pdf_path = working.with_suffix('.pdf') if pdf else None
                result = worker(profile, working, kind, temp, width, height, pdf=pdf_path)
                record.update(result)
                if not result['success'] or not result['content_unchanged']:
                    raise ValueError(result.get('error') or 'Content preservation check failed.')
                if pdf_path and not pdf_path.is_file():
                    raise ValueError('Office did not create the requested PDF preview.')
                after = validate_package(working)
                if before['charts'] != after['charts']:
                    raise ValueError('The number of chart parts changed; output withheld for review.')
                if before['embeddings'] != after['embeddings']:
                    raise ValueError('Embedded objects changed; output withheld for a dedicated preservation workflow.')
                if kind == 'word':
                    validate_word_logo(working)
                if digest(source) != original_hash:
                    raise ValueError('Source changed during processing; output withheld.')
                destination.parent.mkdir(parents=True, exist_ok=True)
                outputs = [(working, destination)]
                if pdf_path:
                    preview = destination.with_name(destination.name + '.review.pdf')
                    outputs.append((pdf_path, preview))
                output_hash = digest(working)
                deliver_copies(outputs)
                record['sha256'] = output_hash
                record['source_sha256'] = original_hash
                if pdf_path:
                    record['preview_pdf'] = str(preview)
                record['status'] = 'processed_needs_visual_review'
        except (OSError, ValueError, subprocess.TimeoutExpired, zipfile.BadZipFile, ET.ParseError) as exc:
            record.update(status='failed', success=False, error=str(exc))
        report['files'].append(record)
        write_json(report_path, report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', type=Path, default=SKILL / 'assets/company-profile.json')
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('doctor', help='Read-only dependency/profile check; does not launch Office.')
    check = commands.add_parser('inspect', help='Read-only checks on Word, Excel or PowerPoint; print JSON.')
    check.add_argument('inputs', nargs='+', type=Path)
    check.add_argument('--recursive', action='store_true')
    commands.add_parser('templates', help='Create the missing draft DOTX/XLTX/POTX plus PDF review copies.')
    cmd = commands.add_parser('apply', help='Standardize copies of modern Office files.')
    cmd.add_argument('inputs', nargs='+', type=Path)
    cmd.add_argument('--output', required=True, type=Path)
    cmd.add_argument('--recursive', action='store_true')
    cmd.add_argument('--dry-run', action='store_true')
    cmd.add_argument('--pdf', action='store_true', help='Also export PDF review copies with native Office.')
    args = parser.parse_args(argv)
    try:
        if args.command == 'doctor':
            result = doctor(args.profile)
        elif args.command == 'inspect':
            result = inspect_inputs(args.inputs, args.profile, args.recursive)
        else:
            if args.command == 'templates' or not args.dry_run:
                check_native_host(args.profile)
            if args.command == 'templates':
                result = create_templates(args.profile)
            else:
                result = apply(args.inputs, args.output, args.profile, args.recursive, args.dry_run, args.pdf)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if isinstance(result, dict) and any(f.get('status') in {'failed','unsupported_conversion_required'} for f in result.get('files', [])) else 0
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    sys.exit(main())
