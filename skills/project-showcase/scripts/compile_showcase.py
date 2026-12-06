"""Showcase 单文件/静态站点双模编译器（compile_showcase.py）。

读取通过校验门禁的 showcase-spec.json，结合模板资源（shell.html、tokens.css、
blocks.css、runtime.js），执行资产内联或静态资源哈希拷贝、`asset://` 协议替换、
custom_stages CSS 自动作用域前缀化与 JS 注册包装，输出：
- `single` 模式：单文件自包含 `<out_dir>/showcase.html`
- `site` 模式：可托管静态站点 `<out_dir>/site/`
- `both` 模式：同时生成上述两者

用法：
    python -X utf8 skills/project-showcase/scripts/compile_showcase.py <spec.json> -o <out_dir> [--mode single|site|both] [--project-root <dir>] [--resources-dir <dir>]
"""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import html
import json
import re
import sys
from pathlib import Path
from typing import Any

try:
    from .schema_defs import (
        ASSET_URI_RE,
        IMAGE_MIME_MAP,
        load_stage_text_field,
        resolve_project_path,
    )
    from .validate_spec import validate_showcase_spec
except ImportError:
    from schema_defs import (
        ASSET_URI_RE,
        IMAGE_MIME_MAP,
        load_stage_text_field,
        resolve_project_path,
    )
    from validate_spec import validate_showcase_spec

REQUIRED_RESOURCE_FILES = ("shell.html", "tokens.css", "blocks.css", "runtime.js")
_CLOSE_SCRIPT_RE = re.compile(r"</script", re.IGNORECASE)
_CLOSE_STYLE_RE = re.compile(r"</style", re.IGNORECASE)


def _escape_inline_script(js_text: str) -> str:
    """防止内联脚本中出现 `</script>` 导致 HTML 解析提前闭合。"""
    return _CLOSE_SCRIPT_RE.sub(r"<\\/script", js_text)


def _escape_inline_style(css_text: str) -> str:
    """防止内联样式中出现 `</style>` 导致 HTML 解析提前闭合。"""
    return _CLOSE_STYLE_RE.sub(r"<\\/style", css_text)


def _escape_json_for_script(data: Any) -> str:
    """序列化 JSON 并将 `</` 转义为 `<\\/`，防止提前闭合 script 标签。"""
    raw = json.dumps(data, ensure_ascii=False)
    return raw.replace("</", "<\\/")


def _safe_filename_stem(key: str) -> str:
    """将 asset_key 转为安全的文件名前缀。"""
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "-", key).strip("-")
    return cleaned or "asset"


def _replace_asset_uris(text: str, assets_compiled: dict[str, dict[str, Any]]) -> str:
    """将文本中的所有 `asset://<key>` 替换为对应的 `resolved_uri`。"""

    def _sub(match: re.Match[str]) -> str:
        key = match.group(1)
        asset_entry = assets_compiled.get(key)
        if asset_entry and "resolved_uri" in asset_entry:
            return str(asset_entry["resolved_uri"])
        return match.group(0)

    return ASSET_URI_RE.sub(_sub, text)


def _replace_asset_uris_recursive(
    obj: Any, assets_compiled: dict[str, dict[str, Any]]
) -> Any:
    """递归替换 JSON 结构中所有字符串字段里的 `asset://<key>`。"""
    if isinstance(obj, str):
        return _replace_asset_uris(obj, assets_compiled)
    if isinstance(obj, list):
        return [_replace_asset_uris_recursive(item, assets_compiled) for item in obj]
    if isinstance(obj, dict):
        return {
            k: _replace_asset_uris_recursive(v, assets_compiled) for k, v in obj.items()
        }
    return obj


def scope_stage_css(css_text: str, stage_id: str) -> str:
    """为 custom_stage 的自定义 CSS 自动添加作用域前缀。

    将普通选择器前缀化为 `.ps-custom-stage[data-stage-id="<stage_id>"] <selector>`；
    正确保留 `@keyframes`、`@font-face` 等块，并递归处理 `@media`、`@supports`、
    `@container`、`@layer` 内部规则。若选择器已包含 `[data-stage-id` 则不重复添加。
    """
    scope_prefix = f'.ps-custom-stage[data-stage-id="{stage_id}"]'
    n = len(css_text)
    i = 0
    out: list[str] = []

    while i < n:
        # 保留前导空白
        ws_start = i
        while i < n and css_text[i] in " \t\r\n":
            i += 1
        if i > ws_start:
            out.append(css_text[ws_start:i])
        if i >= n:
            break

        # 保留注释
        if css_text.startswith("/*", i):
            end_comment = css_text.find("*/", i + 2)
            if end_comment == -1:
                out.append(css_text[i:])
                break
            out.append(css_text[i : end_comment + 2])
            i = end_comment + 2
            continue

        # 扫描规则头直到 '{' 或 ';'
        start = i
        in_str: str | None = None
        while i < n:
            ch = css_text[i]
            if in_str:
                if ch == "\\" and i + 1 < n:
                    i += 2
                    continue
                if ch == in_str:
                    in_str = None
            else:
                if css_text.startswith("/*", i):
                    end_c = css_text.find("*/", i + 2)
                    i = n if end_c == -1 else end_c + 2
                    continue
                if ch in ("'", '"'):
                    in_str = ch
                elif ch in ("{", ";"):
                    break
            i += 1

        if i >= n:
            out.append(css_text[start:])
            break

        prelude = css_text[start:i].strip()
        if css_text[i] == ";":
            out.append(css_text[start : i + 1])
            i += 1
            continue

        # 匹配完整花括号块体
        depth = 1
        block_start = i + 1
        i += 1
        in_str = None
        while i < n and depth > 0:
            ch = css_text[i]
            if in_str:
                if ch == "\\" and i + 1 < n:
                    i += 2
                    continue
                if ch == in_str:
                    in_str = None
            else:
                if css_text.startswith("/*", i):
                    end_c = css_text.find("*/", i + 2)
                    i = n if end_c == -1 else end_c + 2
                    continue
                if ch in ("'", '"'):
                    in_str = ch
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
            i += 1

        block_body = css_text[block_start : i - 1] if depth == 0 else css_text[block_start:]
        lower_prelude = prelude.lower()

        if lower_prelude.startswith("@"):
            if re.match(r"^@(?:media|supports|container|layer|document)\b", lower_prelude):
                scoped_inner = scope_stage_css(block_body, stage_id)
                out.append(f"{prelude} {{{scoped_inner}}}")
            else:
                # @keyframes / @font-face / @page 等直接原样保留
                out.append(f"{prelude} {{{block_body}}}")
            continue

        # 普通选择器列表按逗号拆分并添加作用域前缀
        scoped_selectors: list[str] = []
        for raw_sel in prelude.split(","):
            sel = raw_sel.strip()
            if not sel:
                continue
            if "[data-stage-id" in sel:
                scoped_selectors.append(sel)
            else:
                scoped_selectors.append(f"{scope_prefix} {sel}")

        joined_sel = ", ".join(scoped_selectors) if scoped_selectors else prelude
        out.append(f"{joined_sel} {{{block_body}}}")

    return "".join(out)


_STAGE_FN_EXPR_RE = re.compile(
    r"^(?:async\s+)?(?:function\s*\(|(?:\([^)]*\)|[A-Za-z_$][A-Za-z0-9_$]*)\s*=>)"
)


def _wrap_stage_js(stage_id: str, js_text: str) -> str:
    """将单个 custom_stage 的 JS 代码包装为全局注册协议格式。

    同时兼容两种编写形态：
    1. 直接语句体（推荐）：直接使用作用域内已解构的 `{ root, assets, getColorMode, onColorModeChange }`；
    2. 函数表达式：`function(ctx) { ... }` 或 `(ctx) => { ... }`，自动解包并传入 `ctx` 调用。
    """
    quoted_id = json.dumps(stage_id, ensure_ascii=False)
    stripped = js_text.strip()
    if _STAGE_FN_EXPR_RE.match(stripped):
        expr = stripped[:-1].rstrip() if stripped.endswith(";") else stripped
        indented_expr = "\n".join(
            f"    {line}" if line.strip() else "" for line in expr.splitlines()
        )
        return (
            f"window.__PS_REGISTER_STAGE__ && window.__PS_REGISTER_STAGE__({quoted_id}, function(ctx) {{\n"
            f"  const __stageFn = (\n{indented_expr}\n  );\n"
            f"  if (typeof __stageFn === \"function\") __stageFn(ctx);\n"
            f"}});\n"
        )

    indented_body = "\n".join(
        f"  {line}" if line.strip() else "" for line in js_text.splitlines()
    )
    return (
        f"window.__PS_REGISTER_STAGE__ && window.__PS_REGISTER_STAGE__({quoted_id}, function(ctx) {{\n"
        f"  const {{ root, assets, getColorMode, onColorModeChange }} = ctx;\n"
        f"{indented_body}\n"
        f"}});\n"
    )


def _build_og_tags(meta: dict[str, Any]) -> str:
    """生成 Open Graph 元信息标签组。"""
    title_attr = html.escape(f"{meta['project_name']} · {meta['tagline']}", quote=True)
    desc_attr = html.escape(meta["description"], quote=True)
    return "\n".join(
        [
            f'<meta property="og:title" content="{title_attr}">',
            f'<meta property="og:description" content="{desc_attr}">',
            '<meta property="og:type" content="website">',
        ]
    )


def _load_resources(resources_dir: Path) -> dict[str, str]:
    """加载 shell.html、tokens.css、blocks.css 与 runtime.js 模板资源。"""
    if not resources_dir.exists() or not resources_dir.is_dir():
        raise FileNotFoundError(
            f"模板资源目录不存在：{resources_dir}。"
            f"请确认 resources/ 目录已就绪，或通过 `--resources-dir` 参数指定模板目录。"
        )

    missing = [
        name for name in REQUIRED_RESOURCE_FILES if not (resources_dir / name).is_file()
    ]
    if missing:
        raise FileNotFoundError(
            f"模板资源目录 {resources_dir} 缺少必要文件：{', '.join(missing)}。"
            f"可通过 `--resources-dir` 参数指定包含完整模板的目录。"
        )

    return {
        name: (resources_dir / name).read_text(encoding="utf-8")
        for name in REQUIRED_RESOURCE_FILES
    }


def _prepare_assets_for_single(
    raw_assets: dict[str, dict[str, Any]],
    project_root: Path,
    spec_dir: Path | None = None,
) -> dict[str, dict[str, Any]]:
    """在 single 模式下将所有本地资产编码为内联 Data URI 与 srcdoc。"""
    compiled: dict[str, dict[str, Any]] = {}
    for key, item in raw_assets.items():
        resolved_path = resolve_project_path(
            project_root, item["path"], spec_dir=spec_dir
        )
        data = resolved_path.read_bytes()
        kind = item["kind"]

        entry = copy.deepcopy(item)
        if kind == "image":
            mime = IMAGE_MIME_MAP[resolved_path.suffix.lower()]
            b64 = base64.b64encode(data).decode("ascii")
            entry["resolved_uri"] = f"data:{mime};base64,{b64}"
        elif kind == "html":
            b64 = base64.b64encode(data).decode("ascii")
            entry["resolved_uri"] = f"data:text/html;charset=utf-8;base64,{b64}"
            entry["resolved_srcdoc"] = data.decode("utf-8", errors="replace")
        compiled[key] = entry
    return compiled


def _prepare_assets_for_site(
    raw_assets: dict[str, dict[str, Any]],
    project_root: Path,
    site_dir: Path,
    spec_dir: Path | None = None,
) -> dict[str, dict[str, Any]]:
    """在 site 模式下将资产按内容 SHA1 前 8 位写入 site/assets/ 或 site/demos/。"""
    assets_out = site_dir / "assets"
    demos_out = site_dir / "demos"
    assets_out.mkdir(parents=True, exist_ok=True)
    demos_out.mkdir(parents=True, exist_ok=True)

    compiled: dict[str, dict[str, Any]] = {}
    for key, item in raw_assets.items():
        resolved_path = resolve_project_path(
            project_root, item["path"], spec_dir=spec_dir
        )
        data = resolved_path.read_bytes()
        sha8 = hashlib.sha1(data).hexdigest()[:8]
        safe_key = _safe_filename_stem(key)
        kind = item["kind"]

        entry = copy.deepcopy(item)
        if kind == "image":
            ext = resolved_path.suffix.lower()
            filename = f"{safe_key}-{sha8}{ext}"
            (assets_out / filename).write_bytes(data)
            entry["resolved_uri"] = f"./assets/{filename}"
        elif kind == "html":
            filename = f"{safe_key}-{sha8}.html"
            (demos_out / filename).write_bytes(data)
            entry["resolved_uri"] = f"./demos/{filename}"
        compiled[key] = entry
    return compiled


def _compile_stages_and_spec(
    spec: dict[str, Any],
    assets_compiled: dict[str, dict[str, Any]],
    project_root: Path,
    spec_dir: Path | None = None,
) -> tuple[dict[str, Any], str, list[tuple[str, str]]]:
    """构建编译后的 spec JSON、作用域化自定义 CSS 与按舞台隔离的注册 JS 列表。"""
    compiled_spec = copy.deepcopy(spec)
    compiled_spec["assets"] = assets_compiled
    compiled_spec["sections"] = _replace_asset_uris_recursive(
        compiled_spec.get("sections", []), assets_compiled
    )

    css_blocks: list[str] = []
    js_blocks: list[tuple[str, str]] = []
    compiled_stages: dict[str, dict[str, Any]] = {}

    raw_stages = spec.get("custom_stages") or {}
    for stage_id, stage in raw_stages.items():
        html_text, _ = load_stage_text_field(
            stage, "html", project_root, spec_dir=spec_dir
        )
        css_text, _ = load_stage_text_field(
            stage, "css", project_root, spec_dir=spec_dir
        )
        js_text, _ = load_stage_text_field(
            stage, "js", project_root, spec_dir=spec_dir
        )

        has_js = bool(js_text and js_text.strip())
        stage_out: dict[str, Any] = {
            "html": _replace_asset_uris(html_text or "", assets_compiled)
        }
        if has_js:
            stage_out["has_js"] = True
        if "fallback_note" in stage and stage["fallback_note"] is not None:
            stage_out["fallback_note"] = stage["fallback_note"]
        compiled_stages[stage_id] = stage_out

        if css_text and css_text.strip():
            resolved_css = _replace_asset_uris(css_text, assets_compiled)
            scoped_css = scope_stage_css(resolved_css, stage_id)
            css_blocks.append(f"/* custom-stage: {stage_id} */\n{scoped_css.strip()}\n")

        if has_js and js_text is not None:
            resolved_js = _replace_asset_uris(js_text, assets_compiled)
            js_blocks.append((stage_id, _wrap_stage_js(stage_id, resolved_js)))

    compiled_spec["custom_stages"] = compiled_stages
    merged_stage_css = "\n".join(css_blocks)
    return compiled_spec, merged_stage_css, js_blocks


def _render_shell_html(
    shell_template: str,
    meta: dict[str, Any],
    style_block: str,
    data_script_block: str,
    runtime_script_block: str,
) -> str:
    """按锁定占位符契约渲染最终 HTML 文档。"""
    lang = meta.get("lang") or "zh-CN"
    color_mode = meta.get("default_mode") or "dark"
    page_title = html.escape(f"{meta['project_name']} · {meta['tagline']}", quote=False)
    meta_desc = html.escape(meta["description"], quote=True)
    og_tags = _build_og_tags(meta)

    replacements = {
        "{{HTML_LANG}}": html.escape(str(lang), quote=True),
        "{{THEME_ID}}": html.escape(str(meta["theme"]), quote=True),
        "{{COLOR_MODE}}": html.escape(str(color_mode), quote=True),
        "{{PAGE_TITLE}}": page_title,
        "{{META_DESCRIPTION}}": meta_desc,
        "{{OG_TAGS}}": og_tags,
        "{{STYLE_BLOCK}}": style_block,
        "{{DATA_SCRIPT_BLOCK}}": data_script_block,
        "{{RUNTIME_SCRIPT_BLOCK}}": runtime_script_block,
    }

    rendered = shell_template
    for placeholder, value in replacements.items():
        rendered = rendered.replace(placeholder, value)
    return rendered


def compile_single(
    spec: dict[str, Any],
    resources: dict[str, str],
    project_root: Path,
    out_dir: Path,
    spec_dir: Path | None = None,
) -> Path:
    """编译单文件自包含模式，输出 `<out_dir>/showcase.html`（每个舞台独立 `<script>` 隔离，杜绝单点异常连坐）。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    assets_compiled = _prepare_assets_for_single(
        spec.get("assets") or {}, project_root, spec_dir=spec_dir
    )
    compiled_spec, stage_css, stage_js_list = _compile_stages_and_spec(
        spec, assets_compiled, project_root, spec_dir=spec_dir
    )

    style_block = "\n".join(
        [
            f'<style id="ps-tokens">\n{_escape_inline_style(resources["tokens.css"])}\n</style>',
            f'<style id="ps-blocks">\n{_escape_inline_style(resources["blocks.css"])}\n</style>',
            f'<style id="ps-custom-stages">\n{_escape_inline_style(stage_css)}\n</style>',
        ]
    )
    data_script_block = (
        '<script id="ps-showcase-data" type="application/json">'
        f"{_escape_json_for_script(compiled_spec)}"
        "</script>"
    )

    stage_script_tags: list[str] = []
    if not stage_js_list:
        stage_script_tags.append('<script id="ps-stages-reg"></script>')
    else:
        for idx, (stage_id, wrapped_js) in enumerate(stage_js_list):
            id_attr = ' id="ps-stages-reg"' if idx == 0 else ""
            safe_sid = html.escape(stage_id, quote=True)
            stage_script_tags.append(
                f'<script{id_attr} data-stage-reg="{safe_sid}">\n{_escape_inline_script(wrapped_js)}</script>'
            )

    runtime_script_block = "\n".join(
        [
            f'<script id="ps-runtime">\n{_escape_inline_script(resources["runtime.js"])}\n</script>',
            *stage_script_tags,
            "<script>window.__PS_BOOT__ && window.__PS_BOOT__();</script>",
        ]
    )

    final_html = _render_shell_html(
        resources["shell.html"],
        spec["meta"],
        style_block,
        data_script_block,
        runtime_script_block,
    )
    target = out_dir / "showcase.html"
    target.write_text(final_html, encoding="utf-8")
    return target


def compile_site(
    spec: dict[str, Any],
    resources: dict[str, str],
    project_root: Path,
    out_dir: Path,
    spec_dir: Path | None = None,
) -> Path:
    """编译可部署静态站点模式，输出 `<out_dir>/site/` 目录。"""
    site_dir = out_dir / "site"
    assets_dir = site_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    assets_compiled = _prepare_assets_for_site(
        spec.get("assets") or {}, project_root, site_dir, spec_dir=spec_dir
    )
    compiled_spec, stage_css, stage_js_list = _compile_stages_and_spec(
        spec, assets_compiled, project_root, spec_dir=spec_dir
    )
    merged_stage_js = "\n".join(wrapped for _, wrapped in stage_js_list)

    # 写出样式与运行时静态资源
    (assets_dir / "tokens.css").write_text(resources["tokens.css"], encoding="utf-8")
    (assets_dir / "blocks.css").write_text(resources["blocks.css"], encoding="utf-8")
    (assets_dir / "custom-stages.css").write_text(stage_css, encoding="utf-8")
    (assets_dir / "runtime.js").write_text(resources["runtime.js"], encoding="utf-8")
    (assets_dir / "custom-stages.js").write_text(merged_stage_js, encoding="utf-8")
    (site_dir / ".nojekyll").write_text("", encoding="utf-8")

    style_block = "\n".join(
        [
            '<link rel="stylesheet" href="./assets/tokens.css">',
            '<link rel="stylesheet" href="./assets/blocks.css">',
            '<link rel="stylesheet" href="./assets/custom-stages.css">',
        ]
    )
    data_script_block = (
        '<script id="ps-showcase-data" type="application/json">'
        f"{_escape_json_for_script(compiled_spec)}"
        "</script>"
    )
    runtime_script_block = "\n".join(
        [
            '<script src="./assets/runtime.js"></script>',
            '<script src="./assets/custom-stages.js"></script>',
            "<script>window.__PS_BOOT__ && window.__PS_BOOT__();</script>",
        ]
    )

    final_html = _render_shell_html(
        resources["shell.html"],
        spec["meta"],
        style_block,
        data_script_block,
        runtime_script_block,
    )
    index_path = site_dir / "index.html"
    index_path.write_text(final_html, encoding="utf-8")
    return site_dir


def compile_showcase(
    spec_path: Path,
    out_dir: Path,
    mode: str = "both",
    project_root: Path | None = None,
    resources_dir: Path | None = None,
) -> dict[str, Path]:
    """执行完整校验与编译流程，返回生成的产物路径映射。"""
    resolved_spec = spec_path.resolve()
    if not resolved_spec.exists() or not resolved_spec.is_file():
        raise FileNotFoundError(f"Spec 文件不存在：{resolved_spec}")

    spec = json.loads(resolved_spec.read_text(encoding="utf-8"))
    spec_dir = resolved_spec.parent
    resolved_project_root = (
        project_root.resolve() if project_root is not None else spec_dir
    )

    # 编译前强制执行 Schema 与 JS 语法门禁校验
    errors = validate_showcase_spec(
        spec, resolved_project_root, spec_dir=spec_dir
    )
    if errors:
        joined = "\n".join(errors)
        raise ValueError(f"Spec 校验未通过（共 {len(errors)} 项错误）：\n{joined}")

    default_resources = Path(__file__).resolve().parent.parent / "resources"
    resolved_resources_dir = (
        resources_dir.resolve() if resources_dir is not None else default_resources
    )
    resources = _load_resources(resolved_resources_dir)

    outputs: dict[str, Path] = {}
    resolved_out = out_dir.resolve()
    if mode in ("single", "both"):
        outputs["single"] = compile_single(
            spec, resources, resolved_project_root, resolved_out, spec_dir=spec_dir
        )
    if mode in ("site", "both"):
        outputs["site"] = compile_site(
            spec, resources, resolved_project_root, resolved_out, spec_dir=spec_dir
        )
    return outputs


def main(argv: list[str] | None = None) -> int:
    """CLI 入口函数。"""
    parser = argparse.ArgumentParser(
        description="将 showcase-spec.json 编译为单文件 HTML 或静态站点。"
    )
    parser.add_argument("spec_path", help="showcase-spec.json 文件路径")
    parser.add_argument(
        "-o",
        "--out-dir",
        dest="out_dir",
        required=True,
        help="编译产物输出目录",
    )
    parser.add_argument(
        "--mode",
        choices=("single", "site", "both"),
        default="both",
        help="编译模式：single（单文件）、site（静态站点）或 both（默认）",
    )
    parser.add_argument(
        "--project-root",
        dest="project_root",
        default=None,
        help="可选：解析相对资产与舞台文件路径的项目根目录（默认为 spec.json 所在目录）",
    )
    parser.add_argument(
        "--resources-dir",
        dest="resources_dir",
        default=None,
        help="可选：模板资源目录路径（默认指向 skills/project-showcase/resources）",
    )
    args = parser.parse_args(argv)

    try:
        outputs = compile_showcase(
            spec_path=Path(args.spec_path),
            out_dir=Path(args.out_dir),
            mode=args.mode,
            project_root=Path(args.project_root) if args.project_root else None,
            resources_dir=Path(args.resources_dir) if args.resources_dir else None,
        )
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"[编译失败] {exc}", file=sys.stderr)
        return 1

    print("[编译成功] 已生成以下产物：")
    for kind, path in outputs.items():
        print(f"  - {kind}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
