"""project-showcase 全局契约枚举常量与公共工具函数。

本模块定义 showcase-spec.json 的版本号、主题列表、色系模式、
区块类型、资产类型与 MIME 映射等锁定契约，供探针、校验器与编译器共享。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

# =========================
# 锁定的全局接口枚举常量
# =========================

SCHEMA_VERSION = "1.0"

VALID_THEMES = (
    "studio-blueprint",
    "playful-tactile",
    "linear-crisp",
    "editorial-craft",
    "terminal-cyber",
)

VALID_COLOR_MODES = ("dark", "light")

VALID_SECTION_TYPES = (
    "hero",
    "pain-contrast",
    "live-stage",
    "scrolly-walkthrough",
    "bento-grid",
    "hotspot-gallery",
    "terminal-replay",
    "arch-flow",
    "metrics-proof",
    "quickstart-dock",
)

VALID_ASSET_KINDS = ("image", "html")

IMAGE_MIME_MAP = {
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
}

# =========================
# 区块子字段枚举与匹配规则
# =========================

VALID_HERO_LAYOUTS = ("split", "stacked")
VALID_HERO_VISUAL_KINDS = ("custom-stage", "image", "code")
VALID_PAIN_VARIANTS = ("slider", "versus")
VALID_LIVE_STAGE_KINDS = ("custom-stage", "html-demo", "image")
VALID_SCROLLY_PANE_KINDS = ("code", "terminal", "image", "custom-stage")
VALID_BENTO_SPANS = (4, 6, 8, 12)
VALID_TERMINAL_FRAME_KINDS = ("prompt", "output", "success", "warn", "agent")

# 锚点 ID 必须为 kebab-case（小写字母开头，由小写字母、数字和连字符组成）
KEBAB_CASE_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")

# 资产协议引用正则：asset://<asset_key>
ASSET_URI_RE = re.compile(r"asset://([A-Za-z0-9_.-]+)")

# 禁止的外部 CDN 域名关键词（用于拦截脚本、样式或外链资源注入）
FORBIDDEN_CDN_HOSTS = (
    "cdn.",
    "unpkg.com",
    "jsdelivr",
    "cdnjs.",
    "fonts.googleapis.com",
    "fonts.gstatic.com",
    "ajax.googleapis.com",
    "esm.sh",
    "skypack.dev",
    "ga.jspm.io",
)


def resolve_project_path(
    project_root: Path, raw_path: str, spec_dir: Path | None = None
) -> Path:
    """将配置中的相对路径解析为绝对路径（优先查找 project_root，其次回退查找 spec_dir 工作目录）。

    Args:
        project_root: 目标项目根目录路径。
        raw_path: 相对路径或绝对路径字符串。
        spec_dir: 可选的 showcase-spec.json 所在工作目录（支持放置编译生成的演示资产如 demos/*.html，避免污染目标项目目录）。

    Returns:
        解析后的 Path 对象。
    """
    candidate = Path(raw_path)
    if candidate.is_absolute():
        return candidate
    primary = (project_root / candidate).resolve()
    if primary.exists() or spec_dir is None:
        return primary
    fallback = (spec_dir / candidate).resolve()
    if fallback.exists():
        return fallback
    return primary


def load_stage_text_field(
    stage: dict[str, Any],
    field: str,
    project_root: Path,
    spec_dir: Path | None = None,
) -> tuple[str | None, str | None]:
    """读取 custom_stages 中支持内联或文件路径的文本字段。

    支持 `html`/`html_path`、`css`/`css_path`、`js`/`js_path`。
    若同时存在内联文本与 `*_path`，优先读取内联文本；若仅存在 `*_path`，
    则基于 project_root（及可选 spec_dir）以 UTF-8 读取对应文件。

    Args:
        stage: 单个 custom_stage 配置字典。
        field: 字段基础名（"html"、"css" 或 "js"）。
        project_root: 用于解析相对路径的项目根目录。
        spec_dir: 可选的 spec 所在工作目录。

    Returns:
        二元组 `(text, error_message)`。当未配置该字段时返回 `(None, None)`；
        当字段类型非法或文件不存在/读取失败时返回 `(None, 错误说明)`。
    """
    path_field = f"{field}_path"
    has_inline = field in stage and stage[field] is not None
    has_path = path_field in stage and stage[path_field] is not None

    if has_inline:
        val = stage[field]
        if not isinstance(val, str):
            return None, f"字段 `{field}` 必须为字符串"
        return val, None

    if has_path:
        raw_path = stage[path_field]
        if not isinstance(raw_path, str) or not raw_path.strip():
            return None, f"字段 `{path_field}` 必须为非空字符串"
        resolved = resolve_project_path(project_root, raw_path, spec_dir=spec_dir)
        if not resolved.exists() or not resolved.is_file():
            return None, f"字段 `{path_field}` 指向的文件不存在：{raw_path}"
        try:
            return resolved.read_text(encoding="utf-8"), None
        except OSError as exc:
            return None, f"读取 `{path_field}` 文件失败（{raw_path}）：{exc}"

    return None, None
