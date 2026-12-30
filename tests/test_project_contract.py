"""Self-contained Skill, corpus, interface, and content-boundary checks."""
from __future__ import annotations

from pathlib import Path
import json
import re
import shutil
import stat
import struct
import sys
import tempfile
import unittest
from zipfile import ZipFile
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from atlas import load_catalogue
from build import projections
from package import build_archive, source_files
from validate import (PROJECT_FILES, allowed_project_path, expected_rights_registry,
                      validate_interface, validate_project_files,
                      validate_rights_registry, validate_schema_contracts,
                      validate_skill)
from test_contracts import copy_project_fixture

AUTHORED_INTERFACE = (
    'interface:\n'
    '  display_name: "B站热梗知识库"\n'
    '  short_description: "检索B站历史热梗与弹幕表达，核对出处、传播和适用语境"\n'
    '  default_prompt: "使用 $bilibili-meme-atlas 解释这些B站热梗的含义、出处和合适用法，并给出可核验来源。"\n'
    '  icon_small: "./assets/icon.png"\n'
    '  icon_large: "./assets/icon.png"\n'
    'policy:\n'
    '  allow_implicit_invocation: true\n')


def png_rgba_pixels(path):
    body = Path(path).read_bytes()
    if not body.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("not PNG")
    offset = 8
    chunks = []
    image_data = []
    while offset < len(body):
        length = struct.unpack(">I", body[offset:offset + 4])[0]
        name = body[offset + 4:offset + 8]
        data = body[offset + 8:offset + 8 + length]
        chunks.append((name, data))
        if name == b"IDAT":
            image_data.append(data)
        offset += length + 12
    header = next(data for name, data in chunks if name == b"IHDR")
    width, height, depth, color, compression, filtering, interlace = struct.unpack(
        ">IIBBBBB", header)
    if (depth, color, compression, filtering, interlace) != (8, 6, 0, 0, 0):
        raise ValueError("not non-interlaced RGBA8")
    raw = zlib.decompress(b"".join(image_data))
    stride = width * 4
    previous = bytearray(stride)
    pixels = []

    def paeth(a, b, c):
        estimate = a + b - c
        distances = (abs(estimate - a), abs(estimate - b),
                     abs(estimate - c))
        return (a, b, c)[distances.index(min(distances))]

    cursor = 0
    for _row in range(height):
        method = raw[cursor]
        encoded = raw[cursor + 1:cursor + 1 + stride]
        cursor += stride + 1
        decoded = bytearray(stride)
        for index, value in enumerate(encoded):
            left = decoded[index - 4] if index >= 4 else 0
            above = previous[index]
            upper_left = previous[index - 4] if index >= 4 else 0
            if method == 0:
                predictor = 0
            elif method == 1:
                predictor = left
            elif method == 2:
                predictor = above
            elif method == 3:
                predictor = (left + above) // 2
            elif method == 4:
                predictor = paeth(left, above, upper_left)
            else:
                raise ValueError("unknown PNG filter")
            decoded[index] = (value + predictor) & 0xff
        pixels.extend(tuple(decoded[i:i + 4])
                      for i in range(0, stride, 4))
        previous = decoded
    return width, height, pixels


class ProjectContractTests(unittest.TestCase):
    def test_source_requirements_are_not_relaxed_for_older_software_versions(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "bilibili-meme-atlas"
            copy_project_fixture(root)
            names = ("AGENT_INSTALL.md", ".github/dependabot.yml")
            for name in names:
                (root / name).unlink()
            path = root / "references/metadata.json"
            metadata = json.loads(path.read_bytes())
            for version in ("0.1.0", "0.1.1", "0.2.0"):
                metadata["version"] = version
                path.write_bytes((json.dumps(
                    metadata, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
                errors = validate_project_files(root)
                self.assertTrue(any("AGENT_INSTALL.md" in error for error in errors))
                self.assertTrue(any("dependabot.yml" in error for error in errors))
            for name in names:
                (root / name).write_bytes((ROOT / name).read_bytes())
            (root / "LICENSE").unlink()
            self.assertTrue(any("LICENSE" in error for error in validate_project_files(root)))
            (root / "scripts/unregistered.py").write_bytes(b"pass\n")
            self.assertTrue(any("未登记文件" in error for error in validate_project_files(root)))

    def test_complete_skill_is_exactly_whitelisted(self):
        actual = set(source_files(ROOT))
        self.assertEqual(validate_project_files(ROOT), [])
        self.assertTrue(PROJECT_FILES <= actual)
        self.assertTrue(all(allowed_project_path(path) for path in actual))
        self.assertTrue(all(re.fullmatch(r"references/[0-9]{4}-[0-9]{4}\.json", path)
                            for path in actual - PROJECT_FILES))
        self.assertTrue(all(stat.S_ISREG((ROOT / path).stat().st_mode) for path in actual))

    def test_root_git_management_entry_is_excluded_from_product_bytes(self):
        for shape in ("clone", "worktree"):
            with self.subTest(shape=shape), tempfile.TemporaryDirectory() as temp:
                root = Path(temp) / "bilibili-meme-atlas"
                copy_project_fixture(root)
                if shape == "clone":
                    git = root / ".git"
                    git.mkdir()
                    (git / "HEAD").write_text(
                        "ref: refs/heads/main\n", encoding="utf-8")
                else:
                    (root / ".git").write_text(
                        "gitdir: ../.git/worktrees/bilibili-meme-atlas\n",
                        encoding="utf-8")
                self.assertEqual(validate_project_files(root), [])
                files = source_files(root)
                self.assertFalse(any(
                    name == ".git" or name.startswith(".git/")
                    for name in files))
                archive = Path(temp) / (shape + ".zip")
                build_archive(root, archive)
                with ZipFile(archive) as zipped:
                    self.assertFalse(any(
                        name.removeprefix("bilibili-meme-atlas/") == ".git"
                        or name.removeprefix(
                            "bilibili-meme-atlas/").startswith(".git/")
                        for name in zipped.namelist()))

    def test_nested_or_malformed_git_entry_is_not_ignored(self):
        with tempfile.TemporaryDirectory() as temp:
            nested = Path(temp) / "nested"
            copy_project_fixture(nested)
            (nested / "docs" / ".git").mkdir()
            (nested / "docs" / ".git" / "HEAD").write_text(
                "synthetic\n", encoding="utf-8")
            self.assertTrue(validate_project_files(nested))
            with self.assertRaises(ValueError):
                source_files(nested)

            malformed = Path(temp) / "malformed"
            copy_project_fixture(malformed)
            (malformed / ".git").write_text(
                "not a worktree management file\n", encoding="utf-8")
            self.assertTrue(validate_project_files(malformed))
            with self.assertRaises(ValueError):
                source_files(malformed)

    def test_skill_and_interface_validate_together(self):
        self.assertEqual(validate_skill(ROOT), [])
        self.assertEqual(validate_interface(ROOT), [])
        self.assertEqual(validate_schema_contracts(ROOT), [])

    def test_published_schemas_cannot_be_malformed_or_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "bilibili-meme-atlas"
            copy_project_fixture(root)
            entry_schema = root / "references" / "schema.json"
            entry_schema.write_text("not json\n", encoding="utf-8")
            self.assertTrue(validate_schema_contracts(root))
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "bilibili-meme-atlas"
            copy_project_fixture(root)
            source_schema = root / "references" / "sources.schema.json"
            value = json.loads(source_schema.read_text(encoding="utf-8"))
            value["items"]["properties"]["access_level"]["enum"] = ["full"]
            source_schema.write_text(
                json.dumps(value, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8")
            self.assertTrue(validate_schema_contracts(root))

    def test_authored_interface_is_canonical(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "bilibili-meme-atlas"
            shutil.copytree(ROOT / "agents", root / "agents")
            shutil.copytree(ROOT / "assets", root / "assets")
            path = root / "agents" / "openai.yaml"
            self.assertEqual(path.read_text(encoding="utf-8"), AUTHORED_INTERFACE)
            self.assertEqual(validate_interface(root), [])

    def test_interface_rejects_schema_path_and_semantic_drift(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "bilibili-meme-atlas"
            shutil.copytree(ROOT / "agents", root / "agents")
            shutil.copytree(ROOT / "assets", root / "assets")
            path = root / "agents" / "openai.yaml"
            original = AUTHORED_INTERFACE
            mutations = {
                "missing interface field": original.replace('  icon_large: "./assets/icon.png"\n', ''),
                "extra interface field": original.replace('policy:\n', '  theme: "dark"\npolicy:\n'),
                "external icon": original.replace('  icon_small: "./assets/icon.png"', '  icon_small: "https://example.invalid/icon.png"'),
                "path escape": original.replace('  icon_small: "./assets/icon.png"', '  icon_small: "../assets/icon.png"'),
                "different in-tree icon": original.replace('  icon_small: "./assets/icon.png"', '  icon_small: "./assets/cover.webp"'),
                "plain string": original.replace('  display_name: "B站热梗知识库"', '  display_name: B站热梗知识库'),
                "noncanonical icon path": original.replace('  icon_small: "./assets/icon.png"', '  icon_small: "assets/icon.png"'),
                "extra policy field": original + '  undefined_option: false\n',
                "implicit invocation disabled": original.replace('allow_implicit_invocation: true', 'allow_implicit_invocation: false'),
                "display name drift": original.replace('B站热梗知识库', 'B站热梗百科'),
                "description drift": original.replace('适用语境', '当前热度'),
                "prompt drift": original.replace('可核验来源', '相关线索'),
            }
            for label, text in mutations.items():
                path.write_text(text, encoding="utf-8")
                with self.subTest(label=label):
                    self.assertTrue(validate_interface(root))

    def test_corpus_summary_and_every_source_has_a_consumer(self):
        entries, sources, metadata = load_catalogue(ROOT)
        summary = json.loads((ROOT / "references" / "corpus-summary.json").read_text(encoding="utf-8"))
        statistics = summary["statistics"]
        self.assertEqual(statistics["entries"], len(entries))
        self.assertEqual(statistics["sources"], len(sources))
        self.assertEqual(statistics["version"], metadata["version"])
        self.assertEqual(statistics["knowledge_cutoff"], metadata["knowledge_cutoff"])
        self.assertEqual(set(summary["source_files"]), {
            path.name for path in (ROOT / "references").glob("[0-9]*-[0-9]*.json")
        } | {"sources.json", "metadata.json"})
        statuses = {row["evidence_status"] for row in entries}
        self.assertTrue({"verified", "partial"}.issubset(statuses))
        self.assertLessEqual(statuses, {"verified", "partial", "candidate"})
        used = {ref["source_id"] for row in entries for ref in row["evidence"]}
        self.assertEqual(used, set(sources))

    def test_every_published_entry_defines_self_describing_play_guide(self):
        entries, _, _ = load_catalogue(ROOT)
        ids = {row["id"] for row in entries}
        published = [row for row in entries if row["evidence_status"] != "candidate"]
        self.assertTrue(published)
        id_ref = re.compile(r"[(\uFF08]((?:early|mid|recent|extra)-[a-z0-9-]+)[)\uFF09]")
        for row in published:
            usage = row["usage"]
            mode = usage.get("play_mode")
            with self.subTest(entry=row["id"]):
                self.assertIn(mode, {"direct", "cue_only", "explain_only"})
                self.assertTrue(usage.get("how"))
                self.assertTrue(row.get("tags"))
                if row.get("relations"):
                    self.assertTrue(usage.get("distinguish"))
                if mode in {"direct", "cue_only"}:
                    self.assertTrue(usage.get("when"))
                    self.assertEqual(set(usage.get("forms", {})), {"danmaku", "comment", "reply"})
                else:
                    self.assertNotIn("forms", usage)
                for note in usage.get("distinguish", []):
                    for match in id_ref.finditer(note):
                        ref = match.group(1)
                        self.assertIn(ref, ids)
                        self.assertNotEqual(ref, row["id"])

    def test_recent_ai_subject_entries_and_platform_sources_are_available(self):
        entries, sources, _ = load_catalogue(ROOT)
        by_id = {row["id"]: row for row in entries}
        self.assertIn("AI时代", by_id["recent-human-vibe"]["origin"]["summary"])
        self.assertIn("2026年春晚", by_id["recent-real-person"]["meaning"])
        self.assertIn("参与直播", by_id["recent-real-person"]["meaning"])
        self.assertIn("共同在场", by_id["recent-real-person"]["meaning"])
        self.assertTrue(any("造梗机器" in source["title"] for source in sources.values()))
        self.assertTrue(any("bilibili.com" in source["url"] for source in sources.values()))

    def test_user_facing_docs_do_not_embed_release_sha256_values(self):
        concrete = re.compile(r"(?<![A-Za-z0-9])[a-f0-9]{64}(?![A-Za-z0-9])")
        paths = [ROOT / name for name in (
            "README.md", "SKILL.md", "AGENT_INSTALL.md", "CONTENT_RIGHTS.md", "CONTRIBUTING.md",
            "CODE_OF_CONDUCT.md", "SECURITY.md",
        )]
        paths.extend(sorted((ROOT / "docs").glob("*.md")))
        for path in paths:
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                self.assertIsNone(concrete.search(path.read_text(encoding="utf-8")))

    def test_rights_registry_matches_assets_and_sources(self):
        self.assertEqual(validate_rights_registry(ROOT), [])
        observed = json.loads(
            (ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        self.assertEqual(observed, expected_rights_registry(ROOT))
        self.assertEqual(len(observed["sources"]),
                         len(json.loads((ROOT / "references" / "sources.json").read_text(encoding="utf-8"))))
        self.assertEqual({row["path"] for row in observed["assets"]}, {
            "assets/cover.webp", "assets/icon.png",
        })

    def test_skill_frontmatter_and_runtime_contract(self):
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        frontmatter, body = text.split("---\n", 2)[1:]
        fields = dict(line.split(": ", 1) for line in frontmatter.splitlines())
        self.assertEqual(set(fields), {"name", "description"})
        self.assertEqual(fields["name"], "bilibili-meme-atlas")
        self.assertTrue(1 <= len(json.loads(fields["description"])) <= 1024)
        self.assertIn("Python 3.10+", body)

    def test_readme_brand_assets_and_local_links_resolve(self):
        required_assets = {"cover.webp", "icon.png"}
        badges = {
            "https://img.shields.io/badge/Python-3.10%2B-blue.svg",
            "https://img.shields.io/badge/License-MIT-yellow.svg",
        }
        for relative in ("README.md", "docs/README.en.md"):
            path = ROOT / relative
            text = path.read_text(encoding="utf-8")
            with self.subTest(path=relative):
                self.assertTrue(all(name in text for name in required_assets))
                self.assertTrue(all(url in text for url in badges))
            candidates = re.findall(
                r"(?<!!)\[[^]]*\]\(([^)]+)\)|<img[^>]+src=\"([^\"]+)\"",
                text)
            for link, image in candidates:
                target = (link or image).split("#", 1)[0]
                if not target or target.startswith(("https://", "http://", "mailto:")):
                    continue
                with self.subTest(path=relative, target=target):
                    self.assertTrue((path.parent / target).resolve().is_file())
        english = (ROOT / "docs" / "README.en.md").read_text(encoding="utf-8")
        for label in ("Catalogue (Chinese)", "Maintenance (Chinese)",
                      "Verification (Chinese)", "Dependencies (Chinese)"):
            self.assertIn(label, english)
        width, height, pixels = png_rgba_pixels(ROOT / "assets" / "icon.png")
        self.assertEqual((width, height), (512, 512))
        self.assertIn((223, 223, 223, 255), pixels)
        self.assertIn((155, 155, 155, 255), pixels)
        self.assertIn((46, 201, 176, 255), pixels)
        self.assertTrue(any(pixel[3] == 0 for pixel in pixels))
        self.assertTrue(any(pixel[3] == 255 for pixel in pixels))
        rights = (ROOT / "CONTENT_RIGHTS.md").read_text(encoding="utf-8")
        for name in required_assets:
            self.assertIn(f"assets/{name}", rights)

    def test_pr_merge_group_and_main_commit_checks_are_read_only(self):
        workflows = ROOT / ".github" / "workflows"
        self.assertEqual(
            {path.name for path in workflows.iterdir()},
            {"verify.yml", "local-lifecycle-verify.yml", "release-byte-verify.yml"})
        forbidden = (
            "self-hosted", "contents: write", "secrets.", "actions/upload",
            "git push", "gh release", "curl ", "wget ", "pull_request_target:",
        )
        for path in workflows.iterdir():
            text = path.read_text(encoding="utf-8")
            with self.subTest(path=path.name):
                self.assertIn("workflow_dispatch:", text)
                self.assertIn('  push:\n    branches: ["main"]\n', text)
                self.assertIn('  merge_group:\n    types: [checks_requested]\n    branches: ["main"]\n', text)
                self.assertIn("${{ github.event_name == 'push' && github.sha || github.ref }}", text)
                sha_check = (
                    "      - name: Verify checked-out event SHA\n"
                    "        if: ${{ github.event_name == 'push' || github.event_name == 'merge_group' }}\n"
                    "        shell: bash\n"
                    '        run: test "$(git rev-parse HEAD)" = "$GITHUB_SHA"\n')
                self.assertEqual(text.count(sha_check), 1)
                self.assertLess(text.index("uses: actions/checkout@"), text.index(sha_check))
                self.assertLess(text.index(sha_check), text.index("uses: actions/setup-python@"))
                expected_branches = '  pull_request:\n    branches: ["main", "release/v0.1.5-queue-item-*", "fix/v0.1.5-duplicate-source-reference", "fix/v0.1.5-duplicate-source-reference-rebuild", "feat/governance-pr-metadata-gate"]\n'
                self.assertIn(expected_branches, text)
                self.assertIn('    types: [opened, reopened, synchronize, edited, ready_for_review]', text)
                self.assertIn("  contents: read", text)
                if path.name == "verify.yml":
                    self.assertIn("runs-on: ${{ matrix.os }}", text)
                    self.assertIn('os: ["ubuntu-24.04", "windows-2022"]', text)
                    self.assertIn('PYTHONUTF8: "1"', text)
                    self.assertIn('node .github/scripts/governance_gate.cjs event-git', text)
                    self.assertIn('node .github/scripts/governance_gate.cjs event-current', text)
                    self.assertIn('  pull-requests: read', text)
                    self.assertIn("  cancel-in-progress: ${{ github.event_name == 'pull_request' }}", text)
                    self.assertIn('fetch-depth: 0', text)
                    self.assertEqual(text.count('name: Test governance policy regressions'), 1)
                else:
                    self.assertIn("runs-on: ubuntu-24.04", text)
                    self.assertIn("  cancel-in-progress: false", text)
                self.assertIn('python: ["3.10", "3.13"]', text)
                actions = re.findall(
                    r"^[ \t]*(?:-[ \t]+)?uses:[ \t]*(\S+)(?:[ \t]+#.*)?[ \t]*$", text, re.MULTILINE)
                self.assertEqual(len(actions), 2)
                self.assertEqual(
                    {action.split("@", 1)[0] for action in actions},
                    {"actions/checkout", "actions/setup-python"})
                for action in actions:
                    self.assertRegex(
                        action, r"^actions/(?:checkout|setup-python)@[0-9a-f]{40}\Z")
                self.assertIn("python-version: ${{ matrix.python }}", text)
                self.assertIn("run: python -VV", text)
                self.assertIn("persist-credentials: false", text)
                self.assertFalse(any(fragment in text for fragment in forbidden))

    def test_cache_directories_are_rejected_not_packaged(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "bilibili-meme-atlas"
            copy_project_fixture(root)
            cache = root / "scripts" / "__pycache__"
            cache.mkdir()
            (cache / "atlas.pyc").write_bytes(b"synthetic")
            errors = validate_project_files(root)
            self.assertTrue(any("缓存目录" in error for error in errors))

    def test_future_shard_is_part_of_the_valid_project_boundary(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "bilibili-meme-atlas"
            copy_project_fixture(root)
            shard = root / "references" / "2027-2031.json"
            shard.write_text("[]\n", encoding="utf-8")
            self.assertEqual(validate_project_files(root), [])
            for name, body in projections(root).items():
                (root / name).write_bytes(body.encode("utf-8"))
            self.assertIn("references/2027-2031.json", source_files(root))



    def test_early_people_die_game_anime_and_bilibili_evidence_are_distinct(self):
        entries, sources, _ = load_catalogue(ROOT)
        item = next(row for row in entries if row["id"] == "early-people-die")
        refs = {ref["source_id"]: ref["claims"] for ref in item["evidence"]}
        article = sources["early-src-people-die-acg17-2019"]
        video = sources["early-src-people-die-bili-2017"]
        self.assertEqual(refs[article["id"]], ["meaning", "origin"])
        self.assertEqual(article["access_level"], "full")
        self.assertIn("2004年", article["supports"])
        self.assertIn("2006年", article["supports"])
        self.assertEqual(refs[video["id"]], ["platform_usage"])
        self.assertEqual(video["access_level"], "metadata")
        self.assertIn("2017年6月10日", video["supports"])
        self.assertEqual(item["evidence_status"], "partial")

    def test_early_power_five_original_and_platform_title_evidence_are_separate(self):
        entries, sources, _ = load_catalogue(ROOT)
        item = next(row for row in entries if row["id"] == "early-power-five")
        by_source = {ref["source_id"]: ref["claims"] for ref in item["evidence"]}
        official = sources["early-src-powerfive-dragonball-official-2021"]
        bilibili = sources["early-src-powerfive-bili-2013"]
        self.assertEqual(by_source[official["id"]], ["origin"])
        self.assertEqual(official["access_level"], "full")
        self.assertIn("第195回", official["supports"])
        self.assertEqual(by_source[bilibili["id"]], ["platform_usage"])
        self.assertEqual(bilibili["access_level"], "metadata")
        self.assertIn("2013年7月14日", bilibili["supports"])
        self.assertEqual(item["evidence_status"], "partial")

    def test_early_red_blue_cp_2016_video_is_a_cross_work_title_not_an_origin_date(self):
        entries, sources, _ = load_catalogue(ROOT)
        item = next(row for row in entries if row["id"] == "early-red-blue-cp")
        refs = {ref["source_id"]: ref["claims"] for ref in item["evidence"]}
        record = sources["early-src-red-blue-bili-2016"]
        self.assertEqual(refs[record["id"]], ["platform_usage"])
        self.assertEqual(record["access_level"], "metadata")
        self.assertIn("2016年7月14日", record["supports"])
        self.assertIn("《三年E班》《K》《黑子的篮球》", record["supports"])
        self.assertIsNone(item["origin"]["date"])
        self.assertEqual(item["evidence_status"], "partial")

    def test_early_tokiomi_official_story_fanfiction_and_video_are_not_equated(self):
        entries, sources, _ = load_catalogue(ROOT)
        item = next(row for row in entries if row["id"] == "early-tokiomi-fault")
        refs = {ref["source_id"]: ref["claims"] for ref in item["evidence"]}
        official = sources["early-src-tokiomi-fate-zero-ep15-official"]
        fanfic = sources["early-src-tokiomi-fanfic-jjwxc-2012"]
        video = sources["early-src-tokiomi-bili-2021"]
        self.assertEqual(refs[official["id"]], ["origin"])
        self.assertEqual(refs[fanfic["id"]], ["meaning"])
        self.assertEqual(refs[video["id"]], ["platform_usage"])
        self.assertEqual(official["access_level"], "full")
        self.assertEqual(fanfic["access_level"], "full")
        self.assertEqual(video["access_level"], "metadata")
        self.assertIn("最新更新", fanfic["supports"])
        self.assertIsNone(item["origin"]["date"])
        self.assertEqual(item["evidence_status"], "partial")

    def test_early_wind_noisy_official_japanese_scene_and_chinese_use_are_distinct(self):
        entries, sources, _ = load_catalogue(ROOT)
        item = next(row for row in entries if row["id"] == "early-wind-noisy")
        refs = {ref["source_id"]: ref["claims"] for ref in item["evidence"]}
        official = sources["early-src-wind-sunrise-official"]
        jp = sources["early-src-wind-jp-qa-2012"]
        bili = sources["early-src-wind-bili-2019"]
        self.assertEqual(refs[official["id"]], ["origin"])
        self.assertEqual(refs[jp["id"]], ["origin"])
        self.assertEqual(refs[bili["id"]], ["meaning", "platform_usage"])
        self.assertEqual([official["access_level"], jp["access_level"], bili["access_level"]], ["full"] * 3)
        self.assertIn("今日は風が騒がしいな", official["supports"])
        self.assertIn("2019年5月5日", bili["supports"])
        self.assertIsNone(item["origin"]["date"])
        self.assertEqual(item["evidence_status"], "partial")

    def test_early_abandon_treatment_keeps_origin_unconfirmed_and_bilibili_use_scoped(self):
        entries, sources, _ = load_catalogue(ROOT)
        item = next(row for row in entries if row["id"] == "early-abandon-treatment")
        refs = {ref["source_id"]: set(ref["claims"]) for ref in item["evidence"]}
        self.assertIn("meaning", refs["early-src-2013-luoyang-three-word"])
        self.assertIn("origin", refs["early-src-2013-hnr-yang-origin"])
        self.assertIn("origin", refs["early-src-2013-chinanews-treatment-story"])
        self.assertIn("origin", refs["early-src-2009-cctv-wangyin-report"])
        self.assertIn("platform_usage", refs["early-src-2013-bilibili-makoto-mobius"])
        bilibili = sources["early-src-2013-bilibili-makoto-mobius"]
        self.assertEqual(bilibili["access_level"], "metadata")
        self.assertIn("未读取视频", bilibili["limitations"])
        self.assertIn("2013年11月15日", bilibili["supports"])
        self.assertIsNone(item["origin"]["date"])
        self.assertEqual(item["origin"]["precision"], "unknown")
        self.assertEqual(item["evidence_status"], "partial")


    def test_early_airdrop_has_dated_bilibili_comment_and_full_semantic_sources(self):
        entries, sources, _ = load_catalogue(ROOT)
        item = next(row for row in entries if row["id"] == "early-airdrop")
        refs = {ref["source_id"]: set(ref["claims"]) for ref in item["evidence"]}

        cross_post = sources["early-src-airdrop-2015"]
        self.assertEqual(cross_post["access_level"], "full")
        self.assertIn("date", refs[cross_post["id"]])
        self.assertIn("platform_usage", refs[cross_post["id"]])
        self.assertNotIn("origin", refs[cross_post["id"]])
        self.assertIn("2015年7月29日", cross_post["supports"])
        self.assertIn("原始B站评论链接", cross_post["limitations"])

        yilin = sources["early-src-airdrop-yilin-2016"]
        self.assertEqual(yilin["access_level"], "full")
        self.assertIn("meaning", refs[yilin["id"]])
        self.assertIn("空难现场", yilin["supports"])

        research = sources["early-src-airdrop-language-strategy-2016"]
        self.assertEqual(research["access_level"], "full")
        self.assertIn("meaning", refs[research["id"]])
        self.assertIn("2015年1月至2016年7月", research["supports"])

        bili = sources["early-src-airdrop-bili-2018"]
        self.assertEqual(bili["source_type"], "primary")
        self.assertEqual(bili["access_level"], "full")
        self.assertIn("meaning", refs[bili["id"]])
        self.assertIn("platform_usage", refs[bili["id"]])
        self.assertIn("空降坐标", bili["supports"])
        self.assertIn("空降指挥部", bili["supports"])

        self.assertIsNone(item["origin"]["date"])
        self.assertEqual(item["origin"]["precision"], "unknown")
        self.assertEqual(item["origin"]["bilibili_role"], "uncertain")
        self.assertEqual(item["evidence_status"], "partial")

if __name__ == "__main__":
    unittest.main()
