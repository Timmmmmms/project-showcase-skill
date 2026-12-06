# project-showcase

面向 AI Agent 与开发者的**通用项目可视化介绍页生成引擎与 Skill**。无论目标是独立小工具、桌面小软件、微信小程序、Agent Skill / MCP 还是底层工程库，只需运行全息实证探针并按产品真实交互表面编排 `showcase-spec.json`，即可一键编译出优雅克制、高交互的产品发布页——同时输出**单文件离线版**与 **GitHub Pages 静态站目录**。

---

## 核心架构亮点

- **第一性原理自适应积木体系**：内置 **5 大视觉主题母版**（`studio-blueprint`、`playful-tactile`、`linear-crisp`、`editorial-craft`、`terminal-cyber`）与 **10 种标准叙事积木**（`hero`、`pain-contrast`、`live-stage`、`scrolly-walkthrough`、`bento-grid`、`hotspot-gallery`、`terminal-replay`、`arch-flow`、`metrics-proof`、`quickstart-dock`），按项目体量自适应裁剪，天然具备明暗双模、响应式排版与无障碍细节。
- **沙盒定制微缩交互舞台（`custom_stages`）**：通过受控 CSS 令牌（`--ps-*`）与局部 JS 作用域，优先复刻项目面向用户的真实交互表面（9:19 圆角小程序手机视口、桌面微缩窗口、多模式 Skill 意图联动舱或底层机制推演沙盘），同时通过静态门禁杜绝全局样式污染与外部 CDN 依赖。
- **真实资产 `asset://` 协议 + 双模编译**：
  - `--mode single`：所有脚本、样式、字体回退与图片/SVG 资产自动内联（Base64 / `srcdoc`），产出零外部依赖的单文件 `showcase.html`，双击即看、随处转发。
  - `--mode site`：自动拷贝并重写资产相对路径，产出整洁的 `site/` 静态目录，直接部署至 GitHub Pages / Netlify / Cloudflare Pages。
  - `--mode both`（默认）：一次编译同时生成上述两套产物。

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
│       │   ├── validate_spec.py              # Step 4a：规格与安全红线校验器
│       │   └── compile_showcase.py           # Step 4b：单文件 + Pages 双模编译器
│       └── resources/                        # 主题样式令牌、积木模板与前端运行时
├── examples/
│   ├── ferrite-kv/                           # 内置样板 1：嵌入式存储引擎（studio-blueprint）
│   └── orbit-note/                           # 内置样板 2：桌面悬浮便签挂件（playful-tactile）
└── tests/
    ├── test_*.py                             # Python 探针、校验器与双模编译器单元测试
    └── test_runtime_dom.mjs                  # 前端运行时与互动舞台沙盒 DOM 测试
```

---

## 快速体验内置样板

确保本地已安装 **Python 3.10+**（无需额外第三方 Python 依赖）。

### 1. 编译 `ferrite-kv`（底层存储引擎样板）

```bash
# 1) 采集仓库事实
python -X utf8 skills/project-showcase/scripts/inspect_repo.py examples/ferrite-kv -o dist/ferrite-kv/repo-facts.json

# 2) 校验 showcase-spec.json
python -X utf8 skills/project-showcase/scripts/validate_spec.py examples/ferrite-kv/showcase-spec.json --project-root examples/ferrite-kv

# 3) 双模编译（同时生成 showcase.html 与 site/）
python -X utf8 skills/project-showcase/scripts/compile_showcase.py examples/ferrite-kv/showcase-spec.json -o dist/ferrite-kv --mode both --project-root examples/ferrite-kv
```

### 2. 编译 `orbit-note`（桌面挂件应用样板）

```bash
# 1) 采集仓库事实
python -X utf8 skills/project-showcase/scripts/inspect_repo.py examples/orbit-note -o dist/orbit-note/repo-facts.json

# 2) 校验 showcase-spec.json
python -X utf8 skills/project-showcase/scripts/validate_spec.py examples/orbit-note/showcase-spec.json --project-root examples/orbit-note

# 3) 双模编译（同时生成 showcase.html 与 site/）
python -X utf8 skills/project-showcase/scripts/compile_showcase.py examples/orbit-note/showcase-spec.json -o dist/orbit-note --mode both --project-root examples/orbit-note
```

编译完成后，直接用浏览器打开 `dist/ferrite-kv/showcase.html` 或 `dist/orbit-note/showcase.html` 即可离线体验完整页面与交互舞台；`dist/<name>/site/` 目录可直接用于静态站点托管。

---

## 为你的项目生成 Showcase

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

本项目提供完整的 Python 后端流水线测试与 Node.js 前端运行时 DOM 测试：

```bash
# 运行 Python 单元测试（探针、Schema 校验、双模编译与资产打包）
python -X utf8 -m unittest discover -s tests -v

# 运行前端运行时与沙盒 DOM 测试（需 Node.js 18+）
node tests/test_runtime_dom.mjs
```
