# `showcase-spec.json` 完整规范字典

本文档与 `skills/project-showcase/scripts/schema_defs.py` 及 `validate_spec.py` **100% 同步**。编写规格文件时，**严禁虚构不存在的字段、资产路径或基准指标**，所有事实均须来自 `inspect_repo.py` 采集结果。

---

## 1. 顶层结构（Root Schema）

```json
{
  "schema_version": "1.0",
  "meta": { ... },
  "assets": { ... },
  "custom_stages": { ... },
  "sections": [ ... ]
}
```

| 顶层字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `schema_version` | `string` | 是 | 固定填写 `"1.0"`。 |
| `meta` | `object` | 是 | 站点元信息、主题 ID、默认色系与顶栏 CTA 配置。 |
| `assets` | `object` | 否 | 真实项目资产注册表（`asset_key -> 资产定义`），供 `asset_key` 或 `asset://<key>` 引用。 |
| `custom_stages` | `object` | 否 | 沙盒定制互动舞台字典（`stage_id -> 舞台定义`），供 `hero`、`live-stage`、`scrolly-walkthrough` 引用。 |
| `sections` | `array` | 是 | 按阅读顺序排列的叙事积木非空数组（建议 5~8 个）。 |

### 1.1 `meta` 字段说明

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `project_name` | `string` | 是 | 项目名称，用于页面 `<title>` 与顶栏品牌标识。 |
| `tagline` | `string` | 是 | 一句话核心价值主张（建议 12~28 字，直击解决的具体问题）。 |
| `description` | `string` | 是 | 页面元描述（`<meta name="description">`）与页脚项目简介。 |
| `theme` | `string` | 是 | 五大主题 ID 之一：`studio-blueprint`、`playful-tactile`、`linear-crisp`、`editorial-craft`、`terminal-cyber`。 |
| `default_mode` | `string` | 否 | 默认明暗模式：`"dark"` \| `"light"`。 |
| `lang` | `string` | 否 | 页面语言属性，默认 `"zh-CN"`。 |
| `version` | `string` | 否 | 当前版本号徽标（如 `"v1.8.0"`）。 |
| `repo_url` | `string` | 否 | 开源仓库地址（合法 `https://` 链接）。 |
| `license` | `string` | 否 | 开源协议名称（如 `"MIT"`、`"Apache-2.0"`）。 |
| `primary_cta` | `{label, href}` | 否 | 顶栏主行动按钮，对象内 `label` 与 `href` 均必填非空字符串。 |

### 1.2 `assets` 字段说明

注册仓库内真实存在的图片或自包含离线 HTML 演示文件，`path` 相对于 `--project-root` 或相对于 `showcase-spec.json` 所在工作目录 `<work_dir>`（禁止使用本机绝对路径，且 HTML 资产须为已注入完整数据的独立可运行页面，严禁裸嵌空壳模板）：

```json
"assets": {
  "hero-preview": {
    "kind": "image",
    "path": "docs/media/overview.png",
    "alt": "Orbit-Note 桌面悬浮便签主界面",
    "title": "Orbit-Note 主视图"
  },
  "tray-icon": {
    "kind": "image",
    "path": "assets/icon.svg",
    "alt": "Orbit-Note 托盘图标"
  },
  "interactive-demo": {
    "kind": "html",
    "path": "demos/embed.html",
    "title": "交互原型页"
  }
}
```

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `kind` | `string` | 是 | 枚举：`"image"`（支持 `.svg`/`.png`/`.jpg`/`.jpeg`/`.gif`/`.webp`/`.ico`）或 `"html"`（支持 `.html`/`.htm`，且禁止外链 CDN）。 |
| `path` | `string` | 是 | 相对 `--project-root` 的真实文件路径，校验器会检查文件是否存在。 |
| `alt` | `string` | 否 | 图片替代文本。 |
| `title` | `string` | 否 | 资产标题或说明。 |

> **两种引用方式**：在标准积木的结构化字段中填写 `asset_key`（如 `"hero-preview"`）；在 `custom_stages` 的 HTML/CSS 文本中统一写为 `asset://hero-preview`。单文件模式自动内联为 Base64 Data URI / `srcdoc`，站点模式自动拷贝至 `site/assets/` 并重写相对路径。

### 1.3 `custom_stages` 字段说明

支持**内联字符串**（`html`/`css`/`js`）或**外部文件路径**（`html_path`/`css_path`/`js_path`，相对于 `--project-root`）；至少提供 `html`/`html_path` 或 `js`/`js_path` 之一：

```json
"custom_stages": {
  "kv-simulator": {
    "html": "<div class=\"kv-sim\">...</div>",
    "css": ".kv-sim { background: var(--ps-surface); }",
    "js": "const slider = root.querySelector('[data-slider]'); ...",
    "fallback_note": "启用 JavaScript 后可拖动滑块实时推演写放大与 P99 延迟"
  }
}
```

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `html` / `html_path` | `string` | 至少与 `js` 二选一 | 舞台局部 HTML 片段或文件路径（禁止外链 `<script>`/`<link>`）。 |
| `css` / `css_path` | `string` | 否 | 局部样式，须继承 `--ps-*` 变量，禁止 `body`/`html`/`:root`/`*` 全局选择器及外链。 |
| `js` / `js_path` | `string` | 至少与 `html` 二选一 | 局部沙盒脚本，直接编写语句体使用已注入的 `{ root, assets, getColorMode, onColorModeChange }`（详见 [custom-stage-guide.md](./custom-stage-guide.md)）。 |
| `fallback_note` | `string` | 否 | 无脚本或降级环境下的说明文案。 |

---

## 2. 十大标准积木（`sections`）

所有积木共享以下**公共字段**：

| 公共字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `id` | `string` | 是 | 全页唯一且符合 `kebab-case` 正则（`^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$`）的锚点 ID。 |
| `type` | `string` | 是 | 10 种标准积木类型之一。 |
| `title` | `string` | 除 `hero` 外必填 | 章节主标题（非空字符串）。 |
| `nav_label` | `string` | 否 | 顶栏导航短标签（不填时默认回退显示或隐藏）。 |
| `eyebrow` | `string` | 否 | 章节眉标（如 `"ARCHITECTURE"`、`"THE SHIFT"`）。 |
| `subtitle` | `string` | 否 | 章节副标题或核心结论（1~2 句）。 |

下面逐一列出 10 种积木的专属字段与标准 JSON 示例。

---

### 2.1 `hero` — 首屏视觉钩子

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `headline` | `string` | 是 | 首屏主标题，直击核心价值。 |
| `subheadline` | `string` | 是 | 价值补充说明，写明适用对象与核心收益。 |
| `highlight_text` | `string` | 否 | 主标题中需强调高亮的子串。 |
| `badges` | `array<string>` | 否 | 2~4 条精炼卖点/版本徽标。 |
| `actions` | `array<object>` | 否 | 行动按钮数组，每项含 `{label, href?, copy_text?, variant?}`（支持锚点跳转 `href` 或一键复制 `copy_text`；`variant` 如 `"primary"` \| `"secondary"`）。 |
| `layout` | `string` | 否 | 布局模式：`"split"`（左右分栏）或 `"stacked"`（上下堆叠）。 |
| `visual` | `object` | 否 | 首屏视觉区：`kind` 必填 `"custom-stage"` \| `"image"` \| `"code"`；按类型分别配 `stage_id`、`asset_key` 或 `code`/`filename`（注意：必须展示面向用户的真实交互或成果，禁止堆砌内部辅助脚本）。 |

```json
{
  "id": "hero",
  "type": "hero",
  "layout": "split",
  "badges": ["v1.8", "单文件嵌入式 KV", "零外部运行时"],
  "headline": "把微秒级 KV 存储装进单二进制文件",
  "highlight_text": "微秒级 KV 存储",
  "subheadline": "Ferrite-KV 为边缘节点与桌面应用提供零运维、断电可恢复的嵌入式键值引擎，无需独立数据库服务。",
  "actions": [
    { "label": "30 秒快速接入", "href": "#quickstart", "variant": "primary" },
    { "label": "体验写入推演", "href": "#live-sim", "variant": "secondary" }
  ],
  "visual": { "kind": "image", "asset_key": "hero-preview" }
}
```

---

### 2.2 `pain-contrast` — 痛点与方案反差对比

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `variant` | `string` | 是 | 对比形态：`"versus"`（左右双栏卡片对比）或 `"slider"`（交互滑块对比）。 |
| `before` | `object` | 是 | 传统方案/痛点侧：必填 `label`、`title`；可选 `points` (`array<string>`)、`code`、`asset_key`。 |
| `after` | `object` | 是 | 本项目方案/收益侧：必填 `label`、`title`；可选 `points` (`array<string>`)、`code`、`asset_key`。 |

```json
{
  "id": "why-ferrite",
  "type": "pain-contrast",
  "nav_label": "为什么选择",
  "eyebrow": "THE SHIFT",
  "title": "告别笨重的外部缓存服务",
  "subtitle": "从多容器运维到单库直连，让边缘与本地部署零负担。",
  "variant": "versus",
  "before": {
    "label": "传统本地缓存方案",
    "title": "部署重、冷启动慢、状态易丢",
    "points": [
      "需要额外拉起 Redis 容器或后台守护进程",
      "进程异常退出导致内存状态未落盘",
      "多语言绑定版本错配，CI 构建频繁失败"
    ],
    "code": "docker compose up -d redis && wait-for-it localhost:6379"
  },
  "after": {
    "label": "使用 Ferrite-KV",
    "title": "库级嵌入、秒级恢复、开箱即用",
    "points": [
      "单库直连本地目录，零守护进程与端口占用",
      "每笔写入经 CRC32 校验追加 WAL，崩溃自动回放",
      "纯静态链接，单二进制跨平台直接分发"
    ],
    "code": "let db = FerriteDB::open(\"./data.fk\")?;"
  }
}
```

---

### 2.3 `live-stage` — 沙盒定制互动舞台容器

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `tabs` | `array<Tab>` | 是 | 1~4 个可切换演示标签页；每项必填 `id`、`label`、`kind`（`"custom-stage"` \| `"html-demo"` \| `"image"`）。 |
| `tabs[].stage_id` | `string` | `kind="custom-stage"` 时必填 | 指向 `custom_stages` 中已声明的 `stage_id`。 |
| `tabs[].asset_key` | `string` | `kind="html-demo"` 或 `"image"` 时必填 | 指向 `assets` 中对应 `kind`（`html` 或 `image`）的 `asset_key`。 |
| `tabs[].caption` | `string` | 否 | 当前标签页的交互提示或说明。 |

```json
{
  "id": "live-sim",
  "type": "live-stage",
  "nav_label": "在线推演",
  "eyebrow": "INTERACTIVE LAB",
  "title": "实时调节负载，直击 LSM 压缩行为",
  "subtitle": "无需本地编译，在浏览器内直接推演不同写入速率下的写放大与延迟变化。",
  "tabs": [
    {
      "id": "sim-lsm",
      "label": "写入与写放大推演",
      "kind": "custom-stage",
      "stage_id": "kv-simulator",
      "caption": "拖动 QPS 与 Value 大小滑块实时观察指标变化"
    },
    {
      "id": "arch-img",
      "label": "实测视图",
      "kind": "image",
      "asset_key": "hero-preview"
    }
  ]
}
```

---

### 2.4 `scrolly-walkthrough` — 滚动分步导览

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `steps` | `array<Step>` | 是 | 3~6 个有序步骤；每项必填 `id`、`title`、`body`、`pane`。 |
| `steps[].pane` | `object` | 是 | 右侧粘性展示窗：`kind` 必填 `"code"` \| `"terminal"` \| `"image"` \| `"custom-stage"`；按类型配 `code`/`language`、`lines`、`asset_key` 或 `stage_id`。 |

```json
{
  "id": "walkthrough",
  "type": "scrolly-walkthrough",
  "nav_label": "三步上手",
  "eyebrow": "HOW IT WORKS",
  "title": "三步完成从打开数据库到一致快照",
  "steps": [
    {
      "id": "step-open",
      "title": "打开或初始化数据目录",
      "body": "自动检测已有 WAL 日志并校验文件头，无需手动执行建表迁移。",
      "pane": {
        "kind": "code",
        "language": "rust",
        "code": "let db = FerriteDB::open(\"./edge.fk\")?;"
      }
    },
    {
      "id": "step-batch",
      "title": "批量原子写入",
      "body": "通过 WriteBatch 将多条变更合并为单次 fsync，吞吐提升 4.2 倍。",
      "pane": {
        "kind": "code",
        "language": "rust",
        "code": "db.batch(|b| {\n    b.put(\"k1\", \"v1\");\n    b.put(\"k2\", \"v2\");\n})?;"
      }
    },
    {
      "id": "step-snap",
      "title": "零阻塞一致快照",
      "body": "基于 MVCC 序列号生成只读视图，后台备份不影响前台写入延迟。",
      "pane": {
        "kind": "code",
        "language": "rust",
        "code": "let snap = db.snapshot();\nsnap.export_to(\"./backup.fk\")?;"
      }
    }
  ]
}
```

---

### 2.5 `bento-grid` — Bento 特性全景网格

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `cards` | `array<Card>` | 是 | 3~8 张特性卡片；每项必填 `title`、`description`、`span`（12 列网格整数，仅允许 `4` \| `6` \| `8` \| `12`）；可选 `tag`（或 `badge`）、`icon`、`metric`、`chips` (`array<string>`)、`asset_key`、`code_snippet`（或 `code`）。 |

```json
{
  "id": "features",
  "type": "bento-grid",
  "nav_label": "核心能力",
  "eyebrow": "CAPABILITIES",
  "title": "为生产可靠性打磨的核心能力",
  "cards": [
    {
      "title": "前缀压缩 SSTable",
      "description": "对相邻有序键共享前缀编码，时间序列键空间占用降低 58%。",
      "span": 8,
      "badge": "Storage",
      "metric": "-58% 磁盘占用"
    },
    {
      "title": "布隆过滤器加速",
      "description": "每块内嵌 10-bit Bloom Filter，避免 99% 的无效磁盘点查。",
      "span": 4,
      "metric": "99.1% 过滤率"
    },
    {
      "title": "原生 TTL 过期",
      "description": "压缩阶段自动回收过期键，无需外部定时清理任务。",
      "span": 6,
      "badge": "Zero-Ops"
    },
    {
      "title": "零拷贝只读快照",
      "description": "MVCC 序列号隔离读写视图，后台导出不阻塞前台写入。",
      "span": 6,
      "badge": "MVCC"
    }
  ]
}
```

---

### 2.6 `hotspot-gallery` — 实机截图热点画廊

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `views` | `array<View>` | 是 | 1~4 张实机界面视图；每项必填 `id`、`label`、`asset_key`（须为 `image` 资产）、`hotspots`。 |
| `views[].hotspots` | `array<Hotspot>` | 是 | 热点标注数组；每项必填 `x`（`0~100` 数值）、`y`（`0~100` 数值）、`title`、`detail`。 |

```json
{
  "id": "interface-tour",
  "type": "hotspot-gallery",
  "nav_label": "界面细节",
  "eyebrow": "INTERFACE TOUR",
  "title": "点击圆点，拆解桌面悬浮窗的每一处设计",
  "views": [
    {
      "id": "docked-view",
      "label": "贴边收纳视图",
      "asset_key": "hero-preview",
      "hotspots": [
        {
          "x": 18,
          "y": 24,
          "title": "快速捕获栏",
          "detail": "全局快捷键 Alt+Space 呼出，支持 Markdown 与剪贴板贴图直存。"
        },
        {
          "x": 82,
          "y": 14,
          "title": "专注置顶开关",
          "detail": "一键锁定窗口半透明穿透，参照文档记录笔记不遮挡代码。"
        }
      ]
    }
  ]
}
```

---

### 2.7 `terminal-replay` — 终端与智能体对话回放器

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `frames` | `array<Frame>` | 是 | 帧非空数组；每项必填 `kind`（`"prompt"` \| `"agent"` \| `"output"` \| `"success"` \| `"warn"`）与 `text`（`string`），可选 `delay_ms`（`"agent"` 帧可用于展示 AI Skill 响应过程）。 |
| `window_title` | `string` | 否 | 终端标题栏名称（如 `"pulse-cli — zsh"`）。 |
| `autoplay` | `boolean` | 否 | 进入视口是否自动播放，默认 `true`。 |

```json
{
  "id": "cli-replay",
  "type": "terminal-replay",
  "nav_label": "终端回放",
  "eyebrow": "CLI EXPERIENCE",
  "title": "一条命令完成端口诊断与延迟追踪",
  "window_title": "pulse-cli — terminal",
  "frames": [
    { "kind": "prompt", "text": "$ pulse probe https://api.example.internal --count 5" },
    { "kind": "output", "text": "Resolving api.example.internal -> 10.24.0.18 (1.2ms)" },
    { "kind": "output", "text": "TCP Connect: 3.4ms | TLS 1.3: 6.1ms | TTFB P95: 14.8ms" },
    { "kind": "success", "text": "✔ 5/5 probes succeeded (0% packet loss)" }
  ]
}
```

---

### 2.8 `arch-flow` — 架构与数据流图谱

> **克制使用提示**：轻量小工具或单一场景小程序无需使用本积木；复合工程或 Agent Skill 仅用本积木集中交代一次底层保障数据流即可。

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `nodes` | `array<Node>` | 是 | 节点非空数组；每项必填 `id`（节点内唯一）、`label`、`layer`（非负整数，决定分层列位置）；可选 `subtitle`（或 `role` / `detail`）与 `highlight` (`boolean`)。 |
| `edges` | `array<Edge>` | 是 | 连线数组；每项必填 `from`、`to`（均须存在于 `nodes` 中）；可选 `label`、`animated` (`boolean`)、`dashed` (`boolean`)。 |
| `notes` / `callout` | `array` / `string` | 否 | 底部架构设计原则或安全边界说明。 |

```json
{
  "id": "architecture",
  "type": "arch-flow",
  "nav_label": "系统架构",
  "eyebrow": "ARCHITECTURE",
  "title": "写路径与后台压缩解耦设计",
  "nodes": [
    { "id": "api", "label": "Client API", "layer": 0, "role": "入口层", "detail": "线程安全 WriteBatch 封装" },
    { "id": "wal", "label": "Append WAL", "layer": 1, "role": "持久层", "detail": "顺序追加 + CRC32 校验" },
    { "id": "mem", "label": "MemTable", "layer": 1, "role": "内存层", "detail": "无锁跳表有序索引" },
    { "id": "sst", "label": "L0~L3 SSTable", "layer": 2, "role": "磁盘层", "detail": "后台多线程分层归并" }
  ],
  "edges": [
    { "from": "api", "to": "wal", "label": "顺序落盘" },
    { "from": "api", "to": "mem", "label": "内存写入" },
    { "from": "mem", "to": "sst", "label": "异步 Flush", "dashed": true }
  ],
  "callout": "所有读取通过不可变 Snapshot 视图并行执行，彻底消除读写锁争用。"
}
```

---

### 2.9 `metrics-proof` — 实证性能与对比指标

> **硬性裁剪规则**：仅当目标仓库确有真实性能跑分、延迟/吞吐评测或准确率基准集时才允许使用本积木；**严禁**拿代码行数、文件数量、模块个数等源码统计数字充数。

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `items` | `array<Metric>` | 是 | 3~6 个核心实证指标；每项必填 `value`、`label`、`evidence`（**强制必填**，注明基准脚本/测试文件/文档来源）；可选 `delta`、`unit`。 |
| `footnote` | `string` | 否 | 硬件环境与基准复现命令说明。 |

```json
{
  "id": "benchmarks",
  "type": "metrics-proof",
  "nav_label": "实测指标",
  "eyebrow": "BENCHMARKS",
  "title": "用可复现的基准数据说话",
  "items": [
    {
      "value": "0.38 ms",
      "label": "随机点查 P99",
      "delta": "较基线快 2.6x",
      "evidence": "benches/point_lookup.rs"
    },
    {
      "value": "148K ops/s",
      "label": "批量写入吞吐",
      "delta": "1KB Value",
      "evidence": "benches/batch_write.rs"
    },
    {
      "value": "42 ms",
      "label": "冷启动恢复",
      "delta": "100 万条 WAL",
      "evidence": "tests/crash_recovery.rs"
    }
  ],
  "footnote": "测试环境：8-Core NVMe，复现命令 `cargo bench --bench point_lookup`。"
}
```

---

### 2.10 `quickstart-dock` — 分步闭环快速上手坞

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `tabs` | `array<Tab>` | 是 | 1~4 种接入方式标签页；每项必填 `id`、`label`，并提供结构化多步 `steps`（强烈推荐，完整覆盖“安装/挂载 ➔ 首次触发验证”）或单块 `code`；可选 `notes`（或 `description`）。 |
| `tabs[].steps` | `array<Step>` | 与 `code` 至少提供其一 | **推荐写法**：结构化步骤数组 `[{ title, code, note? }]`，每步独立渲染序号标题、说明与右上角一键复制代码块；亦兼容字符串说明清单搭配 `tab.code`。 |
| `tabs[].code` | `string` | 与 `steps[].code` 至少提供其一 | 单段多行命令、配置 JSON 或提示词模板（多行用 `\n` 连接）。 |
| `prerequisites` | `array<string>` | 否 | 环境前置要求胶囊列表（如运行环境版本、宿主客户端要求）。 |
| `next_links` | `array<{label, href, description?}>` | 否 | 底部延伸阅读或跳转卡片列表。 |

```json
{
  "id": "quickstart",
  "type": "quickstart-dock",
  "nav_label": "快速上手",
  "eyebrow": "GET STARTED",
  "title": "两步完成安装挂载与首次对话触发",
  "prerequisites": ["Python 3.10+（纯标准库）", "支持 Claude Code / Cursor / Codex / Antigravity"],
  "tabs": [
    {
      "id": "skill-install",
      "label": "Agent Skill 安装与使用（推荐）",
      "description": "将技能目录放入 AI 客户端的 skills 目录后，即可在对话中通过自然语言唤起全流程。",
      "steps": [
        {
          "title": "克隆仓库并挂载到客户端 Skills 目录",
          "note": "支持项目级（.agents/skills/ 或 .claude/skills/）与全局（~/.claude/skills/）挂载：",
          "code": "git clone <repo_url>\nmkdir -p .agents/skills && cp -r <repo>/my-skill .agents/skills/my-skill"
        },
        {
          "title": "在 AI 对话中用自然语言直接触发",
          "note": "无需记忆内部脚本参数，直接描述你的目标任务即可：",
          "code": "请使用 my-skill 梳理当前订单结算模块的控制流分支，并排查未生效配置。"
        }
      ]
    },
    {
      "id": "cargo",
      "label": "CLI / 库极速体验",
      "code": "cargo add ferrite-kv\ncargo run --example basic_kv",
      "notes": "单命令场景亦可直接使用简洁的 code 字段。"
    }
  ]
}
```
