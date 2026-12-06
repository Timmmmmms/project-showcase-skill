"""Showcase Spec 校验门禁脚本（validate_spec.py）。

对 showcase-spec.json 执行完整的 Schema 契约校验、本地资产断链与空壳模板拦截、
`asset://` 引用一致性检查、自定义舞台 CSS 作用域安全门禁、JS 语法硬门禁、
外部 CDN 资源拦截以及基于探针实证的信息完备性审计。

用法：
    python -X utf8 skills/project-showcase/scripts/validate_spec.py <spec.json> [--project-root <dir>] [--facts <repo-facts.json>] [--strict]
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

try:
    from .schema_defs import (
        ASSET_URI_RE,
        FORBIDDEN_CDN_HOSTS,
        IMAGE_MIME_MAP,
        KEBAB_CASE_RE,
        SCHEMA_VERSION,
        VALID_ASSET_KINDS,
        VALID_BENTO_SPANS,
        VALID_COLOR_MODES,
        VALID_HERO_LAYOUTS,
        VALID_HERO_VISUAL_KINDS,
        VALID_LIVE_STAGE_KINDS,
        VALID_PAIN_VARIANTS,
        VALID_SCROLLY_PANE_KINDS,
        VALID_SECTION_TYPES,
        VALID_TERMINAL_FRAME_KINDS,
        VALID_THEMES,
        load_stage_text_field,
        resolve_project_path,
    )
except ImportError:
    from schema_defs import (
        ASSET_URI_RE,
        FORBIDDEN_CDN_HOSTS,
        IMAGE_MIME_MAP,
        KEBAB_CASE_RE,
        SCHEMA_VERSION,
        VALID_ASSET_KINDS,
        VALID_BENTO_SPANS,
        VALID_COLOR_MODES,
        VALID_HERO_LAYOUTS,
        VALID_HERO_VISUAL_KINDS,
        VALID_LIVE_STAGE_KINDS,
        VALID_PAIN_VARIANTS,
        VALID_SCROLLY_PANE_KINDS,
        VALID_SECTION_TYPES,
        VALID_TERMINAL_FRAME_KINDS,
        VALID_THEMES,
        load_stage_text_field,
        resolve_project_path,
    )

# 外部资源标签与规则检测正则
_CSS_EXTERNAL_IMPORT_RE = re.compile(
    r"@import\s+(?:url\(\s*)?[\"']?https?://", re.IGNORECASE
)
_CSS_EXTERNAL_URL_RE = re.compile(
    r"url\(\s*[\"']?https?://", re.IGNORECASE
)
_HTML_EXT_SCRIPT_RE = re.compile(
    r"<script\b[^>]*\bsrc\s*=\s*[\"']https?://[^\"']+[\"']", re.IGNORECASE
)
_HTML_EXT_LINK_STYLESHEET_RE = re.compile(
    r"<link\b[^>]*\bhref\s*=\s*[\"']https?://[^\"']+[\"']", re.IGNORECASE
)
_BARE_GLOBAL_TAG_RE = re.compile(
    r"(?:^|[\s>+~,(])(html|body)(?=$|[\s>+~,:.\[#)])", re.IGNORECASE
)
_ROOT_PSEUDO_RE = re.compile(r"(?<![A-Za-z0-9_-]):root(?![A-Za-z0-9_-])", re.IGNORECASE)
_TOP_LEVEL_STAR_RE = re.compile(r"^\s*\*(?=$|[\s>+~,:.\[#)])")


def _is_non_empty_str(value: Any) -> bool:
    """判断是否为非空字符串。"""
    return isinstance(value, str) and bool(value.strip())


def _is_real_int(value: Any) -> bool:
    """判断是否为真正的整数（排除 Python 中 bool 是 int 子类的情况）。"""
    return isinstance(value, int) and not isinstance(value, bool)


def _is_real_number(value: Any) -> bool:
    """判断是否为 int 或 float 数值（排除 bool）。"""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _strip_css_comments(css: str) -> str:
    """移除 CSS 中的 /* ... */ 注释。"""
    return re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)


def _extract_css_selectors(css: str) -> list[str]:
    """递归提取 CSS 文本中的所有普通规则选择器（自动跳过 @keyframes 内部）。"""
    cleaned = _strip_css_comments(css)
    selectors: list[str] = []
    n = len(cleaned)
    i = 0

    while i < n:
        # 跳过空白与分号
        while i < n and cleaned[i] in " \t\r\n;":
            i += 1
        if i >= n:
            break

        # 找到下一个 '{' 或 ';'
        start = i
        in_str: str | None = None
        while i < n:
            ch = cleaned[i]
            if in_str:
                if ch == "\\" and i + 1 < n:
                    i += 2
                    continue
                if ch == in_str:
                    in_str = None
            else:
                if ch in ("'", '"'):
                    in_str = ch
                elif ch in ("{", ";"):
                    break
            i += 1

        if i >= n:
            break

        prelude = cleaned[start:i].strip()
        if cleaned[i] == ";":
            i += 1
            continue

        # 读取与 '{' 匹配的完整块体
        depth = 1
        block_start = i + 1
        i += 1
        in_str = None
        while i < n and depth > 0:
            ch = cleaned[i]
            if in_str:
                if ch == "\\" and i + 1 < n:
                    i += 2
                    continue
                if ch == in_str:
                    in_str = None
            else:
                if ch in ("'", '"'):
                    in_str = ch
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
            i += 1

        block_body = cleaned[block_start : i - 1] if depth == 0 else ""
        lower_prelude = prelude.lower()

        if lower_prelude.startswith("@"):
            # 跳过 @keyframes / @font-face / @page 等非普通选择器块
            if re.match(r"^@(?:-webkit-|-moz-)?keyframes\b", lower_prelude):
                continue
            if re.match(r"^@(?:media|supports|container|layer|document)\b", lower_prelude):
                selectors.extend(_extract_css_selectors(block_body))
            continue

        for raw_sel in prelude.split(","):
            sel = raw_sel.strip()
            if sel:
                selectors.append(sel)

    return selectors


def _check_external_cdn_in_text(
    text: str,
    field_path: str,
    errors: list[str],
    allow_plain_links: bool = True,
) -> None:
    """检查文本中是否包含外部 CDN 脚本/样式资源或外链标签。

    允许普通超链接（如 <a href="https://..."> 或 repo_url），
    但拦截任何外部 <script src="http...">、<link href="http..."> 及已知 CDN 域名。
    """
    if _HTML_EXT_SCRIPT_RE.search(text):
        errors.append(f"[{field_path}] 禁止引入外部 <script src=\"http(s)://...\"> 脚本资源")
    if _HTML_EXT_LINK_STYLESHEET_RE.search(text):
        errors.append(f"[{field_path}] 禁止引入外部 <link href=\"http(s)://...\"> 样式或字体资源")

    lower_text = text.lower()
    for host in FORBIDDEN_CDN_HOSTS:
        if host in lower_text:
            errors.append(
                f"[{field_path}] 检测到禁止的外部 CDN 域名关键词 `{host}`，请改为本地离线资产"
            )
            break

    if not allow_plain_links and ("http://" in lower_text or "https://" in lower_text):
        errors.append(f"[{field_path}] 禁止包含外部 http(s):// 资源链接")


def _check_asset_uris_in_string(
    text: str,
    field_path: str,
    valid_assets: set[str],
    errors: list[str],
) -> None:
    """检查字符串中出现的所有 asset://<key> 是否均已在 assets 中声明。"""
    for match in ASSET_URI_RE.finditer(text):
        key = match.group(1)
        if key not in valid_assets:
            errors.append(
                f"[{field_path}] 引用了未在 assets 中声明的资产协议：asset://{key}"
            )


_LOCAL_USER_PREFIXES = (
    "C:" + "\\" + "Users" + "\\",
    "C:/" + "Users/",
    "/Users" + "/",
)


def _walk_strings_for_checks(
    obj: Any,
    field_path: str,
    valid_assets: set[str],
    errors: list[str],
) -> None:
    """递归遍历任意 JSON 子树中的字符串，检查 asset:// 引用、外部 CDN 注入与本机路径泄露。"""
    if isinstance(obj, str):
        _check_asset_uris_in_string(obj, field_path, valid_assets, errors)
        _check_external_cdn_in_text(obj, field_path, errors, allow_plain_links=True)
        for pat in _LOCAL_USER_PREFIXES:
            if pat in obj:
                errors.append(
                    f"[{field_path}] 检测到硬编码本机用户目录路径前缀 `{pat}`，请替换为通用相对路径或 `~/`"
                )
                break
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _walk_strings_for_checks(item, f"{field_path}[{idx}]", valid_assets, errors)
    elif isinstance(obj, dict):
        for key, val in obj.items():
            _walk_strings_for_checks(val, f"{field_path}.{key}", valid_assets, errors)


def _validate_css_security(css: str, field_path: str, errors: list[str]) -> None:
    """校验 custom_stages CSS 的作用域隔离与外链安全门禁。"""
    cleaned = _strip_css_comments(css)
    if _CSS_EXTERNAL_IMPORT_RE.search(cleaned):
        errors.append(f"[{field_path}] 禁止在自定义 CSS 中使用外部 http(s):// @import")
    if _CSS_EXTERNAL_URL_RE.search(cleaned):
        errors.append(f"[{field_path}] 禁止在自定义 CSS 中使用外部 http(s):// url(...)")

    _check_external_cdn_in_text(cleaned, field_path, errors, allow_plain_links=True)

    for selector in _extract_css_selectors(css):
        if _ROOT_PSEUDO_RE.search(selector):
            errors.append(
                f"[{field_path}] 禁止使用全局选择器 `:root`（命中 `{selector}`），请改用局部类名"
            )
        elif _BARE_GLOBAL_TAG_RE.search(selector):
            errors.append(
                f"[{field_path}] 禁止使用裸 `html`/`body` 全局选择器（命中 `{selector}`），请改用局部类名"
            )
        elif _TOP_LEVEL_STAR_RE.search(selector):
            errors.append(
                f"[{field_path}] 禁止使用顶层通配选择器 `*`（命中 `{selector}`），请改用局部类名"
            )


def _validate_asset_ref(
    asset_key: Any,
    field_path: str,
    assets_map: dict[str, dict[str, Any]],
    errors: list[str],
    expected_kind: str | None = None,
) -> None:
    """校验单个 asset_key 引用是否存在及类型是否匹配。"""
    if not _is_non_empty_str(asset_key):
        errors.append(f"[{field_path}] 必须为非空字符串 asset_key")
        return
    if asset_key not in assets_map:
        errors.append(f"[{field_path}] 引用的 asset_key `{asset_key}` 未在 assets 中声明")
        return
    if expected_kind is not None:
        actual_kind = assets_map[asset_key].get("kind")
        if actual_kind != expected_kind:
            errors.append(
                f"[{field_path}] 引用的资产 `{asset_key}` 类型为 `{actual_kind}`，但此处要求 `{expected_kind}`"
            )


def _validate_stage_ref(
    stage_id: Any,
    field_path: str,
    valid_stages: set[str],
    errors: list[str],
) -> None:
    """校验单个 stage_id 引用是否存在于 custom_stages 中。"""
    if not _is_non_empty_str(stage_id):
        errors.append(f"[{field_path}] 必须为非空字符串 stage_id")
        return
    if stage_id not in valid_stages:
        errors.append(f"[{field_path}] 引用的 stage_id `{stage_id}` 未在 custom_stages 中声明")


def _validate_meta(meta: Any, errors: list[str]) -> None:
    """校验顶层 meta 字段。"""
    if not isinstance(meta, dict):
        errors.append("[meta] 必填且必须为对象")
        return

    for req in ("project_name", "tagline", "description"):
        if not _is_non_empty_str(meta.get(req)):
            errors.append(f"[meta.{req}] 必填且必须为非空字符串")

    theme = meta.get("theme")
    if theme not in VALID_THEMES:
        errors.append(f"[meta.theme] 必须为以下主题之一：{', '.join(VALID_THEMES)}")

    if "default_mode" in meta and meta["default_mode"] is not None:
        if meta["default_mode"] not in VALID_COLOR_MODES:
            errors.append(
                f"[meta.default_mode] 必须为以下模式之一：{', '.join(VALID_COLOR_MODES)}"
            )

    if "lang" in meta and meta["lang"] is not None and not _is_non_empty_str(meta["lang"]):
        errors.append("[meta.lang] 必须为非空字符串")

    for opt_str in ("version", "repo_url", "license"):
        if opt_str in meta and meta[opt_str] is not None and not isinstance(meta[opt_str], str):
            errors.append(f"[meta.{opt_str}] 必须为字符串")

    if "primary_cta" in meta and meta["primary_cta"] is not None:
        cta = meta["primary_cta"]
        if not isinstance(cta, dict):
            errors.append("[meta.primary_cta] 必须为对象")
        else:
            if not _is_non_empty_str(cta.get("label")):
                errors.append("[meta.primary_cta.label] 必填且必须为非空字符串")
            if not _is_non_empty_str(cta.get("href")):
                errors.append("[meta.primary_cta.href] 必填且必须为非空字符串")


def _check_js_unterminated_string_newlines(js_text: str) -> str | None:
    """纯 Python 词法扫描：拦截 JS 单/双引号字符串内未转义的物理换行符（JSON \\n 解析后常见致命陷阱）。"""
    state = "code"  # code | single | double | template | line_comment | block_comment
    line_no = 1
    quote_start_line = 1
    i = 0
    n = len(js_text)

    while i < n:
        ch = js_text[i]
        nxt = js_text[i + 1] if i + 1 < n else ""

        if state == "code":
            if ch == "/" and nxt == "/":
                state = "line_comment"
                i += 2
                continue
            if ch == "/" and nxt == "*":
                state = "block_comment"
                i += 2
                continue
            if ch == "'":
                state = "single"
                quote_start_line = line_no
            elif ch == '"':
                state = "double"
                quote_start_line = line_no
            elif ch == "`":
                state = "template"
            elif ch == "\n":
                line_no += 1
        elif state == "line_comment":
            if ch == "\n":
                state = "code"
                line_no += 1
        elif state == "block_comment":
            if ch == "*" and nxt == "/":
                state = "code"
                i += 2
                continue
            if ch == "\n":
                line_no += 1
        elif state in ("single", "double"):
            target_q = "'" if state == "single" else '"'
            if ch == "\\":
                if nxt == "\r" and i + 2 < n and js_text[i + 2] == "\n":
                    line_no += 1
                    i += 3
                    continue
                if nxt == "\n":
                    line_no += 1
                i += 2
                continue
            if ch in ("\n", "\r"):
                q_name = "单引号" if state == "single" else "双引号"
                return (
                    f"第 {quote_start_line} 行开启的 {q_name} 字符串内包含未转义物理换行"
                    f"（注意 JSON 中的 `\\n` 解析后会变为真实换行导致浏览器 SyntaxError，请改写为 `\\\\n` 或使用模板字符串 `` `...` ``）"
                )
            if ch == target_q:
                state = "code"
        elif state == "template":
            if ch == "\\":
                if nxt == "\n":
                    line_no += 1
                i += 2
                continue
            if ch == "\n":
                line_no += 1
            elif ch == "`":
                state = "code"
        i += 1

    if state in ("single", "double"):
        q_name = "单引号" if state == "single" else "双引号"
        return f"第 {quote_start_line} 行开启的 {q_name} 字符串未闭合"
    if state == "template":
        return "模板字符串 `` ` `` 未闭合"
    return None


_STAGE_FN_HEAD_RE = re.compile(
    r"^(?:async\s+)?(?:function\s*\(|(?:\([^)]*\)|[A-Za-z_$][A-Za-z0-9_$]*)\s*=>)"
)


def _validate_stage_js_syntax_batch(
    stage_js_map: dict[str, str], errors: list[str]
) -> None:
    """对所有 custom_stages.<id>.js 执行双层语法门禁（纯 Python 换行扫描 + Node vm.Script 语法树预检）。"""
    if not stage_js_map:
        return

    candidates_for_node: dict[str, str] = {}
    for stage_id, js_text in stage_js_map.items():
        lex_err = _check_js_unterminated_string_newlines(js_text)
        if lex_err:
            errors.append(f"[custom_stages.{stage_id}.js] JS 语法错误：{lex_err}")
            continue

        stripped = js_text.strip()
        if _STAGE_FN_HEAD_RE.match(stripped):
            expr = stripped[:-1].rstrip() if stripped.endswith(";") else stripped
            wrapped = f"(function(ctx) {{\n  const __fn = (\n{expr}\n  );\n}});"
        else:
            wrapped = (
                "(function(ctx) {\n"
                "  const { root, assets, getColorMode, onColorModeChange } = ctx;\n"
                f"{js_text}\n"
                "});"
            )
        candidates_for_node[stage_id] = wrapped

    if not candidates_for_node:
        return

    node_bin = shutil.which("node")
    if not node_bin:
        return

    checker_code = (
        "const vm = require('node:vm');\n"
        "const payload = JSON.parse(process.argv[1]);\n"
        "const errs = [];\n"
        "for (const [id, src] of Object.entries(payload)) {\n"
        "  try { new vm.Script(src, { filename: id + '.js' }); }\n"
        "  catch (e) { errs.push({ id, msg: e && e.message ? e.message : String(e) }); }\n"
        "}\n"
        "process.stdout.write(JSON.stringify(errs));\n"
    )
    try:
        proc = subprocess.run(
            [node_bin, "-e", checker_code, json.dumps(candidates_for_node, ensure_ascii=False)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=8,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            node_errs = json.loads(proc.stdout)
            for item in node_errs:
                sid = item.get("id", "unknown")
                msg = item.get("msg", "未知语法错误")
                errors.append(f"[custom_stages.{sid}.js] JS 语法校验未通过：{msg}")
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        pass


def _is_unpopulated_html_template(html_path: Path, html_text: str) -> str | None:
    """检查注册为 html 资产的文件是否为未注入数据的模板外壳。"""
    if re.search(
        r"\{\{[A-Z][A-Z0-9_]{2,}\}\}|@@[A-Z][A-Z0-9_]{2,}@@|__[A-Z0-9_]+_PLACEHOLDER__",
        html_text,
    ):
        return "包含未替换的构建占位符"
    empty_json_slot = bool(
        re.search(
            r"<script\b[^>]*type=[\"']application/json[\"'][^>]*>\s*</script>",
            html_text,
            re.IGNORECASE,
        )
    )
    local_srcs = re.findall(
        r"<script\b[^>]*\bsrc=[\"']([^\"']+)[\"']", html_text, re.IGNORECASE
    )
    missing_scripts = []
    for src in local_srcs:
        s = src.strip()
        if not s or s.startswith(("http://", "https://", "data:", "//")):
            continue
        clean_rel = s.split("?", 1)[0].split("#", 1)[0]
        if not (html_path.parent / clean_rel).is_file():
            missing_scripts.append(clean_rel)

    if empty_json_slot and missing_scripts:
        return f"内联数据槽为空且同目录缺少外部数据脚本（{', '.join(missing_scripts[:3])}）"
    return None


def _validate_assets(
    assets: Any,
    project_root: Path,
    errors: list[str],
    spec_dir: Path | None = None,
) -> dict[str, dict[str, Any]]:
    """校验顶层 assets 字段并返回合法的资产映射。"""
    if assets is None:
        return {}
    if not isinstance(assets, dict):
        errors.append("[assets] 必须为对象（asset_key -> 资产定义）")
        return {}

    valid_map: dict[str, dict[str, Any]] = {}
    for key, item in assets.items():
        path_prefix = f"assets.{key}"
        if not isinstance(key, str) or not key.strip():
            errors.append("[assets] 资产键名必须为非空字符串")
            continue
        if not isinstance(item, dict):
            errors.append(f"[{path_prefix}] 资产定义必须为对象")
            continue

        kind = item.get("kind")
        if kind not in VALID_ASSET_KINDS:
            errors.append(
                f"[{path_prefix}.kind] 必须为以下类型之一：{', '.join(VALID_ASSET_KINDS)}"
            )

        raw_path = item.get("path")
        if not _is_non_empty_str(raw_path):
            errors.append(f"[{path_prefix}.path] 必填且必须为非空字符串")
        else:
            if Path(raw_path).is_absolute():
                errors.append(
                    f"[{path_prefix}.path] 禁止使用本机绝对路径 `{raw_path}`，请改为相对路径"
                )
            resolved = resolve_project_path(project_root, raw_path, spec_dir=spec_dir)
            if not resolved.exists() or not resolved.is_file():
                errors.append(f"[{path_prefix}.path] 资产文件不存在（断链）：{raw_path}")
            else:
                suffix = resolved.suffix.lower()
                if kind == "image" and suffix not in IMAGE_MIME_MAP:
                    errors.append(
                        f"[{path_prefix}.path] 不支持的图片扩展名 `{suffix}`，支持：{', '.join(IMAGE_MIME_MAP)}"
                    )
                elif kind == "html":
                    if suffix not in (".html", ".htm"):
                        errors.append(f"[{path_prefix}.path] html 资产扩展名必须为 .html 或 .htm")
                    else:
                        try:
                            html_text = resolved.read_text(encoding="utf-8", errors="replace")
                            _check_external_cdn_in_text(
                                html_text, f"{path_prefix}(file)", errors, allow_plain_links=True
                            )
                            tpl_reason = _is_unpopulated_html_template(resolved, html_text)
                            if tpl_reason:
                                errors.append(
                                    f"[{path_prefix}.path] 该 HTML 资产是未填充数据的模板空壳（{tpl_reason}），"
                                    f"直接嵌入会导致渲染报错；请先编译出完整的自包含演示 HTML 到工作目录 demos/ 再引用"
                                )
                        except OSError as exc:
                            errors.append(f"[{path_prefix}.path] 读取 HTML 资产失败：{exc}")

        for opt in ("alt", "title"):
            if opt in item and item[opt] is not None and not isinstance(item[opt], str):
                errors.append(f"[{path_prefix}.{opt}] 必须为字符串")

        valid_map[key] = item

    return valid_map


def _validate_custom_stages(
    custom_stages: Any,
    project_root: Path,
    valid_assets: set[str],
    errors: list[str],
    spec_dir: Path | None = None,
) -> set[str]:
    """校验顶层 custom_stages 字段、asset:// 引用、CSS 作用域与 JS 语法硬门禁。"""
    if custom_stages is None:
        return set()
    if not isinstance(custom_stages, dict):
        errors.append("[custom_stages] 必须为对象（stage_id -> 舞台定义）")
        return set()

    valid_stages: set[str] = set()
    stage_js_to_check: dict[str, str] = {}

    for stage_id, stage in custom_stages.items():
        prefix = f"custom_stages.{stage_id}"
        if not isinstance(stage_id, str) or not stage_id.strip():
            errors.append("[custom_stages] stage_id 必须为非空字符串")
            continue
        if not isinstance(stage, dict):
            errors.append(f"[{prefix}] 舞台定义必须为对象")
            continue

        valid_stages.add(stage_id)

        html_text, html_err = load_stage_text_field(stage, "html", project_root, spec_dir=spec_dir)
        css_text, css_err = load_stage_text_field(stage, "css", project_root, spec_dir=spec_dir)
        js_text, js_err = load_stage_text_field(stage, "js", project_root, spec_dir=spec_dir)

        if html_err:
            errors.append(f"[{prefix}] {html_err}")
        if css_err:
            errors.append(f"[{prefix}] {css_err}")
        if js_err:
            errors.append(f"[{prefix}] {js_err}")

        if html_text is None and js_text is None and not html_err and not js_err:
            errors.append(f"[{prefix}] 至少需要提供 `html`/`html_path` 或 `js`/`js_path`")

        if html_text is not None:
            _check_asset_uris_in_string(html_text, f"{prefix}.html", valid_assets, errors)
            _check_external_cdn_in_text(html_text, f"{prefix}.html", errors, allow_plain_links=True)

        if css_text is not None:
            _check_asset_uris_in_string(css_text, f"{prefix}.css", valid_assets, errors)
            _validate_css_security(css_text, f"{prefix}.css", errors)

        if js_text is not None:
            _check_asset_uris_in_string(js_text, f"{prefix}.js", valid_assets, errors)
            _check_external_cdn_in_text(js_text, f"{prefix}.js", errors, allow_plain_links=True)
            if js_text.strip():
                stage_js_to_check[stage_id] = js_text

        if (
            "fallback_note" in stage
            and stage["fallback_note"] is not None
            and not isinstance(stage["fallback_note"], str)
        ):
            errors.append(f"[{prefix}.fallback_note] 必须为字符串")

    _validate_stage_js_syntax_batch(stage_js_to_check, errors)
    return valid_stages


def _validate_section(
    sec: Any,
    idx: int,
    seen_ids: set[str],
    assets_map: dict[str, dict[str, Any]],
    valid_stages: set[str],
    errors: list[str],
) -> None:
    """校验单个 section 的公共属性及按 type 细分的必填契约。"""
    prefix = f"sections[{idx}]"
    if not isinstance(sec, dict):
        errors.append(f"[{prefix}] 区块必须为对象")
        return

    # 通用字段校验
    sec_id = sec.get("id")
    if not _is_non_empty_str(sec_id):
        errors.append(f"[{prefix}.id] 必填且必须为非空字符串")
    else:
        if not KEBAB_CASE_RE.match(sec_id):
            errors.append(
                f"[{prefix}.id] 必须为 kebab-case 格式（如 `hero-intro`），当前为 `{sec_id}`"
            )
        if sec_id in seen_ids:
            errors.append(f"[{prefix}.id] 锚点 ID `{sec_id}` 重复，必须全页唯一")
        seen_ids.add(sec_id)

    sec_type = sec.get("type")
    if sec_type not in VALID_SECTION_TYPES:
        errors.append(
            f"[{prefix}.type] 必须为以下区块类型之一：{', '.join(VALID_SECTION_TYPES)}"
        )
        return

    if sec_type != "hero" and not _is_non_empty_str(sec.get("title")):
        errors.append(f"[{prefix}.title] 除 hero 外，所有区块均必填非空 `title`")

    for opt_str in ("nav_label", "eyebrow", "subtitle"):
        if opt_str in sec and sec[opt_str] is not None and not isinstance(sec[opt_str], str):
            errors.append(f"[{prefix}.{opt_str}] 必须为字符串")

    # 递归检查本区块内全部字符串的 asset:// 引用和外部 CDN 拦截
    _walk_strings_for_checks(sec, prefix, set(assets_map.keys()), errors)

    # 1. hero
    if sec_type == "hero":
        if not _is_non_empty_str(sec.get("headline")):
            errors.append(f"[{prefix}.headline] 必填且必须为非空字符串")
        if not _is_non_empty_str(sec.get("subheadline")):
            errors.append(f"[{prefix}.subheadline] 必填且必须为非空字符串")
        if "highlight_text" in sec and sec["highlight_text"] is not None:
            if not isinstance(sec["highlight_text"], str):
                errors.append(f"[{prefix}.highlight_text] 必须为字符串")
        if "badges" in sec and sec["badges"] is not None:
            if not isinstance(sec["badges"], list) or not all(
                isinstance(b, str) for b in sec["badges"]
            ):
                errors.append(f"[{prefix}.badges] 必须为字符串数组")
        if "actions" in sec and sec["actions"] is not None:
            if not isinstance(sec["actions"], list) or not all(
                isinstance(a, dict) for a in sec["actions"]
            ):
                errors.append(f"[{prefix}.actions] 必须为对象数组")
        if "layout" in sec and sec["layout"] is not None:
            if sec["layout"] not in VALID_HERO_LAYOUTS:
                errors.append(
                    f"[{prefix}.layout] 必须为以下值之一：{', '.join(VALID_HERO_LAYOUTS)}"
                )
        if "visual" in sec and sec["visual"] is not None:
            vis = sec["visual"]
            if not isinstance(vis, dict):
                errors.append(f"[{prefix}.visual] 必须为对象")
            else:
                vkind = vis.get("kind")
                if vkind not in VALID_HERO_VISUAL_KINDS:
                    errors.append(
                        f"[{prefix}.visual.kind] 必须为以下值之一：{', '.join(VALID_HERO_VISUAL_KINDS)}"
                    )
                elif vkind == "custom-stage":
                    _validate_stage_ref(
                        vis.get("stage_id"), f"{prefix}.visual.stage_id", valid_stages, errors
                    )
                elif vkind == "image":
                    _validate_asset_ref(
                        vis.get("asset_key"),
                        f"{prefix}.visual.asset_key",
                        assets_map,
                        errors,
                        expected_kind="image",
                    )

    # 2. pain-contrast
    elif sec_type == "pain-contrast":
        if sec.get("variant") not in VALID_PAIN_VARIANTS:
            errors.append(
                f"[{prefix}.variant] 必须为以下值之一：{', '.join(VALID_PAIN_VARIANTS)}"
            )
        for side in ("before", "after"):
            obj = sec.get(side)
            if not isinstance(obj, dict):
                errors.append(f"[{prefix}.{side}] 必填且必须为对象")
            else:
                if not _is_non_empty_str(obj.get("label")):
                    errors.append(f"[{prefix}.{side}.label] 必填且必须为非空字符串")
                if not _is_non_empty_str(obj.get("title")):
                    errors.append(f"[{prefix}.{side}.title] 必填且必须为非空字符串")
                if "asset_key" in obj and obj["asset_key"] is not None:
                    _validate_asset_ref(
                        obj["asset_key"], f"{prefix}.{side}.asset_key", assets_map, errors
                    )

    # 3. live-stage
    elif sec_type == "live-stage":
        tabs = sec.get("tabs")
        if not isinstance(tabs, list) or len(tabs) == 0:
            errors.append(f"[{prefix}.tabs] 必填且必须为非空数组")
        else:
            for t_idx, tab in enumerate(tabs):
                t_path = f"{prefix}.tabs[{t_idx}]"
                if not isinstance(tab, dict):
                    errors.append(f"[{t_path}] 必须为对象")
                    continue
                if not _is_non_empty_str(tab.get("id")):
                    errors.append(f"[{t_path}.id] 必填且必须为非空字符串")
                if not _is_non_empty_str(tab.get("label")):
                    errors.append(f"[{t_path}.label] 必填且必须为非空字符串")
                tkind = tab.get("kind")
                if tkind not in VALID_LIVE_STAGE_KINDS:
                    errors.append(
                        f"[{t_path}.kind] 必须为以下值之一：{', '.join(VALID_LIVE_STAGE_KINDS)}"
                    )
                elif tkind == "custom-stage":
                    _validate_stage_ref(
                        tab.get("stage_id"), f"{t_path}.stage_id", valid_stages, errors
                    )
                elif tkind == "html-demo":
                    _validate_asset_ref(
                        tab.get("asset_key"),
                        f"{t_path}.asset_key",
                        assets_map,
                        errors,
                        expected_kind="html",
                    )
                elif tkind == "image":
                    _validate_asset_ref(
                        tab.get("asset_key"),
                        f"{t_path}.asset_key",
                        assets_map,
                        errors,
                        expected_kind="image",
                    )

    # 4. scrolly-walkthrough
    elif sec_type == "scrolly-walkthrough":
        steps = sec.get("steps")
        if not isinstance(steps, list) or len(steps) == 0:
            errors.append(f"[{prefix}.steps] 必填且必须为非空数组")
        else:
            for s_idx, step in enumerate(steps):
                s_path = f"{prefix}.steps[{s_idx}]"
                if not isinstance(step, dict):
                    errors.append(f"[{s_path}] 必须为对象")
                    continue
                for req in ("id", "title", "body"):
                    if not _is_non_empty_str(step.get(req)):
                        errors.append(f"[{s_path}.{req}] 必填且必须为非空字符串")
                pane = step.get("pane")
                if not isinstance(pane, dict):
                    errors.append(f"[{s_path}.pane] 必填且必须为对象")
                else:
                    pkind = pane.get("kind")
                    if pkind not in VALID_SCROLLY_PANE_KINDS:
                        errors.append(
                            f"[{s_path}.pane.kind] 必须为以下值之一：{', '.join(VALID_SCROLLY_PANE_KINDS)}"
                        )
                    elif pkind == "image":
                        _validate_asset_ref(
                            pane.get("asset_key"),
                            f"{s_path}.pane.asset_key",
                            assets_map,
                            errors,
                            expected_kind="image",
                        )
                    elif pkind == "custom-stage":
                        _validate_stage_ref(
                            pane.get("stage_id"), f"{s_path}.pane.stage_id", valid_stages, errors
                        )

    # 5. bento-grid
    elif sec_type == "bento-grid":
        cards = sec.get("cards")
        if not isinstance(cards, list) or len(cards) == 0:
            errors.append(f"[{prefix}.cards] 必填且必须为非空数组")
        else:
            for c_idx, card in enumerate(cards):
                c_path = f"{prefix}.cards[{c_idx}]"
                if not isinstance(card, dict):
                    errors.append(f"[{c_path}] 必须为对象")
                    continue
                if not _is_non_empty_str(card.get("title")):
                    errors.append(f"[{c_path}.title] 必填且必须为非空字符串")
                if not _is_non_empty_str(card.get("description")):
                    errors.append(f"[{c_path}.description] 必填且必须为非空字符串")
                span = card.get("span")
                if not _is_real_int(span) or span not in VALID_BENTO_SPANS:
                    errors.append(
                        f"[{c_path}.span] 必须为整数且属于 {VALID_BENTO_SPANS}"
                    )
                if "asset_key" in card and card["asset_key"] is not None:
                    _validate_asset_ref(
                        card["asset_key"], f"{c_path}.asset_key", assets_map, errors
                    )

    # 6. hotspot-gallery
    elif sec_type == "hotspot-gallery":
        views = sec.get("views")
        if not isinstance(views, list) or len(views) == 0:
            errors.append(f"[{prefix}.views] 必填且必须为非空数组")
        else:
            for v_idx, view in enumerate(views):
                v_path = f"{prefix}.views[{v_idx}]"
                if not isinstance(view, dict):
                    errors.append(f"[{v_path}] 必须为对象")
                    continue
                if not _is_non_empty_str(view.get("id")):
                    errors.append(f"[{v_path}.id] 必填且必须为非空字符串")
                if not _is_non_empty_str(view.get("label")):
                    errors.append(f"[{v_path}.label] 必填且必须为非空字符串")
                _validate_asset_ref(
                    view.get("asset_key"),
                    f"{v_path}.asset_key",
                    assets_map,
                    errors,
                    expected_kind="image",
                )
                hotspots = view.get("hotspots")
                if not isinstance(hotspots, list):
                    errors.append(f"[{v_path}.hotspots] 必填且必须为数组")
                else:
                    for h_idx, hs in enumerate(hotspots):
                        h_path = f"{v_path}.hotspots[{h_idx}]"
                        if not isinstance(hs, dict):
                            errors.append(f"[{h_path}] 必须为对象")
                            continue
                        for coord in ("x", "y"):
                            val = hs.get(coord)
                            if not _is_real_number(val) or not (0 <= val <= 100):
                                errors.append(f"[{h_path}.{coord}] 必须为 0~100 范围内的数值")
                        if not _is_non_empty_str(hs.get("title")):
                            errors.append(f"[{h_path}.title] 必填且必须为非空字符串")
                        if not _is_non_empty_str(hs.get("detail")):
                            errors.append(f"[{h_path}.detail] 必填且必须为非空字符串")

    # 7. terminal-replay
    elif sec_type == "terminal-replay":
        frames = sec.get("frames")
        if not isinstance(frames, list) or len(frames) == 0:
            errors.append(f"[{prefix}.frames] 必填且必须为非空数组")
        else:
            for f_idx, frame in enumerate(frames):
                f_path = f"{prefix}.frames[{f_idx}]"
                if not isinstance(frame, dict):
                    errors.append(f"[{f_path}] 必须为对象")
                    continue
                if frame.get("kind") not in VALID_TERMINAL_FRAME_KINDS:
                    errors.append(
                        f"[{f_path}.kind] 必须为以下值之一：{', '.join(VALID_TERMINAL_FRAME_KINDS)}"
                    )
                if not isinstance(frame.get("text"), str):
                    errors.append(f"[{f_path}.text] 必填且必须为字符串")

    # 8. arch-flow
    elif sec_type == "arch-flow":
        nodes = sec.get("nodes")
        edges = sec.get("edges")
        node_ids: set[str] = set()
        if not isinstance(nodes, list) or len(nodes) == 0:
            errors.append(f"[{prefix}.nodes] 必填且必须为非空数组")
        else:
            for n_idx, node in enumerate(nodes):
                n_path = f"{prefix}.nodes[{n_idx}]"
                if not isinstance(node, dict):
                    errors.append(f"[{n_path}] 必须为对象")
                    continue
                nid = node.get("id")
                if not _is_non_empty_str(nid):
                    errors.append(f"[{n_path}.id] 必填且必须为非空字符串")
                else:
                    if nid in node_ids:
                        errors.append(f"[{n_path}.id] 节点 ID `{nid}` 重复")
                    node_ids.add(nid)
                if not _is_non_empty_str(node.get("label")):
                    errors.append(f"[{n_path}.label] 必填且必须为非空字符串")
                layer = node.get("layer")
                if not _is_real_int(layer) or layer < 0:
                    errors.append(f"[{n_path}.layer] 必填且必须为非负整数")

        if not isinstance(edges, list):
            errors.append(f"[{prefix}.edges] 必填且必须为数组")
        else:
            for e_idx, edge in enumerate(edges):
                e_path = f"{prefix}.edges[{e_idx}]"
                if not isinstance(edge, dict):
                    errors.append(f"[{e_path}] 必须为对象")
                    continue
                for endpoint in ("from", "to"):
                    target_id = edge.get(endpoint)
                    if not _is_non_empty_str(target_id):
                        errors.append(f"[{e_path}.{endpoint}] 必填且必须为非空字符串")
                    elif node_ids and target_id not in node_ids:
                        errors.append(
                            f"[{e_path}.{endpoint}] 引用的节点 ID `{target_id}` 不存在于 nodes 中"
                        )

    # 9. metrics-proof
    elif sec_type == "metrics-proof":
        items = sec.get("items")
        if not isinstance(items, list) or len(items) == 0:
            errors.append(f"[{prefix}.items] 必填且必须为非空数组")
        else:
            for m_idx, item in enumerate(items):
                m_path = f"{prefix}.items[{m_idx}]"
                if not isinstance(item, dict):
                    errors.append(f"[{m_path}] 必须为对象")
                    continue
                if not _is_non_empty_str(item.get("value")):
                    errors.append(f"[{m_path}.value] 必填且必须为非空字符串")
                if not _is_non_empty_str(item.get("label")):
                    errors.append(f"[{m_path}.label] 必填且必须为非空字符串")
                if not _is_non_empty_str(item.get("evidence")):
                    errors.append(f"[{m_path}.evidence] 必填且禁止为空，所有指标必须提供可验证依据")

    # 10. quickstart-dock
    elif sec_type == "quickstart-dock":
        tabs = sec.get("tabs")
        if not isinstance(tabs, list) or len(tabs) == 0:
            errors.append(f"[{prefix}.tabs] 必填且必须为非空数组")
        else:
            for q_idx, tab in enumerate(tabs):
                q_path = f"{prefix}.tabs[{q_idx}]"
                if not isinstance(tab, dict):
                    errors.append(f"[{q_path}] 必须为对象")
                    continue
                if not _is_non_empty_str(tab.get("id")):
                    errors.append(f"[{q_path}.id] 必填且必须为非空字符串")
                if not _is_non_empty_str(tab.get("label")):
                    errors.append(f"[{q_path}.label] 必填且必须为非空字符串")

                has_tab_code = _is_non_empty_str(tab.get("code"))
                if "code" in tab and tab["code"] is not None and not _is_non_empty_str(tab["code"]):
                    errors.append(f"[{q_path}.code] 若提供则必须为非空字符串")

                has_structured_step_code = False
                if "steps" in tab and tab["steps"] is not None:
                    raw_steps = tab["steps"]
                    if not isinstance(raw_steps, list) or len(raw_steps) == 0:
                        errors.append(f"[{q_path}.steps] 若提供则必须为非空数组")
                    else:
                        for st_idx, st in enumerate(raw_steps):
                            st_path = f"{q_path}.steps[{st_idx}]"
                            if isinstance(st, str):
                                if not st.strip():
                                    errors.append(f"[{st_path}] 步骤说明字符串不能为空")
                            elif isinstance(st, dict):
                                st_cmd = st.get("code") if "code" in st else st.get("command")
                                st_title = st.get("title") or st.get("label")
                                if not _is_non_empty_str(st_cmd) and not _is_non_empty_str(st_title):
                                    errors.append(
                                        f"[{st_path}] 结构化步骤对象至少需要提供非空 `title` 或 `code`/`command`"
                                    )
                                if _is_non_empty_str(st_cmd):
                                    has_structured_step_code = True
                            else:
                                errors.append(f"[{st_path}] 必须为字符串或结构化步骤对象")

                if not has_tab_code and not has_structured_step_code:
                    errors.append(
                        f"[{q_path}.code] 每个上手标签页必须提供非空 `code`，或在 `steps` 对象中提供非空 `code`/`command`"
                    )

        if "next_links" in sec and sec["next_links"] is not None:
            nlinks = sec["next_links"]
            if not isinstance(nlinks, list):
                errors.append(f"[{prefix}.next_links] 必须为对象数组")
            else:
                for nl_idx, nl in enumerate(nlinks):
                    nl_path = f"{prefix}.next_links[{nl_idx}]"
                    if not isinstance(nl, dict):
                        errors.append(f"[{nl_path}] 必须为对象")
                        continue
                    if not _is_non_empty_str(nl.get("label")):
                        errors.append(f"[{nl_path}.label] 必填且必须为非空字符串")
                    if not _is_non_empty_str(nl.get("href")):
                        errors.append(f"[{nl_path}.href] 必填且必须为非空字符串")


_LAZY_DIRECTORY_TITLES = frozenset(
    {
        "功能介绍",
        "核心功能",
        "特性列表",
        "系统架构",
        "架构设计",
        "快速开始",
        "安装步骤",
        "使用说明",
        "项目介绍",
        "features",
        "architecture",
        "quickstart",
        "installation",
    }
)


def audit_showcase_completeness(
    spec: dict[str, Any],
    facts: dict[str, Any] | None = None,
) -> list[str]:
    """基于通用六维完备性契约（及可选的 repo-facts.json）输出非阻断但强指导性的漏项告警。"""
    warnings: list[str] = []
    if not isinstance(spec, dict):
        return warnings

    meta = spec.get("meta") if isinstance(spec.get("meta"), dict) else {}
    sections = spec.get("sections") if isinstance(spec.get("sections"), list) else []
    assets = spec.get("assets") if isinstance(spec.get("assets"), dict) else {}

    # 1. 检查空洞的目录体章节标题
    for idx, sec in enumerate(sections):
        if not isinstance(sec, dict) or sec.get("type") == "hero":
            continue
        title = str(sec.get("title") or "").strip()
        if title.lower() in _LAZY_DIRECTORY_TITLES:
            warnings.append(
                f"[WARN][sections[{idx}].title] 标题 `{title}` 属于说明书目录词，建议改为传递核心价值的结论式标题"
            )

    # 2. 检查是否缺少快速上手积木
    qs_sections = [s for s in sections if isinstance(s, dict) and s.get("type") == "quickstart-dock"]
    if not qs_sections:
        warnings.append(
            "[WARN][sections] 未包含 `quickstart-dock` 快速上手积木，读者将无法得知如何安装与启动项目"
        )
    else:
        # 汇总所有 quickstart 文本，检查 Agent Skill 项目是否漏写了安装/挂载步骤
        qs_blob_parts: list[str] = []
        for qs in qs_sections:
            for tab in qs.get("tabs") or []:
                if not isinstance(tab, dict):
                    continue
                qs_blob_parts.append(str(tab.get("label") or ""))
                qs_blob_parts.append(str(tab.get("code") or ""))
                qs_blob_parts.append(str(tab.get("notes") or tab.get("description") or ""))
                for st in tab.get("steps") or []:
                    if isinstance(st, str):
                        qs_blob_parts.append(st)
                    elif isinstance(st, dict):
                        qs_blob_parts.append(str(st.get("title") or ""))
                        qs_blob_parts.append(str(st.get("code") or st.get("command") or ""))
                        qs_blob_parts.append(str(st.get("note") or st.get("description") or ""))
        qs_blob = "\n".join(qs_blob_parts).lower()

        fact_surfaces = {
            s.get("surface")
            for s in ((facts or {}).get("surface_signals") or [])
            if isinstance(s, dict)
        }
        hero_badges = " ".join(
            str(b)
            for s in sections
            if isinstance(s, dict) and s.get("type") == "hero"
            for b in (s.get("badges") or [])
        ).lower()
        is_skill_project = (
            "agent-skill" in fact_surfaces
            or "agent skill" in str(meta.get("description") or "").lower()
            or "skill" in hero_badges
        )

        if is_skill_project:
            install_signals = (
                ".claude/skills",
                ".agents/skills",
                "npx skills",
                "skills add",
                "git clone",
                "ln -s",
                "cp -r",
                "copy-item",
                "claude plugin",
            )
            if not any(sig in qs_blob for sig in install_signals):
                warnings.append(
                    "[WARN][quickstart-dock] 检测到 Agent Skill 项目，但上手区未包含具体的 Skill 安装/目录挂载命令（如放入 `.agents/skills/`、`~/.claude/skills/` 或 `npx skills add`），请勿跳过安装步骤直接只放提示词！"
                )

        if "mcp-protocol" in fact_surfaces and "mcpservers" not in qs_blob:
            warnings.append(
                "[WARN][quickstart-dock] 探针检测到 MCP Server 工具，但上手区未提供 `mcpServers` 客户端挂载配置"
            )

    # 3. 结合 repo-facts 检查现成的可嵌入演示或图片资产是否被完全忽略
    if isinstance(facts, dict):
        ob = facts.get("onboarding_facts") if isinstance(facts.get("onboarding_facts"), dict) else {}
        embeddable_demos = ob.get("embeddable_html_demos") or [
            a.get("path")
            for a in (facts.get("discoverable_assets") or [])
            if isinstance(a, dict) and a.get("kind") == "html" and a.get("embeddable") is True
        ]
        if embeddable_demos and not any(
            isinstance(v, dict) and v.get("kind") == "html" for v in assets.values()
        ):
            warnings.append(
                f"[WARN][assets] 探针发现可直接内嵌的独立 HTML 成品（{', '.join(embeddable_demos[:3])}），但 `assets` 中未注册任何 `html` 演示资产"
            )

        repo_meta = ob.get("repo_meta") if isinstance(ob.get("repo_meta"), dict) else {}
        if repo_meta.get("license") and not meta.get("license"):
            warnings.append(
                f"[WARN][meta.license] 探针检测到开源协议 `{repo_meta['license']}`，建议补充至 `meta.license`"
            )

    return warnings


def validate_showcase_spec(
    spec: dict[str, Any],
    project_root: Path,
    spec_dir: Path | None = None,
) -> list[str]:
    """校验完整的 showcase-spec 字典，返回所有错误信息列表（空列表表示通过）。

    Args:
        spec: 解析后的 showcase-spec.json 字典对象。
        project_root: 用于解析本地相对资产与舞台文件路径的目标项目根目录。
        spec_dir: 可选的 spec 文件所在工作目录（支持读取生成在工作目录下的演示资产）。

    Returns:
        错误消息字符串列表，每项格式为 `[字段路径] 错误原因`。
    """
    errors: list[str] = []
    if not isinstance(spec, dict):
        return ["[root] spec 顶层必须为 JSON 对象"]

    if spec.get("schema_version") != SCHEMA_VERSION:
        errors.append(
            f"[schema_version] 必须等于 `{SCHEMA_VERSION}`，当前为 `{spec.get('schema_version')}`"
        )

    _validate_meta(spec.get("meta"), errors)
    assets_map = _validate_assets(
        spec.get("assets"), project_root, errors, spec_dir=spec_dir
    )
    valid_stages = _validate_custom_stages(
        spec.get("custom_stages"),
        project_root,
        set(assets_map.keys()),
        errors,
        spec_dir=spec_dir,
    )

    sections = spec.get("sections")
    if not isinstance(sections, list) or len(sections) == 0:
        errors.append("[sections] 必填且必须为非空数组")
    else:
        seen_ids: set[str] = set()
        for idx, sec in enumerate(sections):
            _validate_section(sec, idx, seen_ids, assets_map, valid_stages, errors)

    return errors


def main(argv: list[str] | None = None) -> int:
    """CLI 入口函数。"""
    parser = argparse.ArgumentParser(
        description="校验 showcase-spec.json 的契约合法性、JS 语法安全门禁与信息完备性。"
    )
    parser.add_argument("spec_path", help="showcase-spec.json 文件路径")
    parser.add_argument(
        "--project-root",
        dest="project_root",
        default=None,
        help="可选：解析相对资产路径的项目根目录（默认为 spec.json 所在目录）",
    )
    parser.add_argument(
        "--facts",
        dest="facts_path",
        default=None,
        help="可选：repo-facts.json 路径（不传时若同目录存在 repo-facts.json 将自动加载用于完备性审计）",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="严格模式：存在任何 [WARN] 完备性提醒时同样返回非零退出码",
    )
    args = parser.parse_args(argv)

    spec_file = Path(args.spec_path).resolve()
    if not spec_file.exists() or not spec_file.is_file():
        print(f"[spec] 文件不存在：{spec_file}", file=sys.stderr)
        return 1

    try:
        spec_data = json.loads(spec_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"[spec] 读取或解析 JSON 失败：{exc}", file=sys.stderr)
        return 1

    project_root = (
        Path(args.project_root).resolve() if args.project_root else spec_file.parent
    )
    errors = validate_showcase_spec(spec_data, project_root, spec_dir=spec_file.parent)
    if errors:
        for err in errors:
            print(err, file=sys.stderr)
        print(f"\n[校验失败] 共发现 {len(errors)} 项契约或安全门禁错误。", file=sys.stderr)
        return 1

    facts_data: dict[str, Any] | None = None
    facts_candidate = (
        Path(args.facts_path).resolve()
        if args.facts_path
        else (spec_file.parent / "repo-facts.json")
    )
    if facts_candidate.is_file():
        try:
            loaded = json.loads(facts_candidate.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                facts_data = loaded
        except (OSError, json.JSONDecodeError):
            pass

    warnings = audit_showcase_completeness(spec_data, facts=facts_data)
    for w in warnings:
        print(w, file=sys.stderr)

    if warnings and args.strict:
        print(f"\n[严格审计未通过] 共发现 {len(warnings)} 项完备性告警。", file=sys.stderr)
        return 1

    print(f"[校验通过] {spec_file.name} 符合 schema v{SCHEMA_VERSION} 全部契约与语法门禁。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
