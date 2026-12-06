"""project-showcase 核心引擎自动化回归测试套件（test_engine.py）。

覆盖：
1. inspect_repo.py 对当前仓库及模拟目录的扫描输出结构完整性；
2. validate_spec.py 正向通过两套官方标杆样板，反向精准拦截全部红线违规；
3. compile_showcase.py 对 ferrite-kv 与 orbit-note 的 --mode both 双模编译产物完整性。
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

# 计算仓库根目录与关键路径（严禁硬编码绝对路径）
REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "skills" / "project-showcase" / "scripts"
EXAMPLES_DIR = REPO_ROOT / "skills" / "project-showcase" / "examples"
FERRITE_SPEC = EXAMPLES_DIR / "ferrite-kv" / "showcase-spec.json"
ORBIT_SPEC = EXAMPLES_DIR / "orbit-note" / "showcase-spec.json"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from validate_spec import audit_showcase_completeness, validate_showcase_spec  # noqa: E402


def _run_py(script_name: str, *args: str) -> subprocess.CompletedProcess[str]:
    """以 UTF-8 模式运行 scripts 目录下的 Python CLI 脚本。"""
    cmd = [sys.executable, "-X", "utf8", str(SCRIPTS_DIR / script_name), *args]
    return subprocess.run(
        cmd,
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


class TestInspectRepo(unittest.TestCase):
    """测试目标仓库资产探针 inspect_repo.py。"""

    def test_inspect_current_repo(self) -> None:
        """扫描当前仓库，验证输出 JSON 顶层结构完整且能识别 SKILL.md 与资产。"""
        proc = _run_py("inspect_repo.py", str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        data = json.loads(proc.stdout)

        for key in (
            "repo_name",
            "tree_overview",
            "languages",
            "manifests",
            "docs_summary",
            "discoverable_assets",
            "recommended_theme",
        ):
            self.assertIn(key, data, f"缺少字段: {key}")

        self.assertIsInstance(data["tree_overview"], list)
        self.assertGreater(len(data["discoverable_assets"]), 0)
        self.assertIn("theme", data["recommended_theme"])
        self.assertIn("reason", data["recommended_theme"])

    def test_inspect_mock_repo_with_output_file(self) -> None:
        """在临时目录构造模拟仓库，验证噪音过滤、清单解析与 -o 文件输出。"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "pulse-cli"
            (root / "src").mkdir(parents=True)
            (root / "assets").mkdir()
            (root / "node_modules" / "pkg").mkdir(parents=True)

            (root / "package.json").write_text(
                json.dumps(
                    {
                        "name": "pulse-cli",
                        "version": "0.9.0",
                        "description": "轻量终端观测工具",
                        "bin": {"pulse": "bin/pulse.js"},
                        "scripts": {"test": "node --test"},
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (root / "README.md").write_text(
                "# Pulse CLI\n\n## 快速开始\n\n![预览](assets/demo.svg)\n",
                encoding="utf-8",
            )
            (root / "src" / "main.py").write_text("print('ok')\n", encoding="utf-8")
            (root / "assets" / "demo.svg").write_text("<svg></svg>", encoding="utf-8")
            (root / "node_modules" / "pkg" / "ignored.js").write_text(
                "console.log(1);\n", encoding="utf-8"
            )

            out_json = Path(tmp) / "facts.json"
            proc = _run_py("inspect_repo.py", str(root), "-o", str(out_json))
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            self.assertTrue(out_json.exists())

            facts = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(facts["repo_name"], "pulse-cli")
            self.assertIn("package.json", facts["manifests"])
            self.assertEqual(facts["recommended_theme"]["theme"], "terminal-cyber")
            asset_paths = [a["path"] for a in facts["discoverable_assets"]]
            self.assertIn("assets/demo.svg", asset_paths)
            self.assertFalse(any("node_modules" in p for p in asset_paths))

    def test_inspect_miniprogram_repo(self) -> None:
        """模拟微信小程序工程，验证 WXML/WXSS 语言、app.json 路由与交互表面信号采集。"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "split-bill-miniapp"
            (root / "pages" / "index").mkdir(parents=True)
            (root / "app.json").write_text(
                json.dumps(
                    {
                        "pages": ["pages/index/index", "pages/ledger/index"],
                        "window": {"navigationBarTitleText": "轻账本"},
                        "tabBar": {
                            "list": [
                                {"pagePath": "pages/index/index", "text": "算账"},
                                {"pagePath": "pages/ledger/index", "text": "账本"},
                            ]
                        },
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (root / "pages" / "index" / "index.wxml").write_text(
                "<view class='card'>AA 分账</view>\n", encoding="utf-8"
            )
            (root / "pages" / "index" / "index.wxss").write_text(
                ".card { padding: 12rpx; }\n", encoding="utf-8"
            )

            proc = _run_py("inspect_repo.py", str(root))
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            facts = json.loads(proc.stdout)

            lang_names = {item["language"] for item in facts["languages"]}
            self.assertIn("WXML", lang_names)
            self.assertIn("WXSS", lang_names)
            self.assertIn("miniprogram", facts["manifests"])
            self.assertEqual(facts["manifests"]["miniprogram"]["page_count"], 2)
            self.assertEqual(facts["manifests"]["miniprogram"]["tab_bar_items"], ["算账", "账本"])
            surfaces = {s["surface"] for s in facts["surface_signals"]}
            self.assertIn("miniprogram-ui", surfaces)
            self.assertEqual(facts["recommended_theme"]["theme"], "playful-tactile")

    def test_inspect_skill_subdir_with_parent_readme(self) -> None:
        """模拟无根 README 的纯 Skill 子目录，验证 SKILL 正文提取、MCP 嗅探与父仓 README 线索。"""
        with tempfile.TemporaryDirectory() as tmp:
            mono = Path(tmp) / "handbook"
            skill_dir = mono / "flow-skill"
            (skill_dir / "guides").mkdir(parents=True)
            (skill_dir / "engine").mkdir()

            (mono / "README.md").write_text(
                "# Flow Suite\n\n`flow-skill` 提供全屏可交互工作台与多模式协同能力。\n",
                encoding="utf-8",
            )
            (skill_dir / "SKILL.md").write_text(
                "---\nname: flow-skill\ndescription: 梳理流程并支持批注写回（支持 CLI 等价调用）\n---\n\n"
                "# Flow Skill 指南\n\n## 一、三大工作模式\n- 模式 A：新建\n- 模式 B：追问写回\n",
                encoding="utf-8",
            )
            (skill_dir / "guides" / "sync.md").write_text(
                "# 协同同步说明\n\n窗口获焦自动刷新。\n", encoding="utf-8"
            )
            (skill_dir / "engine" / "mcp_server.py").write_text(
                "# Model Context Protocol stdio JSON-RPC\n"
                'TOOLS = [{"name": "flow_compile"}, {"name": "flow_diff"}]\n',
                encoding="utf-8",
            )

            proc = _run_py("inspect_repo.py", str(skill_dir))
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            facts = json.loads(proc.stdout)

            # 无根 README 时应回退提取 SKILL.md 正文大纲，避免 docs_summary 为空
            self.assertTrue(facts["docs_summary"]["found"])
            self.assertEqual(facts["docs_summary"]["path"], "SKILL.md")
            self.assertTrue(
                any("三大工作模式" in h["text"] for h in facts["docs_summary"]["headings"])
            )
            self.assertIsNotNone(facts["doc_catalog"]["parent_readme_hint"])
            self.assertIn("mcp", facts["manifests"])
            self.assertIn("flow_compile", facts["manifests"]["mcp"]["detected_tools"])
            # 验证 onboarding_facts 自动生成 Skill 安装必答清单与父仓特性支柱
            self.assertIn("onboarding_facts", facts)
            surfaces_in_checklist = {
                c["surface"] for c in facts["onboarding_facts"]["required_checklist"]
            }
            self.assertIn("agent-skill", surfaces_in_checklist)
            self.assertIn("mcp-protocol", surfaces_in_checklist)
            # 即使描述中提及 CLI，Skill 项目也不应被误判为 terminal-cyber
            self.assertEqual(facts["recommended_theme"]["theme"], "linear-crisp")

    def test_inspect_distinguishes_html_demo_vs_shell_template(self) -> None:
        """验证探针能准确区分独立可嵌入 HTML 演示与未填数据的模板空壳。"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "viz-tool"
            (root / "ui").mkdir(parents=True)
            (root / "demos").mkdir()
            (root / "ui" / "shell.html").write_text(
                "<!doctype html><html><body>{{MAIN_BODY}}</body></html>", encoding="utf-8"
            )
            (root / "ui" / "standalone.html").write_text(
                '<!doctype html><html><body><script type="application/json" id="payload"></script>'
                '<script src="missing-spec.js"></script></body></html>',
                encoding="utf-8",
            )
            (root / "demos" / "live.html").write_text(
                "<!doctype html><html><body><div>Self-contained Demo</div></body></html>",
                encoding="utf-8",
            )

            proc = _run_py("inspect_repo.py", str(root))
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            facts = json.loads(proc.stdout)
            by_path = {a["path"]: a for a in facts["discoverable_assets"]}
            self.assertFalse(by_path["ui/shell.html"]["embeddable"])
            self.assertEqual(by_path["ui/shell.html"]["html_role"], "template-shell")
            self.assertFalse(by_path["ui/standalone.html"]["embeddable"])
            self.assertTrue(by_path["demos/live.html"]["embeddable"])
            self.assertEqual(
                facts["onboarding_facts"]["embeddable_html_demos"], ["demos/live.html"]
            )


class TestValidateSpec(unittest.TestCase):
    """测试契约校验与安全门禁 validate_spec.py。"""

    def test_official_examples_pass(self) -> None:
        """两套官方标杆样板必须 0 错误通过校验。"""
        for spec_path in (FERRITE_SPEC, ORBIT_SPEC):
            proc = _run_py("validate_spec.py", str(spec_path))
            self.assertEqual(
                proc.returncode,
                0,
                msg=f"{spec_path.name} 校验失败:\n{proc.stderr}",
            )

    def _load_ferrite_spec(self) -> dict:
        return json.loads(FERRITE_SPEC.read_text(encoding="utf-8"))

    def test_reject_missing_required_fields(self) -> None:
        """反向测试：缺失必填字段必须报错。"""
        spec = self._load_ferrite_spec()
        del spec["meta"]["tagline"]
        errors = validate_showcase_spec(spec, FERRITE_SPEC.parent)
        self.assertTrue(any("meta.tagline" in e for e in errors), errors)

    def test_reject_invalid_theme(self) -> None:
        """反向测试：非法 theme 必须拦截。"""
        spec = self._load_ferrite_spec()
        spec["meta"]["theme"] = "neon-rainbow"
        errors = validate_showcase_spec(spec, FERRITE_SPEC.parent)
        self.assertTrue(any("meta.theme" in e for e in errors), errors)

    def test_reject_broken_asset_protocol(self) -> None:
        """反向测试：未声明的 asset://missing 引用必须拦截。"""
        spec = self._load_ferrite_spec()
        spec["sections"][0]["subheadline"] += " 见 asset://missing"
        errors = validate_showcase_spec(spec, FERRITE_SPEC.parent)
        self.assertTrue(any("asset://missing" in e for e in errors), errors)

    def test_reject_invalid_bento_span(self) -> None:
        """反向测试：非法 bento 跨列 span: 5 必须拦截。"""
        spec = self._load_ferrite_spec()
        for sec in spec["sections"]:
            if sec["type"] == "bento-grid":
                sec["cards"][0]["span"] = 5
                break
        errors = validate_showcase_spec(spec, FERRITE_SPEC.parent)
        self.assertTrue(any(".span]" in e for e in errors), errors)

    def test_reject_orphan_arch_edge(self) -> None:
        """反向测试：arch-flow 引用不存在节点 ID 必须拦截。"""
        spec = self._load_ferrite_spec()
        for sec in spec["sections"]:
            if sec["type"] == "arch-flow":
                sec["edges"].append({"from": "api", "to": "ghost-node"})
                break
        errors = validate_showcase_spec(spec, FERRITE_SPEC.parent)
        self.assertTrue(any("ghost-node" in e for e in errors), errors)

    def test_reject_custom_css_global_pollution(self) -> None:
        """反向测试：自定义舞台 CSS 污染 body {} 必须拦截。"""
        spec = self._load_ferrite_spec()
        spec["custom_stages"]["lsm-sandbox"]["css"] += "\nbody { background: red; }"
        errors = validate_showcase_spec(spec, FERRITE_SPEC.parent)
        self.assertTrue(any("body" in e for e in errors), errors)

    def test_reject_external_cdn_injection(self) -> None:
        """反向测试：注入外部 CDN 脚本或样式链接必须拦截。"""
        spec = copy.deepcopy(self._load_ferrite_spec())
        cdn_url = "https://" + "cdn.jsdelivr.net/npm/demo/index.js"
        spec["custom_stages"]["lsm-sandbox"]["html"] += (
            f'<script src="{cdn_url}"></script>'
        )
        errors = validate_showcase_spec(spec, FERRITE_SPEC.parent)
        self.assertTrue(any("script" in e.lower() or "cdn" in e.lower() for e in errors), errors)

    def test_reject_custom_stage_js_newline_and_syntax_error(self) -> None:
        """反向测试：custom_stages.js 单引号内物理换行或语法错误必须被硬门禁拦截。"""
        spec = copy.deepcopy(self._load_ferrite_spec())
        spec["custom_stages"]["lsm-sandbox"]["js"] = "const broken = '第一行\n第二行';"
        errors = validate_showcase_spec(spec, FERRITE_SPEC.parent)
        self.assertTrue(
            any("custom_stages.lsm-sandbox.js" in e for e in errors),
            msg=f"未拦截单引号物理换行: {errors}",
        )

        spec2 = copy.deepcopy(self._load_ferrite_spec())
        spec2["custom_stages"]["lsm-sandbox"]["js"] = "const x = { a: 1,, };"
        errors2 = validate_showcase_spec(spec2, FERRITE_SPEC.parent)
        self.assertTrue(
            any("custom_stages.lsm-sandbox.js" in e for e in errors2),
            msg=f"未拦截 JS 语法错误: {errors2}",
        )

    def test_quickstart_structured_steps_and_skill_install_warning(self) -> None:
        """测试 quickstart-dock 结构化多步契约通过，且漏写 Skill 安装步骤时触发完备性告警。"""
        spec = copy.deepcopy(self._load_ferrite_spec())
        spec["meta"]["description"] = "一套强大的 Agent Skill 智能体技能"
        for sec in spec["sections"]:
            if sec["type"] == "quickstart-dock":
                sec["tabs"] = [
                    {
                        "id": "prompt-only",
                        "label": "仅提示词",
                        "steps": [
                            {
                                "title": "直接对话提问",
                                "code": "请帮我分析这段代码。",
                            }
                        ],
                    }
                ]
                break
        errors = validate_showcase_spec(spec, FERRITE_SPEC.parent)
        self.assertEqual(errors, [], msg=f"结构化 steps 不应报契约错误: {errors}")

        warnings = audit_showcase_completeness(
            spec,
            facts={"surface_signals": [{"surface": "agent-skill"}]},
        )
        self.assertTrue(
            any("quickstart-dock" in w and "安装" in w for w in warnings),
            msg=f"未对漏写 Skill 安装步骤发出完备性告警: {warnings}",
        )

    def test_reject_unpopulated_html_shell_asset(self) -> None:
        """反向测试：把未注入数据的 HTML 模板空壳注册为 html 资产时必须拦截。"""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            shell_html = tmp_dir / "blank-shell.html"
            shell_html.write_text(
                '<!doctype html><html><body><script type="application/json" id="spec"></script>'
                '<script src="missing-data.js"></script></body></html>',
                encoding="utf-8",
            )
            spec = copy.deepcopy(self._load_ferrite_spec())
            spec["assets"]["page_inspector"] = {
                "kind": "html",
                "path": "blank-shell.html",
                "title": "空壳模板",
            }
            errors = validate_showcase_spec(spec, FERRITE_SPEC.parent, spec_dir=tmp_dir)
            self.assertTrue(
                any("模板空壳" in e for e in errors),
                msg=f"未拦截空壳 HTML 模板资产: {errors}",
            )


class TestCompileShowcase(unittest.TestCase):
    """测试双模打包编译器 compile_showcase.py。"""

    def test_compile_both_examples(self) -> None:
        """对 ferrite-kv 与 orbit-note 执行 --mode both 编译并校验全部产物。"""
        cases = [
            ("ferrite-kv", FERRITE_SPEC, True),
            ("orbit-note", ORBIT_SPEC, False),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            for name, spec_path, has_html_demo in cases:
                out_dir = Path(tmp) / name
                proc = _run_py(
                    "compile_showcase.py",
                    str(spec_path),
                    "-o",
                    str(out_dir),
                    "--mode",
                    "both",
                )
                self.assertEqual(proc.returncode, 0, msg=f"{name} 编译失败:\n{proc.stderr}")

                # 1. 验证 single 模式产物
                single_file = out_dir / "showcase.html"
                self.assertTrue(single_file.exists(), f"{name} 缺少 showcase.html")
                html = single_file.read_text(encoding="utf-8")
                self.assertGreater(len(html), 20_000, f"{name} showcase.html 体积异常偏小")
                self.assertIn("data:image/svg+xml;base64,", html)
                if has_html_demo:
                    self.assertIn("resolved_srcdoc", html)
                self.assertNotIn("{{STYLE_BLOCK}}", html)
                self.assertNotIn("{{DATA_SCRIPT_BLOCK}}", html)
                self.assertNotIn("{{RUNTIME_SCRIPT_BLOCK}}", html)
                self.assertNotIn("asset://", html)

                # 验证脚本严格加载顺序：runtime -> stages-reg -> __PS_BOOT__() 调用
                idx_runtime = html.find('id="ps-runtime"')
                idx_stages = html.find('id="ps-stages-reg"')
                idx_boot = html.rfind("window.__PS_BOOT__ && window.__PS_BOOT__()")
                self.assertGreater(idx_runtime, 0)
                self.assertGreater(idx_stages, idx_runtime)
                self.assertGreater(idx_boot, idx_stages)

                # 2. 验证 site 模式产物
                site_dir = out_dir / "site"
                self.assertTrue((site_dir / "index.html").exists())
                self.assertTrue((site_dir / ".nojekyll").exists())
                assets_dir = site_dir / "assets"
                for fname in (
                    "tokens.css",
                    "blocks.css",
                    "custom-stages.css",
                    "runtime.js",
                    "custom-stages.js",
                ):
                    self.assertTrue((assets_dir / fname).exists(), f"{name} 缺少 site/assets/{fname}")

                svg_assets = list(assets_dir.glob("*.svg"))
                self.assertGreater(len(svg_assets), 0, f"{name} 未拷贝 SVG 资产至 site/assets/")

                if has_html_demo:
                    demos_dir = site_dir / "demos"
                    self.assertTrue(demos_dir.exists())
                    self.assertGreater(len(list(demos_dir.glob("*.html"))), 0)

    def test_compile_stage_js_function_wrapper_compat(self) -> None:
        """验证 custom_stages.js 同时兼容直接语句体与 function(ctx) 包裹写法。"""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            spec = json.loads(ORBIT_SPEC.read_text(encoding="utf-8"))
            first_stage_id = next(iter(spec["custom_stages"]))
            spec["custom_stages"][first_stage_id]["js"] = (
                "function(ctx) { const el = ctx.root.querySelector('div'); if (el) el.dataset.ok = '1'; }"
            )
            spec_file = tmp_path / "spec.json"
            spec_file.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")

            out_dir = tmp_path / "out"
            proc = _run_py(
                "compile_showcase.py",
                str(spec_file),
                "-o",
                str(out_dir),
                "--mode",
                "site",
                "--project-root",
                str(ORBIT_SPEC.parent),
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            stages_js = (out_dir / "site" / "assets" / "custom-stages.js").read_text(
                encoding="utf-8"
            )
            self.assertIn("const __stageFn =", stages_js)
            self.assertIn('if (typeof __stageFn === "function") __stageFn(ctx);', stages_js)


if __name__ == "__main__":
    unittest.main()
