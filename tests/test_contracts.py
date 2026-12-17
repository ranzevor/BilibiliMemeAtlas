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
from atlas import SHARDS, CatalogueError, attach_sources, evidence_for, get_entries, load_catalogue, markdown, search, strict_json_loads, suggest_play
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
        "schema_version": "1.0",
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

    def test_play_requires_scene_and_section_fit(self):
        row = record("mid-youth-return", "爷青回")
        accepted = suggest_play([row], scene="nostalgia", category="acg", form="danmaku")
        self.assertEqual(accepted["strategy"], "adapt")
        self.assertEqual([r["term"] for r in accepted["candidates"]], ["爷青回"])
        reply = suggest_play([row], scene="nostalgia", category="acg", form="reply")
        self.assertNotEqual(accepted["focus"], reply["focus"])
        for scene, category in (("other", "acg"), ("nostalgia", "tech")):
            with self.subTest(scene=scene, category=category):
                got = suggest_play([row], scene=scene, category=category, form="comment")
                self.assertEqual((got["strategy"], got["candidates"]), ("plain", []))

    def test_play_drops_candidates_and_sensitive_terms(self):
        row = record("mid-youth-return", "爷青回", status="candidate")
        rows = [row]
        kwargs = dict(scene="nostalgia", category="acg", form="comment")
        self.assertEqual(suggest_play(rows, **kwargs)["candidates"], [])
        row.update(evidence_status="verified", sensitivity=["示例边界"])
        self.assertEqual(suggest_play(rows, **kwargs)["candidates"], [])

    def test_music_context_uses_the_speakers_stance_towards_the_same_pairing(self):
        script = str(ROOT / "scripts" / "atlas.py")
        scene = "古筝和沙画一起讲灵汐的故事"
        surprise = "没想到古筝和沙画真的同台了"
        for context, previous, term in (
            (f"{scene}，我平时爱听古筝，也一直追沙画", None, "双厨狂喜"),
            (f"{scene}，我两样都喜欢", None, "双厨狂喜"),
            ("这回古筝与沙画一起讲灵汐的故事，我喜欢古筝与沙画", None, "双厨狂喜"),
            (f"没想到{scene}", None, "梦幻联动"),
            (f"{scene}，这个搭配真惊喜", None, "梦幻联动"),
            ("没想到古筝还能配沙画", None, "梦幻联动"),
            ("没想到古筝配沙画居然还挺搭。", None, "梦幻联动"),
            ("古筝和沙画竟然联动了，谁能想到。", None, "梦幻联动"),
            ("古筝配沙画，没想到这么搭。", None, "梦幻联动"),
            ("钢琴和皮影戏居然同台，我一直喜欢钢琴和皮影戏", None, "双厨狂喜"),
            (f"{scene}，用了什么媒介？", None, None),
            (f"没想到{scene}，请问这个怎么做的", None, None),
            (f"没想到{scene}，能告诉我用什么设备", None, None),
            (scene, "我一直喜欢古筝和沙画", None),
            (f"{scene}，她说：我一直喜欢古筝和沙画", None, None),
            (f"{scene}，有人喊「我喜欢古筝和沙画」", None, None),
            (f"{scene}，我喜欢古筝", None, None),
            (f"{scene}，我喜欢古筝，也很喜欢剪纸", None, None),
            (f"{scene}，我不喜欢这个搭配，真惊喜", None, None),
            (f"{scene}，没想到票已经卖光了", None, None),
            ("我喜欢古筝，也喜欢沙画", None, None),
            ("如果古筝和沙画一起表演，真惊喜", None, None),
            ("明天古筝和沙画一起表演，真惊喜", None, None),
            ("没想到古筝没配沙画", None, None),
            ("没想到古筝配沙画，结果难听得很", None, None),
            (f"{surprise}，音画完全合不上拍", None, None),
            (f"{surprise}，配得乱七八糟", None, None),
            (f"{surprise}，节奏完全对不上", None, None),
            (f"{surprise}，想问沙画是谁做的", None, None),
            (f"{surprise}，我两样都喜欢，可音画不同步", None, None),
            ("钢琴和皮影戏居然同台，钢琴是谁弹的啊", None, None),
            ("没想到古筝配沙画，拍子没对上", None, None),
            ("古筝和动画竟然同框了，但搭配得一团糟", None, None),
            (f"{surprise}，我两样都喜欢，但音画严重不同步", None, None),
            (f"{surprise}，想问下这段沙画是谁画的", None, None),
            (f"{surprise}，原本担心节奏对不上，结果配合得天衣无缝", None, "梦幻联动"),
            (f"{surprise}，我两样都喜欢，完全没有不合拍的地方", None, "双厨狂喜"),
            (f"{surprise}，但我感觉音画不同步", None, None),
            (f"{surprise}，不过这段音画不同步", None, None),
            (f"{surprise}，节奏真对不上", None, None),
            (f"{surprise}，整体音画对不上拍", None, None),
            (f"{surprise}，弹幕里写着“前排，沙画是谁做的，我关注了”", None, "梦幻联动"),
            (f"{surprise}，弹幕里写着“前排，节奏真对不上，散了”", None, "梦幻联动"),
            (f"{surprise}，太惊喜了", None, "梦幻联动"),
            (f"{surprise}，终于知道沙画是谁做的", None, "梦幻联动"),
            (f"{surprise}，音画合拍", None, "梦幻联动"),
            (f"{surprise}，节奏完全对得上", None, "梦幻联动"),
            (f"{surprise}，我两样都喜欢，配得真好", None, "双厨狂喜"),
            (f"想问的已经有答案了，{surprise}", None, "梦幻联动"),
            (f"{surprise}，字幕里写着“想问沙画是谁做的”", None, "梦幻联动"),
            (f"{surprise}，我都舍不得眨眼", None, "梦幻联动"),
            (f"{surprise}，座位号对不上", None, "梦幻联动"),
            ("没想到古筝配沙画，效果很差", None, None),
            ("古筝和沙画竟然同台了，不过观感不佳", None, None),
            ("没想到古筝配沙画，表现相当糟糕", None, None),
            ("据说，古筝和沙画竟然同台了", None, None),
            ("我刚听说，古筝和沙画居然联动了", None, None),
            ("传闻：古筝和沙画竟然同台了", None, None),
            ("据传古筝和沙画居然联动了，真惊喜", None, None),
            ("没想到古筝配沙画，效果很好", None, "梦幻联动"),
            ("没想到古筝配沙画，效果差不多", None, "梦幻联动"),
            ("朋友觉得古筝配沙画，太惊喜了", None, None),
            ("原以为古筝配沙画，太惊喜了，结果画面里只有古筝。", None, None),
            ("我喜欢古筝，也喜欢沙画。界面上写着古筝配沙画，但我根本没看见这一段。", None, None),
            ("没想到古筝配沙画居然没来", None, None),
            ("没想到古筝配沙画，但是感觉一般。", None, None),
            ("没想到古筝配沙画，结果那场演出没播。", None, None),
            ("没想到古筝和沙画一起演出只是传言", None, None),
            ("古筝和沙画竟然联动的消息是假的。", None, None),
            ("没想到古筝配沙画是网友编的。", None, None),
            ("没想到古筝配沙画，是网友编的。", None, None),
            ("没想到古筝配沙画，实际是假的。", None, None),
            ("古筝和沙画居然同台了。其实是假的。", None, None),
            ("没想到古筝配沙画，假的。", None, None),
            ("没想到古筝配沙画，画面来自提案。", None, None),
            ("古筝配沙画的画面来自提案，真惊喜。", None, None),
            ("没想到古筝配沙画只是彩排方案", None, None),
            ("古筝和沙画一起表演，我两样都喜欢，但我其实只喜欢古筝", None, None),
        ):
            with self.subTest(context=context, previous=previous):
                command = [sys.executable, script, "play", "--context", context,
                           "--category", "music", "--form", "danmaku"]
                if previous:
                    command.extend(["--previous", previous])
                got = json.loads(subprocess.check_output(command, encoding="utf-8"))
                self.assertEqual(got["strategy"], "adapt" if term else "plain")
                self.assertEqual([item["expression"] for item in got["candidates"]],
                                 [term] if term else [])

    def test_play_context_selects_tank_engage_only_after_actual_elimination(self):
        script = str(ROOT / "scripts" / "atlas.py")
        for context, expression in (
            ("坦克直接冲进点里，队友还没跟上，开团不到一秒就被集火淘汰", "果断就会白给"),
            ("主坦率先进场开团，全队还没来得及进场，结果主坦立刻被集火带走了。", "果断就会白给"),
            ("重装先开团，队伍尚未到位，随后自己被集火击倒出局", "果断就会白给"),
            ("坦克直接冲进点里，队友紧跟着进场，最后一起拿下了点", None),
            ("坦克直接冲进点里，队友还没跟上，结果另一名队友被集火淘汰", None),
            ("重装先开团，队伍尚未到位，结果主坦被集火淘汰", None),
            ("如果坦克先冲进点里，队友还没跟上，可能会被集火淘汰", None),
            ("坦克假装直接冲进点里，队友还没跟上，坦克被集火淘汰", None),
            ("据说坦克直接冲进点里，队友还没跟上，坦克被集火淘汰", None),
            ("他说「坦克直接冲进点里，队友还没跟上，坦克被集火淘汰」", None),
            ("坦克直接冲进点里，队友还没跟上，坦克被集火淘汰但后来救回来了", None),
            ("坦克直接冲进点里，队友还没跟上，坦克差点被集火淘汰", None),
            ("坦克直接冲进点里，队友还没跟上，直接领了白给的皮肤", None),
        ):
            with self.subTest(context=context):
                args = [sys.executable, script, "play", "--context", context,
                        "--category", "esports", "--form", "danmaku"]
                got = json.loads(subprocess.check_output(args, encoding="utf-8"))
                self.assertEqual(got["strategy"], "adapt" if expression else "plain")
                self.assertEqual([item["expression"] for item in got["candidates"]],
                                 [expression] if expression else [])

    def test_play_context_disambiguates_outcome_on_real_catalogue(self):
        script = str(ROOT / "scripts" / "atlas.py")
        def run(context, previous=None):
            args = [sys.executable, script, "play", "--context", context,
                    "--category", "game", "--form", "danmaku"]
            if previous:
                args.extend(["--previous", previous])
            return json.loads(subprocess.check_output(args, encoding="utf-8"))

        for context, previous, expression in (
            ("下一秒就空跳掉下台阶", "这关闭着眼都能过", "果断就会白给"),
            *[(context + ending, None, expected)
              for context, expression in (
                  ("他直接起跳，结果摔下去了", "果断就会白给"),
                  ("他脚下一滑，结果滚回平台了", "优雅，实在是优雅"),
              )
              for ending, expected in (
                  ("", expression),
                  ("呀！", expression),
                  ("吗？", None),
                  ("吗", None),
                  ("么……", None),
                  ("么…", None),
                  ("?", None),
                  ("？！", None),
                  ("怎么接梗？", expression),
                  ("弹幕怎么写？", expression),
                  ("能帮我写句弹幕吗？", expression),
                  ("能帮我写条短弹幕吗？", expression),
                  ("帮我写句弹幕行吗？", expression),
                  ("怎么配一句弹幕？", expression),
                  ("吗怎么接梗？", None),
                  ("，怎么接梗？", None),
              )],
            ("能过吗？他直接起跳，结果摔下去了", None, "果断就会白给"),
            ("他喊「能行吗？」脚下一滑，结果滚回平台了", None, "优雅，实在是优雅"),
            ("他直接起跳，结果掉进坑里了吗？", "看我的", None),
            ("他脚下一滑却贴边滚上去了么", None, None),
            ("话音刚落，他直接起跳却摔下台阶", None, "果断就会白给"),
            *[(f"他直接起跳，结果{outcome}", None, expression)
              for outcome, expression in (
                  ("摔下去的是队友", None),
                  ("摔下悬崖的是队友", None),
                  ("掉进坑里的是队友", None),
                  ("掉进队友挖的坑里", "果断就会白给"),
                  ("摔下队友搭的平台", "果断就会白给"),
                  ("掉进队友挖的坑里的是别人", None),
                  ("掉进队友挖的坑里的不是他", None),
                  ("掉进队友挖的坑里的是他的背包", None),
                  ("掉进队友挖的坑里的是他自己", "果断就会白给"),
                  ("掉进队友挖的坑里的是不是他自己", None),
                  ("掉进队友挖的坑里的好像是他自己", None),
                  ("掉进队友挖的坑里的人是谁", None),
                  ("摔下楼梯的不是他", None),
                  ("摔下悬崖的是他自己", "果断就会白给"),
                  ("摔下楼梯后来又跳回去的是他自己", None),
                  ("摔下去的不是他", None),
                  ("摔下去的可能是他自己", None),
                  ("摔下去的是他自己吗", None),
                  ("摔下去的是他自己？", None),
                  ("摔下去的是他自己", "果断就会白给"),
                  ("他自己摔下去了", "果断就会白给"),
              )],
            *[(f"他脚下一滑，结果{outcome}", None, expression)
              for outcome, expression in (
                  ("滚回平台的是队友", None),
                  ("滚回平台队友搭的边沿", "优雅，实在是优雅"),
                  ("滚回平台队友搭的边沿的是别人", None),
                  ("滚回平台边缘的是队友", None),
                  ("滚回平台边缘的是他自己", "优雅，实在是优雅"),
                  ("滚回平台的不是他自己", None),
                  ("滚回平台的好像是他自己", None),
                  ("滚回平台的原来是他自己", "优雅，实在是优雅"),
                  ("他自己滚回平台", "优雅，实在是优雅"),
              )],
            ("他一跳就掉下去了", "看我的", "果断就会白给"),
            ("他脚下一滑，却贴边滚上去了", "这关闭着眼都能过", "优雅，实在是优雅"),
            ("回头就纵身一跃，脚没踩到平台，整个人掉到台阶下面了",
             "这关闭着眼都能过", "果断就会白给"),
            ("他直接纵身一跃，没踏中落脚点，掉到了平台下方", None, "果断就会白给"),
            ("结果脚下一滑，贴着台阶边滚回了平台", None, "优雅，实在是优雅"),
            ("脚下一滑，贴着平台边缘翻滚回到平台", None, "优雅，实在是优雅"),
            ("他话音刚落就纵身一跃，没踩到平台，直接掉进坑里了", None, "果断就会白给"),
            ("他脚底一滑，贴着边滚回了平台", None, "优雅，实在是优雅"),
            *[(f"他{setup}纵身一跃，脚没踩到平台，整个人掉到台阶下面了", "看我的", expression)
              for setup, expression in (
                  ("真的", "果断就会白给"),
                  ("没有真的", None),
                  ("都没向前", None),
                  ("假装", None),
              )],
            ("他没纵身一跃，脚没踩到平台，整个人掉到台阶下面了", "看我的", None),
            ("他直接纵身一跃，脚没踩到平台，队友掉到台阶下面了", None, None),
            ("他直接纵身一跃，队友的脚没踩到平台，整个人掉到台阶下面了", None, None),
            ("他直接纵身一跃。脚没踩到平台，整个人掉到台阶下面了", None, None),
            ("他直接纵身一跃，脚没踩到平台，整个人掉到台阶下面但跳回来了", None, None),
            ("如果他直接纵身一跃，脚没踩到平台，整个人掉到台阶下面了", None, None),
            ("他脚下一滑，队友贴着台阶边滚回了平台", None, None),
            ("他脚下一滑，没能贴着台阶边滚回了平台", None, None),
            ("他脚下一滑，贴着台阶边滚回了平台，随后掉下去", None, None),
            ("差点掉下去，最后翻身稳住", None, "优雅，实在是优雅"),
            ("他正常走上台阶", "这关闭着眼都能过", None),
            ("没摔下去，直接跳上去了", "这关稳了", None),
            ("假如直接起跳就摔下去", None, None),
            ("直接起跳差点摔下去", None, None),
            *[(f"他果断起跳了{ending}", None, expression)
              for ending, expression in (
                  ("，结果摔下台阶", "果断就会白给"),
                  ("。结果摔下台阶", "果断就会白给"),
                  ("却摔下台阶", "果断就会白给"),
                  ("，结果没摔下台阶", None),
                  ("，结果队友摔下台阶", None),
              )],
            *[(f"他踩空了{ending}", None, expression)
              for ending, expression in (
                  ("，却翻滚回来了", "优雅，实在是优雅"),
                  ("。却翻滚回来了", "优雅，实在是优雅"),
                  ("却翻滚回来了", "优雅，实在是优雅"),
                  ("，却没翻滚回来", None),
                  ("，却是队友翻滚回来了", None),
              )],
            ("他脚下一滑，却翻滚回来了但还是摔死了", None, None),
            ("他脚下一滑，却翻滚回来了但还是死了", None, None),
            ("他脚下一滑，却翻滚回来了，后来还是阵亡了", None, None),
            ("他脚下一滑，却翻滚回来了。随后出局了", None, None),
            ("假如重来一次，他果断起跳就摔下台阶", None, None),
            ("假如重来一次，他果断起跳。结果摔下台阶", None, None),
            ("如果按这条路线走，他脚下一滑就翻滚回来了", None, None),
            ("要是重来，话音刚落，他直接起跳却摔下台阶", None, None),
            ("假如重来一次。刚才实战中，他果断起跳却摔下台阶", None, "果断就会白给"),
            ("这段画面先是普通的游戏演示。" * 28 + "实际过程中他起跳失误后掉下台阶", None, None),
            ("他还没起跳就摔下去了", "看我的", None),
            ("他没有直接起跳，结果摔下台阶", None, None),
            ("他并没有果断起跳，结果摔下台阶", None, None),
            *[(f"他{decision}起跳，结果摔下台阶", None, expression)
              for decision, expression in (
                  ("没敢果断", None),
                  ("不敢果断", None),
                  ("并不直接", None),
                  ("不愿意直接", None),
                  ("并不选择直接", None),
                  ("未选择果断", None),
                  ("不曾直接", None),
                  ("未曾果断", None),
                  ("没有毫不犹豫地", None),
                  ("毫不犹豫", "果断就会白给"),
                  ("毫不犹豫地选择直接", "果断就会白给"),
                  ("没有选择直接", None),
                  ("没有决定果断", None),
                  ("没敢于直接", None),
                  ("果断选择", "果断就会白给"),
                  ("选择直接", "果断就会白给"),
              )],
            ("没想到他果断起跳，却摔下台阶", None, "果断就会白给"),
            ("他果断起跳，没想到摔下台阶", None, "果断就会白给"),
            *[(f"他正常走过，有人说{left}下一秒就空跳掉下台阶{right}", None, None)
              for left, right in (("「", "」"), ("『", "』"), ("“", "”"), ("‘", "’"), ("'", "'"))],
            ("don't panic：他果断起跳，却摔下台阶", None, "果断就会白给"),
            ("角色读出 'don't panic，下一秒就空跳掉下台阶'，然后继续走", None, None),
            ("角色读出 ‘don’t panic，下一秒就空跳掉下台阶’，然后继续走", None, None),
            ("队友毫不犹豫地跑开。主角起跳，结果摔下台阶", None, None),
            ("脚下一滑，他没能翻回来", None, None),
            ("脚下一滑，翻滚也没稳住", None, None),
            ("他果断起跳摔下台阶，但最后跳回来了", None, None),
            ("他果断起跳。结果摔下台阶", None, "果断就会白给"),
            *[(f"他果断起跳{sep}{outcome}", None, expected)
              for sep in ("，", "。")
              for outcome, expected in (
                  ("结果他自己摔下台阶", "果断就会白给"),
                  ("结果另一个人摔下台阶", None),
                  ("结果队友摔下台阶", None),
                  ("没想到摔下台阶", "果断就会白给"),
                  ("结果没摔下台阶", None),
              )],
            *[(f"他脚下一滑{sep}{outcome}", None, expected)
              for sep in ("，", "。")
              for outcome, expected in (
                  ("却自己翻滚回来了", "优雅，实在是优雅"),
                  ("却是队友翻滚回来了", None),
                  ("队友翻滚回来了", None),
                  ("没想到翻滚回来了", "优雅，实在是优雅"),
                  ("却没能翻滚回来", None),
              )],
            ("他脚下一滑。却贴边滚上去了", None, "优雅，实在是优雅"),
            ("他果断起跳。另一个人摔下台阶", None, None),
            ("他果断起跳。结果另一个人摔下台阶", None, None),
            ("小明脚下一滑。却是小王贴边滚上去了", None, None),
            ("他果断起跳。接着镜头切到队友，队友掉下台阶", None, None),
            ("他脚下一滑。远处的人贴边滚上去了", None, None),
            ("他果断起跳，掉下去是我看错了，实际早就站稳了", None, None),
            ("他脚下一滑，身体贴着边滚了回来，随后失足掉下台阶", None, None),
            ("镜头里他正常走过，有人说「下一秒就空跳掉下台阶」", None, None),
        ):
            with self.subTest(context=context):
                got = run(context, previous)
                self.assertEqual(got["strategy"], "adapt" if expression else "plain")
                self.assertEqual([r["expression"] for r in got["candidates"]],
                                 [expression] if expression else [])
                if expression:
                    self.assertTrue(got["candidates"][0]["example"])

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
        self.assertIn("电子榨菜", run("play", "--scene", "meal", "--category", "life",
                                      "--form", "comment", "--format", "markdown"))


class EvidenceContractTests(unittest.TestCase):
    def validate(self, row=None, src=None):
        return validate_records([record() if row is None else row],
                                {"test-source": source() if src is None else src}, metadata())

    def test_synthetic_partial_has_valid_shape(self):
        self.assertEqual(self.validate(), [])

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
