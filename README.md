# project-showcase

> **Turn any software repository into an interactive, zero-dependency product showcase page — both a single-file offline HTML and a ready-to-deploy static site.**

面向 AI Agent 与开发者的**通用项目可视化介绍页生成引擎与 Agent Skill**。无论目标是独立小工具、桌面软件、微信小程序、浏览器扩展、Web 应用、Agent Skill / MCP 工具还是底层工程库，只需运行全息实证探针并按产品真实交互表面编排 `showcase-spec.json`，即可一键编译出优雅克制、高交互的产品发布页——同时输出**零外链单文件离线版（`showcase.html`）**与 **GitHub Pages 静态站目录（`site/`）**。

---

## 核心架构亮点

- **第一性原理自适应积木体系**：内置 **5 大视觉主题母版**（`studio-blueprint`、`playful-tactile`、`linear-crisp`、`editorial-craft`、`terminal-cyber`）与 **10 种标准叙事积木**（`hero`、`pain-contrast`、`live-stage`、`scrolly-walkthrough`、`bento-grid`、`hotspot-gallery`、`terminal-replay`、`arch-flow`、`metrics-proof`、`quickstart-dock`），按项目体量自适应裁剪，天然支持明暗双模、响应式排版与无障碍细节。
- **沙盒定制微缩交互舞台（`custom_stages`）**：通过受控 CSS 令牌（`--ps-*`）与局部 JS 作用域，优先复刻项目面向用户的真实交互表面（9:19 小程序视口、桌面微缩窗口、多模式 Skill 意图联动舱或底层机制推演沙盘），并通过静态安全门禁杜绝全局样式污染与外部 CDN 依赖。
- **全息实证探针与完备性门禁**：先采集真实仓库结构、生态清单、文档、命令与本地资产，再经 Schema 与安全红线校验，杜绝编造指标、空壳演示与本机路径泄漏。
- **真实资产 `asset://` 协议 + 双模编译**：
  - `--mode single`：所有脚本、样式、字体回退与图片/SVG/Demo 资产自动内联（Base64 / `srcdoc`），产出零外部依赖的单文件 `showcase.html`，双击即看、随处转发。
  - `--mode site`：自动拷贝并重写资产相对路径，产出整洁的 `site/` 静态目录，可直接部署至 GitHub Pages / Netlify / Cloudflare Pages。
  - `--mode both`（默认）：一次编译同时生成上述两套产物。
- **零第三方 Python 依赖**：核心探针、校验器与编译器均基于 **Python 3.10+ 标准库**实现，开箱即用。

---

## 作为 AI Agent Skill 使用

本项目内置符合 Agent Skills 规范的技能目录 [`skills/project-showcase/`](skills/project-showcase/SKILL.md)，支持 **Claude Code、Cursor、Codex、Antigravity** 等主流 AI 编程助手。

### 1. 安装 / 挂载 Skill

将仓库中的 `skills/project-showcase` 目录复制到对应客户端的技能目录中：

```bash
# 示例：克隆仓库后挂载到全局通用 skills 目录
git clone <your-repo-url>
cp -r project-showcase/skills/project-showcase ~/.agents/skills/project-showcase

# 或挂载到 Claude Code 全局目录
cp -r project-showcase/skills/project-showcase ~/.claude/skills/project-showcase
```

### 2. 对话触发

挂载完成后，在任意目标项目仓库中直接向 Agent 发送自然语言指令即可触发完整四步工作流：

> 「帮我为当前项目生成一个可视化交互介绍页（Showcase），同时输出单文件离线版和静态站目录。」

---

## 四步标准工作流

```text
[1. 实证探针] inspect_repo.py   ──▶ 提取仓库事实、资产清单与上手命令 (repo-facts.json)
       │
[2. 规格编排] showcase-spec.json ──▶ 匹配主题母版、裁剪积木并编写微缩交互舞台
       │
[3. 安全校验] validate_spec.py  ──▶ 校验 Schema、asset:// 资产与离线安全红线
       │
[4. 双模编译] compile_showcase.py ─▶ 输出单文件 showcase.html + 静态站 site/
```

---

## 目录结构

```text
.
├── README.md
├── skills/
│   └── project-showcase/
│       ├── SKILL.md                          # Agent 四步黄金工作流主入口
│       ├── references/
│       │   ├── design-archetypes.md          # 5 大主题母版、品类配方与文案反模式
│       │   ├── spec-schema.md                # showcase-spec.json 与 10 种积木字典
│       │   └── custom-stage-guide.md         # 互动舞台 CSS 令牌、ctx API 与代码范式
│       ├── scripts/
│       │   ├── inspect_repo.py               # Step 1：仓库实证探针采集器
│       │   ├── schema_defs.py                # 公共 Schema 与常量定义
│       │   ├── validate_spec.py              # Step 4a：规格与安全红线校验器
│       │   └── compile_showcase.py           # Step 4b：单文件 + Pages 双模编译器
│       ├── resources/                        # 主题样式令牌、积木模板与前端运行时
│       └── examples/
│           ├── ferrite-kv/                   # 内置样板 1：嵌入式存储引擎（studio-blueprint）
│           └── orbit-note/                   # 内置样板 2：桌面悬浮便签挂件（playful-tactile）
└── tests/
    ├── test_engine.py                        # Python 探针、校验器与双模编译器单元测试
    ├── test_cleanliness.py                   # 全仓 UTF-8、无本机路径与零外链门禁测试
    └── test_runtime_dom.mjs                  # 前端运行时与互动舞台沙盒 DOM 测试
```

---

## 快速体验内置样板

确保本地已安装 **Python 3.10+**（无需安装任何第三方 Python 包）。

### 1. 编译 `ferrite-kv`（底层存储引擎样板）

```bash
# 1) 采集仓库事实
python -X utf8 skills/project-showcase/scripts/inspect_repo.py skills/project-showcase/examples/ferrite-kv -o dist/ferrite-kv/repo-facts.json

# 2) 校验 showcase-spec.json
python -X utf8 skills/project-showcase/scripts/validate_spec.py skills/project-showcase/examples/ferrite-kv/showcase-spec.json --project-root skills/project-showcase/examples/ferrite-kv

# 3) 双模编译（同时生成 showcase.html 与 site/）
python -X utf8 skills/project-showcase/scripts/compile_showcase.py skills/project-showcase/examples/ferrite-kv/showcase-spec.json -o dist/ferrite-kv --mode both --project-root skills/project-showcase/examples/ferrite-kv
```

### 2. 编译 `orbit-note`（桌面挂件应用样板）

```bash
# 1) 采集仓库事实
python -X utf8 skills/project-showcase/scripts/inspect_repo.py skills/project-showcase/examples/orbit-note -o dist/orbit-note/repo-facts.json

# 2) 校验 showcase-spec.json
python -X utf8 skills/project-showcase/scripts/validate_spec.py skills/project-showcase/examples/orbit-note/showcase-spec.json --project-root skills/project-showcase/examples/orbit-note

# 3) 双模编译（同时生成 showcase.html 与 site/）
python -X utf8 skills/project-showcase/scripts/compile_showcase.py skills/project-showcase/examples/orbit-note/showcase-spec.json -o dist/orbit-note --mode both --project-root skills/project-showcase/examples/orbit-note
```

编译完成后，直接用浏览器打开 `dist/ferrite-kv/showcase.html` 或 `dist/orbit-note/showcase.html` 即可离线体验完整页面与交互舞台；`dist/<name>/site/` 目录可直接用于静态站点托管。

---

## 为你的项目生成 Showcase（命令行方式）

```bash
# Step 1: 运行实证探针
python -X utf8 skills/project-showcase/scripts/inspect_repo.py <target_repo> -o <work_dir>/repo-facts.json

# Step 2~3: 参考 skills/project-showcase/SKILL.md 编写 <work_dir>/showcase-spec.json

# Step 4a: 校验规格与沙盒红线
python -X utf8 skills/project-showcase/scripts/validate_spec.py <work_dir>/showcase-spec.json --project-root <target_repo>

# Step 4b: 双模编译
python -X utf8 skills/project-showcase/scripts/compile_showcase.py <work_dir>/showcase-spec.json -o <out_dir> --mode both --project-root <target_repo>
```

---

## 运行自动化测试

本项目提供完整的 Python 后端流水线测试、全仓洁净度门禁测试与 Node.js 前端运行时 DOM 测试：

```bash
# 运行 Python 单元测试与全仓洁净度检查
python -X utf8 -m unittest discover -s tests -v

# 运行前端运行时与沙盒 DOM 测试（需 Node.js 18+）
node tests/test_runtime_dom.mjs
```
