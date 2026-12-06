---
name: project-showcase
description: 为任意形态的软件项目（独立小工具、桌面小软件、微信小程序、浏览器扩展、Web 应用、Agent Skill、MCP 工具、CLI 或底层工程库）生成契合产品气质、高交互的可视化介绍网页（Showcase），同时输出单文件离线版 HTML 与 GitHub Pages 静态站。当用户要求为项目制作可视化介绍网页、产品发布页、交互式导览 HTML 或宣传主页时触发。
---

# `project-showcase` — 通用项目可视化介绍页工作流

以**「第一性原理提炼产品灵魂 + 奥卡姆剃刀自适应编排 + 微缩交互表面复刻」**为核心方法论，将任意代码仓库转化为恰如其分、可直接体验的产品介绍网页。一次编译同时产出零外链单文件 `showcase.html` 与可托管静态站 `site/`。

## 按需查阅参考手册（Progressive Disclosure）

仅在对应阶段读取所需手册，保持上下文精炼：

- **通用产品基因匹配、体量裁剪与反模式清单**：[references/design-archetypes.md](./references/design-archetypes.md)
- **`showcase-spec.json` 完整契约与 10 种积木字典**：[references/spec-schema.md](./references/spec-schema.md)
- **`custom_stages` 三大通用微缩舞台母版与沙盒规范**：[references/custom-stage-guide.md](./references/custom-stage-guide.md)

## 核心铁律（不可违背）

1. **只把「人的交互表面」推上首屏与主舞台，但绝不跳过「从 0 到 1 安装动作」**：首屏与导览永远站在真实使用者的动作视角（扫码点按、拖拽文件、说一句自然语言或调用公开命令）介绍项目，严禁把给 AI 跑的后台内部脚本或构建内脏翻到首屏；但到了底部 `quickstart-dock`，**必须完整交代用户从获取/安装/挂载到首次跑通的全步骤**（如 Agent Skill 必须先写如何将技能目录放入客户端 `skills/` 或通过 CLI 安装，再写对话触发提示词，**严禁跳过安装直接只贴提示词**！）。
2. **奥卡姆剃刀裁剪形式，六维底线守住完备（不注水、更不漏项）**：项目体量决定页面厚度——轻量工具/小程序用 **4~5 个积木**，复合型工程用 **5~7 个积木**；但无论用几块积木，都必须 100% 覆盖下方 **「通用六维信息完备性账本」**，严禁丢三落四。
3. **100% 实证、真品优先与离线自包含**：所有功能、命令与资产必须源自目标仓库真实依据；凡仓库存在可直接嵌入的截图/SVG/独立 HTML 成品（或内置示例可编译出独立 HTML 成品），必须优先挂载展示；严禁编造数据、严禁本机绝对路径泄漏、严禁引入任何外部 CDN 资源。

---

## 四步标准工作流（强制 SOP）

严禁跳过探针盲写，也严禁绕过编译器手写散装整页 HTML。

### Step 1：全息实证探针与关键入口精读

先对目标仓库 `<target_repo>` 运行探针，采集结构、生态清单、全景文档、交互表面信号、**上手命令与核心卖点账本（`onboarding_facts`）**及本地资产：

```bash
python -X utf8 skills/project-showcase/scripts/inspect_repo.py <target_repo> -o <work_dir>/repo-facts.json
```

仔细核对 `<work_dir>/repo-facts.json` 中的关键字段：
- `onboarding_facts`：包含自动提取的 `extracted_code_blocks`（安装/配置/示例原始命令）、`core_pillars`（防截断核心特性）、`repo_meta`（许可证与仓库链接）及按物种生成的 **`required_checklist`（必答清单）**；
- `surface_signals` 与 `discoverable_assets`：注意区分 `embeddable: true`（可直接作为 `html-demo` 嵌入的独立成品）与 `html_role: "template-shell"`（未注入数据的外壳模板，**严禁直接裸嵌空壳**；若仓库自带示例配置与编译脚本，先编译一份真实成品 HTML 到 `<work_dir>/demos/` 再引用！）；
- `docs_summary` 与 `doc_catalog`（含 `parent_readme_hint`）：按需补读 1~3 个关键入口原文，确保无事实盲区。

---

### Step 2：通用六维完备性提炼与自适应积木编排

读取 [references/design-archetypes.md](./references/design-archetypes.md)。**动笔写 JSON 前，必须逐项核清以下「通用六维完备性底线」（缺一不可）**：

1. **身份与宿主环境（Identity & Host）**：它是什么物种？运行在什么宿主/平台上？（如 Claude Code / Cursor / Codex / Antigravity Skill、MCP 客户端、macOS/Windows 桌面、微信小程序、浏览器扩展、CLI 或 SDK 库；同步补齐 `meta.license`、`meta.repo_url`、`meta.version`）。
2. **痛点与核心跃迁（Pain & Shift）**：没有它之前用户卡在哪里？它的核心确定性壁垒是什么？
3. **主干能力全集（100% Core Pillars）**：完整覆盖 `docs_summary`、`parent_readme_hint` 与 `onboarding_facts.core_pillars` 中的全部顶层模块与工作模式（如 Skill 的全部任务模式路由 + 交付物核心工作台 + 静态分析/评测能力），**严禁抓局部算例漏掉主干支柱**。
4. **实机成品与微缩交互（Real Artifacts + Live Surface）**：有现成截图/SVG 或可编译出的真实 `.html` 成品时务必挂载进 `assets` 登台展示，配合紧扣「人的交互表面」的 `custom_stages` 微缩互动舱。
5. **从 0 到 1 安装与配置（Zero-to-One Setup —— 严禁跳步）**：使用 `quickstart-dock` 的结构化 `steps[]` 分步写清：① 环境前置要求（`prerequisites`）➔ ② 下载/安装/目录挂载或客户端配置 ➔ ③ 最小触发与验证。若仓库（如纯 `SKILL.md` 目录）未自带安装脚本，须按 `onboarding_facts.required_checklist` 给出行业通用的标准挂载命令（放入 `.agents/skills/<name>` 或 `~/.claude/skills/<name>` 等）。
6. **体量裁剪与语态镜像（Right-Sizing & Tone）**：
   - 匹配五大视觉主题之一（`studio-blueprint`、`playful-tactile`、`linear-crisp`、`editorial-craft`、`terminal-cyber`），文案温度镜像产品气质。
   - **硬性裁剪规则**：无真实性能跑分或基准评测脚本时**严禁使用 `metrics-proof`**（绝不拿代码行数、文件数凑数）；轻量小工具无需强画多层 `arch-flow`；底层实现原理全页最多在 `arch-flow` 集中交代 **1 次**。

---

### Step 3：编写 `showcase-spec.json` 与微缩交互舞台

读取 [references/spec-schema.md](./references/spec-schema.md) 与 [references/custom-stage-guide.md](./references/custom-stage-guide.md)，编写 `<work_dir>/showcase-spec.json`。

#### 互动舞台设计第一原则（`custom_stages`）
每个 Showcase **必须包含至少 1 个紧扣「人的交互表面」的互动体验**，优先顺序如下：
1. **界面复刻舱**：面向小程序、小软件、小工具、插件或 UI 产品，构建微缩设备视口（如居中 9:19 圆角手机视口带底部 Tab 切换、桌面悬浮窗或即时转换面板），让访客亲手点按走通核心流程。
2. **多模式意图 ➔ 产物联动舱**：面向 Agent Skill、MCP 或工作流工具，让访客点击切换全部核心任务模式，直观看到“用户自然语言输入 ➔ 后台确定性保障 ➔ 交付产物实时响应”。
3. **真实离线成品实机把玩（强烈推荐）**：若仓库自带独立 `.html` 成品，或可通过仓库内置示例一键编译出独立 `.html` 成品（放入 `<work_dir>/demos/`），务必注册为 `assets`（`kind: "html"`）并在 `live-stage` 中以 `html-demo` 标签页呈现真机交互！
4. **机制参数沙盘**：仅在纯无界面底层引擎、算法或协议库中使用滑块/开关推演内部状态。

#### 技术契约与语法红线（校验器硬门禁）
- `schema_version` 固定为 `"1.0"`；`meta` 必填 `project_name`、`tagline`、`description`、`theme`；所有 `sections[].id` 为全页唯一 `kebab-case`；除 `hero` 外所有积木必填非空结论式 `title`（拒绝“功能介绍”“系统架构”等目录词）。
- 本地图片（`kind: "image"`）与自包含 HTML（`kind: "html"`，禁止裸嵌空壳模板）统一在顶层 `assets` 用相对 `--project-root` 或相对 `<work_dir>` 的路径声明，禁止本机绝对路径。
- 舞台 `css` 必须使用 `--ps-*` 设计令牌以自适应明暗双模，**严禁**出现 `html`、`body`、`:root`、`*` 全局选择器及任何外部 `http(s)://` 资源引用。
- 舞台 `js` 必须通过语法门禁校验：**严禁在 JS 单引号 `'...'` 或双引号 `"..."` 字符串内使用 JSON 单斜杠 `\n`（解析后会变为物理换行触发浏览器 `SyntaxError`！多行文本一律写 `\\n` 或改用反引号模板字符串 `` `...` ``）**；作用域已注入 `root`、`assets`、`getColorMode`、`onColorModeChange`，严禁查询全局 `document` 篡改宿主页面。

---

### Step 4：完备性四问自审、严格门禁校验与双模编译

执行编译前，对照**「完备与优雅四问」**逐条自检：

- **Q1 视角是否清晰？** 首屏与前两屏是否聚焦用户真实交互与收益，把内部辅助脚本收敛到了唯一的 `arch-flow`？
- **Q2 主干与真品是否齐全？** `onboarding_facts.core_pillars` 中的全部核心模式/支柱是否都已落位？现成或可编译的实机截图/HTML 演示是否已登台？
- **Q3 从 0 到 1 安装是否闭环？** 新手只看 `quickstart-dock` 能否不查任何外部资料，顺利完成「安装/挂载/配置 ➔ 第一次成功触发」？（Skill 是否写明了目录安装步骤？）
- **Q4 是否克制零注水？** 是否剔除了凑数指标、重复赘述和空洞套话？

确认无误后，依次运行机器门禁（自动关联 `repo-facts.json` 执行完备性审计）与双模编译器（必须 `0` 错误且处理完所有合理 `[WARN]`）：

```bash
# 1) 契约、JS 语法硬门禁与六维完备性审计
python -X utf8 skills/project-showcase/scripts/validate_spec.py <work_dir>/showcase-spec.json --project-root <target_repo> --facts <work_dir>/repo-facts.json

# 2) 单文件 + 静态站双模编译
python -X utf8 skills/project-showcase/scripts/compile_showcase.py <work_dir>/showcase-spec.json -o <out_dir> --mode both --project-root <target_repo>
```

> **工作目录建议**：将 `<work_dir>` 与 `<out_dir>` 放在独立输出目录（如 `dist/<project>/`），避免污染 `<target_repo>`。

编译通过后，向用户简明汇报：
1. 单文件离线版 `<out_dir>/showcase.html` 与静态站 `<out_dir>/site/index.html` 路径；
2. 提炼出的项目核心定位、选用的视觉主题及积木编排理由；
3. 定制互动舞台模拟的核心交互场景。
