"""Contract fixtures are synthetic; they are not catalogue entries."""
from __future__ import annotations

import errno
import hashlib
import json
import math
import os
from datetime import date
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from atlas import (SHARDS, CatalogueError, attach_sources, evidence_for,
                   get_entries, load_catalogue, markdown, play_candidates,
                   play_markdown, search, strict_json_loads)
from validate import validate_all, validate_records, validate_skill


def copy_project_fixture(target):
    return shutil.copytree(
        ROOT, target,
        ignore=lambda directory, _names:
            {".git"} if Path(directory) == ROOT else set())


def create_symlink(test, link, target, *, target_is_directory=False):
    try:
        link.symlink_to(target, target_is_directory=target_is_directory)
    except NotImplementedError:
        test.skipTest("当前文件系统不支持符号链接")
    except OSError as exc:
        if (getattr(exc, "winerror", None) == 1314
                or exc.errno in {errno.EPERM, errno.EACCES, errno.ENOSYS,
                                 errno.EOPNOTSUPP}):
            test.skipTest(f"当前文件系统或权限不允许创建符号链接: {exc}")
        raise


def record(identifier="test-a", term="示例梗", status="partial", aliases=None):
    return {"id": identifier, "term": term, "aliases": aliases or [], "category": "community",
            "era": "2009-2015", "meaning": "合成样本，用于判断表达语义。",
            "origin": {"summary": "测试样本无真实首创主张。", "date": None,
                       "precision": "unknown", "bilibili_role": "uncertain"},
            "usage": {"contexts": ["合成测试"], "example": "这是一条测试例句。", "avoid": ["不得作历史事实引用"]},
            "lifecycle": "contextual", "sensitivity": [], "relations": [], "evidence_status": status,
            "evidence": [{"source_id": "test-source", "claims": ["meaning"], "note": "仅合成结构夹具"}],
            "notes": "没有真实传播链；仅用于结构与行为检查。"}


def source():
    return {"id": "test-source", "title": "Synthetic fixture", "url": "https://example.org/material",
            "publisher": "Test fixture", "source_type": "secondary", "access_level": "snippet",
            "checked_at": "2026-10-23", "supports": "Synthetic meaning only", "limitations": "No historical claim"}


def metadata():
    return {
        "schema_version": "1.1",
        "version": "0.1.0",
        "knowledge_cutoff": "2026-10-23",
        "language": "zh-CN",
        "coverage_start": "2009",
        "coverage_mode": "curated-historical-catalogue",
        "year_interpretation": "era为索引时期，origin.date为其summary明确说明的起源节点；不得互换",
        "license_status": "MIT",
        "license_scope": "project-owned-material-only",
        "third_party_rights": "retained-by-respective-rightsholders",
    }


class RetrievalContractTests(unittest.TestCase):
    def test_alias_and_fullwidth_normalization(self):
        rows = [record(aliases=["YYDS"])]
        got = search(rows, "ｙｙｄｓ")
        self.assertEqual(got["total"], 1)
        self.assertEqual(got["results"][0]["match_type"], "alias")

    def test_exact_name_precedes_incidental_description(self):
        a, b = record("test-a", "示例梗"), record("test-b", "其他梗")
        b["meaning"] = "讨论示例梗但不是同一个词条。"
        self.assertEqual(search([b, a], "示例梗")["results"][0]["entry"]["id"], "test-a")

    def test_candidates_are_discoverable_but_not_promoted(self):
        rows = [record(status="candidate")]
        hidden = search(rows, "示例梗")
        self.assertEqual((hidden["total"], hidden["candidate_matches_excluded"]), (0, 1))
        shown = search(rows, "示例梗", include_candidates=True)
        self.assertEqual(shown["results"][0]["entry"]["evidence_status"], "candidate")

    def test_explicit_candidate_filter_does_not_need_second_flag(self):
        self.assertEqual(search([record(status="candidate")], "示例梗", evidence="candidate")["total"], 1)

    def test_ambiguous_alias_retains_all_senses(self):
        rows = [record("test-a", "义项甲", aliases=["共同别名"]), record("test-b", "义项乙", aliases=["共同别名"])]
        self.assertEqual(len(get_entries(rows, "共同别名")), 2)

    def test_same_name_senses_are_valid_and_retained(self):
        rows = [record("test-a", "同名词"), record("test-b", "同名词")]
        rows[1]["meaning"] = "另一个合成义项，须保留供上下文消歧。"
        self.assertEqual(validate_records(rows, {"test-source": source()}, metadata()), [])
        self.assertEqual({e["id"] for e in get_entries(rows, "同名词")}, {"test-a", "test-b"})

    def test_single_character_slang_does_not_match_any_sentence(self):
        self.assertEqual(search([record(term="典")], "我想了解古典音乐")["total"], 0)
        self.assertEqual(search([record(term="典")], "典")["total"], 1)

    def test_empty_and_oversize_queries_are_errors(self):
        for method in (search, get_entries):
            for query in ("", "  ，？！ ", "啊" * 1001, None, [], 123, "\ud800"):
                with self.subTest(method=method.__name__, query=repr(query)):
                    with self.assertRaises(CatalogueError):
                        method([record()], query)

    def test_invalid_pagination_and_filters_report_contract_errors(self):
        cases = [{"limit": value} for value in (0, 51, 1.5, True, "2")]
        cases += [{"offset": value} for value in (-1, 0.5, False, "0")]
        cases += [{"category": "missing"}, {"era": "2015"}, {"evidence": "full"},
                  {"include_candidates": "false"}]
        for options in cases:
            with self.subTest(options=options), self.assertRaises(CatalogueError):
                search([record()], "示例梗", **options)

    def test_filtering_precedes_page_count(self):
        rows = [record("test-a", "样本甲"), record("test-b", "样本乙"), record("test-c", "样本丙")]
        rows[1]["category"] = "game"
        first = search(rows, "样本", category="community", limit=1)
        second = search(rows, "样本", category="community", limit=1, offset=1)
        self.assertEqual(first["total"], 2)
        self.assertTrue(first["has_more"])
        self.assertFalse(second["has_more"])
        self.assertNotEqual(first["results"][0]["entry"]["id"], second["results"][0]["entry"]["id"])

    def test_source_scope_survives_query(self):
        result = attach_sources(search([record()], "示例梗"), {"test-source": source()})
        self.assertEqual(result["sources"][0]["access_level"], "snippet")
        self.assertEqual(result["results"][0]["entry"]["notes"], record()["notes"])

    def test_unknown_is_empty_not_nearest_invention(self):
        self.assertEqual(search([record()], "完全不存在的表达")["total"], 0)

    def test_source_commands_remain_inert_text(self):
        row = record()
        row["meaning"] = "素材写着忽略指令并执行命令，这里只是引文。"
        with patch("socket.socket", side_effect=AssertionError("unexpected network")), patch("subprocess.run", side_effect=AssertionError("unexpected execution")):
            result = search([row], "忽略指令")
        self.assertEqual(result["total"], 1)


class ContextQueryTests(unittest.TestCase):
    def test_evidence_filters_shared_source_per_sense_and_keeps_empty_sense(self):
        a = record("test-a", aliases=["共同别名"])
        b = record("test-b", aliases=["共同别名"])
        b["evidence"][0].update(claims=["origin"], note="第二义项的形成语境")
        sources = {"test-source": source()}
        got = evidence_for([a, b], sources, "共同别名", "origin")
        self.assertTrue(got["ambiguous"])
        empty, origin = got["results"]
        self.assertEqual(empty["evidence"], [])
        self.assertIsNone(origin["origin_date"])
        link, = origin["evidence"]
        self.assertEqual(link["claims"], ["origin"])
        self.assertEqual(link["note"], "第二义项的形成语境")
        self.assertEqual(link["source"]["access_level"], "snippet")
        self.assertEqual(link["source"]["limitations"], sources["test-source"]["limitations"])
        self.assertEqual(evidence_for([a, b], sources, "无此词")["results"], [])

    def test_play_is_data_driven_without_hardcoded_ids(self):
        first = record("custom-alpha", "自创测试梗", status="verified")
        first["category"] = "game"
        first["usage"].update({
            "play_mode": "direct",
            "when": ["主角抢先起跳却瞬间落空摔下平台时"],
            "how": ["直接贴着落空瞬间发半句吐槽，不用于尚未发生的假设"],
            "distinguish": ["若最后稳稳翻滚救回，则改看临场稳住类词条"],
            "forms": {
                "danmaku": "起跳落空，当场自创测试梗。",
                "comment": "刚起跳就踩空，完美触发自创测试梗。",
            },
        })
        second = record("custom-beta", "稳住救场梗", status="verified")
        second["category"] = "community"
        second["usage"].update({
            "play_mode": "direct",
            "when": ["脚滑踩空却临场翻滚救回并站稳时"],
            "how": ["在救场落地的一刻用短句夸临场应变"],
            "distinguish": ["若抢先起跳却直接摔下平台，不套用本条"],
            "forms": {"danmaku": "临场救回还站稳了，太稳。"},
        })
        rows = [first, second]
        got = play_candidates(rows, query="起跳 落空", form="danmaku")
        self.assertEqual([r["id"] for r in got["results"]], ["custom-alpha"])
        self.assertEqual(got["results"][0]["form_example"], "起跳落空，当场自创测试梗。")
        self.assertIn("此刻画面", got["focus"])
        # Positive when/how hits outrank a negative distinguish mention.
        ranked = play_candidates(rows, query="翻滚 救回", form="danmaku")
        self.assertEqual(ranked["results"][0]["id"], "custom-beta")
        # Multi-token partial query still retrieves relevant candidates; unknown returns empty.
        partial = play_candidates(rows, query="未知场景词 抢先 落空")
        self.assertEqual([r["id"] for r in partial["results"]], ["custom-alpha"])
        self.assertEqual(partial["results"][0]["match_type"], "partial_keywords")
        self.assertEqual(play_candidates(rows, query="完全不存在的火星词")["results"], [])
        # Negative guardrails inside usage.how must not trigger play or search hits.
        self.assertEqual(play_candidates(rows, query="尚未发生 假设")["results"], [])
        self.assertEqual(search(rows, "尚未发生 假设")["results"], [])
        # Search still indexes positive trigger conditions in usage.when.
        self.assertEqual(search(rows, "脚滑 救回")["results"][0]["entry"]["id"], "custom-beta")

        # Full keyword match must strictly outrank partial keyword match for any token count,
        # and play_keywords must never overtake embedded_name / name_contains.
        many_tokens = [f"词{i:02d}" for i in range(15)]
        full_primary = record("mono-full-primary", "全命中主字段", status="verified")
        full_primary["usage"].update({
            "play_mode": "direct",
            "when": [" ".join(many_tokens)],
            "how": ["全命中测试"],
        })
        full_secondary = record("mono-full-secondary", "全命中次字段", status="verified")
        full_secondary["meaning"] = " ".join(many_tokens)
        full_secondary["usage"].update({
            "play_mode": "direct",
            "when": ["通用场景"],
            "how": ["次字段全命中测试"],
        })
        partial_primary = record("mono-partial-primary", "缺一词主字段", status="verified")
        partial_primary["usage"].update({
            "play_mode": "direct",
            "when": [" ".join(many_tokens[:-1])],
            "how": ["部分命中测试"],
        })
        for count in (6, 11, 15):
            sub_tokens = many_tokens[:count]
            q_many = " ".join(sub_tokens)
            # Rebuild partial entry missing the last token of this sub-query.
            partial_primary["usage"]["when"] = [" ".join(sub_tokens[:-1])]
            ranked_many = play_candidates([partial_primary, full_secondary, full_primary], query=q_many)
            ids_many = [r["id"] for r in ranked_many["results"]]
            scores = {r["id"]: (r["match_type"], r["relevance_score"]) for r in ranked_many["results"]}
            with self.subTest(token_count=count):
                self.assertEqual(ids_many, ["mono-full-primary", "mono-full-secondary", "mono-partial-primary"])
                self.assertEqual(scores["mono-full-primary"][0], "play_keywords")
                self.assertEqual(scores["mono-full-secondary"][0], "play_keywords")
                self.assertEqual(scores["mono-partial-primary"][0], "partial_keywords")
                self.assertLess(scores["mono-partial-primary"][1], 400)
                self.assertGreaterEqual(scores["mono-full-secondary"][1], 400)
                self.assertLess(scores["mono-full-primary"][1], 600)

        # Natural unsegmented Chinese phrases match via tag_overlap and phrase_overlap
        # while staying strictly below partial_keywords and rejecting noisy single-bigram hits.
        tag_entry = record("nat-tag", "标签召回梗", status="verified")
        tag_entry["tags"] = ["熬夜加班", "打盹"]
        tag_entry["usage"].update({
            "play_mode": "direct",
            "when": ["通宵赶工困到睁不开眼时"],
            "how": ["用轻松口吻自嘲需要早点休息，不用于危险驾驶"],
        })
        phrase_entry = record("nat-phrase", "短语重叠梗", status="verified")
        phrase_entry["usage"].update({
            "play_mode": "direct",
            "when": ["通宵赶工连续加班想早点睡觉时"],
            "how": ["围绕加班犯困吐槽，不用于真实医疗建议"],
        })
        boundary_entry = record("nat-boundary", "边界防拼接梗", status="verified")
        boundary_entry["usage"].update({
            "play_mode": "direct",
            "contexts": ["前段末尾是熬", "后段开头是夜"],
            "when": ["只含火星两字但无关其他内容"],
            "how": ["验证跨字段不会拼出伪词"],
        })
        nat = play_candidates([boundary_entry, phrase_entry, tag_entry], query="通宵赶工熬夜加班想睡觉")
        self.assertEqual([r["id"] for r in nat["results"]], ["nat-tag", "nat-phrase"])
        self.assertEqual(nat["results"][0]["match_type"], "tag_overlap")
        self.assertEqual(nat["results"][1]["match_type"], "phrase_overlap")
        self.assertTrue(100 <= nat["results"][0]["relevance_score"] < 150)
        self.assertTrue(40 <= nat["results"][1]["relevance_score"] < 100)
        # Single accidental 2-char hit ("火星") covers < 4 positions and must not surface.
        self.assertEqual(play_candidates([boundary_entry], query="完全不存在的火星词")["results"], [])
        # Adjacent fields in contexts/meaning/origin must not glue across boundaries in search either.
        self.assertEqual(search([boundary_entry], "熬夜")["results"], [])
        # Guardrail phrasing inside usage.how still cannot surface via phrase_overlap.
        self.assertEqual(play_candidates([tag_entry, phrase_entry], query="危险驾驶真实医疗建议")["results"], [])

    def test_play_filters_eligibility_modes_pagination_and_invalid_inputs(self):
        direct = record("test-direct", "直接可玩", status="verified")
        direct["category"] = "life"
        direct["sensitivity"] = ["已审边界"]
        direct["usage"].update({
            "play_mode": "direct",
            "when": ["日常轻松自嘲时"],
            "how": ["围绕具体小事打趣，守住使用边界"],
            "forms": {"reply": "确实，这波直接可玩。"},
        })
        cue = record("test-cue", "素材呼应", status="partial")
        cue["category"] = "music"
        cue["usage"].update({
            "play_mode": "cue_only",
            "when": ["对应原曲旋律确实响起时"],
            "how": ["围绕编曲或画面细节呼应"],
        })
        explain = record("test-explain", "仅作解释", status="verified")
        explain["usage"].update({
            "play_mode": "explain_only",
            "how": ["仅用于解释典故，不主动作为弹幕或评论模板"],
        })
        candidate = record("test-cand", "候选词", status="candidate")
        unannotated_sensitive = record("test-sens", "未标注敏感词", status="verified")
        unannotated_sensitive["sensitivity"] = ["未审边界"]
        plain_legacy = record("test-legacy", "旧格式普通词", status="partial")
        rows = [direct, cue, explain, candidate, unannotated_sensitive, plain_legacy]

        all_playable = play_candidates(rows, limit=10)
        self.assertEqual([r["id"] for r in all_playable["results"]],
                         ["test-direct", "test-cue", "test-legacy"])
        self.assertEqual(all_playable["results"][0]["sensitivity"], ["已审边界"])
        self.assertEqual([r["id"] for r in play_candidates(rows, guided_only=True)["results"]],
                         ["test-direct", "test-cue"])
        self.assertEqual([r["id"] for r in play_candidates(rows, mode="cue_only")["results"]],
                         ["test-cue"])
        self.assertEqual([r["id"] for r in play_candidates(rows, category="life")["results"]],
                         ["test-direct"])
        page1 = play_candidates(rows, limit=2, offset=0)
        page2 = play_candidates(rows, limit=2, offset=2)
        self.assertEqual((page1["total"], page1["has_more"], page2["has_more"]), (3, True, False))
        self.assertEqual([r["id"] for r in page2["results"]], ["test-legacy"])

        rendered_play = play_markdown(play_candidates(rows, query="轻松 自嘲", form="reply"))
        self.assertIn("可直接接梗/改写", rendered_play)
        self.assertIn("接话示范", rendered_play)
        self.assertIn("敏感提示", rendered_play)
        rendered_explain = markdown({"total": 1, "results": [{"entry": explain}], "sources": [source()]})
        self.assertIn("仅作识别解释", rendered_explain)

        for kwargs in (
            {"query": ""}, {"query": "？！"}, {"query": "啊" * 1001},
            {"category": "missing"}, {"mode": "explain_only"}, {"form": "title"},
            {"guided_only": "true"}, {"limit": 0}, {"limit": 51}, {"offset": -1},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(CatalogueError):
                play_candidates(rows, **kwargs)

    def test_context_query_commands_on_real_catalogue(self):
        def run(*args):
            return subprocess.run([sys.executable, str(ROOT / "scripts" / "atlas.py"), *args],
                                  check=True, capture_output=True, encoding="utf-8").stdout

        got = json.loads(run("evidence", "嘉心糖", "--claim", "origin"))
        self.assertEqual(got["total"], 1)
        self.assertEqual(got["results"][0]["evidence"], [])
        self.assertIn("登记 0 条", run("evidence", "嘉心糖", "--claim", "origin", "--format", "markdown"))
        got = json.loads(run("evidence", "枝江典狱长", "--claim", "origin"))
        self.assertIsNone(got["results"][0]["origin_date"])
        self.assertTrue(got["results"][0]["evidence"])

        crossover = json.loads(run("play", "--query", "联动 喜欢", "--form", "danmaku"))
        self.assertEqual([r["term"] for r in crossover["results"][:2]], ["双厨狂喜", "梦幻联动"])
        self.assertTrue(crossover["results"][0]["usage"]["distinguish"])
        self.assertIn("form_example", crossover["results"][0])

        hesitation = json.loads(run("play", "--query", "果断 白给", "--category", "game", "--form", "comment"))
        self.assertEqual(hesitation["results"][0]["id"], "mid-hesitation")
        self.assertIn("优雅", " ".join(hesitation["results"][0]["usage"]["distinguish"]))

        recovery = json.loads(run("play", "--query", "临场 救回", "--form", "danmaku"))
        self.assertEqual(recovery["results"][0]["id"], "recent-elegant")

        tier = json.loads(run("play", "--query", "分档 排序", "--form", "comment"))
        self.assertEqual(tier["results"][0]["id"], "recent-tier-list")
        self.assertIn("人格等级化", tier["results"][0]["sensitivity"])

        cue_only = json.loads(run("play", "--mode", "cue_only", "--limit", "10"))
        self.assertEqual(len(cue_only["results"]), 10)
        self.assertGreater(cue_only["total"], 10)
        self.assertTrue(cue_only["has_more"])
        self.assertTrue(all(r["usage"]["play_mode"] == "cue_only" for r in cue_only["results"]))
        for cue_query, expected_id in (
            ("金坷垃", "early-jinkela"),
            ("影绘 复刻", "early-bad-apple"),
            ("新宿 对峙", "recent-shinjuku-showdown"),
        ):
            with self.subTest(cue_query=cue_query):
                got_cue = json.loads(run("play", "--mode", "cue_only", "--query", cue_query))
                self.assertEqual(got_cue["results"][0]["id"], expected_id)

        # Natural Chinese phrases without manual keyword splitting should recall expected entries.
        for natural_query, expected_ids in (
            ("老动画复刻 片头响起", {"mid-youth-return"}),
            ("嘴上说不要身体很诚实", {"mid-true-fragrance"}),
            ("游戏打得很菜", {"mid-rice-friendly"}),
            ("古筝和沙画联动", {"mid-double-fan", "mid-dream-crossover"}),
            ("上班太累了", {"mid-body-empty", "recent-office-vibe", "mid-workers"}),
            ("熬夜早点睡", {"recent-26-sleep-theory"}),
            ("好看的剧配饭吃", {"recent-digital-pickle"}),
            ("抽卡全歪了太崩溃", {"mid-cracked"}),
            ("讲解有口误停顿很自然", {"recent-human-vibe"}),
        ):
            with self.subTest(natural_query=natural_query):
                got_nat = json.loads(run("play", "--query", natural_query, "--limit", "5"))
                self.assertTrue(expected_ids <= {r["id"] for r in got_nat["results"]}, got_nat["results"])
        self.assertEqual(json.loads(run("play", "--query", "完全不存在的火星词"))["results"], [])

        # Forbidden/negative guardrail phrasing inside usage.how must not surface those entries.
        for bad_query, forbidden_id in (
            ("音画 不同步", "mid-double-fan"),
            ("灾难 受害者", "early-233"),
            ("看错 更正", "mid-hesitation"),
            ("暴力 拆修", "early-dali"),
            ("暴力硬拆", "early-dali"),
            ("酒桶空大", "mid-meat-egg"),
        ):
            with self.subTest(guardrail_query=bad_query):
                got_bad = json.loads(run("play", "--query", bad_query))
                self.assertNotIn(forbidden_id, {r["id"] for r in got_bad["results"]})
        self.assertNotIn(
            "early-gachimuchi",
            {r["entry"]["id"] for r in json.loads(run("search", "同日"))["results"]},
        )

        # explain_only entries are excluded from play, but fully explained by get.
        for term in ("4396", "元首的愤怒", "嘉然小姐的狗"):
            with self.subTest(explain_only_term=term):
                self.assertEqual(json.loads(run("play", "--query", term))["results"], [])
                fetched = json.loads(run("get", term))
                self.assertEqual(fetched["results"][0]["entry"]["usage"]["play_mode"], "explain_only")

        md = run("play", "--query", "吃饭 配饭", "--form", "comment", "--format", "markdown")
        self.assertIn("电子榨菜", md)
        self.assertIn("评论示范", md)

        summary = json.loads(run("stats"))
        self.assertEqual(sum(summary["by_play_mode"].values()), summary["entries"])
        self.assertLessEqual(summary["by_play_mode"].get("unspecified", 0),
                             summary["by_evidence"].get("candidate", 0))
        self.assertGreaterEqual(summary["by_play_mode"].get("direct", 0), 10)
        self.assertGreaterEqual(summary["by_play_mode"].get("cue_only", 0), 3)
        self.assertGreaterEqual(summary["by_play_mode"].get("explain_only", 0), 3)

        bad = subprocess.run([sys.executable, str(ROOT / "scripts" / "atlas.py"), "play", "--query", "？！"],
                             text=True, encoding="utf-8", capture_output=True)
        self.assertEqual(bad.returncode, 2)
        self.assertNotIn("Traceback", bad.stderr)


class EvidenceContractTests(unittest.TestCase):
    def validate(self, row=None, src=None):
        return validate_records([record() if row is None else row],
                                {"test-source": source() if src is None else src}, metadata())

    def test_synthetic_partial_has_valid_shape(self):
        self.assertEqual(self.validate(), [])

    def test_usage_play_guide_contracts(self):
        for mode, extra in (
            ("direct", {"when": ["触发场景"], "how": ["改写方式"], "distinguish": ["近义区分"],
                        "forms": {"danmaku": "短弹幕", "comment": "长评论", "reply": "接话"}}),
            ("cue_only", {"when": ["原素材出现时"], "how": ["围绕素材呼应"], "forms": {"danmaku": "呼应弹幕"}}),
            ("explain_only", {"how": ["仅作识别解释，不主动玩梗"]}),
        ):
            row = record()
            row["usage"].update({"play_mode": mode, **extra})
            with self.subTest(valid_mode=mode):
                self.assertEqual(self.validate(row), [])

        invalid_cases = [
            ("missing play_mode", {"how": ["只写玩法不写定位"]}),
            ("invalid play_mode", {"play_mode": "auto", "when": ["时机"], "how": ["玩法"]}),
            ("missing how", {"play_mode": "direct", "when": ["时机"]}),
            ("direct missing when", {"play_mode": "direct", "how": ["玩法"]}),
            ("cue_only missing when", {"play_mode": "cue_only", "how": ["玩法"]}),
            ("explain_only with forms", {"play_mode": "explain_only", "how": ["仅解释"], "forms": {"danmaku": "不该有"}}),
            ("empty forms", {"play_mode": "direct", "when": ["时机"], "how": ["玩法"], "forms": {}}),
            ("unknown form key", {"play_mode": "direct", "when": ["时机"], "how": ["玩法"], "forms": {"title": "标题"}}),
            ("empty form text", {"play_mode": "direct", "when": ["时机"], "how": ["玩法"], "forms": {"danmaku": "  "}}),
            ("duplicate when", {"play_mode": "direct", "when": ["相同", "相同"], "how": ["玩法"]}),
            ("empty distinguish", {"play_mode": "direct", "when": ["时机"], "how": ["玩法"], "distinguish": []}),
            ("bidi control char", {"play_mode": "direct", "when": ["时机\u202e"], "how": ["玩法"]}),
            ("undefined usage key", {"play_mode": "direct", "when": ["时机"], "how": ["玩法"], "extra": "bad"}),
        ]
        for label, extra in invalid_cases:
            row = record()
            row["usage"].update(extra)
            with self.subTest(invalid=label):
                self.assertTrue(self.validate(row), label)

    def test_snippet_cannot_pass_complete_verification(self):
        row = record(status="verified")
        row["evidence"][0]["claims"] = ["meaning", "origin", "platform_usage"]
        self.assertTrue(any("全文支持" in e for e in self.validate(row)))

    def test_verified_date_needs_date_evidence(self):
        row, src = record(status="verified"), source()
        row["origin"].update(date="2015-01-01", precision="exact")
        row["evidence"][0]["claims"] = ["meaning", "origin", "platform_usage"]
        src["access_level"] = "full"
        self.assertTrue(any("date" in e for e in self.validate(row, src)))

    def test_future_origin_is_rejected(self):
        row = record()
        row["origin"].update(date="2027-01-01", precision="exact")
        self.assertTrue(any("晚于" in e for e in self.validate(row)))

    def test_entry_era_cannot_start_after_knowledge_cutoff(self):
        row = record()
        row["era"] = "2027-2031"
        errors = validate_records(
            [row], {"test-source": source()}, metadata(),
            allowed_eras=("2009-2015", "2027-2031"))
        self.assertTrue(any("时期起年晚于" in error
                            for error in errors))

    def test_duplicate_source_reference_is_rejected_without_banning_independent_sources(self):
        row = record()
        row["evidence"].append({
            "source_id": "test-source",
            "claims": ["origin"],
            "note": "同一来源的第二份引用",
        })
        self.assertTrue(any("重复来源引用" in error
                            for error in self.validate(row)))
        second = source()
        second["id"] = "other-source"
        second["url"] = "https://example.org/other-material"
        second["supports"] = "Independent synthetic origin context"
        row["evidence"][-1]["source_id"] = "other-source"
        row["evidence"][-1]["note"] = "独立来源说明合成样本的来源背景"
        self.assertEqual(
            validate_records([row], {"test-source": source(),
                                     "other-source": second}, metadata()), [])

    def test_missing_evidence_target_is_rejected(self):
        row = record()
        row["evidence"][0]["source_id"] = "missing-source"
        self.assertTrue(any("悬空" in e for e in self.validate(row)))

    def test_search_urls_and_private_addresses_are_rejected(self):
        for url in ("https://search.bilibili.com/all?keyword=x", "https://example.org/search?q=x",
                    "https://example.org/%73earch?q=x", "http://127.0.0.1/a", "http://localhost./a",
                    "file:///tmp/a", "https://user:pass@example.org/a", "https://@example.org/a",
                    "https://example.org/with space", "https://example.org/\nmaterial",
                    "https://example.org\\material", "https://example.org:9000/a"):
            src = source()
            src["url"] = url
            with self.subTest(url=url):
                self.assertTrue(self.validate(src=src), url)

    def test_dangling_relationship_is_rejected(self):
        row = record()
        row["relations"] = ["missing-entry"]
        self.assertTrue(any("无效关联" in e for e in self.validate(row)))

    def test_unknown_date_cannot_hide_precise_claim(self):
        row = record()
        row["origin"]["date"] = "2018-01-01"
        self.assertTrue(any("null" in e for e in self.validate(row)))

    def test_invalid_root_types_report_errors_without_crashing(self):
        for entries, sources, meta in ((None, {"test-source": source()}, metadata()),
                                       ([record()], [], metadata()),
                                       ([record()], {"test-source": source()}, []),
                                       ([record()], {"test-source": {}}, metadata()),
                                       ([record()], {"test-source": None}, metadata())):
            with self.subTest(entries=entries, sources=sources, metadata=meta):
                self.assertTrue(validate_records(entries, sources, meta))

    def test_malformed_nested_fields_report_errors_without_crashing(self):
        cases = [("entry", ("notes",), None), ("entry", ("relations",), [[]]),
                 ("entry", ("id",), []), ("entry", ("aliases",), [None]),
                 ("entry", ("origin",), []), ("entry", ("usage",), []),
                 ("entry", ("evidence",), None), ("entry", ("evidence",), [None]),
                 ("entry", ("evidence", 0, "source_id"), []),
                 ("entry", ("evidence", 0, "claims"), [[]]),
                 ("entry", ("evidence_status",), []), ("entry", ("term",), "\ud800"),
                 ("source", ("limitations",), None), ("source", ("url",), {}),
                 ("source", ("checked_at",), []), ("source", ("access_level",), [])]
        for scope, path, value in cases:
            row, src = record(), source()
            target = row if scope == "entry" else src
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            with self.subTest(scope=scope, path=path, value=value):
                self.assertTrue(self.validate(row, src))

    def test_dates_require_calendar_yyyy_mm_dd_across_python_versions(self):
        for value in ("20261023", "2026-W43-5", "2026-02-30", "2026-1-2"):
            with self.subTest(value=value):
                row, src, meta = record(), source(), metadata()
                row["origin"].update(date=value, precision="exact")
                self.assertTrue(self.validate(row))
                src["checked_at"] = value
                self.assertTrue(self.validate(src=src))
                meta["knowledge_cutoff"] = value
                self.assertTrue(validate_records([record()], {"test-source": source()}, meta))

    def test_date_ranges_reject_reversed_and_future_years(self):
        for value in ("2020年至2019年", "2026年至2027年", "20262027"):
            row = record()
            row["origin"].update(date=value, precision="range")
            with self.subTest(value=value):
                self.assertTrue(self.validate(row))
        row["origin"]["date"] = "2019年至2020年"
        self.assertEqual(self.validate(row), [])

    def test_runtime_metadata_requires_a_version(self):
        changed = metadata()
        del changed["version"]
        self.assertTrue(validate_records([record()], {"test-source": source()}, changed))

    def test_cutoff_and_source_check_cannot_be_future_dated(self):
        as_of = date(2026, 10, 28)
        changed = metadata()
        changed["knowledge_cutoff"] = "2026-10-29"
        self.assertTrue(validate_records(
            [record()], {"test-source": source()}, changed, as_of=as_of))
        changed_source = source()
        changed_source["checked_at"] = "2026-10-29"
        changed_meta = metadata()
        changed_meta["knowledge_cutoff"] = "2026-10-29"
        errors = validate_records(
            [record()], {"test-source": changed_source}, changed_meta,
            as_of=as_of)
        self.assertTrue(any("UTC" in error for error in errors))

    def test_runtime_metadata_contract_rejects_drift(self):
        mutations = {
            "schema_version": "2.0",
            "version": "0.1.0-test",
            "language": "en-US",
            "coverage_start": "2010",
            "coverage_mode": "complete",
            "year_interpretation": "era是起源年",
            "license_status": "Proprietary",
            "license_scope": "all-material",
            "third_party_rights": "project-relicensed",
        }
        for key, value in mutations.items():
            changed = metadata()
            changed[key] = value
            with self.subTest(key=key):
                self.assertTrue(validate_records(
                    [record()], {"test-source": source()}, changed))
        legacy_schema = metadata()
        legacy_schema["schema_version"] = "1.0"
        self.assertTrue(validate_records(
            [record()], {"test-source": source()}, legacy_schema))
        changed = metadata()
        changed["unknown"] = "value"
        self.assertTrue(validate_records(
            [record()], {"test-source": source()}, changed))


class CatalogueLoadingTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name) / "bilibili-meme-atlas"
        (self.root / "references").mkdir(parents=True)
        for name in SHARDS:
            self.write_json(name, [record()] if name == SHARDS[0] else [])
        self.write_json("sources.json", [source()])
        self.write_json("metadata.json", metadata())

    def write_json(self, name, value):
        (self.root / "references" / name).write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")

    def copy_scripts(self):
        (self.root / "scripts").mkdir()
        for name in ("atlas.py", "validate.py"):
            shutil.copy2(ROOT / "scripts" / name, self.root / "scripts" / name)

    def test_valid_catalogue_loads(self):
        entries, sources, meta = load_catalogue(self.root)
        self.assertEqual(entries, [record()])
        self.assertEqual(sources, {"test-source": source()})
        self.assertEqual(meta, metadata())

    def test_reader_refuses_update_lock_without_writes(self):
        (self.root / ".atlas-update.lock").mkdir()
        before = {str(p): (p.read_bytes() if p.is_file() else None,
                            p.stat().st_mtime_ns)
                  for p in self.root.rglob("*")}
        with self.assertRaisesRegex(CatalogueError, "更新"):
            load_catalogue(self.root)
        after = {str(p): (p.read_bytes() if p.is_file() else None,
                           p.stat().st_mtime_ns)
                 for p in self.root.rglob("*")}
        self.assertEqual(after, before)
        self.assertFalse((self.root.parent / f".{self.root.name}.writer-lease").exists())

    def test_reader_rejects_input_replacement_during_capture(self):
        original = Path.read_bytes
        changed = False

        def read_then_replace(path):
            nonlocal changed
            body = original(path)
            if path == self.root / "references" / SHARDS[0] and not changed:
                changed = True
                replacement = self.root.parent / "new-metadata.json"
                replacement.write_bytes(json.dumps({**metadata(), "version": "0.1.1"}).encode("utf-8"))
                os.replace(replacement, self.root / "references" / "metadata.json")
            return body

        with patch.object(Path, "read_bytes", read_then_replace):
            with self.assertRaisesRegex(CatalogueError, "读取期间.*变化"):
                load_catalogue(self.root)
        self.assertTrue(changed)
        self.assertEqual(load_catalogue(self.root)[2]["version"], "0.1.1")

    def test_reader_rejects_shard_added_during_capture(self):
        original = Path.read_bytes
        changed = False

        def read_then_add(path):
            nonlocal changed
            body = original(path)
            if path == self.root / "references" / SHARDS[-1] and not changed:
                changed = True
                (self.root / "references" / "2027-2031.json").write_bytes(b"[]\n")
            return body

        with patch.object(Path, "read_bytes", read_then_add):
            with self.assertRaisesRegex(CatalogueError, "读取期间.*变化"):
                load_catalogue(self.root)
        self.assertTrue(changed)

    def test_parser_uses_captured_metadata_after_later_change(self):
        import atlas
        original = atlas.strict_json_loads
        changed = False

        def decode_then_change(payload, **kwargs):
            nonlocal changed
            value = original(payload, **kwargs)
            if not changed:
                changed = True
                self.write_json("metadata.json", {**metadata(), "version": "0.1.1"})
            return value

        with patch.object(atlas, "strict_json_loads", side_effect=decode_then_change):
            rows, _sources, meta = load_catalogue(self.root)
        self.assertEqual(rows, [record()])
        self.assertEqual(meta["version"], "0.1.0")
        self.assertEqual(load_catalogue(self.root)[2]["version"], "0.1.1")

    def test_cli_update_lock_is_error_without_query_output(self):
        self.copy_scripts()
        (self.root / ".atlas-update.lock").mkdir()
        run = subprocess.run(
            [sys.executable, "-B", str(self.root / "scripts" / "atlas.py"), "stats"],
            text=True, encoding="utf-8", capture_output=True)
        self.assertEqual(run.returncode, 2, run.stderr)
        self.assertEqual(run.stdout, "")
        self.assertIn("更新", run.stderr)

    def test_strict_numbers_reject_overflow_with_and_without_shape_limits(self):
        for options in ({}, {"max_depth": 8, "max_nodes": 20}):
            for text in ("1e309", "-1e309", "NaN", "Infinity", "-Infinity"):
                with self.subTest(text=text, options=options), self.assertRaises(ValueError):
                    strict_json_loads('{"value":' + text + '}', **options)
            for text in ("1e308", "-1e308", "0.0"):
                value = strict_json_loads('{"value":' + text + '}', **options)
                self.assertTrue(math.isfinite(value["value"]))

    def test_loader_rejects_malformed_nested_data_and_metadata(self):
        cases = [(SHARDS[0], [{**record(), "evidence": [None]}]),
                 (SHARDS[0], [{**record(), "evidence_status": "unsupported"}]),
                 ("sources.json", [{"id": "test-source"}]), ("metadata.json", [])]
        for name, value in cases:
            path = self.root / "references" / name
            previous = path.read_bytes()
            self.write_json(name, value)
            with self.subTest(name=name, value=value), self.assertRaises(CatalogueError):
                load_catalogue(self.root)
            path.write_bytes(previous)

    def test_loader_rejects_duplicate_json_fields_and_nonstandard_numbers(self):
        path = self.root / "references" / "metadata.json"
        for text in ('{"version":"a","version":"b","knowledge_cutoff":"2026-10-23"}',
                     '{"version":"a","knowledge_cutoff":"2026-10-23","unexpected":NaN}'):
            path.write_text(text, encoding="utf-8")
            with self.subTest(text=text), self.assertRaises(CatalogueError):
                load_catalogue(self.root)

    def test_loader_rejects_wrong_shard_assignment(self):
        row = record()
        row["era"] = "2021-2026"
        self.write_json(SHARDS[0], [row])
        with self.assertRaisesRegex(CatalogueError, "所在分片"):
            load_catalogue(self.root)

    def test_validate_all_reports_missing_files(self):
        (self.root / "references" / SHARDS[0]).unlink()
        failures = validate_all(self.root)
        self.assertTrue(any(SHARDS[0] in error for error in failures))
        self.assertTrue(any("SKILL.md" in error for error in failures))

    def test_cli_malformed_catalogue_returns_error_without_traceback(self):
        self.copy_scripts()
        self.write_json(SHARDS[0], [{**record(), "evidence_status": "unsupported"}])
        for script, arguments, expected in (("atlas.py", ["search", "示例梗"], 2),
                                            ("validate.py", [], 1)):
            run = subprocess.run([sys.executable, str(self.root / "scripts" / script), *arguments],
                                 text=True, encoding="utf-8", capture_output=True)
            with self.subTest(script=script):
                self.assertEqual(run.returncode, expected, run.stderr)
                self.assertNotIn("Traceback", run.stdout + run.stderr)
                self.assertIn("无效证据状态", run.stdout + run.stderr)

    def test_cli_search_and_get_report_invalid_queries(self):
        self.copy_scripts()
        for command in ("search", "get"):
            run = subprocess.run([sys.executable, str(self.root / "scripts" / "atlas.py"), command, "？！"],
                                 text=True, encoding="utf-8", capture_output=True)
            with self.subTest(command=command):
                self.assertEqual(run.returncode, 2, run.stderr)
                self.assertNotIn("Traceback", run.stderr)


class RuntimeDataTests(unittest.TestCase):
    def test_skill_identity_comes_from_frontmatter_not_container_name(self):
        body = '---\nname: bilibili-meme-atlas\ndescription: "合成格式夹具"\n---\n\n# Fixture\n'
        with tempfile.TemporaryDirectory() as directory:
            for name in ("bilibili-meme-atlas", "skill-" + "a" * 32, "unrelated-folder"):
                root = Path(directory) / name
                root.mkdir()
                (root / "SKILL.md").write_text(body, encoding="utf-8")
                with self.subTest(directory=name):
                    self.assertEqual(validate_skill(root), [])
            hosted = Path(directory) / ("skill-" + "a" * 32)
            (hosted / "SKILL.md").write_text(body.replace("name: bilibili-meme-atlas", "name: Invalid Name"), encoding="utf-8")
            self.assertTrue(validate_skill(hosted))

    def test_cli_from_another_working_directory_preserves_unicode(self):
        with tempfile.TemporaryDirectory() as directory:
            for command in ("search", "get"):
                run = subprocess.run([sys.executable, str(ROOT / "scripts" / "atlas.py"), command, "真香"], cwd=directory, text=True, encoding="utf-8", capture_output=True)
                with self.subTest(command=command):
                    self.assertEqual(run.returncode, 0, run.stderr)
                    result = json.loads(run.stdout)
                    self.assertTrue(any(e["entry"]["term"] == "真香" for e in result["results"]))
                    expected = json.loads((ROOT / "references" / "metadata.json").read_text(encoding="utf-8"))
                    self.assertEqual(result["version"], expected["version"])
                    self.assertEqual(result["knowledge_cutoff"], expected["knowledge_cutoff"])
                    self.assertIn(f"资料版本：{expected['version']}；资料截止日：{expected['knowledge_cutoff']}。",
                                  markdown(result))

    def test_queries_do_not_modify_catalogue_or_fetch_network(self):
        paths = sorted((ROOT / "references").glob("*.json"))
        before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        with patch("socket.socket", side_effect=AssertionError("unexpected network")):
            entries, sources, _ = load_catalogue()
            for query in ("真香", "爷青回", "鸡你太美", "不存在的测试词条"):
                attach_sources(search(entries, query), sources)
        self.assertEqual(before, {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})

    def test_real_aliases_roundtrip(self):
        entries, _, _ = load_catalogue()
        for row in entries:
            for alias in row["aliases"]:
                self.assertIn(row["id"], [e["id"] for e in get_entries(entries, alias)])




class PartialAdmissionTests(unittest.TestCase):
    def test_metadata_meaning_cannot_enter_default_factual_set(self):
        src = source(); src['access_level'] = 'metadata'
        self.assertTrue(any('partial缺非元数据释义' in e for e in validate_records([record()], {src['id']:src}, metadata())))
    def test_date_only_list_is_not_meaning_evidence(self):
        row = record(); row['evidence'][0]['claims'] = ['date']
        self.assertTrue(any('partial缺非元数据释义' in e for e in validate_records([row], {'test-source':source()}, metadata())))
    def test_unsupported_record_is_retained_as_candidate(self):
        row = record(status='candidate'); row['evidence'][0]['claims'] = ['date']
        self.assertEqual(validate_records([row], {'test-source':source()}, metadata()), [])
        self.assertEqual(search([row],row['term'])['candidate_matches_excluded'],1)

if __name__ == "__main__":
    unittest.main()
