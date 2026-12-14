"""Observable packaging, provenance, and safe-install behavior."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import package_lapdex as package
import package_stickers as stickers


class PackagingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory(prefix="lapdex-unified-fixture-")
        cls.addClassCleanup(temporary.cleanup)
        cls.archive = package.build_archive(Path(temporary.name))

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="lapdex-package-test-")
        self.temp = Path(self.temporary.name)
        self.addCleanup(self.temporary.cleanup)

    def build(self):
        return self.archive

    def test_default_install_dir_uses_host_profile_and_windows_data_directory(self):
        with patch.dict(os.environ, {"LAPDEX_HOME": str(self.temp / "profile")}):
            self.assertEqual(package.default_skills_dir(), self.temp / "profile" / "skills")
        with patch.dict(os.environ, {"LAPDEX_HOME": "", "LOCALAPPDATA": str(self.temp),
                                     "LAPDEX_DATA_DIR_SUFFIX": ""}), patch.object(sys, "platform", "win32"):
            self.assertEqual(package.default_skills_dir(), self.temp / "lapdex" / "skills")

    def rewrite(self, original, replacements=None, extra=()):
        rewritten = self.temp / "changed.zip"
        replacements = replacements or {}
        with zipfile.ZipFile(original) as source, zipfile.ZipFile(rewritten, "w") as target:
            for info in source.infolist():
                target.writestr(info, replacements.get(info.filename, source.read(info)))
            for name, data in extra:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)
                    target.writestr(name, data)
        return rewritten

    def test_build_and_install_from_unrelated_working_directory(self):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts" / "package_lapdex.py"),
             "--output", str(self.temp / "dist")], cwd=self.temp,
            capture_output=True, text=True, check=True,
        )
        self.assertIn("Built:", result.stdout)
        archive = self.temp / "dist" / package.ARCHIVE_NAME
        manifest, payload = package.read_archive(archive)
        self.assertEqual(manifest["name"], "laco-laoshifu")
        self.assertNotIn("docs", {Path(name).parts[0] for name in payload})
        self.assertFalse(any("__pycache__" in name or name.endswith(".pyc") for name in payload))
        # Lapdex prunes references/ while scanning: only this entry is discovered.
        self.assertEqual([name for name in payload if name.endswith("SKILL.md")
                          and not name.startswith("references/")], ["SKILL.md"])
        bundled_workflows = {
            Path(name).parent.name for name in payload
            if name.startswith(f"{package.RESOURCE_ROOT}/skills/") and name.endswith("/SKILL.md")
        }
        self.assertEqual(bundled_workflows, set(package.SKILL_NAMES))
        memory_workflow = f"{package.RESOURCE_ROOT}/skills/laplace-learning/SKILL.md"
        self.assertIn(memory_workflow, payload)
        self.assertIn(memory_workflow.encode("utf-8"), payload["SKILL.md"])
        self.assertFalse(any("private-memory" in Path(name).parts for name in payload))
        self.assertEqual(list(archive.parent.iterdir()), [archive])
        self.assertIn(package.sha256(archive.read_bytes()), result.stdout)
        skills_dir = self.temp / "install" / "skills"
        planned = package.install_archive(archive, skills_dir, dry_run=True)
        self.assertFalse(skills_dir.exists())
        installed = package.install_archive(archive, skills_dir)
        self.assertEqual(planned, installed)
        for relative, data in payload.items():
            self.assertEqual((installed / relative).read_bytes(), data)
        # The installed KB must locate its own resources, independently of cwd.
        query = subprocess.run(
            [sys.executable, "-B", str(installed / package.RESOURCE_ROOT / "source" / "tools" / "kb.py"),
             "abbr", "硼扩散", "--json"], cwd=self.temp,
            capture_output=True, encoding="utf-8", check=True,
            env={**os.environ, "PYTHONUTF8": "1"},
        )
        self.assertIn("硼扩", query.stdout)
        self.assertIn("BK", query.stdout)
        subprocess.run(
            [sys.executable, "-B", str(installed / package.RESOURCE_ROOT / "source" / "tools" / "kb.py"),
             "verify"], cwd=self.temp, capture_output=True, encoding="utf-8", check=True,
            env={**os.environ, "PYTHONUTF8": "1"},
        )

    def test_all_sixteen_original_snapshots_keep_exact_bytes(self):
        archive = self.build()
        _, payload = package.read_archive(archive)
        original = json.loads((ROOT / "source" / "manifest.json").read_text(encoding="utf-8-sig"))
        self.assertEqual(len(original["files"]), 16)
        for record in original["files"]:
            name = f"{package.RESOURCE_ROOT}/source/" + record["path"]
            self.assertEqual(payload[name], (ROOT / "source" / record["path"]).read_bytes())
            self.assertEqual(package.sha256(payload[name]), record["sha256"])

    def test_single_root_bundle_includes_stickers_and_offline_office(self):
        archive = self.build()
        manifest, payload = package.read_archive(archive)
        self.assertEqual((manifest["version"], manifest["distribution"]), (package.VERSION, "unified"))
        with zipfile.ZipFile(archive) as source:
            package.check_plaza_members(archive, source)
            self.assertIn("SKILL.md", source.namelist())
        nested = {k.removeprefix(package.STICKER_ROOT + "/"): v for k, v in payload.items()
                  if k.startswith(package.STICKER_ROOT + "/")}
        self.assertEqual(stickers.validate_stickers(nested), 100)
        self.assertIn("【表情包】", payload["SKILL.md"].decode())
        self.assertIn(package.OFFICE_WORKER, payload)
        self.assertIn(f"{package.OFFICE_VENDOR}/comtypes/client/dynamic.py", payload)
        self.assertFalse(any(Path(name).suffix.lower() in package.WINDOWS_EXECUTABLE_SUFFIXES | {".zip", ".whl"} for name in payload))
        with self.assertRaisesRegex(ValueError, "name/version"):
            package.validate_entry(payload["SKILL.md"], "0.0.0")
        manifest["distribution"] = "plaza"
        with self.assertRaisesRegex(ValueError, "distribution"):
            package.read_archive(self.rewrite(archive, {package.MANIFEST_NAME: json.dumps(manifest).encode()}))

    def test_extracted_installer_validates_and_upgrades_with_backup(self):
        root = self.temp / "unpacked"
        with zipfile.ZipFile(self.build()) as release:
            release.extractall(root)
        skills = self.temp / "本机技能"
        cmd = [sys.executable, "-I", "-X", "utf8", "-B", str(root / "install.py"), "--skills-dir", str(skills)]
        def run(*args):
            return subprocess.run([*cmd, *args], cwd=self.temp, capture_output=True, encoding="utf-8", timeout=30)
        self.assertEqual(run("--dry-run").returncode, 0)
        self.assertFalse(skills.exists())
        old = package.install_archive(ROOT / "dist/laco-laoshifu-plaza-0.3.2.zip", skills)
        (old / "my-notes.txt").write_text("keep")
        self.assertEqual(run().returncode, 0)
        self.assertTrue((old / package.OFFICE_WORKER).is_file())
        self.assertTrue((old / package.STICKER_ROOT / "references/catalog.md").is_file())
        self.assertEqual((old / "my-notes.txt").read_text(), "keep")
        self.assertEqual(len(list(skills.glob(".laco-laoshifu.bak-*"))), 1)
        (root / "SKILL.md").write_text("changed")
        rejected = run()
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("checksum", rejected.stderr)
        self.assertNotEqual((old / "SKILL.md").read_text(encoding="utf-8"), "changed")

    def test_plaza_file_limits_and_legacy_releases(self):
        archive = ROOT / "dist/laco-laoshifu-plaza-0.3.2.zip"
        additions = [(f"notes/{n}.md", b"") for n in range(201)]
        with self.assertRaisesRegex(ValueError, "200 files"):
            package.read_archive(self.rewrite(archive, extra=additions))
        with self.assertRaisesRegex(ValueError, "Unsupported plaza entry"):
            package.read_archive(self.rewrite(archive, extra=[(".env", b"")]))
        with self.assertRaisesRegex(ValueError, "Windows executable"):
            package.read_archive(self.rewrite(archive, extra=[("references/new/tool.PS1", b"")]))
        with self.assertRaisesRegex(ValueError, "Unsupported plaza entry"):
            package.read_archive(self.rewrite(archive, extra=[(package.OFFICE_LIBRARY, b"")]))
        with self.assertRaisesRegex(ValueError, r"\.ps1"):
            package.read_archive(ROOT / "dist/laco-laoshifu-plaza-0.3.0.zip")
        old = ROOT / "dist/laco-laoshifu-lapdex-0.2.5.zip"
        self.assertEqual(package.read_archive(old)[0]["version"], "0.2.5")

    def test_full_to_plaza_upgrade_keeps_inspection_and_disables_native_commands(self):
        skills = self.temp / "skills"
        target = package.install_archive(ROOT / "dist/laco-laoshifu-lapdex-0.3.0.zip", skills)
        self.assertTrue((target / package.LEGACY_OFFICE_WORKER).is_file())
        personal = target / "notes.txt"
        personal.write_text("keep")
        archive = ROOT / "dist/laco-laoshifu-plaza-0.3.2.zip"
        package.install_archive(archive, skills, upgrade=True)
        self.assertFalse((target / package.OFFICE_WORKER).exists())
        self.assertFalse((target / package.LEGACY_OFFICE_WORKER).exists())
        self.assertFalse((target / package.OFFICE_LIBRARY).exists())
        self.assertEqual(personal.read_text(), "keep")
        # A stale unmanaged file from manual unpacking must not enable a native task.
        (target / package.OFFICE_WORKER).write_text("# stale")
        office = [sys.executable, "-X", "utf8", "-B", str(target / package.OFFICE_SCRIPT)]
        def run(*args):
            return subprocess.run([*office, *map(str, args)], cwd=self.temp, encoding="utf-8", capture_output=True)
        diagnosis = run("doctor")
        self.assertEqual(diagnosis.returncode, 0, diagnosis.stderr)
        self.assertEqual(json.loads(diagnosis.stdout)["office_mode"], "read_only")
        self.assertIsNone(json.loads(diagnosis.stdout)["powershell"])
        self.assertIsNone(json.loads(diagnosis.stdout)["office_backend"])
        source = ROOT / "docs/examples/office/before"
        output = self.temp / "proposed"
        for cmd in [("inspect", source), ("apply", source, "--output", output, "--dry-run")]:
            result = run(*cmd)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(json.loads(result.stdout)["files"]), 3)
        for cmd in [("templates",), ("apply", source, "--output", output, "--pdf")]:
            result = run(*cmd)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("完整安装包", result.stderr)
        self.assertFalse(output.exists())
        self.assertEqual(package.read_archive(self.build())[0]["distribution"], "unified")

    @unittest.skipUnless(os.name == "nt" and os.environ.get("LACO_TEST_OFFICE_COM") == "1",
                         "Set LACO_TEST_OFFICE_COM=1 to run with the desktop Office applications")
    def test_installed_full_package_applies_three_formats_without_powershell(self):
        skills = self.temp / "技能与 Office"
        old = ROOT / "dist/laco-laoshifu-lapdex-0.3.1.zip"
        package.install_archive(old, skills)
        target = package.install_archive(self.build(), skills, upgrade=True)
        self.assertFalse((target / package.LEGACY_OFFICE_WORKER).exists())
        self.assertTrue((target / package.OFFICE_VENDOR / "comtypes/__init__.py").is_file())
        inputs = ROOT / "docs/examples/office/before"
        output = self.temp / "规范化结果"
        env = dict(os.environ, PATH=str(self.temp / "empty-path"))
        def run(*args):
            process = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(target / package.OFFICE_SCRIPT), *map(str, args)],
                                     cwd=self.temp, env=env, capture_output=True, encoding="utf-8", timeout=150)
            self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
            return json.loads(process.stdout)
        info = run("doctor")
        self.assertEqual(info["office_backend"], "python_com")
        self.assertTrue(info["com_runtime"]["available"])
        before = {p: package.sha256(p.read_bytes()) for p in inputs.iterdir() if p.suffix in {".docx", ".xlsx", ".pptx"}}
        report = run("apply", inputs, "--output", output, "--pdf")
        self.assertEqual({r["format"] for r in report["files"]}, {"word", "excel", "powerpoint"})
        for record in report["files"]:
            self.assertEqual(record["backend"], "python_com")
            self.assertTrue(record["content_unchanged"] and record["success"])
            self.assertEqual(before[Path(record["input"])], record["source_sha256"])
            self.assertEqual(package.sha256(Path(record["output"]).read_bytes()), record["sha256"])
            self.assertTrue(Path(record["preview_pdf"]).read_bytes().startswith(b"%PDF-"))
        self.assertEqual(before, {p: package.sha256(p.read_bytes()) for p in before})
        self.assertTrue(all(f["status"] == "checked" for f in run("inspect", output)["files"]))

    def test_existing_build_and_install_are_preserved(self):
        archive = self.temp / "dist" / package.ARCHIVE_NAME
        archive.parent.mkdir()
        shutil.copyfile(self.build(), archive)
        original = archive.read_bytes()
        with self.assertRaises(FileExistsError):
            package.build_archive(archive.parent)
        self.assertEqual(archive.read_bytes(), original)
        self.assertEqual(package.build_archive(self.temp / "dist", force=True), archive)
        installed = package.install_archive(archive, self.temp / "skills")
        user_file = installed / "local-notes.txt"
        user_file.write_text("retain", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            package.install_archive(archive, self.temp / "skills")
        self.assertEqual(user_file.read_text(encoding="utf-8"), "retain")

    def test_output_cannot_be_written_inside_packaged_resource_trees(self):
        for name in ("source", "skills"):
            with self.subTest(directory=name), self.assertRaises(ValueError):
                package.build_archive(ROOT / name / "build-output")

    def test_corrupt_payload_and_unlisted_file_are_rejected(self):
        archive = self.build()
        changed = self.rewrite(archive, {
            f"{package.RESOURCE_ROOT}/source/README.md": b"changed"})
        with self.assertRaisesRegex(ValueError, "checksum"):
            package.read_archive(changed)
        changed = self.rewrite(ROOT / "dist/laco-laoshifu-plaza-0.3.2.zip", extra=[("unlisted.txt", b"extra")])
        with self.assertRaisesRegex(ValueError, "every payload"):
            package.read_archive(changed)

    def test_path_traversal_duplicates_case_collisions_and_links_are_rejected(self):
        archive = ROOT / "dist/laco-laoshifu-lapdex-0.3.2.zip"
        for name in ("laco-laoshifu/../escape", "/absolute", "laco-laoshifu/C:/escape",
                     "laco-laoshifu\\escape", "laco-laoshifu/SKILL.md", "laco-laoshifu/skill.md"):
            with self.subTest(name=name):
                changed = self.rewrite(archive, extra=[(name, b"extra")])
                with self.assertRaises(ValueError):
                    package.read_archive(changed)
        linked = zipfile.ZipInfo("laco-laoshifu/link")
        linked.create_system = 3
        linked.external_attr = (stat.S_IFLNK | 0o777) << 16
        changed = self.rewrite(archive, extra=[(linked, b"../outside")])
        with self.assertRaisesRegex(ValueError, "links"):
            package.read_archive(changed)

    def test_original_snapshot_cannot_be_changed_by_rewriting_bundle_manifest(self):
        archive = self.build()
        manifest, payload = package.read_archive(archive)
        name = next(name for name in payload
                    if name.startswith(f"{package.RESOURCE_ROOT}/source/references/kd/"))
        modified = b"replaced original"
        for record in manifest["files"]:
            if record["path"] == name:
                record["bytes"] = len(modified)
                record["sha256"] = package.sha256(modified)
        changed = self.rewrite(archive, {
            name: modified,
            package.MANIFEST_NAME: json.dumps(manifest).encode("utf-8"),
        })
        with self.assertRaisesRegex(ValueError, "Original snapshot"):
            package.read_archive(changed)

    def test_upgrade_replaces_managed_files_and_preserves_user_files(self):
        archive = self.build()
        skills_dir = self.temp / "skills"
        installed = package.install_archive(archive, skills_dir)
        user_note = installed / "user-overrides" / "custom-template.txt"
        user_note.parent.mkdir(parents=True, exist_ok=True)
        user_note.write_text("keep-me", encoding="utf-8")
        (installed / "SKILL.md").write_text("outdated", encoding="utf-8")

        planned = package.install_archive(archive, skills_dir, dry_run=True, upgrade=True)
        self.assertEqual(planned, installed)
        self.assertEqual((installed / "SKILL.md").read_text(encoding="utf-8"), "outdated")

        res = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts" / "package_lapdex.py"),
             "--install", str(archive), "--skills-dir", str(skills_dir), "--upgrade"],
            capture_output=True, text=True, check=True,
        )
        self.assertIn("Upgraded:", res.stdout)
        self.assertNotEqual((installed / "SKILL.md").read_text(encoding="utf-8"), "outdated")
        self.assertEqual(user_note.read_text(encoding="utf-8"), "keep-me")
        self.assertEqual([p.name for p in skills_dir.iterdir()], [package.SKILL_NAME])


if __name__ == "__main__":
    unittest.main()
