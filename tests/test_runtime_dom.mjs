/**
 * project-showcase 前端运行时、JSON 载荷与 CSS 契约交叉回归测试（test_runtime_dom.mjs）
 * 零外部 npm 依赖，直接使用 Node.js v24 原生能力运行。
 */

import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, "..");

const RESOURCES_DIR = path.join(REPO_ROOT, "skills", "project-showcase", "resources");
const SCRIPTS_DIR = path.join(REPO_ROOT, "skills", "project-showcase", "scripts");
const EXAMPLES_DIR = path.join(REPO_ROOT, "skills", "project-showcase", "examples");

const RUNTIME_JS_PATH = path.join(RESOURCES_DIR, "runtime.js");
const BLOCKS_CSS_PATH = path.join(RESOURCES_DIR, "blocks.css");
const TOKENS_CSS_PATH = path.join(RESOURCES_DIR, "tokens.css");

/**
 * 使用 vm.Script 校验一段 JavaScript 代码语法是否完全合法
 * @param {string} code 源码字符串
 * @param {string} filename 逻辑文件名
 */
function assertValidJsSyntax(code, filename) {
  assert.doesNotThrow(() => {
    new vm.Script(code, { filename });
  }, `JS 语法校验失败: ${filename}`);
}

/**
 * 从编译产出的 showcase.html 中提取并解析 ps-showcase-data JSON 载荷
 * @param {string} html 编译后的 HTML 内容
 * @returns {any}
 */
function extractShowcaseData(html) {
  const match = html.match(
    /<script\s+id="ps-showcase-data"\s+type="application\/json">([\s\S]*?)<\/script>/i
  );
  assert.ok(match, "未在 HTML 中找到 <script id=\"ps-showcase-data\" type=\"application/json\">");
  const rawJson = match[1].replace(/<\\\//g, "</");
  return JSON.parse(rawJson);
}

console.log("=== [1/5] 校验 resources/runtime.js 语法合法性与关键契约对齐 ===");
const runtimeCode = fs.readFileSync(RUNTIME_JS_PATH, "utf8");
assertValidJsSyntax(runtimeCode, "resources/runtime.js");
assert.ok(
  runtimeCode.includes("__PS_REGISTER_STAGE__") && runtimeCode.includes("__PS_BOOT__"),
  "runtime.js 必须暴露 __PS_REGISTER_STAGE__ 与 __PS_BOOT__"
);
assert.ok(
  runtimeCode.includes("meta.project_name"),
  "runtime.js 顶栏与页脚必须读取 meta.project_name 主契约字段"
);
console.log("  [OK] resources/runtime.js 语法、入口与 meta.project_name 契约通过");

console.log("=== [2/4] 交叉校验 tokens.css 5 大主题 × 2 模式 ===");
const tokensCss = fs.readFileSync(TOKENS_CSS_PATH, "utf8");
const themes = [
  "studio-blueprint",
  "playful-tactile",
  "linear-crisp",
  "editorial-craft",
  "terminal-cyber",
];
for (const theme of themes) {
  for (const mode of ["dark", "light"]) {
    const selector = `[data-ps-theme="${theme}"][data-ps-mode="${mode}"]`;
    assert.ok(
      tokensCss.includes(selector),
      `tokens.css 缺少主题模式选择器: ${selector}`
    );
  }
}
console.log("  [OK] 5 大主题 × Light/Dark 共 10 组选择器完整");

console.log("=== [3/4] 交叉校验 runtime.js 与 blocks.css 十大积木关键类名双向对齐 ===");
const blocksCss = fs.readFileSync(BLOCKS_CSS_PATH, "utf8");
const requiredBlockClasses = [
  "ps-sec-hero",
  "ps-compare-slider",
  "ps-stage-shell",
  "ps-scrolly-layout",
  "ps-bento",
  "ps-hotspot-stage",
  "ps-term-window",
  "ps-arch-svg",
  "ps-metrics-grid",
  "ps-qs-shell",
  "ps-sec-header",
  "ps-sec-title",
  "ps-sec-subtitle",
  "ps-custom-stage",
  "ps-stage-fallback",
  "ps-toast",
];

for (const cls of requiredBlockClasses) {
  assert.ok(
    blocksCss.includes(`.${cls}`),
    `blocks.css 缺少契约类名: .${cls}`
  );
  if (cls === "ps-sec-hero") {
    assert.ok(
      runtimeCode.includes("ps-sec-") && runtimeCode.includes('"hero"'),
      "runtime.js 未动态生成 .ps-sec-hero 类名"
    );
  } else {
    assert.ok(
      runtimeCode.includes(cls),
      `runtime.js 未使用契约类名: ${cls}`
    );
  }
}
console.log(`  [OK] 全部 ${requiredBlockClasses.length} 项核心契约类名在 runtime.js 与 blocks.css 中双向对齐`);

console.log("=== [4/4] 实机编译两套标杆样板并校验 JSON 载荷与 custom-stages.js 语法 ===");
const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "ps-runtime-test-"));
try {
  for (const exampleName of ["ferrite-kv", "orbit-note"]) {
    const specPath = path.join(EXAMPLES_DIR, exampleName, "showcase-spec.json");
    const outDir = path.join(tmpDir, exampleName);
    execFileSync(
      "python",
      [
        "-X",
        "utf8",
        path.join(SCRIPTS_DIR, "compile_showcase.py"),
        specPath,
        "-o",
        outDir,
        "--mode",
        "both",
      ],
      { cwd: REPO_ROOT, encoding: "utf8", stdio: "pipe" }
    );

    const singleHtml = fs.readFileSync(path.join(outDir, "showcase.html"), "utf8");
    const parsedSpec = extractShowcaseData(singleHtml);
    assert.equal(parsedSpec.schema_version, "1.0");
    assert.ok(Array.isArray(parsedSpec.sections) && parsedSpec.sections.length >= 7);

    // 验证 custom_stages 精简：不包含冗余 css/js
    for (const [stageId, stageObj] of Object.entries(parsedSpec.custom_stages || {})) {
      assert.equal(stageObj.css, undefined, `${exampleName} 载荷不应重复包含 ${stageId}.css`);
      assert.equal(stageObj.js, undefined, `${exampleName} 载荷不应重复包含 ${stageId}.js`);
    }

    // 验证 html 资产在单文件载荷中确实生成了非空 resolved_srcdoc
    for (const [assetKey, assetObj] of Object.entries(parsedSpec.assets || {})) {
      if (assetObj.kind === "html") {
        assert.ok(
          typeof assetObj.resolved_srcdoc === "string" && assetObj.resolved_srcdoc.length > 20,
          `${exampleName} 的 html 资产 ${assetKey} 缺少非空 resolved_srcdoc`
        );
      }
    }

    // 验证 site/assets/custom-stages.js 语法合法
    const stagesJsPath = path.join(outDir, "site", "assets", "custom-stages.js");
    const stagesJs = fs.readFileSync(stagesJsPath, "utf8");
    assertValidJsSyntax(stagesJs, `${exampleName}/site/assets/custom-stages.js`);
    assert.ok(
      stagesJs.includes("__PS_REGISTER_STAGE__"),
      `${exampleName} custom-stages.js 未调用 __PS_REGISTER_STAGE__`
    );

    console.log(`  [OK] ${exampleName} 编译产物 JSON 解析与 custom-stages.js 语法校验通过`);
  }
} finally {
  fs.rmSync(tmpDir, { recursive: true, force: true });
}

console.log("=== [5/5] 校验 dist/ 下所有实机展示页产物的全量内联脚本语法与核心数据完整度 ===");
const distDir = path.join(REPO_ROOT, "dist");
if (fs.existsSync(distDir)) {
  for (const proj of fs.readdirSync(distDir)) {
    const htmlPath = path.join(distDir, proj, "showcase.html");
    if (!fs.existsSync(htmlPath)) continue;
    const html = fs.readFileSync(htmlPath, "utf8");
    const spec = extractShowcaseData(html);
    assert.ok(spec.meta && spec.meta.project_name, `${proj} 缺少 meta.project_name`);

    // 先剥离 JSON 数据脚本块（避免其中 resolved_srcdoc 含有的字面 <script> 干扰正则），再逐段校验所有可执行脚本块
    const htmlWithoutJsonData = html.replace(
      /<script\s+id="ps-showcase-data"\s+type="application\/json">[\s\S]*?<\/script>/i,
      ""
    );
    const scriptRe = /<script\b(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/gi;
    let m;
    let idx = 0;
    while ((m = scriptRe.exec(htmlWithoutJsonData)) !== null) {
      idx += 1;
      assertValidJsSyntax(m[1], `dist/${proj}/showcase.html#inline-script-${idx}`);
    }
    assert.ok(idx >= 3, `dist/${proj}/showcase.html 可执行脚本块数量异常`);
    console.log(`  [OK] dist/${proj}/showcase.html 共 ${idx} 段内联脚本语法与载荷校验全部通过`);
  }
}

console.log("\n[ALL PASSED] test_runtime_dom.mjs 全部验收项通过。");
