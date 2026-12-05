# 离线发行字节合同

## 范围

`scripts/release.py` 生成发行元数据，并离线核对安装资产。安装核对绑定 `owner/name` 仓库和完整源码修订，并核对标签实际解析到该修订。命令读取本地输入并向标准输出写入 JSON。

迁移旧流程时，删去 `lint`、`check-source`、`verify-release` 步骤。发行元数据使用 `describe` 和 `prepare-request` 生成，安装资产使用 `verify-installable-release` 核对。

版本使用三段数字格式，标签为 `v<version>`。生成发行请求时，UTF-8 说明文件提供正文，首行去掉 Markdown 一级标题前缀后作为标题；首行为空时标题使用标签。资料截止日表示语料核查时点。

## 清单

清单格式为 `bilibili-meme-atlas-release/v1`，顶层恰好包含：

- `format`、`version`、`title`；
- `source`：完整项目文件数和运行时目录身份；
- `notes`：发行说明字节数和摘要，仅作为说明文件的描述信息；
- `package`：`source_only`，或 `skill_zip` 的固定文件名、文件数、字节数和运行时身份。

`source_only` 不接受自定义资产，也不满足安装前置条件。`skill_zip` 的资产目录须恰好包含 `bilibili-meme-atlas-v<version>.zip` 和 `SHA256SUMS-v<version>.txt`。校验和文件只有一行：归档摘要、两个 ASCII 空格、归档文件名和单个 LF。首次发行和任何供安装的发行都必须使用 `skill_zip`。

## 生成发行元数据

在项目目录之外准备说明和资产，并将 `describe` 的 JSON 标准输出保存为清单：

```bash
python3 scripts/package.py build --output /已有目录/assets/bilibili-meme-atlas-vX.Y.Z.zip
python3 scripts/release.py describe \
  --notes /已有目录/notes.md \
  --assets-dir /已有目录/assets
python3 scripts/release.py prepare-request \
  --notes /已有目录/notes.md \
  --assets-dir /已有目录/assets
```

`prepare-request` 用指定说明文件生成标题和正文，并从源码版本与指定文件生成标签及资产元数据。

## 可安装发行门禁

需要生成绑定仓库的发行请求时，检出要发布的源码提交，并将仓库和完整源码修订作为参数：

```bash
python3 scripts/release.py prepare-installable-request \
  --notes /已有目录/notes.md \
  --assets-dir /已有目录/assets \
  --repository OWNER/REPOSITORY \
  --source-revision SOURCE_REVISION
```

安装前，从同一仓库回读发行，将标签解析为最终提交，并取得可信的资产字节数和 SHA-256 摘要。从已信任的本指南对应提交的完整仓库检出运行校验工具，将选定发行的标签源码检出传给 `--source-root`。回读对象包含 `repository`、`tag_target`、`tag`、`draft`、`prerelease` 和 `assets`。兼容含 `name` 和 `body` 的旧输入。每个资产项恰好包含 `name`、`size` 和带 `sha256:` 前缀的可信 `digest`。

```bash
python3 "/指南对应的完整仓库目录/scripts/release.py" verify-installable-release \
  --source-root /对应标签的完整源码目录 \
  --assets-dir /已有目录/assets \
  --metadata /已有目录/observed.json \
  --repository OWNER/REPOSITORY \
  --source-revision SOURCE_REVISION
```

仓库及标签提交、套装资产、可信摘要和源码归档内容全部匹配时，命令返回 `MATCH` 和 `installable: true`。已有清单可通过 `--manifest` 核对其源码和归档身份。旧命令的 `--notes` 可继续传入。核对 v0.1.7 时，以其标签检出作为源码输入，随后从该标签检出执行安装器。
