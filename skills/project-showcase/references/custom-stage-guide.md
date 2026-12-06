# `custom_stages` 定制互动舞台开发指南

`custom_stages` 是 Showcase 页面的点睛之笔：它运行在严格隔离的局部沙盒内，让访客无需安装环境就能直接在浏览器里**触摸到项目最真实的交互表面**。

---

## 1. 通用选型第一法则：优先复刻「人的交互表面」

动笔设计舞台前，先判断用户平时看到和操作的是什么：

1. **有可视界面的项目（微信小程序、App、桌面小软件、独立小工具、浏览器扩展、UI 库）** ➔ 采用 **「母版一：微缩设备/窗口交互舱」**（如居中 9:19 圆角手机视口切换底部 Tab，或桌面微缩窗口点按体验处理前后对比）。
2. **对话/指令驱动的项目（Agent Skill、MCP 工具、自动化工作流、CLI）** ➔ 采用 **「母版二：多模式意图 ➔ 产物联动舱」**（切换全部核心触发场景/提问模式，联动展示「用户输入的自然语言或命令 ➔ 后台自动完成的关键动作 ➔ 最终交付产物的界面响应」）。
3. **纯无界面的底层项目（存储引擎、编译器内核、算法库）** ➔ 采用 **「母版三：内部状态与参数实时沙盘」**。

---

## 2. CSS 设计令牌（`--ps-*` Tokens）与安全红线

舞台 CSS **必须**继承宿主主题提供的 CSS 变量，以在 5 套主题与亮/暗双模间无缝融合：

| 变量名 | 用途 | 典型应用场景 |
| :--- | :--- | :--- |
| `--ps-bg` / `--ps-bg-subtle` | 页面主底色 / 次级柔和底色 | 嵌套画布底色、手机屏幕背景、次级分栏 |
| `--ps-surface` | 舞台卡片主表面色 | 舞台外框、控制面板主底色 |
| `--ps-surface-elevated` | 浮层高光表面色 | 微缩窗口、手机机身内卡片、按钮底色 |
| `--ps-border` / `--ps-border-strong` | 标准细描边 / 强调边框 | 分割线、设备外框、激活态轮廓 |
| `--ps-text` / `--ps-text-secondary` / `--ps-text-muted` | 主文字 / 次要说明 / 弱化辅助色 | 标题、正文说明、辅助角标 |
| `--ps-accent` / `--ps-accent-soft` / `--ps-accent-contrast` | 主强调色 / 强调柔底 / 强调色上反白字 | 激活 Tab、高亮节点、主行动按钮 |
| `--ps-success` / `--ps-warning` / `--ps-danger` | 语义状态色 | 校验通过、拦截提示、差异对比标记 |
| `--ps-code-bg` / `--ps-code-text` | 代码/终端底色与文字色 | 提示词气泡、日志预览、公式片段 |
| `--ps-radius-sm` / `--ps-radius-md` / `--ps-radius-lg` | 小 / 中 / 大圆角 | 徽标、卡片、微缩窗口与手机圆角外壳 |
| `--ps-font-sans` / `--ps-font-mono` | 正文无衬线 / 等宽字体栈 | 界面文案、代码与参数读数 |
| `--ps-ease-out` / `--ps-ease-spring` | 平滑缓出 / 物理微弹曲线 | 页面切换、窗口展开、节点聚焦动效 |

### 强制安全与语法门禁（`validate_spec.py` 自动拦截）
1. **严禁全局选择器**：`css` 中禁止出现 `html`、`body`、`:root` 或顶层 `*` 选择器；所有规则必须使用舞台专属前缀类名（编译器会自动加上 `.ps-custom-stage[data-stage-id="..."]` 作用域）。
2. **严禁外部网络资源**：`html`、`css`、`js` 中禁止出现任何外部 CDN 脚本、字体、样式或图床链接，确保单文件 `showcase.html` 断网 100% 可用。
3. **严禁内联 `<script>` 与全局 DOM 篡改**：不在 `html` 内写 `<script>`；在 `js` 内严禁调用 `document.querySelector` 操作舞台外部元素，一律使用 `root.querySelector(...)`。
4. **严禁 JS 字符串物理换行（高频致命陷阱！）**：在 JSON 的 `"js"` 字段中，单斜杠 `\n` 会被 JSON 解析为**真实换行符**，若写在 JS 单引号 `'...'` 或双引号 `"..."` 内会直接引发浏览器 `SyntaxError: Invalid or unexpected token`！需要在 JS 字符串中换行时，**必须双写转义 `\\n`，或改用 ES6 反引号模板字符串 `` `...` ``，或通过 `['行1', '行2'].join('\\n')` 拼接**（`validate_spec.py` 会执行词法与 Node V8 语法树双重硬门禁校验）。
5. **明暗双模自适应**：禁止写死纯白 `#ffffff` 或纯黑 `#000000` 背景与文字色。

---

## 3. JS 沙盒作用域与 `asset://<key>` 资产协议

编译器会自动将 `custom_stages.<stage_id>.js` 包装在局部注册函数中，并预先向作用域注入以下变量（**推荐直接编写函数体语句**；编译器亦自动兼容 `function(ctx) { ... }` 写法）：

| 已注入变量 | 类型 | 说明 |
| :--- | :--- | :--- |
| `root` | `HTMLElement` | 当前互动舞台的根容器，所有查询与事件监听均挂在 `root` 下。 |
| `assets` | `Record<string, { uri, srcdoc, alt, title, kind }>` | 已解析的资产字典，动态读取图片地址使用 `assets["key"].uri`。 |
| `getColorMode` | `() => "light" \| "dark"` | 获取当前亮暗外观模式。 |
| `onColorModeChange` | `(cb: (mode) => void) => () => void` | 监听亮暗模式切换，返回取消订阅函数。 |
| `ctx` | `object` | 包含上述四个属性的完整上下文对象。 |

在 `html`、`css` 或 `js` 字符串中引用已注册的 `assets` 时，可统一书写 `asset://<key>`（例如 `<img src="asset://app-icon" alt="" />`），编译器会在单文件模式下自动替换为 Base64 Data URI，在站点模式下重写为相对路径。

---

## 4. 三大通用微缩舞台代码母版

### 母版一：微缩设备 / 窗口交互舱（适用于微信小程序、App、小软件、小工具）

演示居中 **9:19 圆角小程序视口** + 底部 Tab 切换（桌面小软件只需将 `.mp-phone` 改为宽屏 `.app-win` 窗口即可）：

```json
"miniapp-preview": {
  "fallback_note": "启用 JavaScript 后可点击底部导航体验小程序页面流转。",
  "html": "<div class=\"mp-stage\"><div class=\"mp-side\"><div class=\"mp-kicker\">扫码即用 · 零注册</div><h4 class=\"mp-head\" data-role=\"scene-title\">三秒发起群聚餐 AA 账单</h4><p class=\"mp-desc\" data-role=\"scene-desc\">自动按参与菜品拆分应付金额，一键生成群聊小程序卡片。</p><div class=\"mp-tips\"><button type=\"button\" class=\"mp-chip is-active\" data-tab=\"split\">拼单算账</button><button type=\"button\" class=\"mp-chip\" data-tab=\"ledger\">月度账本</button><button type=\"button\" class=\"mp-chip\" data-tab=\"share\">群卡片预览</button></div></div><div class=\"mp-phone-wrap\"><div class=\"mp-phone\"><div class=\"mp-statusbar\"><span>09:41</span><span class=\"mp-capsule\">••• ◯</span></div><div class=\"mp-navbar\" data-role=\"nav-title\">轻账本 · 聚餐分账</div><div class=\"mp-screen\" data-role=\"screen\"><div class=\"mp-card\"><strong>周五火锅局 (4人)</strong><span>总额 ¥368.00 · 人均 ¥92.00</span></div><div class=\"mp-card\"><span>小陈（不含酒水）</span><strong>¥78.00</strong></div><div class=\"mp-card\"><span>其余 3 人各付</span><strong>¥96.67</strong></div></div><div class=\"mp-tabbar\"><button type=\"button\" class=\"mp-tab is-active\" data-tab=\"split\">算账</button><button type=\"button\" class=\"mp-tab\" data-tab=\"ledger\">账本</button><button type=\"button\" class=\"mp-tab\" data-tab=\"share\">分享</button></div></div></div></div>",
  "css": ".mp-stage{display:grid;grid-template-columns:1.1fr minmax(240px,300px);gap:24px;align-items:center;padding:20px;background:var(--ps-surface);border:1px solid var(--ps-border);border-radius:var(--ps-radius-md)}.mp-side{display:flex;flex-direction:column;gap:10px}.mp-kicker{font-size:12px;font-family:var(--ps-font-mono);color:var(--ps-accent);font-weight:600}.mp-head{margin:0;font-size:18px;color:var(--ps-text)}.mp-desc{margin:0;font-size:13.5px;line-height:1.6;color:var(--ps-text-secondary)}.mp-tips{display:flex;flex-wrap:wrap;gap:8px;margin-top:6px}.mp-chip{padding:6px 12px;border-radius:var(--ps-radius-sm);border:1px solid var(--ps-border);background:var(--ps-surface-elevated);color:var(--ps-text-secondary);font-size:12px;cursor:pointer}.mp-chip.is-active{background:var(--ps-accent);color:var(--ps-accent-contrast);border-color:var(--ps-accent)}.mp-phone-wrap{display:flex;justify-content:center}.mp-phone{width:256px;border-radius:28px;padding:12px;background:var(--ps-bg-subtle);border:2px solid var(--ps-border-strong);box-shadow:var(--ps-shadow-md);display:flex;flex-direction:column;gap:8px}.mp-statusbar{display:flex;justify-content:space-between;align-items:center;font-size:11px;font-family:var(--ps-font-mono);color:var(--ps-text-muted);padding:0 6px}.mp-capsule{padding:1px 7px;border-radius:99px;border:1px solid var(--ps-border);font-size:10px}.mp-navbar{text-align:center;font-size:13px;font-weight:700;color:var(--ps-text);padding-bottom:6px;border-bottom:1px solid var(--ps-border)}.mp-screen{min-height:190px;display:flex;flex-direction:column;gap:8px;padding:6px 2px}.mp-card{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:10px;border-radius:var(--ps-radius-sm);background:var(--ps-surface-elevated);border:1px solid var(--ps-border);font-size:12px;color:var(--ps-text)}.mp-card span{color:var(--ps-text-secondary)}.mp-tabbar{display:grid;grid-template-columns:repeat(3,1fr);gap:4px;padding-top:6px;border-top:1px solid var(--ps-border)}.mp-tab{padding:6px 0;border:none;border-radius:var(--ps-radius-sm);background:transparent;color:var(--ps-text-muted);font-size:12px;font-weight:600;cursor:pointer}.mp-tab.is-active{color:var(--ps-accent);background:var(--ps-accent-soft)}@media (max-width:720px){.mp-stage{grid-template-columns:1fr}}",
  "js": "const views={split:{nav:'轻账本 · 聚餐分账',title:'三秒发起群聚餐 AA 账单',desc:'自动按参与菜品拆分应付金额，一键生成群聊小程序卡片。',rows:[['周五火锅局 (4人)','¥368.00'],['小陈（不含酒水）','¥78.00'],['其余 3 人各付','¥96.67']]},ledger:{nav:'轻账本 · 月度统计',title:'本地离线优先，打开即看收支',desc:'优先读写本地缓存并静默云同步，弱网地铁环境依然秒开。',rows:[['本月餐饮分摊','¥642.00'],['待好友结算 (2笔)','¥193.34'],['已结清归档','14 笔']]},share:{nav:'轻账本 · 转发预览',title:'微信群内点开卡片直接认领',desc:'好友无需下载额外 App，点开群消息即可核对明细并标记已付。',rows:[['群卡片标题','周五火锅 AA 账单'],['已认领成员','3 / 4 人'],['状态更新','实时同步提醒']]}};const screenEl=root.querySelector('[data-role=\"screen\"]');const navEl=root.querySelector('[data-role=\"nav-title\"]');const titleEl=root.querySelector('[data-role=\"scene-title\"]');const descEl=root.querySelector('[data-role=\"scene-desc\"]');function renderTab(key){const v=views[key]||views.split;navEl.textContent=v.nav;titleEl.textContent=v.title;descEl.textContent=v.desc;screenEl.innerHTML=v.rows.map((r)=>'<div class=\"mp-card\"><span>'+r[0]+'</span><strong>'+r[1]+'</strong></div>').join('');root.querySelectorAll('[data-tab]').forEach((btn)=>{btn.classList.toggle('is-active',btn.getAttribute('data-tab')===key);});}root.addEventListener('click',(e)=>{const btn=e.target.closest('[data-tab]');if(btn)renderTab(btn.getAttribute('data-tab'));});"
}
```

### 母版二：多模式意图 ➔ 产物联动舱（适用于 Agent Skill、MCP 工具、AI 插件与工作流）

让访客点击切换真实用户指令（完整覆盖该 Skill/工具支持的**全部核心工作模式**），直观展示「用户自然语言输入 ➔ 后台自动保障动作 ➔ 交付产物界面的实时响应」：

```json
"skill-mode-stage": {
  "fallback_note": "启用 JavaScript 后可切换不同触发意图，查看从提问到产物交付的闭环。",
  "html": "<div class=\"sk-stage\"><div class=\"sk-modes\" role=\"tablist\"><button type=\"button\" class=\"sk-tab is-active\" data-mode=\"draft\">模式 1 · 自然语言生成方案</button><button type=\"button\" class=\"sk-tab\" data-mode=\"refine\">模式 2 · 产物批注交互迭代</button><button type=\"button\" class=\"sk-tab\" data-mode=\"verify\">模式 3 · 跨版本对比校验</button></div><div class=\"sk-body\"><div class=\"sk-col\"><div class=\"sk-label\">1. 用户真实输入（Human Surface）</div><div class=\"sk-prompt\" data-role=\"prompt\"></div><div class=\"sk-label\">2. 后台自动执行的保障机制</div><ul class=\"sk-checks\" data-role=\"checks\"></ul></div><div class=\"sk-col sk-artifact\"><div class=\"sk-art-bar\"><span data-role=\"art-title\">交付产物响应视图</span><span class=\"sk-badge\" data-role=\"art-badge\"></span></div><div class=\"sk-art-canvas\" data-role=\"canvas\"></div></div></div></div>",
  "css": ".sk-stage{display:flex;flex-direction:column;gap:14px;padding:18px;background:var(--ps-surface);border:1px solid var(--ps-border);border-radius:var(--ps-radius-md)}.sk-modes{display:flex;flex-wrap:wrap;gap:8px}.sk-tab{padding:7px 13px;border-radius:var(--ps-radius-sm);border:1px solid var(--ps-border);background:var(--ps-surface-elevated);color:var(--ps-text-secondary);font-size:12.5px;font-weight:600;cursor:pointer;transition:all .2s var(--ps-ease-out)}.sk-tab.is-active{background:var(--ps-accent);color:var(--ps-accent-contrast);border-color:var(--ps-accent)}.sk-body{display:grid;grid-template-columns:1fr 1.15fr;gap:16px}.sk-col{display:flex;flex-direction:column;gap:10px;padding:14px;border-radius:var(--ps-radius-sm);background:var(--ps-bg-subtle);border:1px solid var(--ps-border)}.sk-label{font-size:11px;font-family:var(--ps-font-mono);text-transform:uppercase;color:var(--ps-text-muted);font-weight:700}.sk-prompt{padding:10px 12px;border-radius:var(--ps-radius-sm);background:var(--ps-code-bg);color:var(--ps-code-text);font-size:13px;line-height:1.55;border-left:3px solid var(--ps-accent)}.sk-checks{margin:0;padding-left:18px;display:flex;flex-direction:column;gap:6px;font-size:12.5px;color:var(--ps-text-secondary);line-height:1.5}.sk-art-bar{display:flex;justify-content:space-between;align-items:center;font-size:12.5px;font-weight:700;color:var(--ps-text)}.sk-badge{font-family:var(--ps-font-mono);font-size:11px;padding:2px 8px;border-radius:99px;background:var(--ps-accent-soft);color:var(--ps-accent)}.sk-art-canvas{display:flex;flex-direction:column;gap:8px}.sk-node{padding:10px 12px;border-radius:var(--ps-radius-sm);background:var(--ps-surface-elevated);border:1px solid var(--ps-border);font-size:12.5px;color:var(--ps-text);display:flex;justify-content:space-between;align-items:center}.sk-node small{color:var(--ps-text-secondary);font-family:var(--ps-font-mono)}@media (max-width:760px){.sk-body{grid-template-columns:1fr}}",
  "js": "const modes={draft:{prompt:'“为 orders 表新增租户隔离字段，评估锁表影响并生成零停机迁移手册。”',checks:['扫描现有索引与外键引用，定位潜在大表阻塞点','按分批回填规范生成双写与切换步骤','输出可交互检查单网页，关联真实 SQL 与回滚预案'],title:'零停机迁移看板已生成',badge:'3 阶段 · 零阻塞',nodes:[['阶段 1 · 新增可空列与并发索引','预计耗时 < 200ms'],['阶段 2 · 游标分批回填历史数据','自动限流保护'],['阶段 3 · 切换约束与旧读取清理','含一键回滚脚本']]},refine:{prompt:'[复制自看板批注 #3] 游标回填期间如果老版本服务写入新订单怎么兜底？',checks:['结合看板上下文检索写入入口代码','自动补充触发器双写兜底方案并写回原看板','切回浏览器标签页即可查看更新后的批注结论'],title:'看板侧栏 · 批注已同步更新',badge:'增量写回完成',nodes:[['批注 #3 · 历史回填双写兜底','已补充双写触发器'],['关联合同源码位置','OrderRepo.ts:L84'],['可勾选已确认批注','合并生成修订版 v2']]},verify:{prompt:'“对比 v1 与 v2 两版迁移方案变更了哪些步骤，导出脱敏报告发给 DBA 评审。”',checks:['语义级比对前后两版步骤与风险等级差异','高亮新增的双写触发器与回滚检查项','自动剥离内网连接串与账号信息后导出独立文件'],title:'方案版本差异与脱敏预览',badge:'+1 兜底步骤 · 已脱敏',nodes:[['新增：Before-Insert 同步触发器','+ ADDED'],['调整：单批游标大小 5000 -> 1000','~ MODIFIED'],['连接串与库表凭证已剥离','可安全外发']]}};const promptEl=root.querySelector('[data-role=\"prompt\"]');const checksEl=root.querySelector('[data-role=\"checks\"]');const titleEl=root.querySelector('[data-role=\"art-title\"]');const badgeEl=root.querySelector('[data-role=\"art-badge\"]');const canvasEl=root.querySelector('[data-role=\"canvas\"]');function selectMode(k){const m=modes[k]||modes.draft;promptEl.textContent=m.prompt;checksEl.innerHTML=m.checks.map((c)=>'<li>'+c+'</li>').join('');titleEl.textContent=m.title;badgeEl.textContent=m.badge;canvasEl.innerHTML=m.nodes.map((n)=>'<div class=\"sk-node\"><strong>'+n[0]+'</strong><small>'+n[1]+'</small></div>').join('');root.querySelectorAll('.sk-tab').forEach((b)=>{b.classList.toggle('is-active',b.getAttribute('data-mode')===k);});}root.addEventListener('click',(e)=>{const btn=e.target.closest('[data-mode]');if(btn)selectMode(btn.getAttribute('data-mode'));});selectMode('draft');"
}
```

### 母版三：内部状态与参数实时沙盘（适用于无界面底层引擎、存储与算法库）

通过按钮与滑块驱动状态流转（完整示例可直接参考 `examples/ferrite-kv/showcase-spec.json` 中的 `lsm-sandbox`）。编写时注意直接使用已注入的 `root` 查询局部控件，切勿硬编码固定黑白颜色。
