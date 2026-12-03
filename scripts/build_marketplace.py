#!/usr/bin/env python3
"""从 marketplace.config.json 生成可部署的插件市场静态站点。

产物（默认写到仓库根的 _site/）：

    _site/index.html                          人看的市场首页
    _site/plugins/marketplace.json            客户端拉取的目录
    _site/plugins/pkgs/<name>-<version>.zip   仓库内托管的插件包
    _site/.nojekyll                           跳过 GitHub Pages 的 Jekyll 处理

配置中的条目有两种来源：

- "package": "cofellow-git-0.1.0.zip"：包放在仓库 packages/ 下，
  构建时计算 SHA256 并复制进站点；
- "url" + "sha256"：包由原发布者 CDN 托管，只登记地址与哈希。

除标准库外不依赖任何东西，CI 与本地跑同一份脚本。
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import shutil
import sys
from pathlib import Path

DEFAULT_BASE_URL = "https://xmengnet.github.io/cofellow-marketplace"
CONFIG_NAME = "marketplace.config.json"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class ConfigError(Exception):
    """配置或包文件不满足发布要求。"""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_config(path: Path) -> dict:
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ConfigError(f"缺少配置文件: {path}")
    except json.JSONDecodeError as exc:
        raise ConfigError(f"配置文件不是合法 JSON: {exc}")

    if not isinstance(config, dict):
        raise ConfigError("配置根节点必须是对象")
    for key in ("name", "plugins"):
        if not config.get(key):
            raise ConfigError(f"配置缺少必填字段: {key}")
    if not isinstance(config["plugins"], list):
        raise ConfigError("plugins 必须是数组")
    return config


def build_entry(plugin: dict, packages_dir: Path, out_dir: Path, base_url: str) -> dict:
    name = str(plugin.get("name", "")).strip()
    version = str(plugin.get("version", "")).strip()
    if not name or not version:
        raise ConfigError("每个插件都必须有 name 与 version")

    source: dict = {"source": "url", "archiveType": "zip"}
    package = plugin.get("package")
    url = plugin.get("url")
    if package:
        # 包名只允许是 packages/ 下的裸文件名，防止配置把构建写到目录外。
        if Path(str(package)).name != str(package):
            raise ConfigError(f"{name}: package 只能是 packages/ 下的文件名")
        src = packages_dir / str(package)
        if not src.is_file():
            raise ConfigError(f"{name}: 缺少插件包 packages/{package}")
        expected = f"{name}-{version}.zip"
        if str(package) != expected:
            raise ConfigError(f"{name}: 包名应为 {expected}，实际是 {package}")
        dest = out_dir / "plugins" / "pkgs" / str(package)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        source["url"] = f"{base_url.rstrip('/')}/plugins/pkgs/{package}"
        source["sha256"] = sha256_file(src)
    elif url:
        sha = str(plugin.get("sha256", "")).strip().lower()
        if not SHA256_RE.match(sha):
            raise ConfigError(f"{name}: 外部包必须登记 64 位十六进制 sha256")
        source["url"] = str(url)
        source["sha256"] = sha
    else:
        raise ConfigError(f"{name}: 必须提供 package（仓库内托管）或 url + sha256（外部托管）")

    entry: dict = {"name": name}
    for key in ("category", "description"):
        value = str(plugin.get(key, "")).strip()
        if value:
            entry[key] = value
    entry["version"] = version
    display = str(plugin.get("displayName", "")).strip()
    if display:
        entry["displayName"] = display
    entry["source"] = source
    components = plugin.get("componentTypes") or []
    if components:
        entry["componentTypes"] = list(components)
    entry["listing"] = {
        key: value
        for key, value in {
            "displayName": display,
            "category": entry.get("category", ""),
            "componentTypes": list(components),
        }.items()
        if value
    }
    entry["publisherType"] = str(plugin.get("publisherType", "official"))
    return entry


def validate_names(config: dict, entries: list[dict]) -> None:
    names: list[str] = []
    for entry in entries:
        if entry["name"] in names:
            raise ConfigError(f"插件名重复: {entry['name']}")
        names.append(entry["name"])

    featured = config.get("featured") or []
    if not isinstance(featured, list):
        raise ConfigError("featured 必须是数组")
    unknown = [name for name in featured if name not in names]
    if unknown:
        raise ConfigError(f"featured 引用了不存在的插件: {', '.join(unknown)}")


def render_index(manifest: dict, base_url: str) -> str:
    rows = []
    for entry in manifest["plugins"]:
        display = entry.get("displayName") or entry["name"]
        version = entry.get("version", "")
        description = entry.get("description", "")
        download = entry["source"]["url"]
        rows.append(
            "<li>"
            f'<div><span class="name">{html.escape(display)}</span>'
            f'<span class="version">v{html.escape(version)}</span></div>'
            f'<div class="desc">{html.escape(description)}</div>'
            f'<a href="{html.escape(download)}">下载插件包</a>'
            "</li>"
        )
    catalog_url = f"{base_url.rstrip('/')}/plugins/marketplace.json"
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CoFellow 插件市场</title>
<style>
  :root {{ color-scheme: light dark; }}
  body {{ margin: 0; padding: 48px 20px; font: 15px/1.6 -apple-system, "Segoe UI", "PingFang SC", sans-serif; }}
  main {{ max-width: 760px; margin: 0 auto; }}
  h1 {{ font-size: 28px; margin: 0 0 8px; }}
  p.lead {{ margin: 0 0 28px; opacity: .72; }}
  code {{ padding: 2px 6px; border-radius: 6px; background: rgba(127,127,127,.16); word-break: break-all; }}
  ul {{ list-style: none; padding: 0; display: grid; gap: 12px; }}
  li {{ border: 1px solid rgba(127,127,127,.28); border-radius: 12px; padding: 14px 16px; }}
  .name {{ font-weight: 600; }}
  .version {{ opacity: .6; font-size: 13px; margin-left: 8px; }}
  .desc {{ margin: 6px 0 10px; opacity: .78; font-size: 14px; }}
  a {{ color: inherit; }}
</style>
</head>
<body>
<main>
  <h1>CoFellow 插件市场</h1>
  <p class="lead">在 CoFellow 中打开「商店 → 添加 → 添加插件市场」，填入下面的地址：<br>
  <code>{html.escape(catalog_url)}</code></p>
  <ul>
{chr(10).join("  " + row for row in rows)}
  </ul>
</main>
</body>
</html>
"""


def build(repo_root: Path, out_dir: Path, base_url: str) -> dict:
    config = load_config(repo_root / CONFIG_NAME)
    packages_dir = repo_root / "packages"

    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)

    entries = [build_entry(p, packages_dir, out_dir, base_url) for p in config["plugins"]]
    validate_names(config, entries)

    referenced = {str(p["package"]) for p in config["plugins"] if p.get("package")}
    unreferenced = sorted(
        path.name for path in packages_dir.glob("*.zip") if path.name not in referenced
    )
    if unreferenced:
        raise ConfigError(
            "packages/ 里有未登记的包（请在配置中登记或删除）: " + ", ".join(unreferenced)
        )

    manifest = {
        "name": config["name"],
        "description": config.get("description", ""),
        "featured": config.get("featured") or [],
        "plugins": entries,
    }
    catalog_path = out_dir / "plugins" / "marketplace.json"
    catalog_path.parent.mkdir(parents=True, exist_ok=True)
    catalog_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "index.html").write_text(render_index(manifest, base_url), encoding="utf-8")
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="_site", help="输出目录（默认 _site）")
    parser.add_argument(
        "--base-url",
        default=os.environ.get("MARKETPLACE_BASE_URL", DEFAULT_BASE_URL),
        help="站点根地址，用于拼插件包下载地址",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = repo_root / out_dir

    try:
        manifest = build(repo_root, out_dir, args.base_url.rstrip("/"))
    except ConfigError as exc:
        print(f"构建失败: {exc}", file=sys.stderr)
        return 1

    print(f"已生成 {len(manifest['plugins'])} 个插件 -> {out_dir}")
    print(f"目录地址: {args.base_url.rstrip('/')}/plugins/marketplace.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
