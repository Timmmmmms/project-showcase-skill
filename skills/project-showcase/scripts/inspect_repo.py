"""仓库资产探针脚本（inspect_repo.py）。

对任意形态的目标项目（独立小工具、桌面小软件、微信小程序、浏览器扩展、Web 应用、
Agent Skill、MCP Server、CLI 工具或底层系统库）执行无偏见的全息客观取证：
扫描目录结构、广谱语言分布、生态入口清单（Manifests）、全景文档大纲、
用户交互表面信号（Surface Signals）以及可发现的媒体/HTML 资产。

用法：
    python -X utf8 skills/project-showcase/scripts/inspect_repo.py <repo_path> [-o <output.json>]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

try:
    import tomllib  # Python 3.11+ 标准库
except ImportError:
    tomllib = None  # type: ignore[assignment]

try:
    from .schema_defs import IMAGE_MIME_MAP, VALID_THEMES
except ImportError:
    from schema_defs import IMAGE_MIME_MAP, VALID_THEMES

# 忽略的构建产物、依赖缓存与版本控制噪音目录
IGNORED_DIRS = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "env",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".tox",
        "node_modules",
        "bower_components",
        "miniprogram_npm",
        "dist",
        "build",
        "out",
        "tmp",
        "temp",
        "target",
        ".next",
        ".nuxt",
        ".svelte-kit",
        ".astro",
        ".cache",
        ".parcel-cache",
        "coverage",
        ".idea",
        ".vscode",
        "vendor",
        ".gradle",
        "Pods",
    }
)

# 广谱开发语言与视图模板后缀映射表（覆盖 Web、小程序、桌面、移动、系统与脚本）
LANGUAGE_EXT_MAP = {
    ".py": "Python",
    ".js": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".jsx": "JavaScript",
    ".wxml": "WXML",
    ".wxss": "WXSS",
    ".wxs": "WXS",
    ".axml": "AXML",
    ".acss": "ACSS",
    ".swan": "SWAN",
    ".ttml": "TTML",
    ".ux": "QuickApp UX",
    ".ets": "ArkTS",
    ".rs": "Rust",
    ".go": "Go",
    ".java": "Java",
    ".kt": "Kotlin",
    ".swift": "Swift",
    ".c": "C",
    ".h": "C/C++ Header",
    ".cpp": "C++",
    ".cc": "C++",
    ".hpp": "C++",
    ".cs": "C#",
    ".rb": "Ruby",
    ".php": "PHP",
    ".sh": "Shell",
    ".bash": "Shell",
    ".zsh": "Shell",
    ".ps1": "PowerShell",
    ".bat": "Batch",
    ".cmd": "Batch",
    ".ahk": "AutoHotkey",
    ".applescript": "AppleScript",
    ".html": "HTML",
    ".htm": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".less": "Less",
    ".vue": "Vue",
    ".svelte": "Svelte",
    ".qml": "QML",
    ".sql": "SQL",
    ".proto": "Protobuf",
    ".graphql": "GraphQL",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".toml": "TOML",
    ".json": "JSON",
    ".md": "Markdown",
    ".mdx": "MDX",
    ".dart": "Dart",
    ".lua": "Lua",
    ".r": "R",
    ".scala": "Scala",
    ".zig": "Zig",
}

# 单个代码文件最大行数统计字节上限（防止读取超大打包产物）
MAX_CODE_FILE_BYTES = 2 * 1024 * 1024
# 最多扫描的资产数量上限
MAX_DISCOVERABLE_ASSETS = 200
# 补充文档目录候选名称
DOC_SUBDIRS = ("guides", "docs", "doc", "references")
# 最多收录的补充核心文档篇数
MAX_CATALOG_DOCS = 8


def _to_posix_rel(path: Path, root: Path) -> str:
    """将路径转换为相对 root 的 POSIX 风格路径字符串。"""
    return path.relative_to(root).as_posix()


def _read_json_dict(path: Path) -> dict[str, Any] | None:
    """安全读取 JSON 对象文件，失败或非字典时返回 None。"""
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _parse_simple_toml(text: str) -> dict[str, Any]:
    """在 Python 3.10 无 tomllib 环境下提供轻量 TOML 键值解析。"""
    result: dict[str, Any] = {}
    current_section: dict[str, Any] = result
    section_re = re.compile(r"^\s*\[([^\[\]]+)\]\s*$")
    kv_re = re.compile(r"^\s*([A-Za-z0-9_-]+)\s*=\s*(.+?)\s*$")

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        sec_match = section_re.match(line)
        if sec_match:
            parts = [p.strip() for p in sec_match.group(1).split(".") if p.strip()]
            target = result
            for part in parts:
                existing = target.get(part)
                if not isinstance(existing, dict):
                    existing = {}
                    target[part] = existing
                target = existing
            current_section = target
            continue
        kv_match = kv_re.match(line)
        if kv_match:
            key, raw_val = kv_match.group(1), kv_match.group(2)
            if raw_val.startswith('"') and raw_val.count('"') >= 2:
                val: Any = raw_val.split('"', 2)[1]
            elif raw_val.startswith("'") and raw_val.count("'") >= 2:
                val = raw_val.split("'", 2)[1]
            else:
                val = raw_val.split("#", 1)[0].strip()
            current_section[key] = val
    return result


def _load_toml(path: Path) -> dict[str, Any]:
    """加载 TOML 文件，优先使用标准库 tomllib，兼容 Python 3.10。"""
    text = path.read_text(encoding="utf-8", errors="replace")
    if tomllib is not None:
        try:
            return tomllib.loads(text)
        except Exception:
            pass
    return _parse_simple_toml(text)


def _strip_frontmatter(text: str) -> str:
    """剥离 Markdown 顶部的 YAML Frontmatter，返回正文部分。"""
    return re.sub(r"^\s*---\s*\r?\n.*?\r?\n---\s*(?:\r?\n|$)", "", text, count=1, flags=re.DOTALL)


def _parse_skill_frontmatter(path: Path) -> dict[str, str]:
    """解析 SKILL.md 顶部的 YAML Frontmatter（纯标准库实现）。"""
    text = path.read_text(encoding="utf-8", errors="replace")
    match = re.match(r"^\s*---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", text, re.DOTALL)
    if not match:
        return {}
    meta: dict[str, str] = {}
    current_key: str | None = None
    for line in match.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        kv = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", line)
        if kv:
            key = kv.group(1).strip()
            val = kv.group(2).strip()
            if (val.startswith('"') and val.endswith('"')) or (
                val.startswith("'") and val.endswith("'")
            ):
                val = val[1:-1]
            meta[key] = val
            current_key = key
        elif current_key and (line.startswith("  ") or line.startswith("\t")):
            sep = " " if meta[current_key] and meta[current_key] not in (">", "|") else ""
            if meta[current_key] in (">", "|"):
                meta[current_key] = line.strip()
            else:
                meta[current_key] = f"{meta[current_key]}{sep}{line.strip()}"
    return meta


def _extract_markdown_outline(
    text: str, max_excerpt_chars: int = 600
) -> tuple[list[dict[str, Any]], str, list[str]]:
    """提取 Markdown 文档的 H1~H3 标题树、纯文本摘要与本地图片引用路径。"""
    body = _strip_frontmatter(text)

    headings: list[dict[str, Any]] = []
    in_fence = False
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = re.match(r"^(#{1,3})\s+(.+?)\s*#*\s*$", stripped)
        if match:
            headings.append({"level": len(match.group(1)), "text": match.group(2).strip()})

    local_images: list[str] = []
    seen_imgs: set[str] = set()
    md_img_re = re.compile(r"!\[[^\]]*\]\(([^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\)")
    html_img_re = re.compile(r'<img\b[^>]*\bsrc=["\']([^"\']+)["\']', re.IGNORECASE)

    for pattern in (md_img_re, html_img_re):
        for m in pattern.finditer(body):
            raw_src = m.group(1).strip().strip("<>")
            lower_src = raw_src.lower()
            if (
                not raw_src
                or lower_src.startswith("http://")
                or lower_src.startswith("https://")
                or lower_src.startswith("data:")
                or lower_src.startswith("#")
            ):
                continue
            normalized = raw_src.lstrip("./")
            if normalized not in seen_imgs:
                seen_imgs.add(normalized)
                local_images.append(normalized)

    cleaned = re.sub(r"```.*?```", " ", body, flags=re.DOTALL)
    cleaned = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", cleaned)
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", cleaned)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = re.sub(r"[#*`>~]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    excerpt = cleaned[:max_excerpt_chars]

    return headings[:50], excerpt, local_images


def _extract_markdown_code_blocks(
    text: str, source_label: str, max_blocks: int = 8
) -> list[dict[str, str]]:
    """提取 Markdown 文档中的围栏代码块及其所属章节标题上下文，防止安装/配置命令在摘要阶段丢失。"""
    body = _strip_frontmatter(text)
    blocks: list[dict[str, str]] = []
    current_heading = ""
    in_fence = False
    fence_marker = ""
    fence_lang = ""
    buf: list[str] = []

    onboarding_kw = (
        "安装",
        "快速开始",
        "快速上手",
        "接入",
        "启动",
        "配置",
        "使用",
        "运行",
        "验证",
        "部署",
        "install",
        "setup",
        "quickstart",
        "getting started",
        "usage",
        "config",
        "mcp",
        "deploy",
        "build",
    )

    for raw_line in body.splitlines():
        stripped = raw_line.strip()
        if not in_fence:
            h_match = re.match(r"^(#{1,4})\s+(.+?)\s*#*\s*$", stripped)
            if h_match:
                current_heading = h_match.group(2).strip()
                continue
            f_match = re.match(r"^(```+|~~~+)\s*([A-Za-z0-9_+-]*)", stripped)
            if f_match:
                in_fence = True
                fence_marker = f_match.group(1)[:3]
                fence_lang = f_match.group(2).strip().lower() or "text"
                buf = []
        else:
            if stripped.startswith(fence_marker):
                in_fence = False
                code_str = "\n".join(buf).strip()
                if code_str:
                    # 跳过纯目录树结构图，聚焦可执行命令、配置与示例
                    is_tree = ("├──" in code_str or "└──" in code_str) and fence_lang in (
                        "text",
                        "plaintext",
                        "",
                    )
                    if not is_tree:
                        lower_ctx = f"{current_heading} {code_str[:200]}".lower()
                        category = (
                            "onboarding"
                            if any(k in lower_ctx for k in onboarding_kw)
                            else "example"
                        )
                        blocks.append(
                            {
                                "source": source_label,
                                "heading": current_heading,
                                "language": fence_lang,
                                "category": category,
                                "code": code_str[:900],
                            }
                        )
                        if len(blocks) >= max_blocks:
                            break
                buf = []
            else:
                buf.append(raw_line)

    return blocks


def _extract_feature_pillars(text: str, max_items: int = 12) -> list[str]:
    """提取 Markdown 中的顶层加粗列表要点（如 `- **特性名**：说明`），防止长文档截断丢失核心卖点。"""
    body = _strip_frontmatter(text)
    pillars: list[str] = []
    in_fence = False
    bullet_re = re.compile(r"^\s*[-*+]\s+\*\*(.+?)\*\*\s*(?:[：:—\-]\s*(.+))?$")

    for raw_line in body.splitlines():
        stripped = raw_line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = bullet_re.match(raw_line)
        if m:
            head = m.group(1).strip()
            tail = (m.group(2) or "").strip()
            cleaned_tail = re.sub(r"`([^`]+)`", r"\1", tail)
            cleaned_tail = re.sub(r"\s+", " ", cleaned_tail)[:140]
            item = f"{head}：{cleaned_tail}" if cleaned_tail else head
            if item not in pillars:
                pillars.append(item)
                if len(pillars) >= max_items:
                    break
    return pillars


def _classify_html_asset(file_path: Path) -> tuple[str, bool]:
    """判定发现的 .html 文件是可直接嵌入的独立成品（standalone-demo）还是未填充数据的外壳模板（template-shell）。"""
    try:
        raw = file_path.read_text(encoding="utf-8", errors="ignore")[:262144]
    except OSError:
        return "unreadable-html", False

    if re.search(r"<script\b[^>]*\bsrc\s*=\s*[\"']https?://", raw, re.IGNORECASE) or re.search(
        r"<link\b[^>]*\bhref\s*=\s*[\"']https?://", raw, re.IGNORECASE
    ):
        return "external-dependent-html", False

    # 检测常见构建占位符（如 {{PAGE_TITLE}}、@@SPEC_JSON@@、__PLACEHOLDER__）
    if re.search(r"\{\{[A-Z][A-Z0-9_]{2,}\}\}|@@[A-Z][A-Z0-9_]{2,}@@|__[A-Z0-9_]+_PLACEHOLDER__", raw):
        return "template-shell", False

    # 检测空的 JSON 数据挂载槽位或同目录缺失的本地外部脚本依赖
    empty_json_slot = bool(
        re.search(
            r"<script\b[^>]*type=[\"']application/json[\"'][^>]*>\s*</script>",
            raw,
            re.IGNORECASE,
        )
    )
    local_srcs = re.findall(r"<script\b[^>]*\bsrc=[\"']([^\"']+)[\"']", raw, re.IGNORECASE)
    missing_local_script = False
    for src in local_srcs:
        s = src.strip()
        if not s or s.startswith(("http://", "https://", "data:", "//")):
            continue
        clean_rel = s.split("?", 1)[0].split("#", 1)[0]
        if not (file_path.parent / clean_rel).is_file():
            missing_local_script = True
            break

    if empty_json_slot or missing_local_script:
        return "template-shell", False

    return "standalone-demo", True


def _detect_repo_meta(repo_root: Path) -> dict[str, str | None]:
    """嗅探开源许可证类型与清洗后的公开远程仓库 HTTPS 地址（严禁泄露凭据或本机路径）。"""
    license_id: str | None = None
    search_roots = [repo_root]
    if repo_root.parent != repo_root:
        search_roots.append(repo_root.parent)

    for base in search_roots:
        for lic_name in ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING"):
            lic_path = base / lic_name
            if lic_path.is_file():
                try:
                    head = lic_path.read_text(encoding="utf-8", errors="ignore")[:2000]
                except OSError:
                    continue
                if "MIT License" in head or "Permission is hereby granted, free of charge" in head:
                    license_id = "MIT"
                elif "Apache License" in head and "Version 2.0" in head:
                    license_id = "Apache-2.0"
                elif "GNU GENERAL PUBLIC LICENSE" in head and "Version 3" in head:
                    license_id = "GPL-3.0"
                elif "BSD 3-Clause" in head:
                    license_id = "BSD-3-Clause"
                elif "Mozilla Public License" in head:
                    license_id = "MPL-2.0"
                elif "ISC License" in head:
                    license_id = "ISC"
                if license_id:
                    break
        if license_id:
            break

    repo_url: str | None = None
    for base in search_roots:
        git_cfg = base / ".git" / "config"
        if git_cfg.is_file():
            try:
                cfg_text = git_cfg.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            m = re.search(r"^\s*url\s*=\s*(\S+)\s*$", cfg_text, re.MULTILINE)
            if m:
                raw_url = m.group(1).strip()
                ssh_m = re.match(r"^git@([A-Za-z0-9.-]+):([A-Za-z0-9_./-]+?)(?:\.git)?$", raw_url)
                https_m = re.match(
                    r"^https?://(?:[^@/]+@)?([A-Za-z0-9.-]+)/([A-Za-z0-9_./-]+?)(?:\.git)?/?$",
                    raw_url,
                )
                if ssh_m:
                    repo_url = f"https://{ssh_m.group(1)}/{ssh_m.group(2)}"
                elif https_m:
                    repo_url = f"https://{https_m.group(1)}/{https_m.group(2)}"
                if repo_url:
                    break

    return {"license": license_id, "repo_url": repo_url}


def build_tree_overview(repo_root: Path) -> list[dict[str, Any]]:
    """构建顶层前 2 层目录树概览（自动忽略噪音目录）。"""
    overview: list[dict[str, Any]] = []
    try:
        top_entries = sorted(
            repo_root.iterdir(),
            key=lambda p: (not p.is_dir(), p.name.lower()),
        )
    except OSError:
        return overview

    for entry in top_entries:
        if entry.name in IGNORED_DIRS:
            continue
        if entry.is_dir():
            children: list[str] = []
            try:
                sub_entries = sorted(
                    entry.iterdir(),
                    key=lambda p: (not p.is_dir(), p.name.lower()),
                )
                for sub in sub_entries:
                    if sub.name in IGNORED_DIRS:
                        continue
                    children.append(f"{sub.name}/" if sub.is_dir() else sub.name)
            except OSError:
                pass
            overview.append(
                {
                    "name": f"{entry.name}/",
                    "type": "dir",
                    "children": children[:40],
                    "truncated": len(children) > 40,
                }
            )
        else:
            overview.append({"name": entry.name, "type": "file"})
    return overview


def scan_languages_and_assets(
    repo_root: Path,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """单次遍历仓库，同时统计编程语言分布与可发现的图片/HTML 演示资产。"""
    ext_stats: dict[str, dict[str, int]] = defaultdict(lambda: {"files": 0, "lines": 0})
    raw_assets: list[dict[str, Any]] = []
    used_keys: set[str] = set()

    for dirpath, dirnames, filenames in os.walk(repo_root):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORED_DIRS)
        current_dir = Path(dirpath)

        for filename in sorted(filenames):
            file_path = current_dir / filename
            suffix = file_path.suffix.lower()
            rel_posix = _to_posix_rel(file_path, repo_root)

            # 1. 统计可识别语言的文件数与代码行数
            if suffix in LANGUAGE_EXT_MAP:
                ext_stats[suffix]["files"] += 1
                try:
                    size = file_path.stat().st_size
                    if size <= MAX_CODE_FILE_BYTES:
                        with file_path.open("r", encoding="utf-8", errors="ignore") as f:
                            line_count = sum(1 for _ in f)
                        ext_stats[suffix]["lines"] += line_count
                except OSError:
                    pass

            # 2. 收集可发现资产（图片与 .html 演示文件）
            if len(raw_assets) < MAX_DISCOVERABLE_ASSETS:
                asset_kind: str | None = None
                if suffix in IMAGE_MIME_MAP:
                    asset_kind = "image"
                elif suffix in (".html", ".htm"):
                    asset_kind = "html"

                if asset_kind is not None:
                    try:
                        size_bytes = file_path.stat().st_size
                    except OSError:
                        size_bytes = 0
                    suggested_key = _suggest_asset_key(rel_posix, used_keys)
                    asset_item: dict[str, Any] = {
                        "path": rel_posix,
                        "kind": asset_kind,
                        "size_bytes": size_bytes,
                        "suggested_asset_key": suggested_key,
                    }
                    if asset_kind == "html":
                        html_role, embeddable = _classify_html_asset(file_path)
                        asset_item["html_role"] = html_role
                        asset_item["embeddable"] = embeddable
                    raw_assets.append(asset_item)

    total_lines = sum(item["lines"] for item in ext_stats.values())
    languages: list[dict[str, Any]] = []
    for ext, stats in sorted(
        ext_stats.items(),
        key=lambda kv: (-kv[1]["lines"], -kv[1]["files"], kv[0]),
    ):
        ratio = round((stats["lines"] / total_lines) * 100, 2) if total_lines > 0 else 0.0
        languages.append(
            {
                "extension": ext,
                "language": LANGUAGE_EXT_MAP[ext],
                "files": stats["files"],
                "lines": stats["lines"],
                "line_ratio_percent": ratio,
            }
        )

    return languages, raw_assets


def _suggest_asset_key(rel_posix: str, used_keys: set[str]) -> str:
    """根据资产相对路径生成简洁、唯一的建议 asset_key。"""
    stem = Path(rel_posix).with_suffix("").as_posix()
    normalized = re.sub(r"[^a-zA-Z0-9]+", "-", stem).strip("-").lower()
    if not normalized:
        normalized = "asset"
    if not normalized[0].isalpha():
        normalized = f"asset-{normalized}"
    if len(normalized) > 48:
        normalized = normalized[-48:].lstrip("-") or "asset"
    candidate = normalized
    index = 2
    while candidate in used_keys:
        candidate = f"{normalized}-{index}"
        index += 1
    used_keys.add(candidate)
    return candidate


def _extract_miniprogram_manifest(repo_root: Path) -> dict[str, Any] | None:
    """嗅探微信/跨端小程序清单（app.json 与 project.config.json）。"""
    proj_cfg = _read_json_dict(repo_root / "project.config.json") or _read_json_dict(
        repo_root / "project.private.config.json"
    )
    mp_root = repo_root
    if proj_cfg and isinstance(proj_cfg.get("miniprogramRoot"), str):
        sub_root = repo_root / proj_cfg["miniprogramRoot"].strip("/")
        if sub_root.is_dir():
            mp_root = sub_root

    app_json = _read_json_dict(mp_root / "app.json")
    if app_json is None and proj_cfg is None:
        return None

    pages = app_json.get("pages", []) if isinstance(app_json, dict) else []
    if app_json is not None and not isinstance(pages, list) and proj_cfg is None:
        return None
    # 避免误判与小程序无关的普通 app.json：须具备 pages 或 tabBar 或 project.config.json
    if (
        proj_cfg is None
        and isinstance(app_json, dict)
        and "pages" not in app_json
        and "tabBar" not in app_json
        and "subPackages" not in app_json
        and "subpackages" not in app_json
    ):
        return None

    window_cfg = (
        app_json.get("window")
        if isinstance(app_json, dict) and isinstance(app_json.get("window"), dict)
        else {}
    )
    tab_bar = (
        app_json.get("tabBar")
        if isinstance(app_json, dict) and isinstance(app_json.get("tabBar"), dict)
        else {}
    )
    tabs = [
        t.get("text") or t.get("pagePath")
        for t in (tab_bar.get("list") or [])
        if isinstance(t, dict) and (t.get("text") or t.get("pagePath"))
    ]
    sub_pkgs = (
        (app_json.get("subPackages") or app_json.get("subpackages") or [])
        if isinstance(app_json, dict)
        else []
    )

    return {
        "project_name": (proj_cfg or {}).get("projectname")
        or window_cfg.get("navigationBarTitleText"),
        "navigation_title": window_cfg.get("navigationBarTitleText"),
        "compile_type": (proj_cfg or {}).get("compileType"),
        "pages": pages[:25] if isinstance(pages, list) else [],
        "page_count": len(pages) if isinstance(pages, list) else 0,
        "subpackage_count": len(sub_pkgs) if isinstance(sub_pkgs, list) else 0,
        "tab_bar_items": tabs[:10],
    }


def _scan_mcp_signals(repo_root: Path) -> dict[str, Any] | None:
    """轻量嗅探仓库中的 MCP Server 配置或工具定义。"""
    tool_names: list[str] = []
    server_files: list[str] = []

    for cfg_name in (".mcp.json", "mcp.json"):
        cfg_data = _read_json_dict(repo_root / cfg_name)
        if cfg_data:
            server_files.append(cfg_name)

    for dirpath, dirnames, filenames in os.walk(repo_root):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORED_DIRS)
        for fname in sorted(filenames):
            if "mcp" not in fname.lower() and fname not in ("server.py", "server.ts", "index.ts"):
                continue
            fpath = Path(dirpath) / fname
            if fpath.suffix.lower() not in (".py", ".ts", ".js", ".mjs"):
                continue
            try:
                if fpath.stat().st_size > 512 * 1024:
                    continue
                src = fpath.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            src_lower = src.lower()
            if (
                "mcp" not in fname.lower()
                and "mcp" not in src_lower
                and "model context protocol" not in src_lower
                and "jsonrpc" not in src_lower
                and "json-rpc" not in src_lower
            ):
                continue
            rel = _to_posix_rel(fpath, repo_root)
            if (
                "mcp" in fname.lower()
                or "model context protocol" in src_lower
                or "tools/list" in src
                or "@mcp.tool" in src_lower
                or "server.tool(" in src_lower
            ):
                server_files.append(rel)
                for pat in (
                    r"""['"]name['"]\s*:\s*['"]([a-zA-Z][a-zA-Z0-9_-]{2,48})['"]""",
                    r"""server\.tool\(\s*['"]([a-zA-Z][a-zA-Z0-9_-]{2,48})['"]""",
                    r"""@mcp\.tool\([^)]*\)\s*(?:async\s+)?def\s+([a-zA-Z_][a-zA-Z0-9_]*)""",
                ):
                    for m in re.finditer(pat, src):
                        tname = m.group(1)
                        if tname not in tool_names and not tname.endswith("-mcp"):
                            tool_names.append(tname)

    if not server_files and not tool_names:
        return None
    return {
        "server_files": server_files[:8],
        "detected_tools": tool_names[:20],
    }


def parse_manifests(repo_root: Path) -> dict[str, Any]:
    """解析仓库中的各类项目清单、小程序/插件/桌面端配置与 Skill 元信息。"""
    manifests: dict[str, Any] = {}

    # 1. package.json（含 CLI bin、VS Code / Raycast / Electron 等特征）
    pkg_data = _read_json_dict(repo_root / "package.json")
    if pkg_data is not None:
        bin_field = pkg_data.get("bin")
        if isinstance(bin_field, dict):
            bin_cmds = list(bin_field.keys())
        elif isinstance(bin_field, str) and bin_field.strip():
            bin_cmds = [str(pkg_data.get("name") or "cli")]
        else:
            bin_cmds = []

        pkg_summary: dict[str, Any] = {
            "name": pkg_data.get("name"),
            "version": pkg_data.get("version"),
            "description": pkg_data.get("description"),
            "license": pkg_data.get("license"),
            "bin": bin_cmds,
            "scripts": list(pkg_data.get("scripts", {}).keys())
            if isinstance(pkg_data.get("scripts"), dict)
            else [],
            "dependencies": list(pkg_data.get("dependencies", {}).keys())
            if isinstance(pkg_data.get("dependencies"), dict)
            else [],
            "devDependencies": list(pkg_data.get("devDependencies", {}).keys())
            if isinstance(pkg_data.get("devDependencies"), dict)
            else [],
        }
        if isinstance(pkg_data.get("contributes"), dict):
            pkg_summary["contributes_keys"] = list(pkg_data["contributes"].keys())
        manifests["package.json"] = pkg_summary

    # 2. pyproject.toml
    pyproject_path = repo_root / "pyproject.toml"
    if pyproject_path.is_file():
        try:
            data = _load_toml(pyproject_path)
            proj = data.get("project") if isinstance(data.get("project"), dict) else {}
            poetry = (
                data.get("tool", {}).get("poetry")
                if isinstance(data.get("tool"), dict)
                and isinstance(data.get("tool", {}).get("poetry"), dict)
                else {}
            )
            source = proj or poetry
            scripts_map = (
                proj.get("scripts")
                if isinstance(proj.get("scripts"), dict)
                else poetry.get("scripts")
                if isinstance(poetry.get("scripts"), dict)
                else {}
            )
            manifests["pyproject.toml"] = {
                "name": source.get("name"),
                "version": source.get("version"),
                "description": source.get("description"),
                "license": source.get("license"),
                "requires_python": source.get("requires-python"),
                "cli_scripts": list(scripts_map.keys()),
            }
        except OSError:
            pass

    # 3. Cargo.toml
    cargo_path = repo_root / "Cargo.toml"
    if cargo_path.is_file():
        try:
            data = _load_toml(cargo_path)
            pkg = data.get("package") if isinstance(data.get("package"), dict) else {}
            manifests["Cargo.toml"] = {
                "name": pkg.get("name"),
                "version": pkg.get("version"),
                "description": pkg.get("description"),
                "edition": pkg.get("edition"),
                "license": pkg.get("license"),
            }
        except OSError:
            pass

    # 4. go.mod
    gomod_path = repo_root / "go.mod"
    if gomod_path.is_file():
        try:
            text = gomod_path.read_text(encoding="utf-8", errors="replace")
            mod_match = re.search(r"^\s*module\s+(\S+)", text, re.MULTILINE)
            go_match = re.search(r"^\s*go\s+(\S+)", text, re.MULTILINE)
            manifests["go.mod"] = {
                "module": mod_match.group(1) if mod_match else None,
                "go_version": go_match.group(1) if go_match else None,
            }
        except OSError:
            pass

    # 5. SKILL.md（支持根目录与 skills/<name>/SKILL.md，同时提取标题骨架与正文摘要）
    skill_files: list[Path] = []
    root_skill = repo_root / "SKILL.md"
    if root_skill.is_file():
        skill_files.append(root_skill)
    skills_dir = repo_root / "skills"
    if skills_dir.is_dir():
        for child in sorted(skills_dir.iterdir()):
            candidate = child / "SKILL.md"
            if candidate.is_file():
                skill_files.append(candidate)

    if skill_files:
        skill_entries = []
        for sf in skill_files:
            raw_text = sf.read_text(encoding="utf-8", errors="replace")
            fm = _parse_skill_frontmatter(sf)
            headings, excerpt, _ = _extract_markdown_outline(raw_text, max_excerpt_chars=800)
            skill_entries.append(
                {
                    "path": _to_posix_rel(sf, repo_root),
                    "frontmatter": fm,
                    "headings": headings[:25],
                    "body_excerpt": excerpt,
                }
            )
        manifests["skills"] = skill_entries

    # 6. 微信/跨端小程序配置（app.json / project.config.json）
    mp_manifest = _extract_miniprogram_manifest(repo_root)
    if mp_manifest is not None:
        manifests["miniprogram"] = mp_manifest

    # 7. 浏览器扩展 / 通用插件清单（manifest.json / plugin.json）
    ext_manifest = _read_json_dict(repo_root / "manifest.json")
    if ext_manifest is not None:
        manifests["manifest.json"] = {
            "name": ext_manifest.get("name"),
            "version": ext_manifest.get("version"),
            "description": ext_manifest.get("description"),
            "manifest_version": ext_manifest.get("manifest_version"),
            "has_action_popup": bool(
                ext_manifest.get("action") or ext_manifest.get("browser_action")
            ),
            "has_side_panel": bool(ext_manifest.get("side_panel")),
            "has_content_scripts": bool(ext_manifest.get("content_scripts")),
        }

    for plugin_rel in ("plugin.json", ".claude-plugin/plugin.json"):
        plugin_data = _read_json_dict(repo_root / plugin_rel)
        if plugin_data is not None:
            manifests["plugin.json"] = {
                "path": plugin_rel,
                "name": plugin_data.get("name"),
                "version": plugin_data.get("version"),
                "description": plugin_data.get("description"),
            }
            break

    # 8. 桌面端 Tauri 配置（tauri.conf.json / src-tauri/tauri.conf.json）
    for tauri_rel in ("tauri.conf.json", "src-tauri/tauri.conf.json"):
        tauri_data = _read_json_dict(repo_root / tauri_rel)
        if tauri_data is not None:
            app_cfg = tauri_data.get("app") if isinstance(tauri_data.get("app"), dict) else {}
            tauri_v1 = tauri_data.get("tauri") if isinstance(tauri_data.get("tauri"), dict) else {}
            windows = app_cfg.get("windows") or tauri_v1.get("windows") or []
            first_win = windows[0] if isinstance(windows, list) and windows and isinstance(windows[0], dict) else {}
            manifests["tauri.conf.json"] = {
                "path": tauri_rel,
                "product_name": tauri_data.get("productName")
                or (tauri_data.get("package") or {}).get("productName"),
                "version": tauri_data.get("version")
                or (tauri_data.get("package") or {}).get("version"),
                "window_title": first_win.get("title"),
                "has_tray": bool(app_cfg.get("trayIcon") or tauri_v1.get("systemTray")),
            }
            break

    # 9. MCP Server 信号嗅探
    mcp_info = _scan_mcp_signals(repo_root)
    if mcp_info is not None:
        manifests["mcp"] = mcp_info

    return manifests


def summarize_docs(repo_root: Path) -> dict[str, Any]:
    """提取主入口文档（优先根目录 README.md，缺省回退 SKILL.md）的标题树、摘要、核心卖点与代码块。"""
    primary_path: Path | None = None
    try:
        for entry in sorted(repo_root.iterdir(), key=lambda p: p.name.lower()):
            if entry.is_file() and entry.name.lower().startswith("readme") and entry.suffix.lower() in (".md", ".mdx"):
                primary_path = entry
                break
    except OSError:
        pass

    # 若根目录无 README，自动回退读取根目录 SKILL.md，避免纯 Skill 项目文档摘要为空
    if primary_path is None:
        skill_fallback = repo_root / "SKILL.md"
        if skill_fallback.is_file():
            primary_path = skill_fallback

    if primary_path is None:
        return {
            "found": False,
            "path": None,
            "headings": [],
            "excerpt": "",
            "feature_pillars": [],
            "code_blocks": [],
            "local_images": [],
        }

    text = primary_path.read_text(encoding="utf-8", errors="replace")
    rel_primary = _to_posix_rel(primary_path, repo_root)
    headings, excerpt, local_images = _extract_markdown_outline(text, max_excerpt_chars=1200)
    pillars = _extract_feature_pillars(text, max_items=12)
    code_blocks = _extract_markdown_code_blocks(text, source_label=rel_primary, max_blocks=8)

    return {
        "found": True,
        "path": rel_primary,
        "headings": headings,
        "excerpt": excerpt,
        "feature_pillars": pillars,
        "code_blocks": code_blocks,
        "local_images": local_images,
    }


def collect_doc_catalog(repo_root: Path) -> dict[str, Any]:
    """汇总仓库内补充说明文档大纲（guides/docs/references）及紧邻父仓 README 线索。"""
    supplementary: list[dict[str, Any]] = []
    seen_rel: set[str] = set()

    candidates: list[Path] = []
    root_skill = repo_root / "SKILL.md"
    if root_skill.is_file():
        candidates.append(root_skill)

    for sub_name in DOC_SUBDIRS:
        sub_dir = repo_root / sub_name
        if sub_dir.is_dir():
            for md_file in sorted(sub_dir.glob("*.md")):
                if md_file.is_file():
                    candidates.append(md_file)

    for doc_path in candidates:
        if len(supplementary) >= MAX_CATALOG_DOCS:
            break
        rel = _to_posix_rel(doc_path, repo_root)
        if rel in seen_rel:
            continue
        seen_rel.add(rel)
        try:
            raw = doc_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        headings, excerpt, _ = _extract_markdown_outline(raw, max_excerpt_chars=600)
        supplementary.append(
            {
                "path": rel,
                "headings": headings[:20],
                "excerpt": excerpt,
                "feature_pillars": _extract_feature_pillars(raw, max_items=8),
                "code_blocks": _extract_markdown_code_blocks(raw, source_label=rel, max_blocks=4),
            }
        )

    # 当目标为 Monorepo / 父仓库下的子目录时，检查紧邻父目录是否存在关联 README.md
    parent_hint: dict[str, Any] | None = None
    has_root_readme = any(
        p.is_file() and p.name.lower().startswith("readme")
        for p in repo_root.iterdir()
        if p.exists()
    )
    if not has_root_readme and repo_root.parent != repo_root:
        for p_name in ("README.md", "readme.md"):
            parent_readme = repo_root.parent / p_name
            if parent_readme.is_file():
                try:
                    p_text = parent_readme.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    break
                if repo_root.name.lower() in p_text.lower():
                    p_headings, p_excerpt, _ = _extract_markdown_outline(
                        p_text, max_excerpt_chars=1200
                    )
                    parent_hint = {
                        "note": "检测到父目录存在提及本项目的 README，包含全局产品特性、快速开始与评测命令实证；资产可直接来自 --project-root 或编译生成到 <work_dir>/demos/。",
                        "headings": p_headings[:25],
                        "excerpt": p_excerpt,
                        "feature_pillars": _extract_feature_pillars(p_text, max_items=12),
                        "code_blocks": _extract_markdown_code_blocks(
                            p_text, source_label="parent:README.md", max_blocks=8
                        ),
                    }
                break

    return {
        "documents": supplementary,
        "parent_readme_hint": parent_hint,
    }


def detect_surface_signals(
    languages: list[dict[str, Any]],
    manifests: dict[str, Any],
    discoverable_assets: list[dict[str, Any]],
) -> list[dict[str, str]]:
    """客观提取面向真实用户的交互表面（Human Surface）信号，辅助上层避免内脏外翻与漏写安装闭环。"""
    signals: list[dict[str, str]] = []
    lang_names = {item["language"] for item in languages}

    if "miniprogram" in manifests or "WXML" in lang_names:
        mp = manifests.get("miniprogram", {})
        tabs = mp.get("tab_bar_items") or []
        detail = f"共 {mp.get('page_count', 0)} 个页面路由" + (
            f"，底部导航：{', '.join(str(t) for t in tabs)}" if tabs else ""
        )
        signals.append(
            {
                "surface": "miniprogram-ui",
                "human_entrypoint": "扫码/搜索即用，手指点按小程序页面与底部 Tab 流转；开发接入为微信开发者工具导入项目",
                "evidence": detail,
            }
        )

    if "skills" in manifests:
        skill_names = [
            s.get("frontmatter", {}).get("name") or s.get("path", "SKILL.md")
            for s in manifests["skills"]
        ]
        signals.append(
            {
                "surface": "agent-skill",
                "human_entrypoint": "先将技能目录安装/挂载至 AI 客户端 skills 目录（或通过 skills CLI 安装），再在对话中用自然语言触发全模式闭环（切勿漏掉安装步骤，也切勿将给 AI 执行的内部脚本误作日常手动步骤）",
                "evidence": f"检测到 Skill 定义：{', '.join(skill_names)}",
            }
        )

    if "mcp" in manifests:
        tools = manifests["mcp"].get("detected_tools") or []
        signals.append(
            {
                "surface": "mcp-protocol",
                "human_entrypoint": "在支持 MCP 的客户端配置 mcpServers 启动命令，供智能体自动调用工具",
                "evidence": f"检测到 {len(tools)} 个 MCP 工具：{', '.join(tools[:8])}"
                if tools
                else "检测到 MCP Server 实现",
            }
        )

    if "tauri.conf.json" in manifests or "QML" in lang_names or "AutoHotkey" in lang_names:
        signals.append(
            {
                "surface": "desktop-gui",
                "human_entrypoint": "安装桌面端应用后通过窗口、系统托盘或全局快捷键交互",
                "evidence": "检测到桌面端窗口/托盘或快捷键脚本特征",
            }
        )

    if "manifest.json" in manifests and manifests["manifest.json"].get("manifest_version"):
        signals.append(
            {
                "surface": "browser-extension",
                "human_entrypoint": "从商店安装或加载解压扩展后，通过浏览器工具栏弹窗、侧边栏或网页增强交互",
                "evidence": f"Manifest V{manifests['manifest.json'].get('manifest_version')}",
            }
        )

    embeddable_html = [
        a["path"]
        for a in discoverable_assets
        if a.get("kind") == "html" and a.get("embeddable") is True
    ]
    template_html = [
        a["path"]
        for a in discoverable_assets
        if a.get("kind") == "html" and a.get("embeddable") is False
    ]
    if embeddable_html:
        signals.append(
            {
                "surface": "interactive-web-artifact",
                "human_entrypoint": "浏览器可视化画布/界面直接点击、缩放、调参与探索（可直接注册为 html-demo 实机嵌入）",
                "evidence": f"包含可直接内嵌的自包含 HTML 成品：{', '.join(embeddable_html[:4])}",
            }
        )
    elif template_html:
        signals.append(
            {
                "surface": "interactive-web-artifact-template",
                "human_entrypoint": "项目产出可交互 HTML 成品（注意仓库内现有 HTML 为模板外壳，勿直接裸嵌空壳；若存在内置示例输入，可先编译生成真实 HTML 到 <work_dir>/demos/ 再作为 html-demo 嵌入）",
                "evidence": f"检测到 HTML 视图模板外壳：{', '.join(template_html[:4])}",
            }
        )

    pkg_bins = (manifests.get("package.json") or {}).get("bin") or []
    py_scripts = (manifests.get("pyproject.toml") or {}).get("cli_scripts") or []
    if pkg_bins or py_scripts:
        cmds = [*pkg_bins, *py_scripts]
        signals.append(
            {
                "surface": "cli-command",
                "human_entrypoint": "通过包管理器安装后在终端直接执行公开命令与参数",
                "evidence": f"声明的公开命令入口：{', '.join(cmds[:6])}",
            }
        )

    return signals


def build_onboarding_facts(
    repo_root: Path,
    manifests: dict[str, Any],
    docs_summary: dict[str, Any],
    doc_catalog: dict[str, Any],
    surface_signals: list[dict[str, str]],
    discoverable_assets: list[dict[str, Any]],
) -> dict[str, Any]:
    """构建防遗漏「从 0 到 1 上手与核心资产实证账本」（onboarding_facts）。

    汇总文档中的真实命令代码块、顶层价值支柱、仓库许可证/链接元信息，
    并根据探测到的交互表面自动生成不可遗漏的必答清单（required_checklist）。
    """
    repo_meta = _detect_repo_meta(repo_root)

    # 聚合不重复的文档代码块（优先父仓/主仓 README，其次补充文档）
    all_blocks: list[dict[str, str]] = []
    seen_codes: set[str] = set()

    parent_hint = doc_catalog.get("parent_readme_hint") or {}
    block_sources = [
        *(parent_hint.get("code_blocks") or []),
        *(docs_summary.get("code_blocks") or []),
    ]
    for doc_item in doc_catalog.get("documents") or []:
        block_sources.extend(doc_item.get("code_blocks") or [])

    for blk in block_sources:
        code_key = blk.get("code", "").strip()
        if not code_key or code_key in seen_codes:
            continue
        seen_codes.add(code_key)
        all_blocks.append(blk)
        if len(all_blocks) >= 12:
            break

    # 聚合核心能力支柱（防长文截断导致漏掉重要特性）
    pillars: list[str] = []
    for p in [
        *(parent_hint.get("feature_pillars") or []),
        *(docs_summary.get("feature_pillars") or []),
    ]:
        if p not in pillars:
            pillars.append(p)
        if len(pillars) >= 14:
            break

    surfaces = {s["surface"] for s in surface_signals}
    checklist: list[dict[str, str]] = []

    if "agent-skill" in surfaces:
        skill_entries = manifests.get("skills") or []
        first_skill_name = (
            (skill_entries[0].get("frontmatter") or {}).get("name")
            if skill_entries
            else None
        ) or repo_root.name
        has_explicit_skill_install = any(
            any(
                kw in b.get("code", "").lower()
                for kw in ("npx skills", ".claude/skills", ".agents/skills", "claude plugin")
            )
            for b in all_blocks
        )
        checklist.append(
            {
                "surface": "agent-skill",
                "requirement": "quickstart-dock 首推 Tab 必须采用多步 steps 结构完整交代：① 安装/挂载 Skill ➔ ② 自然语言触发提示词（覆盖全部核心模式），严禁跳过安装步骤直接只放提示词！",
                "install_hint": (
                    "仓库文档已包含显式 Skill 安装命令，请直接引用。"
                    if has_explicit_skill_install
                    else f"仓库未单独编写安装器，请给出通用标准 Skill 安装步骤：克隆仓库并将 `{first_skill_name}` 目录复制或软链至项目 `.agents/skills/{first_skill_name}` 或全局 `~/.claude/skills/{first_skill_name}`（兼容 Claude Code / Cursor / Codex / Antigravity 等主流客户端）。"
                ),
            }
        )

    if "mcp-protocol" in surfaces:
        mcp_info = manifests.get("mcp") or {}
        srv_files = mcp_info.get("server_files") or []
        tools = mcp_info.get("detected_tools") or []
        checklist.append(
            {
                "surface": "mcp-protocol",
                "requirement": "quickstart-dock 必须提供独立的 MCP 客户端挂载 Tab，给出完整可复制的 mcpServers JSON 配置与暴露工具说明。",
                "install_hint": f"服务端入口：{', '.join(srv_files) or '见文档'}；暴露工具（{len(tools)} 个）：{', '.join(tools[:8])}",
            }
        )

    if "miniprogram-ui" in surfaces:
        checklist.append(
            {
                "surface": "miniprogram-ui",
                "requirement": "quickstart-dock 须包含扫码/体验入口说明，以及使用微信开发者工具导入目录、配置 AppID/云环境的完整上手步骤。",
                "install_hint": "结合 project.config.json 与 README 提取真实导入目录与前置条件。",
            }
        )

    if "desktop-gui" in surfaces or "browser-extension" in surfaces:
        checklist.append(
            {
                "surface": "gui-client",
                "requirement": "quickstart-dock 须区分普通用户安装方式（安装包 / Brew / Winget / 浏览器加载已解压扩展）与开发者源码构建方式，并说明首次唤出快捷键或入口。",
                "install_hint": "优先把零门槛安装放第 1 个 Tab，源码编译放后续 Tab。",
            }
        )

    if "cli-command" in surfaces or not checklist:
        checklist.append(
            {
                "surface": "cli-or-sdk",
                "requirement": "quickstart-dock 必须完整覆盖「环境前置要求 ➔ 安装/引入命令 ➔ 最小可运行验证示例」三要素。",
                "install_hint": "严格对齐 extracted_code_blocks 与包清单中的真实命令与包名。",
            }
        )

    embeddable_demos = [
        a["path"]
        for a in discoverable_assets
        if a.get("kind") == "html" and a.get("embeddable") is True
    ]
    images = [a["path"] for a in discoverable_assets if a.get("kind") == "image"]

    return {
        "repo_meta": repo_meta,
        "core_pillars": pillars,
        "extracted_code_blocks": all_blocks,
        "embeddable_html_demos": embeddable_demos[:6],
        "discoverable_images": images[:12],
        "required_checklist": checklist,
    }


def recommend_theme(
    languages: list[dict[str, Any]],
    manifests: dict[str, Any],
    docs_summary: dict[str, Any],
) -> dict[str, str]:
    """根据显式工程结构与交互表面给出温和的主题参考建议（避免单词误触发）。"""
    top_langs = {item["language"] for item in languages[:3]}
    all_langs = {item["language"] for item in languages}
    pkg_bins = (manifests.get("package.json") or {}).get("bin") or []
    py_scripts = (manifests.get("pyproject.toml") or {}).get("cli_scripts") or []
    pkg_name = str((manifests.get("package.json") or {}).get("name") or "").lower()
    heading_text = " ".join(h.get("text", "") for h in docs_summary.get("headings", [])).lower()
    excerpt_lower = docs_summary.get("excerpt", "").lower()

    # 1. 小程序 / 桌面效率小软件 / 浏览器扩展 / 创意与轻量交互小工具
    if (
        "miniprogram" in manifests
        or "WXML" in all_langs
        or "tauri.conf.json" in manifests
        or (
            "manifest.json" in manifests
            and bool(manifests["manifest.json"].get("manifest_version"))
        )
        or any(
            k in excerpt_lower
            for k in ("小程序", "悬浮", "挂件", "便签", "widget", "playground", "creative", "game")
        )
    ):
        theme = "playful-tactile"
        reason = "检测到小程序、桌面挂件、扩展或轻量触感交互特征，推荐 playful-tactile（或 linear-crisp）展现亲和灵动的界面体验。"
    # 2. Agent Skill / MCP 工具 / 现代 Web 与全栈应用（优先于 CLI 词匹配，避免 Skill 提及 CLI 被误判）
    elif (
        "skills" in manifests
        or "mcp" in manifests
        or "TypeScript" in top_langs
        or "Vue" in top_langs
        or "Svelte" in top_langs
        or any(k in excerpt_lower for k in ("saas", "dashboard", "ui component", "next.js", "react"))
    ):
        theme = "linear-crisp"
        reason = "检测到 Agent Skill / MCP 或现代交互应用特征，推荐 linear-crisp（若偏精密蓝图/底层架构亦可选 studio-blueprint）。"
    # 3. 明确的命令行工具 / 系统级 CLI
    elif (
        bool(pkg_bins)
        or bool(py_scripts)
        or pkg_name.endswith("-cli")
        or "cli" in heading_text.split()
        or "Shell" in top_langs
        or (
            ("Rust" in top_langs or "Go" in top_langs or "Cargo.toml" in manifests or "go.mod" in manifests)
            and any(k in excerpt_lower for k in ("cli", "terminal", "command-line", "终端", "命令行", "devops", "tui"))
        )
    ):
        theme = "terminal-cyber"
        reason = "检测到明确的命令行入口或终端工具特征，推荐 terminal-cyber 主题突出命令行交互节奏。"
    # 4. 文档 / 知识库 / 内容出版
    elif (
        (languages and languages[0]["language"] in ("Markdown", "MDX"))
        or any(k in excerpt_lower for k in ("blog", "editorial", "book", "knowledge", "magazine", "白皮书"))
    ):
        theme = "editorial-craft"
        reason = "仓库以文档、知识库或内容精排为主，推荐 editorial-craft 主题突出阅读质感。"
    # 5. 默认：工程引擎 / SDK / 开发者工具 / 通用项目
    else:
        theme = "studio-blueprint"
        reason = "仓库偏向工程引擎、SDK 或通用技术项目，推荐 studio-blueprint 主题凸显清晰结构感（请结合实际受众自由调整）。"

    assert theme in VALID_THEMES
    return {"theme": theme, "reason": reason}


def inspect_repository(repo_path: Path) -> dict[str, Any]:
    """执行完整仓库探针扫描并返回结构化报告字典。"""
    repo_root = repo_path.resolve()
    if not repo_root.exists() or not repo_root.is_dir():
        raise FileNotFoundError(f"目标仓库路径不存在或不是目录：{repo_path}")

    tree_overview = build_tree_overview(repo_root)
    languages, discoverable_assets = scan_languages_and_assets(repo_root)
    manifests = parse_manifests(repo_root)
    docs_summary = summarize_docs(repo_root)
    doc_catalog = collect_doc_catalog(repo_root)
    surface_signals = detect_surface_signals(languages, manifests, discoverable_assets)
    onboarding_facts = build_onboarding_facts(
        repo_root,
        manifests,
        docs_summary,
        doc_catalog,
        surface_signals,
        discoverable_assets,
    )
    recommended = recommend_theme(languages, manifests, docs_summary)

    return {
        "repo_name": repo_root.name,
        "tree_overview": tree_overview,
        "languages": languages,
        "manifests": manifests,
        "docs_summary": docs_summary,
        "doc_catalog": doc_catalog,
        "surface_signals": surface_signals,
        "onboarding_facts": onboarding_facts,
        "discoverable_assets": discoverable_assets,
        "recommended_theme": recommended,
    }


def main(argv: list[str] | None = None) -> int:
    """CLI 入口函数。"""
    parser = argparse.ArgumentParser(
        description="扫描代码仓库结构、生态清单、全景文档、交互表面信号与媒体资产，输出 JSON 探针报告。"
    )
    parser.add_argument("repo_path", help="待扫描的目标代码仓库目录路径")
    parser.add_argument(
        "-o",
        "--output",
        dest="output",
        default=None,
        help="可选：将 JSON 报告写入指定文件路径（不指定则输出到标准输出）",
    )
    args = parser.parse_args(argv)

    try:
        report = inspect_repository(Path(args.repo_path))
    except Exception as exc:
        print(f"[错误] 仓库扫描失败：{exc}", file=sys.stderr)
        return 1

    serialized = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(serialized + "\n", encoding="utf-8")
        print(f"[完成] 探针报告已写入：{out_path}")
    else:
        print(serialized)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
