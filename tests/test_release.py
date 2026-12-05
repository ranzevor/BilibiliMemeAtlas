"""Provider-neutral local release byte-contract tests."""
from __future__ import annotations

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from package import build_archive
import package as package_module
import validate as validate_module
from release import (ReleaseError, describe, expected_checksums,
                     prepare_installable_request, prepare_request, read_json,
                     verify_installable_observation)
import release as release_module
from test_contracts import copy_project_fixture


class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = tempfile.TemporaryDirectory()
        cls.base = Path(cls.fixture.name)
        cls.assets = cls.base / "assets"
        cls.assets.mkdir()
        cls.version = json.loads(
            (ROOT / "references" / "metadata.json").read_text(encoding="utf-8"))["version"]
        cls.notes = cls.base / "notes.md"
        cls.notes.write_bytes((
            f"# v{cls.version} — 本地发行字节合同\n\n"
            "用于生成发行请求的说明。\n"
        ).encode("utf-8"))
        cls.archive = cls.assets / f"bilibili-meme-atlas-v{cls.version}.zip"
        cls.archive_report = build_archive(ROOT, cls.archive)
        provisional = {
            "package": {
                "kind": "skill_zip",
                "name": cls.archive.name,
                "sha256": cls.archive_report["sha256"],
            }
        }
        cls.checksums = cls.assets / f"SHA256SUMS-v{cls.version}.txt"
        cls.checksums.write_bytes(expected_checksums(provisional))
        cls.manifest = describe(ROOT, cls.notes, cls.assets)
        cls.repository, cls.revision = "example/bilibili-meme-atlas", "a" * 40
        request = prepare_installable_request(
            cls.manifest, ROOT, cls.notes, cls.repository, cls.revision, cls.assets)
        cls.observation = {
            "tag": request["tag"], "draft": False, "prerelease": False,
            "repository": request["repository"], "tag_target": request["source_revision"],
            "assets": [
                {"name": row["name"], "size": row["bytes"],
                 "digest": "sha256:" + row["sha256"]}
                for row in request["assets"]
            ],
        }

    def installable(self, manifest=None, observation=None, source_root=ROOT, assets_dir=None):
        return verify_installable_observation(
            manifest, source_root, None, observation or self.observation,
            self.repository, self.revision, assets_dir or self.assets)

    @classmethod
    def tearDownClass(cls):
        cls.fixture.cleanup()

    def test_describe_and_construct_complete_release(self):
        manifest = self.manifest
        self.assertEqual(manifest["version"], self.version)
        self.assertEqual(manifest["package"]["kind"], "skill_zip")
        request = prepare_request(manifest, ROOT, self.notes, self.assets)
        self.assertEqual({row["name"] for row in request["assets"]},
                         {self.archive.name, self.checksums.name})
        self.assertEqual(request["tag"], "v" + self.version)

    def test_release_description_rejects_source_change_during_capture(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "source"
            copy_project_fixture(source)
            original_scan = package_module._scan_project
            calls = 0

            def change_before_second_scan(root):
                nonlocal calls
                calls += 1
                if calls == 2:
                    (source / "references" / "schema.json").write_text(
                        "not json\n", encoding="utf-8")
                return original_scan(root)

            with patch(
                    "package._scan_project",
                    side_effect=change_before_second_scan):
                with self.assertRaisesRegex(ValueError, "捕获期间"):
                    describe(source, self.notes)

    def test_fixed_manifest_installation_is_independent_of_new_source_rules(self):
        with patch.object(
                validate_module, "PROJECT_FILES",
                validate_module.PROJECT_FILES | {"docs/new-maintenance.md"}):
            self.assertTrue(self.installable(manifest=self.manifest)["installable"])
        with patch("build.projections", side_effect=ValueError("new projection rules")):
            self.assertTrue(self.installable(manifest=self.manifest)["installable"])

    def test_prepare_reads_current_notes_without_comparing_previous_metadata(self):
        with tempfile.TemporaryDirectory() as temporary:
            notes = Path(temporary) / "notes.md"
            text = "# Revised title\r\n\r\nRevised release text.\r\n"
            notes.write_bytes(text.encode("utf-8"))
            result = prepare_request(self.manifest, ROOT, notes, self.assets)
            self.assertEqual(result["name"], "Revised title")
            self.assertEqual(result["body"], text)

    def test_installation_needs_no_title_or_body_at_real_cli_entry(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            observed = base / "observed.json"
            args = ["verify-installable-release", "--metadata", str(observed),
                    "--assets-dir", str(self.assets), "--repository", self.repository,
                    "--source-revision", self.revision]
            for text in ({}, {"name": "先前标题", "body": "说明\r\n"},
                         {"name": "修改后标题", "body": "与原稿无关"}):
                with self.subTest(text=text):
                    observed.write_text(json.dumps({**self.observation, **text}),
                                        encoding="utf-8")
                    output = StringIO()
                    with redirect_stdout(output):
                        self.assertEqual(release_module.main(args), 0)
                    result = json.loads(output.getvalue())
                    self.assertEqual(result["result"], "MATCH")
                    self.assertTrue(result["installable"])
            fixed = {key: value for key, value in self.manifest.items()
                     if key not in {"notes", "title"}}
            manifest = base / "manifest.json"
            manifest.write_text(json.dumps(fixed), encoding="utf-8")
            output = StringIO()
            with redirect_stdout(output):
                code = release_module.main([
                    *args, "--manifest", str(manifest),
                    "--notes", str(base / "missing.md"),
                ])
            self.assertEqual(code, 0)
            self.assertTrue(json.loads(output.getvalue())["installable"])

    def test_installation_preserves_repository_tag_status_and_asset_checks(self):
        assets = self.observation["assets"]
        for change in (
            {"repository": "other/project"}, {"tag_target": "b" * 40},
            {"tag": "v0.0.0"}, {"draft": True}, {"prerelease": True},
            {"assets": assets[:-1]},
            {"assets": [{**assets[0], "size": assets[0]["size"] + 1}, assets[1]]},
            {"assets": [{**assets[0], "digest": "sha256:" + "0" * 64}, assets[1]]},
            {"assets": [{"name": item["name"]} for item in assets]},
        ):
            with self.subTest(change=change), self.assertRaises(ReleaseError):
                self.installable(observation={**self.observation, **change})

    def test_source_only_release_has_no_assets(self):
        manifest = describe(ROOT, self.notes)
        self.assertEqual(manifest["package"], {"kind": "source_only"})
        request = prepare_request(manifest, ROOT, self.notes)
        self.assertEqual(request["assets"], [])
        bound_request = prepare_installable_request(
            manifest, ROOT, self.notes, self.repository, self.revision, self.assets)
        self.assertEqual({row["name"] for row in bound_request["assets"]},
                         {self.archive.name, self.checksums.name})
        with self.assertRaises(ReleaseError):
            self.installable(manifest=manifest)

    def test_changed_source_or_archive_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            source = base / "bilibili-meme-atlas"
            copy_project_fixture(source)
            skill = source / "SKILL.md"
            skill.write_bytes(skill.read_bytes() + b"\n")
            with self.assertRaisesRegex(ReleaseError, "源码快照身份不一致"):
                self.installable(manifest=self.manifest, source_root=source)
            with self.assertRaises(ValueError):
                self.installable(source_root=source)
            assets = base / "assets"
            shutil.copytree(self.assets, assets)
            archive = assets / self.archive.name
            archive.write_bytes(archive.read_bytes() + b"changed")
            with self.assertRaises(ReleaseError):
                self.installable(assets_dir=assets)

    def test_duplicate_metadata_and_unknown_manifest_fields_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "observed.json"
            path.write_text('{"tag":"a","tag":"b"}', encoding="utf-8")
            with self.assertRaises(ReleaseError):
                read_json(path)
        with self.assertRaises(ReleaseError):
            self.installable(manifest={**self.manifest, "repository": "example/project"})

    def test_checksum_file_is_strict_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            assets = Path(temporary) / "assets"
            shutil.copytree(self.assets, assets)
            checksum = assets / self.checksums.name
            checksum.write_bytes(checksum.read_bytes().replace(b"\n", b"\r\n"))
            described = describe(ROOT, self.notes, assets)
            self.assertEqual(described["package"], self.manifest["package"])
            request = prepare_request(self.manifest, ROOT, self.notes, assets)
            checksum_row = next(row for row in request["assets"] if row["name"] == checksum.name)
            self.assertEqual(checksum_row["bytes"], len(checksum.read_bytes()))
            with self.assertRaisesRegex(ReleaseError, "发行资产字节不一致"):
                self.installable(assets_dir=assets)



if __name__ == "__main__":
    unittest.main()
