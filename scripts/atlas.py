#!/usr/bin/env python3
"""Search a local, provenance-aware Bilibili meme catalogue."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
import json
import math
from pathlib import Path
import re
import stat
import sys
import unicodedata

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
SHARDS = ("2009-2015.json", "2016-2020.json", "2021-2026.json")
FUTURE_SHARD = re.compile(r"([0-9]{4})-([0-9]{4})\.json\Z")
CATEGORIES = ("community", "acg", "guichu", "game", "live", "music", "film", "life", "tech", "esports", "vtuber")
STATUS = ("verified", "partial", "candidate")
LABELS = {"verified": "已核实", "partial": "部分核实", "candidate": "待补证"}


CLAIM_LABELS = {"meaning": "词义", "origin": "起源", "date": "日期", "platform_usage": "站内用法"}
FORMS = ("danmaku", "comment", "reply")
# Scene IDs describe the action in the supplied moment, not the video's popularity.
SCENES = {
    "nostalgia": ("熟悉的作品、画面或旋律重现", ("mid-youth-return",),
                  ("acg", "film", "game", "music", "guichu", "community")),
    "crossover": ("两个熟悉的作品、角色或创作者同场", ("mid-double-fan",),
                  ("acg", "game", "music", "vtuber", "film", "guichu", "live", "community")),
    "preference-flip": ("先嫌弃，实际体验后改观", ("mid-true-fragrance",), CATEGORIES),
    "meal": ("推荐轻松视频佐餐", ("recent-digital-pickle",),
             ("life", "film", "community", "music", "acg", "live")),
    "composure": ("画面里从容化解意外", ("recent-elegant",), CATEGORIES),
    "moved": ("对剧情中的感人细节作即时回应", ("mid-teary",),
              ("acg", "film", "game", "music", "community")),
}
FORM_FOCUS = {
    "danmaku": "对准此刻画面，留一句即时反应。",
    "comment": "挑一个具体细节，补出为什么好笑、好看或让你想到前文。",
    "reply": "先接住对方上一句的意思，再沿同一细节转折或补一句。",
}


class CatalogueError(ValueError):
    pass


def normalize(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    return "".join(c for c in value if not c.isspace() and not unicodedata.category(c).startswith("P"))


def _json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"JSON 对象字段重复: {key}")
        result[key] = value
    return result


def _json_constant(value):
    raise ValueError(f"不允许非标准 JSON 数值: {value}")


def _json_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"JSON 数值超过有限浮点范围: {value}")
    return number


def strict_json_loads(payload, *, max_depth=None, max_nodes=None):
    """Decode UTF-8 JSON with duplicate, constant, size-shape and Unicode checks."""
    if isinstance(payload, (bytes, bytearray)):
        payload = bytes(payload).decode("utf-8")
    elif not isinstance(payload, str):
        raise TypeError("JSON 输入必须是 UTF-8 字节或文本")
    value = json.loads(payload, object_pairs_hook=_json_object,
                       parse_constant=_json_constant, parse_float=_json_float)
    if max_depth is None and max_nodes is None:
        return value
    if (max_depth is not None
            and (type(max_depth) is not int or max_depth < 0)):
        raise ValueError("JSON 深度上限无效")
    if (max_nodes is not None
            and (type(max_nodes) is not int or max_nodes < 1)):
        raise ValueError("JSON 节点上限无效")
    stack = [(value, 0)]
    nodes = 0
    while stack:
        item, depth = stack.pop()
        nodes += 1
        if ((max_depth is not None and depth > max_depth)
                or (max_nodes is not None and nodes > max_nodes)):
            raise ValueError("JSON 嵌套或节点数量超过安全上限")
        if isinstance(item, dict):
            for key, child in item.items():
                key.encode("utf-8")
                stack.append((child, depth + 1))
        elif isinstance(item, list):
            stack.extend((child, depth + 1) for child in item)
        elif isinstance(item, str):
            item.encode("utf-8")
    return value


def load_json(path: Path):
    try:
        return strict_json_loads(path.read_bytes())
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        raise CatalogueError(f"无法读取知识库文件 {path.name}: {exc}") from exc


def era_for_year(year: int) -> str:
    """Return the index window for a spread year, not a claim of first origin."""
    if not isinstance(year, int) or not 2009 <= year <= 9999:
        raise CatalogueError("时期年份无效")
    if year <= 2015:
        return "2009-2015"
    if year <= 2020:
        return "2016-2020"
    if year <= 2026:
        return "2021-2026"
    first = 2027 + (year - 2027) // 5 * 5
    return f"{first}-{first + 4}"


def shard_files(root: Path = ROOT) -> tuple[str, ...]:
    """List known partitions; require consecutive 5-year windows after 2026."""
    reference = Path(root) / "references"
    for name in SHARDS:
        if not (reference / name).is_file():
            raise CatalogueError(f"缺少知识库分片: {name}")
    later = []
    for path in reference.glob("[0-9]*-[0-9]*.json"):
        if path.name in SHARDS:
            continue
        match = FUTURE_SHARD.fullmatch(path.name)
        if not match:
            raise CatalogueError(f"未知时期分片: {path.name}")
        start, end = map(int, match.groups())
        if start < 2027 or end != start + 4 or (start - 2027) % 5:
            raise CatalogueError(f"时期分片范围无效: {path.name}")
        later.append((start, path.name))
    later.sort()
    for index, (start, name) in enumerate(later):
        if start != 2027 + index * 5:
            raise CatalogueError(f"时期分片不连续: {name}")
    return SHARDS + tuple(name for _, name in later)


@dataclass(frozen=True)
class _CatalogueSnapshot:
    entries: list
    sources: dict
    metadata: dict
    shards: tuple[str, ...]


def _catalogue_path_identity(path):
    value = path.stat(follow_symlinks=False)
    return (value.st_dev, value.st_ino, value.st_mode, value.st_size,
            value.st_mtime_ns, value.st_ctime_ns)


def _check_catalogue_update_lock(root, active_update_lock, expected_token):
    lock = root / ".atlas-update.lock"
    if expected_token is not None:
        from writer_lock import WriterLockError, lock_directory_token
        try:
            observed = lock_directory_token(
                lock, "知识更新", expected_names={"journal.json"})
        except WriterLockError as exc:
            raise CatalogueError("知识更新恢复记录在读取期间发生变化") from exc
        if observed != expected_token:
            raise CatalogueError("知识更新恢复记录在读取期间发生变化")
    elif not active_update_lock and (lock.exists() or lock.is_symlink()):
        raise CatalogueError("知识库正在更新或等待恢复，暂不可查询")


def _capture_catalogue(root, *, active_update_lock=False,
                       _update_lock_token=None):
    if type(active_update_lock) is not bool:
        raise CatalogueError("更新读取状态必须为布尔值")
    reference = root / "references"
    if root.is_symlink() or reference.is_symlink():
        raise CatalogueError("知识库目录不能是符号链接")
    try:
        root_before = _catalogue_path_identity(root)
        reference_before = _catalogue_path_identity(reference)
        if (not stat.S_ISDIR(root_before[2])
                or not stat.S_ISDIR(reference_before[2])):
            raise CatalogueError("知识库目录必须是普通目录")
        _check_catalogue_update_lock(root, active_update_lock, _update_lock_token)
        for path in reference.rglob("*"):
            if path.is_symlink() or not (path.is_file() or path.is_dir()):
                raise CatalogueError(f"参考资料包含符号链接或特殊文件: {path.name}")
        names = shard_files(root)
        inputs = (*names, "sources.json", "metadata.json")
        before = {name: _catalogue_path_identity(reference / name)
                  for name in inputs}
        if any(not stat.S_ISREG(identity[2]) for identity in before.values()):
            raise CatalogueError("知识库输入必须是普通文件")
        captured = {}
        for name in inputs:
            path = reference / name
            body = path.read_bytes()
            if (_catalogue_path_identity(path) != before[name]
                    or len(body) != before[name][3]):
                raise CatalogueError("知识库在读取期间发生变化，请重试")
            captured[name] = body
        after = {name: _catalogue_path_identity(reference / name)
                 for name in inputs}
        if (names != shard_files(root) or before != after
                or root_before != _catalogue_path_identity(root)
                or reference_before != _catalogue_path_identity(reference)):
            raise CatalogueError("知识库在读取期间发生变化，请重试")
        _check_catalogue_update_lock(root, active_update_lock, _update_lock_token)
    except OSError as exc:
        raise CatalogueError(f"知识库在读取期间发生变化或无法读取: {exc}") from exc
    return names, captured


def _load_catalogue_snapshot(root: Path = ROOT, *, as_of=None,
                             active_update_lock=False, _update_lock_token=None):
    root = Path(root)
    names, captured = _capture_catalogue(
        root, active_update_lock=active_update_lock,
        _update_lock_token=_update_lock_token)

    def decoded(name):
        try:
            return strict_json_loads(captured[name])
        except (UnicodeError, ValueError, RecursionError) as exc:
            raise CatalogueError(f"无法读取知识库文件 {name}: {exc}") from exc

    entries = []
    locations = []
    for shard in names:
        rows = decoded(shard)
        if not isinstance(rows, list):
            raise CatalogueError(f"{shard} 必须是数组")
        entries.extend(rows)
        locations.extend((row, shard) for row in rows)
    rows = decoded("sources.json")
    if not isinstance(rows, list):
        raise CatalogueError("sources.json 必须是数组")
    sources = {}
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str):
            raise CatalogueError("来源记录缺少有效 ID")
        if row["id"] in sources:
            raise CatalogueError(f"来源 ID 重复: {row['id']}")
        sources[row["id"]] = row
    for row in entries:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str):
            raise CatalogueError("词条缺少有效 ID")
        if row["id"] in ids:
            raise CatalogueError(f"词条 ID 重复: {row['id']}")
        ids.add(row["id"])
    metadata = decoded("metadata.json")
    # Import after this module is initialized; the validator shares these constants.
    from validate import validate_records
    errors = validate_records(
        entries, sources, metadata,
        allowed_eras=tuple(s[:-5] for s in names),
        as_of=as_of)
    for row, shard in locations:
        if row.get("era") != shard[:-5]:
            errors.append(f"{row['id']}: era 与所在分片 {shard} 不一致")
    if errors:
        raise CatalogueError("数据契约校验失败：\n" + "\n".join(errors))
    return _CatalogueSnapshot(entries, sources, metadata, names)


def load_catalogue(root: Path = ROOT, *, as_of=None, active_update_lock=False):
    snapshot = _load_catalogue_snapshot(
        root, as_of=as_of, active_update_lock=active_update_lock)
    return snapshot.entries, snapshot.sources, snapshot.metadata


def _validate_query(value):
    if not isinstance(value, str):
        raise CatalogueError("查询内容必须是字符串")
    if len(value) > 1000:
        raise CatalogueError("查询内容请控制在 1000 个字符以内")
    if any(unicodedata.category(c) == "Cs" for c in value):
        raise CatalogueError("查询内容包含无效 Unicode 字符")
    if not normalize(value):
        raise CatalogueError("查询内容不能为空或只有标点")


def match_score(entry: dict, query: str):
    q = normalize(query)
    if not q:
        return 0, "none"
    term = normalize(entry["term"])
    aliases = [normalize(a) for a in entry["aliases"]]
    if q == normalize(entry["id"]) or q == term:
        return 1000, "exact"
    if q in aliases:
        return 950, "alias"
    names = [term, *aliases]
    if any(q in name for name in names):
        return 700, "name_contains"
    # Avoid one-character slang swallowing unrelated sentences.
    embedded = [name for name in names if len(name) >= 2 and name in q]
    if embedded:
        return 600 + min(max(map(len, embedded)), 80), "embedded_name"
    fields = normalize(" ".join([entry["meaning"], entry["origin"]["summary"],
                                  *entry["usage"]["contexts"], *entry.get("tags", [])]))
    tokens = [normalize(t) for t in re.split(r"[\s,，;；/]+", query)]
    tokens = [t for t in tokens if t]
    if tokens and all(t in fields for t in tokens):
        return 300 + min(sum(map(len, tokens)), 80), "keywords"
    return 0, "none"


def search(entries, query, *, category=None, era=None, evidence=None,
           include_candidates=False, limit=8, offset=0):
    _validate_query(query)
    if type(limit) is not int or type(offset) is not int or not 1 <= limit <= 50 or offset < 0:
        raise CatalogueError("limit 必须为 1–50 之间的整数，offset 必须为非负整数")
    for value, choices, label in ((category, CATEGORIES, "category"),
                                  (era, tuple(dict.fromkeys([*(name[:-5] for name in SHARDS), *(e["era"] for e in entries)])), "era"),
                                  (evidence, STATUS, "evidence")):
        if value is not None and value not in choices:
            raise CatalogueError(f"无效的 {label} 筛选条件")
    if not isinstance(include_candidates, bool):
        raise CatalogueError("include_candidates 必须为布尔值")
    matches = []
    candidate_matches = 0
    for entry in entries:
        if category and entry["category"] != category:
            continue
        if era and entry["era"] != era:
            continue
        if evidence and entry["evidence_status"] != evidence:
            continue
        score, kind = match_score(entry, query)
        if not score:
            continue
        if entry["evidence_status"] == "candidate" and not (include_candidates or evidence == "candidate"):
            candidate_matches += 1
            continue
        matches.append((score, kind, entry))
    matches.sort(key=lambda item: (-item[0], STATUS.index(item[2]["evidence_status"]), item[2]["id"]))
    return {"query": query, "total": len(matches), "offset": offset, "limit": limit,
            "has_more": offset + limit < len(matches),
            "candidate_matches_excluded": candidate_matches,
            "results": [dict(entry=row, match_type=kind, relevance_score=score)
                        for score, kind, row in matches[offset:offset + limit]]}


def get_entries(entries, identifier):
    _validate_query(identifier)
    q = normalize(identifier)
    return [e for e in entries if q in [normalize(e["id"]), normalize(e["term"]),
                                       *(normalize(a) for a in e["aliases"])]]


def attach_sources(result, sources):
    used = {ref["source_id"] for item in result["results"] for ref in item["entry"]["evidence"]}
    result["sources"] = [sources[sid] for sid in sorted(used)]
    return result


def evidence_for(entries, sources, identifier, claim=None):
    if claim is not None and claim not in CLAIM_LABELS:
        raise CatalogueError("无效的 claim 筛选条件")
    rows = []
    for entry in get_entries(entries, identifier):
        links = []
        for ref in entry["evidence"]:
            if claim is not None and claim not in ref["claims"]:
                continue
            source = sources[ref["source_id"]]
            links.append({"source_id": ref["source_id"], "claims": ref["claims"],
                          "note": ref["note"],
                          "source": {key: source[key] for key in
                                     ("title", "url", "access_level", "limitations")}})
        rows.append({"id": entry["id"], "term": entry["term"], "meaning": entry["meaning"],
                     "evidence_status": entry["evidence_status"],
                     "origin_date": entry["origin"]["date"],
                     "origin_precision": entry["origin"]["precision"],
                     "evidence": links})
    return {"query": identifier, "claim": claim, "total": len(rows),
            "ambiguous": len(rows) > 1, "results": rows}


def suggest_play(entries, *, scene, category, form):
    if scene not in (*SCENES, "other") or category not in CATEGORIES or form not in FORMS:
        raise CatalogueError("无效的场景、分区或表达形式")
    moment, ids, categories = SCENES.get(scene, ("其他场景", (), ()))
    by_id = {entry["id"]: entry for entry in entries}
    candidates = []
    for ident in ids if category in categories else ():
        entry = by_id.get(ident)
        if not entry or entry["evidence_status"] == "candidate" or entry["sensitivity"]:
            continue
        candidates.append({"id": ident, "term": entry["term"], "meaning": entry["meaning"],
                           "fit": moment, "contexts": entry["usage"]["contexts"],
                           "avoid": entry["usage"]["avoid"]})
    return {"scene": scene, "category": category, "form": form, "focus": FORM_FOCUS[form],
            "strategy": "adapt" if candidates else "plain", "candidates": candidates}


def _skip_context_tokens(text, pattern, cursor=0):
    """Consume each matched token once, without regex repetition or rescanning."""
    while cursor < len(text):
        if text[cursor].isspace():
            cursor += 1
            continue
        token = pattern.match(text, cursor)
        if not token:
            break
        cursor = token.end()
    return cursor


def _music_crossover_choice(action):
    """Choose a crossover expression from a confirmed music-and-visual pairing."""
    instruments = r"古筝|二胡|琵琶|笛子|小提琴|钢琴|吉他|打击乐|合唱"
    visuals = r"沙画|皮影戏|水墨动画|剪纸|动画|舞蹈"
    media = rf"(?:{instruments}|{visuals})"
    connector = r"\s*(?:和|与|跟|以及|、)\s*"
    modifiers = r"(?:居然|竟然|还能?|真的|也|就){0,3}"
    appearance = r"同台|同框|同时出现|一起(?:出现|演出|表演)|合作|联动|合演"
    narrative = r"一起(?:讲(?:述)?|演绎|呈现)(?:[^的是否没未配]{0,16}的?)?(?:故事|传说|情节|片段|作品|主题)"
    enacted = rf"(?:{appearance}|{narrative})(?:了)?"
    alongside = rf"\s*{modifiers}(?:配上|配着|搭配|配|[×xX+＋])\s*"
    observed = r"(?:我)?(?:刚|刚刚|今天|这次|这回)?(?:看到|看见|观众看到|画面里|镜头里|这段(?:里)?)?"
    surprise = r"(?:我)?(?:真|真的|还真)?(?:没想到|想不到|意想不到)"
    lead = rf"(?P<lead>{surprise}|{observed})\s*"
    # Require a complete affirmative clause, rather than a pairing inside a report or proposal.
    paired = rf"(?:{alongside}(?P<with>{media})(?:\s*{enacted}|了)?|"
    paired += rf"{connector}(?P<and>{media})\s*{modifiers}{enacted})"
    appreciation = r"\s*(?:居然|竟然)?(?:还)?(?:挺|很|真|蛮)(?:搭|合拍|好看|好听)(?:了)?"
    pairing = re.compile(rf"{lead}(?P<first>{media}){paired}(?:{appreciation})?")
    clauses = [part.strip() for part in re.split(r"[，,。.!！;；\n]+", action) if part.strip()]
    pair_contexts = {}
    for index, part in enumerate(clauses):
        match = pairing.fullmatch(part)
        if not match:
            continue
        left, right = match["first"], match["with"] or match["and"]
        if bool(re.fullmatch(instruments, left)) != bool(re.fullmatch(instruments, right)):
            unexpected = bool(re.fullmatch(surprise, match["lead"]) or re.search(r"居然|竟然", match[0]))
            pair_contexts.setdefault(frozenset((left, right)), set()).add((index, unexpected))
    if len(pair_contexts) != 1:
        return None

    # Prefer a plain response for questions, unrealized plans, and adverse reactions.
    credit_question = (
        r"(?:我?(?:想问问?|想请教)(?:一下|下)?[：:]?\s*)?"
        rf"(?:(?:这|那)(?:段|个|场|次|首|幅))?(?:{media}|伴奏|配乐|画面)"
        r"(?:到底|究竟)?(?:是|由)?谁(?:负责|创作|制作|表演|演奏|画|做|弹|配)的?[呀啊呢]?"
    )
    # A mismatch must be asserted, rather than feared or denied.
    timing = r"(?:节奏|拍子|音画|声画)(?:却|还是|也)?"
    degree = r"(?:完全|根本|一直|有点|总是|严重|真的?)?"
    mismatch = (
        r"(?:但是?|不过|可是?|结果|然而|却)?(?:我?(?:觉得|感觉))?(?:这段|这次|这里|整体)?"
        rf"(?:{timing}{degree}(?:对不上|没对上)(?:拍子?|节奏)?|"
        rf"(?:{timing})?{degree}(?:合不上拍|不合拍|不同步|"
        r"(?:配|搭|配合|搭配)得(?:很乱|乱七八糟|一团糟)))(?:了|啊|呀)?"
    )
    if any(re.fullmatch(credit_question, clause) or re.fullmatch(mismatch, clause) for clause in clauses):
        return None
    if re.search(
        r"[?？]|请问|告诉我|想知道|什么|怎么|哪些|哪两种|能否|能不能|有没有|是不是|"
        r"会不会|[吗么](?:[。！!]|$)|"
        r"如果|假如|要是|假设|希望|期待|想看|打算|准备|计划|本来要|取消|假装|明天|下周|即将|预告|"
        r"不是|并非|(?:没(?:有)?|未)(?:来|合|同|一起|配|联动|看(?:到|见)|播|演|发生)|"
        r"(?:是|只是|来自)(?:传言|传闻|方案|彩排方案|提案|假的|"
        r"[^,，。；;！？!?\n]{0,10}(?:编|杜撰|捏造|虚构)的)|"
        r"(?:^|[，,。；;])\s*假的(?=[。.!！;；,，]|$)|"
        r"消息不实|说错|看错|听错|失败|"
        r"只(?:有|喜欢|爱听|爱看|关注|追)|"
        r"(?:不|没(?:有)?|讨厌|反感)(?:太|怎么|那么|很|再)?(?:喜欢|爱听|爱看|意外|惊喜|搭|和谐)|"
        r"讨厌|反感|难听|难看|失望|尴尬|违和|反话|(?:感觉|觉得)(?:很|挺|比较)?一般|"
        r"(?:效果|表现|听感|观感|观赏性)(?:真的|实在|确实|还是)?"
        r"(?:很|太|挺|比较|特别|有点|相当)?(?:差劲|差(?!不多|距|别|异|点)|糟糕|糟|不佳)|"
        r"(?:^|[，,。；;：:])\s*(?:我(?:刚|之前)?(?:听说|听闻)|据说|据传|传闻(?:说)?|听说|听闻)"
        rf"(?=[，,：:\s]|{media})|"
        r"(?:他|她|有人|朋友|评论区)(?:说|写|问|表示)|(?:说|表示|评论)\s*:",
        action,
    ):
        return None

    pair, mentions = next(iter(pair_contexts.items()))
    pairing_clauses = {index for index, _ in mentions}
    interest_modifier = r"(?:平时|本来|一直|从小|常常|经常|特别|真的|确实|就|很|都|也|还){0,5}"
    interest = r"喜欢|爱听|爱看|爱|关注|追"
    one_interest = rf"{interest_modifier}(?:{interest})\s*"
    list_objects = rf"({media}){connector}({media})"
    for i, clause in enumerate(clauses):
        shared = re.fullmatch(
            rf"我(?:{one_interest}{list_objects}|{interest_modifier}{list_objects}都{one_interest})",
            clause,
        )
        explicit_pair = shared and frozenset(filter(None, shared.groups())) == pair
        referenced_pair = i - 1 in pairing_clauses and re.fullmatch(
            rf"我{interest_modifier}(?:两样|两种|两个|这俩)都{one_interest}", clause)
        if explicit_pair or referenced_pair:
            return "mid-double-fan", "双厨狂喜", "明确喜欢联动双方"
        first = re.fullmatch(rf"我{one_interest}({media})", clause)
        if first and i + 1 < len(clauses):
            second = re.fullmatch(rf"(?:我{one_interest}|(?:也|还){one_interest})({media})", clauses[i + 1])
            if second and frozenset((first[1], second[1])) == pair:
                return "mid-double-fan", "双厨狂喜", "明确喜欢联动双方"

    delightful = r"(?:太|真|挺|有点|好|真是|真够)(?:意外|惊喜)"
    pairing_reaction = rf"(?:(?:这个?|这俩|这两样)(?:组合|搭配|联动)?(?:也|还)?(?:是|让人|令人)?)?{delightful}(?:了)?"
    for index, unexpected in mentions:
        if unexpected or (index + 1 < len(clauses) and re.fullmatch(
                rf"{pairing_reaction}|{surprise}(?:这俩)?这么搭", clauses[index + 1])):
            return "mid-dream-crossover", "梦幻联动", "对跨领域搭配感到惊喜"
    return None



def _tank_engage_choice(action):
    """Match a committed engage, an unready team, and the initiating tank's exit."""
    parts = re.split(r"[，,。；;\n]", action.rstrip("。！!"))
    if len(parts) != 3:
        return None
    engage, team, outcome = (part.strip() for part in parts)
    tank = r"(?:坦克|主坦|重装)"
    commit = r"(?:先|率先|直接|抢先|果断)"
    entry = r"(?:冲进(?:了)?(?:点里|点内|目标点)|进场开团|进点开团|开团)"
    starter = re.fullmatch(rf"({tank}){commit}{entry}(?:了)?", engage)
    if not starter:
        return None
    if not re.fullmatch(r"(?:队友|队伍|全队)(?:都)?(?:还|尚)?(?:没(?:有|来得及)?|未能?)(?:跟上|进场|到位)", team):
        return None
    # The outcome can repeat the tank or omit the subject, but cannot supply another actor.
    lead = r"(?:结果|随后)?"
    elapsed = r"(?:开团(?:还)?不到(?:一|两|二|[1-9])秒|刚进场|一进场|下一秒|立刻|马上)?"
    if not re.fullmatch(rf"{lead}(?:{starter[1]}|他自己|自己)?{elapsed}(?:就|便)?被集火(?:淘汰|击倒出局|带走|打掉)(?:了)?",
                        outcome):
        return None
    return "mid-hesitation", "果断就会白给", "先手脱节后被集火淘汰"


def _game_context_choice(action, previous):
    hypothetical = r"如果|假如|要是|否则"
    correction = rf"{hypothetical}|以为|看错|听错|说错|误判|更正|示范|教学|现实"
    fall = (r"摔(?:下|落)|掉(?:下|进|落)|落空|白给|坠落|踩空|失足"
            r"|掉到(?:了)?(?:台阶|平台)(?:下(?:面|方)?|底下)")
    missed_footing = re.compile(r"(?:脚(?:下)?)?没(?:有|能)?(?:踩|踏)(?:到|中|上)(?:平台|台阶|落脚点)")
    recovery = (r"(?:翻(?:身|滚)?|滚|拉|爬|撑|跳|救)(?:了)?"
                r"(?:回(?:来|去|(?:了|到)?平台)|上(?:去|来)|稳住)|翻身稳住|站稳|回到平台")
    terminal_failure = r"摔死|坠亡|身亡|阵亡|死亡|死了|淘汰|出局"
    jump = r"纵身一跃|空跳|起跳|一跳|跳起|跳了|跳空|跳过去"
    hazard = r"脚(?:下|底)?一滑|滑了(?:一下)?|(?:差点|险些)(?:摔下|掉下)(?:去|台阶|平台)?|失足|踩空|滑下"
    bridge = r"结果|却|但(?:是)?|最后|随后|接着|没想到|哪想到|竟然"
    manner = r"直接|就|一脚|一下|一滚|(?:身体)?贴(?:着(?:平台|台阶)?边|边)(?:缘)?"
    decisive = r"果断|立刻|马上|直接|当即|毫不犹豫|一口气|下一秒|话音刚落|转头就|说完就|刚说|拍胸脯"
    negation = r"(?:还)?没(?:有|能|来得及)?|并未|未能|差点|险些|试图|打算|假装|假意|会"
    decision_verb = r"选择|决定|尝试|考虑|愿意|敢于|敢"
    modifiers = re.compile(rf"(?:{decisive}|{manner}|{decision_verb}|真的|确实|向前|往前)(?:地)?")
    # Match the affirmative idiom as a unit so its inner 不 is not a negator.
    action_polarity = re.compile(rf"毫不犹豫|(?P<negative>{negation}|并?不(?:曾)?|未(?:曾)?)")
    pronoun = re.compile(r"[我他她](?:自己)?")
    previous_setup = re.search(r"闭(?:着)?眼|稳过|稳了|看我的|这还不简单|轻松|直接跳", previous or "")
    separators = "，,。！？!?；;\n "
    clauses = action.rstrip(separators)
    ending = action[len(clauses):]
    parts = re.split(r"([，,。！？!?；;\n]+)", clauses.lstrip(separators))
    segments = [part.strip() for part in parts[::2]]
    if not segments or not segments[-1]:
        return None

    # A condition scopes all comma-linked clauses in its sentence, including
    # an action borrowed by a following result sentence.
    def hypothetical_sentence(index):
        first = index
        while first and not re.search(r"[^，,]", parts[2 * first - 1]):
            first -= 1
        last = index
        while last + 1 < len(segments) and not re.search(r"[^，,]", parts[2 * last + 1]):
            last += 1
        return any(re.search(hypothetical, part) for part in segments[first:last + 1])

    if hypothetical_sentence(len(segments) - 1):
        return None

    for trigger, effect, chosen in (
        (hazard, recovery, ("recent-elegant", "优雅，实在是优雅", "临场救回")),
        (jump, fall, ("mid-hesitation", "果断就会白给", "果断出手却落空")),
    ):
        # Jump failures can include one intermediate missed-footing clause.
        last = len(segments) - 1
        footing_bridge = (trigger == jump and last >= 2
                          and missed_footing.fullmatch(segments[last - 1])
                          and all(re.fullmatch(r"[，,]+", parts[2 * i + 1])
                                  for i in (last - 2, last - 1)))
        for index in range(last, max(-1, last - (3 if footing_bridge else 2)), -1):
            part = segments[index]
            start = re.search(trigger, part)
            if not start or hypothetical_sentence(index):
                continue
            setup = part[:start.start()]
            last_negation = None
            for marker in action_polarity.finditer(setup):
                if marker.lastgroup == "negative":
                    last_negation = marker
            if re.search(correction, part) or (
                last_negation and _skip_context_tokens(setup, modifiers, last_negation.end()) == len(setup)
            ):
                continue
            actor = pronoun.match(setup)
            if actor and _skip_context_tokens(setup, modifiers, actor.end()) == len(setup):
                same_actor = rf"(?:{actor.group()[0]}自己|自己)"
            else:
                same_actor = None
            # 完成体「了」属于前面的动作；已经包含在词项里的「了」计入匹配。
            tail = part[start.end():].lstrip()
            if not start.group().endswith("了"):
                tail = tail.removeprefix("了").lstrip()
            if index != len(segments) - 1:
                if tail:
                    continue
                tail = segments[-1]
                separator = parts[2 * index + 1]
                if re.search(r"[^，,]", separator) and not re.match(rf"(?:{bridge})", tail):
                    continue
            if re.search(correction, tail):
                continue
            # An expectation marker is a connector. A real negation or changed
            # subject remains ahead of the outcome, which prevents a match.
            prefixes = [bridge, manner]
            if same_actor:
                prefixes.append(same_actor)
            if footing_bridge and index == last - 2:
                prefixes.append("整个人")
            lead = re.compile("|".join(f"(?:{item})" for item in prefixes))
            outcome = re.compile(effect).match(tail, _skip_context_tokens(tail, lead))
            if not outcome:
                continue
            conflicting = rf"{fall}|{recovery}|{negation}|也没"
            if trigger == hazard:
                # 中途翻回并不代表最终脱险。
                conflicting += rf"|{terminal_failure}"
            suffix = tail[outcome.end():]
            # 疑问语气紧跟结局或其方向、落点、完成体，后续请求有自己的问号。
            landing = r"(?:去|来|(?:了)?(?:台阶|平台|悬崖|楼梯|坑里?|边缘|边沿))?"
            if re.match(rf"\s*{landing}(?:了|的)?\s*(?:[吗么]|[啊呀吧呢]?[!.~\s]*\?)",
                        suffix + ending):
                continue
            # 结局动词后的「的是……」可以把前面看似省略的主语改为另一位人物。
            # 只接受完整、明确指回动作主语的肯定识别。
            identity = re.search(
                r"的\s*(?:人|玩家|角色)?\s*"
                r"(?=(?:(?:原来|其实|好像|可能|也许|似乎|应该|大概|恐怕|到底|究竟)\s*)?"
                r"(?:并?不)?是|谁)",
                suffix,
            )
            if identity:
                subject = suffix[identity.end():].strip()
                if (not same_actor or re.search(r"[？?]\s*$", action)
                        or not re.fullmatch(rf"(?:原来|其实)?是{same_actor}(?:本人)?", subject)):
                    continue
                suffix = suffix[:identity.start()]
            if re.search(conflicting, suffix):
                continue
            if trigger == jump and not (re.search(decisive, setup) or previous_setup
                                        or (index and re.fullmatch(r"话音刚落|说完|刚说完|下一秒", segments[index - 1]))):
                continue
            return chosen
    return None


def suggest_context_play(entries, *, context, previous=None, category, form):
    """Select a corpus form from the described outcome before drafting a line."""
    _validate_query(context)
    if previous is not None:
        _validate_query(previous)
    if category not in CATEGORIES or form not in FORMS:
        raise CatalogueError("无效的分区或表达形式")
    result = {"category": category, "form": form, "focus": FORM_FOCUS[form],
              "strategy": "plain", "candidates": []}
    if category not in ("game", "esports", "live", "music"):
        return result

    # Quotes describe neither the current outcome nor the speaker’s own stance.
    # ASCII apostrophes inside Latin words are not dialogue delimiters.
    # Inside a quotation, keep contractions such as "don't" in the same span.
    latin_word = r"[A-Za-z0-9]"
    quoted = (
        r"「[^」]*」|『[^』]*』|“[^”]*”|\x22[^\x22]*\x22"
        rf"|‘(?:[^’]|(?<={latin_word})’(?={latin_word}))*’"
        rf"|(?<!{latin_word})'(?:[^']|(?<={latin_word})'(?={latin_word}))*'"
    )
    action = unicodedata.normalize("NFKC", re.sub(quoted, " ", context))
    if category == "music":
        chosen = _music_crossover_choice(action)
    else:
        chosen = (_tank_engage_choice(action) if category in ("game", "esports") else None)
        chosen = chosen or _game_context_choice(action, previous)
    if not chosen:
        return result
    ident, phrase, fit = chosen

    for entry in entries:
        if (entry["id"] == ident and entry["evidence_status"] != "candidate"
                and not entry["sensitivity"]
                and (phrase == entry["term"] or phrase in entry["aliases"])):
            result["candidates"].append(
                {"id": ident, "term": entry["term"], "meaning": entry["meaning"],
                 "fit": fit, "expression": phrase, "example": entry["usage"]["example"],
                 "contexts": entry["usage"]["contexts"], "avoid": entry["usage"]["avoid"]})
            result["strategy"] = "adapt"
            break
    return result


def evidence_markdown(result):
    label = CLAIM_LABELS.get(result["claim"], "全部命题")
    lines = [f"资料版本：{result['version']}；资料截止日：{result['knowledge_cutoff']}。",
             f"找到 {result['total']} 项；筛选：{label}。", ""]
    for row in result["results"]:
        lines.extend([f"## {row['term']}（{row['id']}）", "", row["meaning"],
                      f"条目状态：{LABELS[row['evidence_status']]}；本版命题来源登记 {len(row['evidence'])} 条。"])
        if row["origin_date"] and result["claim"] in (None, "origin"):
            lines.append(f"词条登记的起源节点日期：{row['origin_date']}（{row['origin_precision']}）。")
        for link in row["evidence"]:
            source = link["source"]
            claims = "、".join(CLAIM_LABELS[c] for c in link["claims"])
            lines.append(f"- [{source['title']}]({source['url']})（{claims}；{source['access_level']}）：{link['note']}")
            if source["limitations"]:
                lines.append(f"  - 来源局限：{source['limitations']}")
        lines.append("")
    return "\n".join(lines)


def play_markdown(result):
    lines = [result["focus"]]
    if not result["candidates"]:
        lines.append("用日常表达接住这个细节即可。")
    for row in result["candidates"]:
        lines.append(f"- **{row['term']}**：{row['fit']}。{row['meaning']}")
        if "expression" in row:
            lines.append(f"  - 梗式：{row['expression']}。词条例句：{row['example']}")
        lines.append(f"  - 使用边界：{'；'.join(row['avoid'])}")
    return "\n".join(lines)


def stats(entries, sources, metadata):
    return {"version": metadata["version"], "knowledge_cutoff": metadata["knowledge_cutoff"],
            "entries": len(entries), "sources": len(sources),
            "by_evidence": dict(sorted(Counter(e["evidence_status"] for e in entries).items())),
            "by_era": dict(sorted(Counter(e["era"] for e in entries).items())),
            "by_category": dict(sorted(Counter(e["category"] for e in entries).items())),
            "source_access": dict(sorted(Counter(s["access_level"] for s in sources.values()).items())),
            "coverage": "按年代与分区组织的收录集；未建立全站历史梗总量，不计算全量覆盖率"}


def markdown(result):
    if "results" not in result:
        return "```json\n" + json.dumps(result, ensure_ascii=False, indent=2) + "\n```\n"
    lines = []
    if "version" in result and "knowledge_cutoff" in result:
        lines += [f"资料版本：{result['version']}；资料截止日：{result['knowledge_cutoff']}。", ""]
    lines += [f"找到 {result['total']} 项，本页显示 {len(result['results'])} 项。", ""]
    source_map = {s["id"]: s for s in result.get("sources", [])}
    for item in result["results"]:
        e = item["entry"]
        lines += [f"## {e['term']}", "", e["meaning"], "",
                  f"**出处：** {e['origin']['summary']}",
                  f"**证据：** {LABELS[e['evidence_status']]}；索引时期 {e['era']}。", "",
                  f"**适用场景：** {'；'.join(e['usage']['contexts'])}",
                  f"**例句：** {e['usage']['example']}",
                  f"**使用边界：** {'；'.join(e['usage']['avoid'])}", ""]
        if e.get("notes"):
            lines += [f"**资料说明：** {e['notes']}", ""]
        for ref in e["evidence"]:
            s = source_map[ref["source_id"]]
            lines += [f"- [{s['title']}]({s['url']})：{ref['note']}（{s['access_level']}）"]
        lines.append("")
    if result.get("candidate_matches_excluded"):
        lines += [f"另有 {result['candidate_matches_excluded']} 项待补证命中；使用 --include-candidates 查看。", ""]
    if result.get("has_more"):
        lines += [f"下一页：--offset {result['offset'] + result['limit']}", ""]
    return "\n".join(lines)


def bounded_int(value):
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("请输入整数") from exc
    if number < 0:
        raise argparse.ArgumentTypeError("不得为负数")
    return number


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    lookup = sub.add_parser("search", help="按词条、别名与关键词检索")
    lookup.add_argument("query")
    lookup.add_argument("--category", choices=CATEGORIES)
    lookup.add_argument("--era")
    lookup.add_argument("--evidence", choices=STATUS)
    lookup.add_argument("--include-candidates", action="store_true")
    lookup.add_argument("--limit", type=bounded_int, default=8)
    lookup.add_argument("--offset", type=bounded_int, default=0)
    lookup.add_argument("--format", choices=("json", "markdown"), default="json")
    get = sub.add_parser("get", help="读取 ID、词条名或别名的完整记录")
    get.add_argument("identifier")
    get.add_argument("--format", choices=("json", "markdown"), default="json")
    sources_parser = sub.add_parser("evidence", help="按词条及命题读取来源")
    sources_parser.add_argument("identifier")
    sources_parser.add_argument("--claim", choices=CLAIM_LABELS)
    sources_parser.add_argument("--format", choices=("json", "markdown"), default="json")
    play = sub.add_parser("play", help="按具体场景、分区和表达形式选梗")
    play_input = play.add_mutually_exclusive_group(required=True)
    play_input.add_argument("--scene", choices=(*SCENES, "other"),
                      help="；".join([*(f"{key}：{value[0]}" for key, value in SCENES.items()), "other：其他场景"]))
    play_input.add_argument("--context", help="画面或动作描述（支持部分游戏结局、团战先手脱节和音乐视觉联动）")
    play.add_argument("--previous", help="画面发生前的原话，与 --context 一起使用")
    play.add_argument("--category", required=True, choices=CATEGORIES)
    play.add_argument("--form", required=True, choices=FORMS)
    play.add_argument("--format", choices=("json", "markdown"), default="json")
    summary = sub.add_parser("stats", help="显示真实收录统计")
    summary.add_argument("--format", choices=("json", "markdown"), default="json")
    args = parser.parse_args(argv)
    if args.command == "play" and args.previous is not None and args.context is None:
        play.error("--previous 须与 --context 一起使用")
    try:
        entries, sources, metadata = load_catalogue()
        if args.command == "search":
            result = search(entries, args.query, category=args.category, era=args.era,
                            evidence=args.evidence, include_candidates=args.include_candidates,
                            limit=args.limit, offset=args.offset)
            attach_sources(result, sources)
        elif args.command == "get":
            found = get_entries(entries, args.identifier)
            result = {"query": args.identifier, "total": len(found), "ambiguous": len(found) > 1,
                      "results": [{"entry": e, "match_type": "exact"} for e in found]}
            attach_sources(result, sources)
        elif args.command == "evidence":
            result = evidence_for(entries, sources, args.identifier, args.claim)
        elif args.command == "play":
            if args.context is None:
                result = suggest_play(entries, scene=args.scene, category=args.category, form=args.form)
            else:
                result = suggest_context_play(entries, context=args.context, previous=args.previous,
                                              category=args.category, form=args.form)
        else:
            result = stats(entries, sources, metadata)
        if args.command in ("search", "get", "evidence"):
            result["version"] = metadata["version"]
            result["knowledge_cutoff"] = metadata["knowledge_cutoff"]
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        render = {"evidence": evidence_markdown, "play": play_markdown}.get(args.command, markdown)
        print(render(result) if args.format == "markdown" else json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (CatalogueError, KeyError, TypeError) as exc:
        print(f"知识库查询失败：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
