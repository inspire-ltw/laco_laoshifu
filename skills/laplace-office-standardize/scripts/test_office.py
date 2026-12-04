"""Offline invariants for input preservation, profiles and Office package checks."""
import copy
from contextlib import redirect_stdout
import io
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import zipfile

SPEC = importlib.util.spec_from_file_location('laplace_office', Path(__file__).with_name('office.py'))
office = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(office)
full_install = unittest.skipUnless(office.office_mode() == 'full', 'Native workflow requires the full package')


def package(path, extras=None):
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('[Content_Types].xml', '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        for name, value in (extras or {}).items():
            archive.writestr(name, value)


class OfficeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.inputs = self.root / 'input'
        self.inputs.mkdir()
        self.output = self.root / 'output'
        self.profile = self.root / 'profile.json'
        cfg = office.read_json(office.SKILL / 'assets/company-profile.json')
        cfg['logo'] = str(office.SKILL / 'assets/company-logo.png')
        for kind, (name, _) in office.TEMPLATES.items():
            cfg[kind]['template'] = name
            package(self.root / name)
        office.write_json(self.profile, cfg)

    def test_png_preserves_original_aspect(self):
        cfg, width, height = office.load_profile(self.profile)
        self.assertEqual((width, height), (75, 67))
        self.assertEqual(office.digest(cfg['logo']), 'a7d14cbb03c0837fcb297c0eed9c1d1d012acda659464744ab62bc33e17e86c0')

    def test_probe_uses_the_same_isolated_python_interpreter(self):
        completed = office.subprocess.CompletedProcess([], 0, stdout='{"available":true}')
        with patch.object(office, 'NATIVE_WORKER', self.profile), patch.object(office.subprocess, 'run', return_value=completed) as run:
            self.assertTrue(office.probe_com()['available'])
        self.assertEqual(run.call_args.args[0], [office.sys.executable, '-I', '-B', '-X', 'utf8', str(self.profile), '--probe'])

    def test_missing_com_component_is_reported_before_creating_output(self):
        info = {'office_mode': 'full', 'com_runtime': {'available': False, 'error': 'Missing COM library'}}
        with patch.object(office, 'doctor', return_value=info), patch.object(office.sys, 'platform', 'win32'):
            with self.assertRaisesRegex(ValueError, 'Missing COM library'):
                office.check_native_host(self.profile)
        self.assertFalse(self.output.exists())

    def test_com_preflight_is_independent_of_powershell(self):
        info = {'office_mode': 'full', 'com_runtime': {'available': True},
                'powershell': None, 'powershell_execution_policy': 'Restricted', 'worker_file_view': {'status': 'mismatch'}}
        with patch.object(office, 'doctor', return_value=info), patch.object(office.sys, 'platform', 'win32'):
            office.check_native_host(self.profile)

    def test_read_only_diagnosis_does_not_probe_a_native_runtime(self):
        with patch.object(office, 'office_mode', return_value='read_only'), patch.object(office.sys, 'platform', 'win32'), \
             patch.object(office, 'probe_com', side_effect=AssertionError('Native runtime queried')):
            info = office.doctor(self.profile)
            self.assertEqual(info['office_mode'], 'read_only')
            self.assertIsNone(info['office_backend'])
            self.assertIsNone(info['com_runtime'])

    def test_concurrent_pdf_blocks_entire_pair_without_overwriting(self):
        office_source = self.inputs / 'note.docx'
        preview_source = self.inputs / 'note.pdf'
        office_source.write_bytes(b'document')
        preview_source.write_bytes(b'preview')
        self.output.mkdir()
        existing = self.output / 'review.pdf'
        existing.write_bytes(b'other job')
        target = self.output / 'note.docx'
        with self.assertRaises(FileExistsError):
            office.deliver_copies([(office_source, target), (preview_source, existing)])
        self.assertFalse(target.exists())
        self.assertEqual(existing.read_bytes(), b'other job')

    def test_directory_structure_and_output_exclusion(self):
        nested = self.inputs / 'nested'
        nested.mkdir()
        package(nested / 'sample.docx')
        package(self.inputs / 'sheet.xlsx')
        nested_output = self.inputs / 'result'
        nested_output.mkdir()
        package(nested_output / 'old.pptx')
        jobs = office.collect_inputs([self.inputs], nested_output, True)
        self.assertEqual(len(jobs), 2)
        self.assertEqual(jobs[0][1].relative_to(nested_output).as_posix(), 'nested/sample.docx')

    def test_overwrite_source_or_existing_output_is_rejected(self):
        source = self.inputs / 'sample.docx'
        package(source)
        with self.assertRaisesRegex(ValueError, 'overwrite'):
            office.collect_inputs([source], self.inputs)
        self.output.mkdir()
        package(self.output / source.name)
        with self.assertRaisesRegex(ValueError, 'overwrite'):
            office.collect_inputs([source], self.output)

    def test_colliding_input_names_are_rejected(self):
        package(self.inputs / 'sample.docx')
        other = self.root / 'other'
        other.mkdir()
        package(other / 'sample.docx')
        with self.assertRaisesRegex(ValueError, 'Colliding'):
            office.collect_inputs([self.inputs / 'sample.docx', other / 'sample.docx'], self.output)

    def test_legacy_file_and_signed_or_macro_package_are_rejected(self):
        legacy = self.inputs / 'old.doc'
        legacy.write_bytes(b'old')
        with self.assertRaisesRegex(ValueError, 'Unsupported file'):
            office.collect_inputs([legacy], self.output)
        for part in ('word/vbaProject.bin', '_xmlsignatures/sig1.xml'):
            path = self.inputs / 'signed.docx'
            package(path, {part: '<signature/>' if part.endswith('.xml') else b'macro'})
            with self.subTest(part=part), self.assertRaisesRegex(ValueError, 'signed'):
                office.validate_package(path)

    def test_malformed_xml_is_detected(self):
        path = self.inputs / 'bad.docx'
        package(path, {'word/document.xml': '<unclosed>'})
        with self.assertRaises(office.ET.ParseError):
            office.validate_package(path)

    def test_word_logo_is_required_in_default_and_first_headers(self):
        path = self.inputs / 'headers.docx'
        parts = {
            'word/document.xml': '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><w:body><w:sectPr><w:headerReference w:type="default" r:id="r1"/><w:headerReference w:type="first" r:id="r2"/><w:titlePg/></w:sectPr></w:body></w:document>',
            'word/_rels/document.xml.rels': '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Target="header1.xml"/><Relationship Id="r2" Target="header2.xml"/></Relationships>',
            'word/header1.xml': '<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"><wp:docPr descr="LaplaceDocs.CompanyLogo"/></w:hdr>',
            'word/header2.xml': '<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"/>'}
        package(path, parts)
        with self.assertRaisesRegex(ValueError, 'first header'):
            office.validate_word_logo(path)
        parts['word/header2.xml'] = parts['word/header1.xml']
        package(path, parts)
        office.validate_word_logo(path)
        parts['word/header1.xml'] = parts['word/header1.xml'].replace('</w:hdr>', '<wp:docPr descr="LaplaceDocs.CompanyLogo"/></w:hdr>')
        package(path, parts)
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            office.validate_word_logo(path)

    def test_profile_does_not_accept_wrong_format_template(self):
        cfg = office.read_json(self.profile)
        cfg['word']['template'] = cfg['excel']['template']
        office.write_json(self.profile, cfg)
        with self.assertRaisesRegex(ValueError, 'Unsupported template'):
            office.load_profile(self.profile)

    @full_install
    def test_existing_templates_are_kept_without_opening_office(self):
        before = {path.name: path.read_bytes() for path in self.root.iterdir() if path.suffix in {'.dotx','.xltx','.potx'}}
        with patch.object(office, 'worker', side_effect=AssertionError('Office launched')):
            results = office.create_templates(self.profile)
        self.assertEqual(len(results), 3)
        self.assertTrue(all(item['status'] == 'existing_template_kept' for item in results))
        self.assertEqual(before, {name: (self.root / name).read_bytes() for name in before})

    def test_dry_run_creates_no_output_and_does_not_launch_office(self):
        source = self.inputs / 'sample.docx'
        package(source)
        with patch.object(office, 'worker', side_effect=AssertionError('Office launched')):
            report = office.apply([source], self.output, self.profile, dry_run=True)
        self.assertEqual(report['files'][0]['status'], 'planned')
        self.assertFalse(self.output.exists())

    def test_inspect_real_formats_is_read_only_and_detects_branding(self):
        examples = Path(__file__).resolve().parents[3] / 'docs/examples/office'
        if not examples.is_dir():
            self.skipTest('Release regression fixtures live in the source checkout')
        profile = office.SKILL / 'assets/company-profile.json'
        for folder, status in [('before', 'findings'), ('after', 'checked')]:
            source = examples / folder
            originals = {p: office.digest(p) for p in source.iterdir() if p.suffix in office.SUPPORTED}
            with patch.object(office, 'worker', side_effect=AssertionError('Office launched')):
                report = office.inspect_inputs([source], profile)
            self.assertTrue(report['read_only'])
            self.assertEqual({f['format'] for f in report['files']}, set(office.TEMPLATES))
            self.assertEqual({f['status'] for f in report['files']}, {status})
            self.assertEqual(originals, {p: office.digest(p) for p in originals})

    def test_portable_cli_paths_and_mixed_inspection_failures(self):
        source = self.inputs / 'broken.docx'
        source.write_bytes(b'unsupported document')
        sheet = self.inputs / 'legacy.xls'
        sheet.write_bytes(b'legacy')
        for platform in ('linux', 'darwin'):
            with patch.object(office.sys, 'platform', platform), patch.object(office, 'worker', side_effect=AssertionError('Office launched')):
                stdout = io.StringIO()
                with redirect_stdout(stdout):
                    self.assertEqual(office.main(['--profile', str(self.profile), 'inspect', str(self.inputs),
                                                  str(self.root / 'missing.xlsx')]), 1)
                report = json.loads(stdout.getvalue())
                self.assertEqual(len(report['files']), 3)
                self.assertTrue(all(row['status'] == 'failed' and row['error'] for row in report['files']))
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(office.main(['--profile', str(self.profile), 'apply', str(source),
                                                  '--output', str(self.output), '--dry-run']), 0)
                self.assertFalse(self.output.exists())

    @full_install
    def test_apply_reports_missing_requested_pdf_as_failure(self):
        source = self.inputs / 'sheet.xlsx'
        package(source)
        with patch.object(office, 'worker', return_value={'success': True, 'content_unchanged': True}):
            report = office.apply([source], self.output, self.profile, pdf=True)
        self.assertEqual(report['files'][0]['status'], 'failed')
        self.assertIn('PDF', report['files'][0]['error'])
        self.assertFalse((self.output / source.name).exists())

    def test_batch_reports_legacy_documents_instead_of_silently_omitting_them(self):
        package(self.inputs / 'sample.docx')
        (self.inputs / 'legacy.xls').write_bytes(b'legacy')
        report = office.apply([self.inputs], self.output, self.profile, dry_run=True)
        self.assertEqual({item['status'] for item in report['files']}, {'planned','unsupported_conversion_required'})

    @full_install
    def test_failed_content_check_keeps_source_and_withholds_output(self):
        source = self.inputs / 'sample.docx'
        package(source)
        original = source.read_bytes()
        with patch.object(office, 'worker', return_value={'success': True, 'content_unchanged': False, 'notes': []}):
            report = office.apply([source], self.output, self.profile)
        self.assertEqual(source.read_bytes(), original)
        self.assertFalse((self.output / source.name).exists())
        self.assertEqual(report['files'][0]['status'], 'failed')

    @full_install
    def test_embedded_object_change_withholds_output(self):
        source = self.inputs / 'sample.docx'
        package(source, {'word/embeddings/object1.bin': b'original'})
        def changed_worker(profile, path, *args, **kwargs):
            package(path, {'word/embeddings/object1.bin': b'changed'})
            return {'success': True, 'content_unchanged': True, 'notes': []}
        with patch.object(office, 'worker', side_effect=changed_worker):
            report = office.apply([source], self.output, self.profile)
        self.assertFalse((self.output / source.name).exists())
        self.assertIn('Embedded objects', report['files'][0]['error'])
        self.assertFalse(report['files'][0]['success'])

    @full_install
    def test_same_stem_in_different_formats_has_distinct_pdf_names(self):
        package(self.inputs / 'report.xlsx')
        package(self.inputs / 'report.pptx')
        def copy_worker(profile, path, *args, pdf=None, **kwargs):
            if pdf:
                pdf.write_bytes(b'%PDF-test-preview')
            return {'success': True, 'content_unchanged': True, 'notes': []}
        with patch.object(office, 'worker', side_effect=copy_worker):
            report = office.apply([self.inputs], self.output, self.profile, pdf=True)
        self.assertTrue(all(item['status'] == 'processed_needs_visual_review' for item in report['files']))
        self.assertEqual({Path(item['preview_pdf']).name for item in report['files']},
                         {'report.xlsx.review.pdf','report.pptx.review.pdf'})

    @full_install
    def test_existing_pdf_is_rejected_before_opening_office(self):
        package(self.inputs / 'report.xlsx')
        self.output.mkdir()
        (self.output / 'report.xlsx.review.pdf').write_bytes(b'keep')
        with patch.object(office, 'worker', side_effect=AssertionError('Office launched')):
            with self.assertRaisesRegex(ValueError, 'PDF preview would overwrite'):
                office.apply([self.inputs], self.output, self.profile, pdf=True)


if __name__ == '__main__':
    unittest.main()
