#!/usr/bin/env python3
"""Construct release metadata and verify installation artifacts offline."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from zipfile import BadZipFile, ZipFile

sys.dont_write_bytecode = True

from package import (PackageError, _capture_project, capture_files, verify_archive,
                     version_of)

ROOT = Path(__file__).resolve().parents[1]
FORMAT = "bilibili-meme-atlas-release/v1"
MANIFEST_ARTIFACT_FIELDS = {"format", "version", "source", "package"}
MANIFEST_TEXT_FIELDS = {"title", "notes"}
SEMVER = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\Z")
DIGEST = re.compile(r"[a-f0-9]{64}\Z")
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")
REVISION = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})\Z")


class ReleaseError(ValueError):
    pass


def _reject_duplicate_fields(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ReleaseError(f"JSON 含重复字段: {key}")
        value[key] = item
    return value


def read_json(path):
    try:
        return json.loads(
            Path(path).read_text(encoding="utf-8"),
            object_pairs_hook=_reject_duplicate_fields)
    except (OSError, UnicodeError, ValueError) as exc:
        if isinstance(exc, ReleaseError):
            raise
        raise ReleaseError(f"无法读取 JSON: {exc}") from exc


def _digest(value):
    return isinstance(value, str) and DIGEST.fullmatch(value) is not None


def _positive(value):
    return type(value) is int and value > 0


def snapshot_identity(files: dict[str, bytes]) -> dict:
    inventory = [
        {"path": name, "bytes": len(body),
         "sha256": hashlib.sha256(body).hexdigest()}
        for name, body in sorted(files.items())
    ]
    encoded = json.dumps(
        inventory, ensure_ascii=False, sort_keys=True,
        separators=(",", ":")).encode("utf-8")
    return {
        "files": len(inventory),
        "sha256": hashlib.sha256(encoded).hexdigest(),
    }


def archive_filename(version: str) -> str:
    return f"bilibili-meme-atlas-v{version}.zip"


def checksums_filename(version: str) -> str:
    return f"SHA256SUMS-v{version}.txt"


def expected_checksums(manifest: dict) -> bytes:
    package = manifest["package"]
    if package["kind"] != "skill_zip":
        raise ReleaseError("纯源码发行没有归档校验和文件")
    return f"{package['sha256']}  {package['name']}\n".encode("ascii")


def _release_notes(path, version):
    body = Path(path).read_bytes().decode("utf-8")
    first_line = body.partition("\n")[0].removesuffix("\r").removeprefix("# ")
    return body, first_line or f"v{version}"


def _asset_paths(version: str, directory) -> tuple[Path, Path]:
    directory = Path(directory)
    expected = {archive_filename(version), checksums_filename(version)}
    if (directory.is_symlink() or not directory.is_dir()
            or {path.name for path in directory.iterdir()} != expected):
        raise ReleaseError("资产目录须恰好包含版本归档与校验和文件")
    archive = directory / archive_filename(version)
    checksums = directory / checksums_filename(version)
    if (archive.is_symlink() or checksums.is_symlink()
            or not archive.is_file() or not checksums.is_file()):
        raise ReleaseError("发行资产必须是普通文件")
    return archive, checksums


def _archive_description(archive, files):
    return {"kind": "skill_zip", "name": archive.name,
            **verify_archive(archive, files)}


def _file_summary(source):
    digest = hashlib.sha256()
    size = 0
    for block in iter(lambda: source.read(1024 * 1024), b""):
        digest.update(block)
        size += len(block)
    return {"bytes": size, "sha256": digest.hexdigest()}


def describe(source_root, notes, assets_dir=None) -> dict:
    """Construct a release manifest from the source, notes and optional assets."""
    files, _ = _capture_project(Path(source_root))
    version = version_of(files)
    body, title = _release_notes(notes, version)
    note_bytes = body.encode("utf-8")
    manifest = {
        "format": FORMAT,
        "version": version,
        "title": title,
        "source": snapshot_identity(files),
        "notes": {
            "bytes": len(note_bytes),
            "sha256": hashlib.sha256(note_bytes).hexdigest(),
        },
        "package": {"kind": "source_only"},
    }
    if assets_dir is not None:
        archive = Path(assets_dir) / archive_filename(version)
        with archive.open("rb") as source:
            with ZipFile(source) as bundle:
                members = len(bundle.infolist())
            source.seek(0)
            manifest["package"] = {
                "kind": "skill_zip", "name": archive.name,
                "files": members, **_file_summary(source),
            }
    return manifest


def _manifest_artifacts(value) -> dict:
    if (not isinstance(value, dict)
            or set(value) - MANIFEST_TEXT_FIELDS != MANIFEST_ARTIFACT_FIELDS
            or value["format"] != FORMAT):
        raise ReleaseError("发行清单字段或格式无效")
    version = value["version"]
    if not isinstance(version, str) or not SEMVER.fullmatch(version):
        raise ReleaseError("发行版本必须为三段数字版本")
    source = value["source"]
    if (not isinstance(source, dict) or set(source) != {"files", "sha256"}
            or not _positive(source["files"]) or not _digest(source["sha256"])):
        raise ReleaseError("源码身份无效")
    package = value["package"]
    if not isinstance(package, dict):
        raise ReleaseError("归档合同无效")
    if package.get("kind") == "source_only":
        if set(package) != {"kind"}:
            raise ReleaseError("纯源码发行含未定义字段")
    elif package.get("kind") == "skill_zip":
        if (set(package) != {"kind", "name", "files", "bytes", "sha256"}
                or package["name"] != archive_filename(version)
                or not _positive(package["files"])
                or not _positive(package["bytes"])
                or not _digest(package["sha256"])):
            raise ReleaseError("归档身份无效")
    else:
        raise ReleaseError("不支持的发行资产类型")
    return value


def _checked_source(manifest, source_root):
    files = capture_files(Path(source_root))
    if version_of(files) != manifest["version"]:
        raise ReleaseError("源码版本与发行清单不一致")
    if snapshot_identity(files) != manifest["source"]:
        raise ReleaseError("源码快照身份不一致")
    return files


def _checked_assets(version, package, files, assets_dir):
    if package is not None and package["kind"] == "source_only":
        if assets_dir is not None and any(Path(assets_dir).iterdir()):
            raise ReleaseError("纯源码发行不得包含自定义资产")
        return {}
    if assets_dir is None:
        raise ReleaseError("归档发行须提供资产目录")
    archive, checksums = _asset_paths(version, assets_dir)
    observed_package = _archive_description(archive, files)
    if package is not None and observed_package != package:
        raise ReleaseError("归档内容与发行清单不一致")
    expected_checksum = expected_checksums({"package": observed_package})
    with archive.open("rb") as source:
        archive_bytes = source.read(observed_package["bytes"] + 1)
    with checksums.open("rb") as source:
        checksum_bytes = source.read(len(expected_checksum) + 1)
    if (len(archive_bytes) != observed_package["bytes"]
            or hashlib.sha256(archive_bytes).hexdigest() != observed_package["sha256"]
            or checksum_bytes != expected_checksum):
        raise ReleaseError("发行资产字节不一致")
    return {archive.name: archive_bytes, checksums.name: checksum_bytes}


def prepare_request(manifest, source_root, notes, assets_dir=None) -> dict:
    """Construct a release request; manifest is a legacy input."""
    meta = Path(source_root) / "references" / "metadata.json"
    version = version_of({"references/metadata.json": meta.read_bytes()})
    body, title = _release_notes(notes, version)
    assets = []
    if assets_dir is not None:
        directory = Path(assets_dir)
        for name in sorted((archive_filename(version), checksums_filename(version))):
            with (directory / name).open("rb") as source:
                assets.append({"name": name, **_file_summary(source)})
    return {
        "format": "bilibili-meme-atlas-release-request/v1",
        "tag": "v" + version,
        "name": title,
        "body": body,
        "draft": False,
        "prerelease": False,
        "assets": assets,
    }


def _release_target(repository, source_revision) -> tuple[str, str]:
    if (not isinstance(repository, str) or not REPOSITORY.fullmatch(repository)
            or any(part in {".", ".."} for part in repository.split("/"))):
        raise ReleaseError("发行仓库须为 owner/name")
    if (not isinstance(source_revision, str)
            or not REVISION.fullmatch(source_revision)):
        raise ReleaseError("源码修订须为完整提交标识")
    return repository, source_revision


def prepare_installable_request(manifest, source_root, notes, repository,
                                source_revision, assets_dir) -> dict:
    """Bind an installable release request to one repository and source revision."""
    request = prepare_request(manifest, source_root, notes, assets_dir)
    return {
        **request,
        "format": "bilibili-meme-atlas-installable-release-request/v1",
        "repository": repository,
        "source_revision": source_revision,
    }


def _verify_observed_assets(tag, observed_assets, bodies):
    assets = {}
    for item in observed_assets:
        if (not isinstance(item, dict)
                or set(item) != {"name", "size", "digest"}
                or not isinstance(item["name"], str)
                or type(item["size"]) is not int or item["size"] < 0
                or not isinstance(item["digest"], str)
                or item["name"] in assets):
            raise ReleaseError("发行资产须提供唯一名称、字节数和可信摘要")
        assets[item["name"]] = item
    if set(assets) != set(bodies):
        raise ReleaseError("发行资产列表不一致")
    for name, body in bodies.items():
        item = assets[name]
        if item["size"] != len(body):
            raise ReleaseError("发行资产长度不一致")
        if item["digest"] != "sha256:" + hashlib.sha256(body).hexdigest():
            raise ReleaseError("发行资产摘要不一致")
    return {
        "result": "MATCH",
        "tag": tag,
        "assets": [assets[name] for name in sorted(assets)],
    }


def verify_installable_observation(manifest, source_root, notes, observation,
                                   repository, source_revision,
                                   assets_dir) -> dict:
    """Verify installable artifacts; the legacy notes argument is unused."""
    repository, source_revision = _release_target(repository, source_revision)
    required = {"tag", "draft", "prerelease", "assets", "repository", "tag_target"}
    if (not isinstance(observation, dict)
            or set(observation) - {"name", "body"} != required
            or observation["repository"] != repository
            or observation["tag_target"] != source_revision):
        raise ReleaseError("发行仓库或标签解析的源码修订不一致")
    if manifest is None:
        files = capture_files(Path(source_root))
        version = version_of(files)
        package = None
    else:
        manifest = _manifest_artifacts(manifest)
        package = manifest["package"]
        if package["kind"] != "skill_zip":
            raise ReleaseError("纯源码发行不满足安装前置条件")
        files = _checked_source(manifest, source_root)
        version = manifest["version"]
    if (observation["tag"] != "v" + version
            or observation["draft"] is not False
            or observation["prerelease"] is not False
            or not isinstance(observation["assets"], list)):
        raise ReleaseError("发行元数据与本地合同不一致")
    bodies = _checked_assets(version, package, files, assets_dir)
    result = _verify_observed_assets(observation["tag"], observation["assets"], bodies)
    return {
        **result,
        "repository": repository,
        "source_revision": source_revision,
        "installable": True,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    describe_command = commands.add_parser("describe", help="从本地字节生成发行清单")
    describe_command.add_argument("--source-root", type=Path, default=ROOT)
    describe_command.add_argument("--notes", type=Path, required=True)
    describe_command.add_argument("--assets-dir", type=Path)
    prepare = commands.add_parser("prepare-request", help="生成中立发行对象")
    bound = commands.add_parser("prepare-installable-request", help="生成绑定仓库与源码修订的发行对象")
    install = commands.add_parser("verify-installable-release", help="核对仓库、标签目标与可安装资产")
    for command in (prepare, bound, install):
        installing = command is install
        command.add_argument("--manifest", type=Path,
                             help=None if installing else argparse.SUPPRESS)
        command.add_argument("--source-root", type=Path, default=ROOT)
        command.add_argument("--notes", type=Path, required=not installing,
                             help=argparse.SUPPRESS if installing else None)
        command.add_argument("--assets-dir", type=Path, required=command is not prepare)
        if command is not prepare:
            command.add_argument("--repository", required=True)
            command.add_argument("--source-revision", required=True)
    install.add_argument("--metadata", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "describe":
            result = describe(args.source_root, args.notes, args.assets_dir)
        else:
            if args.action == "prepare-request":
                result = prepare_request(None, args.source_root, args.notes, args.assets_dir)
            elif args.action == "prepare-installable-request":
                result = prepare_installable_request(
                    None, args.source_root, args.notes,
                    args.repository, args.source_revision, args.assets_dir)
            else:
                manifest = read_json(args.manifest) if args.manifest is not None else None
                result = verify_installable_observation(
                    manifest, args.source_root, args.notes,
                    read_json(args.metadata), args.repository,
                    args.source_revision, args.assets_dir)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (BadZipFile, ReleaseError, PackageError, OSError, ValueError, TypeError, UnicodeError) as exc:
        message = ("发行字节校验失败" if args.action == "verify-installable-release"
                   else "发行元数据生成失败")
        print(f"{message}：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
