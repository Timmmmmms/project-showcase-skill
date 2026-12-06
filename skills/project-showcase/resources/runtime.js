/**
 * Project Showcase 交互运行时（零外部依赖 / ES2020+）
 * 负责整站数据驱动渲染、十大标准叙事积木交互状态机、
 * 亮暗主题同步、滚动导航高亮以及定制舞台安全沙盒挂载。
 */
(function () {
  "use strict";

  // =========================================================================
  // 1. 内部状态与定制舞台注册表
  // =========================================================================

  /** 定制舞台初始化函数注册表：Map<stageId, (ctx) => void> */
  const stageRegistry = new Map();

  /** 亮暗模式变更订阅集合：Set<(mode: "dark" | "light") => void> */
  const modeListeners = new Set();

  /** 当前生效的颜色模式 */
  let currentColorMode = "dark";

  /** Toast 隐藏定时器句柄 */
  let toastTimer = null;

  /** 本地存储主题偏好的键名 */
  const COLOR_MODE_STORAGE_KEY = "ps-color-mode";

  // =========================================================================
  // 2. 内置轻量语义 SVG 图标库（20+ 线性图标）
  // =========================================================================

  const ICON_PATHS = {
    sparkles:
      '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3z"/><path d="M5 3v4M3 5h4M19 17v4M17 19h4"/>',
    zap: '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>',
    shield:
      '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="M9 12l2 2 4-4"/>',
    layers:
      '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>',
    terminal:
      '<polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/>',
    code: '<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>',
    cpu: '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><line x1="9" y1="1" x2="9" y2="4"/><line x1="15" y1="1" x2="15" y2="4"/><line x1="9" y1="20" x2="9" y2="23"/><line x1="15" y1="20" x2="15" y2="23"/><line x1="20" y1="9" x2="23" y2="9"/><line x1="20" y1="14" x2="23" y2="14"/><line x1="1" y1="9" x2="4" y2="9"/><line x1="1" y1="14" x2="4" y2="14"/>',
    "git-branch":
      '<line x1="6" y1="3" x2="6" y2="15"/><circle cx="18" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M18 9a9 9 0 0 1-9 9"/>',
    check: '<polyline points="20 6 9 17 4 12"/>',
    copy: '<rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
    sun: '<circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/>',
    moon: '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>',
    play: '<polygon points="5 3 19 12 5 21 5 3"/>',
    pause: '<rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/>',
    "rotate-ccw":
      '<polyline points="1 4 1 10 7 10"/><path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"/>',
    "external-link":
      '<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/>',
    compass:
      '<circle cx="12" cy="12" r="10"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/>',
    box: '<path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/>',
    eye: '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>',
    sliders:
      '<line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/><line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/><line x1="20" y1="21" x2="20" y2="14"/><line x1="20" y1="10" x2="20" y2="3"/><line x1="1" y1="14" x2="7" y2="14"/><line x1="9" y1="8" x2="15" y2="8"/><line x1="17" y1="16" x2="23" y2="16"/>',
  };

  /**
   * 按图标名称生成内联线性 SVG 字符串（未命中时回退至 sparkles）
   * @param {string} name 图标名称
   * @param {string} [className] 附加 CSS 类名
   * @returns {string}
   */
  function renderIcon(name, className) {
    const key = typeof name === "string" && ICON_PATHS[name] ? name : "sparkles";
    const cls = className ? ` class="${escapeAttr(className)}"` : "";
    return `<svg${cls} viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON_PATHS[key]}</svg>`;
  }

  // =========================================================================
  // 3. 安全转义与通用工具函数
  // =========================================================================

  /**
   * HTML 文本内容严格转义，防止尖括号与实体破坏 DOM 结构
   * @param {*} value 任意输入值
   * @returns {string}
   */
  function escapeHtml(value) {
    if (value === null || value === undefined) return "";
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  /**
   * HTML 属性值严格转义
   * @param {*} value 任意输入值
   * @returns {string}
   */
  function escapeAttr(value) {
    return escapeHtml(value).replace(/`/g, "&#96;");
  }

  /**
   * 对 URL 做基础安全过滤，阻止 javascript: 等危险协议
   * @param {string} url 原始 URL
   * @returns {string}
   */
  function sanitizeUrl(url) {
    if (typeof url !== "string") return "#";
    const trimmed = url.trim();
    if (!trimmed) return "#";
    if (/^(javascript|vbscript):/i.test(trimmed)) return "#";
    return trimmed;
  }

  /**
   * 判断链接是否为外部链接
   * @param {string} url 链接地址
   * @returns {boolean}
   */
  function isExternalUrl(url) {
    return typeof url === "string" && /^https?:\/\//i.test(url.trim());
  }

  /**
   * 将数值限制在指定区间内
   * @param {number} num 原始值
   * @param {number} min 最小值
   * @param {number} max 最大值
   * @returns {number}
   */
  function clamp(num, min, max) {
    const n = Number(num);
    if (!Number.isFinite(n)) return min;
    return Math.min(max, Math.max(min, n));
  }

  /**
   * 从资产字典中安全读取指定资源
   * @param {Record<string, any>} assetsMap 标准化资产字典
   * @param {string} key 资产键名
   * @returns {{ uri: string, srcdoc: string, alt: string, title: string, kind: string }}
   */
  function resolveAsset(assetsMap, key) {
    if (!assetsMap || !key || !Object.prototype.hasOwnProperty.call(assetsMap, key)) {
      return { uri: "", srcdoc: "", alt: "", title: "", kind: "" };
    }
    return assetsMap[key];
  }

  /**
   * 构建供定制舞台及内部组件使用的标准化资产字典
   * @param {Record<string, any>} rawAssets spec.assets 原始对象
   * @returns {Record<string, { uri: string, srcdoc: string, alt: string, title: string, kind: string }>}
   */
  function buildAssetsMap(rawAssets) {
    const result = {};
    if (!rawAssets || typeof rawAssets !== "object") return result;
    for (const [key, item] of Object.entries(rawAssets)) {
      if (!item || typeof item !== "object") continue;
      result[key] = {
        uri: typeof item.resolved_uri === "string" ? item.resolved_uri : "",
        srcdoc: typeof item.resolved_srcdoc === "string" ? item.resolved_srcdoc : "",
        alt: typeof item.alt === "string" ? item.alt : "",
        title: typeof item.title === "string" ? item.title : "",
        kind: typeof item.kind === "string" ? item.kind : "",
      };
    }
    return result;
  }

  /**
   * 弹出全局 Toast 提示
   * @param {string} message 提示文本
   */
  function showToast(message) {
    const toastEl = document.getElementById("ps-toast");
    if (!toastEl) return;
    toastEl.textContent = String(message || "");
    toastEl.hidden = false;
    toastEl.classList.add("is-visible");
    if (toastTimer) {
      window.clearTimeout(toastTimer);
    }
    toastTimer = window.setTimeout(() => {
      toastEl.classList.remove("is-visible");
      toastEl.hidden = true;
      toastTimer = null;
    }, 2200);
  }

  /**
   * 将文本复制到剪贴板（兼容现代 Clipboard API 与 file:// 离线降级方案）
   * @param {string} text 待复制文本
   * @returns {Promise<boolean>}
   */
  async function copyText(text) {
    const content = String(text ?? "");
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      try {
        await navigator.clipboard.writeText(content);
        return true;
      } catch (_err) {
        // file:// 或权限受限时降级到 execCommand
      }
    }
    try {
      const textarea = document.createElement("textarea");
      textarea.value = content;
      textarea.setAttribute("readonly", "readonly");
      textarea.style.position = "fixed";
      textarea.style.top = "-9999px";
      textarea.style.left = "-9999px";
      textarea.style.opacity = "0";
      document.body.appendChild(textarea);
      textarea.focus();
      textarea.select();
      const ok = document.execCommand("copy");
      document.body.removeChild(textarea);
      return Boolean(ok);
    } catch (_err) {
      return false;
    }
  }

  /**
   * 执行复制并更新按钮反馈状态与 Toast
   * @param {HTMLElement | null} btnEl 触发按钮元素
   * @param {string} text 待复制文本
   */
  async function handleCopyAction(btnEl, text) {
    const ok = await copyText(text);
    if (!ok) {
      showToast("复制失败，请手动选中复制");
      return;
    }
    showToast("已复制到剪贴板");
    if (btnEl) {
      btnEl.classList.add("is-copied");
      const labelEl = btnEl.querySelector("[data-copy-label]");
      const prevLabel = labelEl ? labelEl.textContent : null;
      if (labelEl) labelEl.textContent = "已复制";
      window.setTimeout(() => {
        btnEl.classList.remove("is-copied");
        if (labelEl && prevLabel !== null) {
          labelEl.textContent = prevLabel;
        }
      }, 1800);
    }
  }

  /**
   * 生成优雅降级错误提示块 HTML
   * @param {string} note 说明文字
   * @returns {string}
   */
  function renderFallbackHtml(note) {
    return `<div class="ps-stage-fallback" role="status">${renderIcon("shield")}<span>${escapeHtml(
      note || "该模块暂时无法渲染，请查看控制台获取详情。"
    )}</span></div>`;
  }

  // =========================================================================
  // 4. 亮暗模式控制器
  // =========================================================================

  /**
   * 安全读取 localStorage 中的主题偏好
   * @returns {"dark" | "light" | null}
   */
  function readStoredColorMode() {
    try {
      const val = window.localStorage.getItem(COLOR_MODE_STORAGE_KEY);
      if (val === "dark" || val === "light") return val;
    } catch (_err) {
      // 隐私模式或 file:// 下忽略存储错误
    }
    return null;
  }

  /**
   * 安全写入 localStorage 中的主题偏好
   * @param {"dark" | "light"} mode 主题模式
   */
  function writeStoredColorMode(mode) {
    try {
      window.localStorage.setItem(COLOR_MODE_STORAGE_KEY, mode);
    } catch (_err) {
      // 忽略存储限制
    }
  }

  /**
   * 获取当前颜色模式
   * @returns {"dark" | "light"}
   */
  function getColorMode() {
    return currentColorMode;
  }

  /**
   * 订阅颜色模式变化，返回取消订阅函数
   * @param {(mode: "dark" | "light") => void} callback 回调函数
   * @returns {() => void}
   */
  function onColorModeChange(callback) {
    if (typeof callback !== "function") {
      return function noop() {};
    }
    modeListeners.add(callback);
    return function unsubscribe() {
      modeListeners.delete(callback);
    };
  }

  /**
   * 更新主题切换按钮的图标与无障碍状态
   * @param {"dark" | "light"} mode 当前模式
   */
  function syncModeToggleButton(mode) {
    const toggleBtn = document.getElementById("ps-mode-toggle");
    if (!toggleBtn) return;
    const isDark = mode === "dark";
    toggleBtn.setAttribute("aria-pressed", String(isDark));
    toggleBtn.setAttribute("aria-label", isDark ? "切换为亮色模式" : "切换为暗色模式");
    toggleBtn.setAttribute("title", isDark ? "切换为亮色模式" : "切换为暗色模式");
    toggleBtn.innerHTML = renderIcon(isDark ? "sun" : "moon");
  }

  /**
   * 应用颜色模式并广播给所有订阅者
   * @param {"dark" | "light"} mode 目标模式
   * @param {boolean} persist 是否持久化到 localStorage
   * @param {boolean} notify 是否触发订阅回调
   */
  function applyColorMode(mode, persist, notify) {
    const normalized = mode === "light" ? "light" : "dark";
    currentColorMode = normalized;
    document.documentElement.dataset.psMode = normalized;
    syncModeToggleButton(normalized);
    if (persist) {
      writeStoredColorMode(normalized);
    }
    if (notify) {
      for (const listener of modeListeners) {
        try {
          listener(normalized);
        } catch (err) {
          console.error("[project-showcase] onColorModeChange 回调执行失败:", err);
        }
      }
    }
  }

  /**
   * 初始化亮暗模式控制器并绑定切换按钮
   * @param {any} spec 整站数据规范
   */
  function initColorModeController(spec) {
    const stored = readStoredColorMode();
    const domMode = document.documentElement.dataset.psMode;
    const metaMode = spec && spec.meta ? spec.meta.default_mode : "";
    const initialMode =
      stored ||
      (domMode === "dark" || domMode === "light" ? domMode : null) ||
      (metaMode === "dark" || metaMode === "light" ? metaMode : null) ||
      "dark";

    applyColorMode(initialMode, false, false);

    const toggleBtn = document.getElementById("ps-mode-toggle");
    if (toggleBtn && !toggleBtn.dataset.psBound) {
      toggleBtn.dataset.psBound = "1";
      toggleBtn.addEventListener("click", () => {
        const nextMode = currentColorMode === "dark" ? "light" : "dark";
        applyColorMode(nextMode, true, true);
      });
    }
  }

  // =========================================================================
  // 5. 通用积木片段渲染器（章节头、代码面板、窗口框）
  // =========================================================================

  /**
   * 渲染标准章节头部（眉标、主标题、副标题）
   * @param {any} sec 章节对象
   * @returns {string}
   */
  function renderSectionHeader(sec) {
    const eyebrow = sec.eyebrow || sec.kicker || "";
    const title = sec.title || "";
    const subtitle = sec.subtitle || sec.description || sec.lead || "";
    if (!eyebrow && !title && !subtitle) return "";
    return `<header class="ps-sec-header">
      ${eyebrow ? `<div class="ps-eyebrow">${escapeHtml(eyebrow)}</div>` : ""}
      ${title ? `<h2 class="ps-sec-title">${escapeHtml(title)}</h2>` : ""}
      ${subtitle ? `<p class="ps-sec-subtitle">${escapeHtml(subtitle)}</p>` : ""}
    </header>`;
  }

  /**
   * 渲染带行号、高亮行与复制按钮的代码面板
   * @param {{ code?: string, lang?: string, language?: string, filename?: string, title?: string, highlight_lines?: number[] }} cfg 代码配置
   * @returns {string}
   */
  function renderCodePanel(cfg) {
    const rawCode = typeof cfg.code === "string" ? cfg.code : "";
    const title = cfg.filename || cfg.title || cfg.lang || cfg.language || "code";
    const highlightSet = new Set(
      Array.isArray(cfg.highlight_lines)
        ? cfg.highlight_lines.map((n) => Number(n)).filter((n) => Number.isFinite(n))
        : []
    );
    const lines = rawCode.split(/\r?\n/);
    const linesHtml = lines
      .map((line, idx) => {
        const lineNo = idx + 1;
        const hlCls = highlightSet.has(lineNo) ? " is-highlighted" : "";
        return `<div class="ps-code-line${hlCls}"><span class="ps-line-num">${lineNo}</span><span class="ps-line-text">${
          escapeHtml(line) || " "
        }</span></div>`;
      })
      .join("");

    return `<div class="ps-code-panel">
      <div class="ps-code-header">
        <span class="ps-code-title">${escapeHtml(title)}</span>
        <button type="button" class="ps-copy-btn" data-copy-text="${escapeAttr(
          rawCode
        )}" aria-label="复制代码">
          ${renderIcon("copy")}
          <span data-copy-label>复制</span>
        </button>
      </div>
      <pre class="ps-code-pre"><code>${linesHtml}</code></pre>
    </div>`;
  }

  /**
   * 渲染带窗口装饰框的图片预览
   * @param {string} assetKey 资产键名
   * @param {Record<string, any>} assetsMap 资产字典
   * @param {string} [fallbackAlt] 备用替代文本
   * @returns {string}
   */
  function renderWindowImage(assetKey, assetsMap, fallbackAlt) {
    const asset = resolveAsset(assetsMap, assetKey);
    if (!asset.uri) {
      return renderFallbackHtml("未找到对应的图片资源：" + (assetKey || "未知"));
    }
    const alt = asset.alt || fallbackAlt || asset.title || "";
    return `<div class="ps-window-frame">
      <div class="ps-window-dots" aria-hidden="true"><span></span><span></span><span></span></div>
      <img src="${escapeAttr(sanitizeUrl(asset.uri))}" alt="${escapeAttr(alt)}" loading="lazy" />
    </div>`;
  }

  /**
   * 渲染操作按钮（支持复制文本或普通/外部跳转链接）
   * @param {any} act 按钮对象
   * @returns {string}
   */
  function renderActionButton(act) {
    if (!act || typeof act !== "object") return "";
    const variant =
      act.variant === "primary" || act.variant === "ghost" ? act.variant : "secondary";
    const cls = `ps-btn ps-btn-${variant}`;
    const label = escapeHtml(act.label || act.text || "了解更多");

    if (typeof act.copy_text === "string" && act.copy_text.length > 0) {
      return `<button type="button" class="${cls}" data-copy-text="${escapeAttr(
        act.copy_text
      )}">${renderIcon("copy")}<span data-copy-label>${label}</span></button>`;
    }

    const href = sanitizeUrl(act.href || "#");
    const external = act.external === true || isExternalUrl(href);
    const targetAttr = external ? ' target="_blank" rel="noopener noreferrer"' : "";
    const trailingIcon = external ? renderIcon("external-link") : "";
    return `<a class="${cls}" href="${escapeAttr(href)}"${targetAttr}><span>${label}</span>${trailingIcon}</a>`;
  }

  // =========================================================================
  // 6. 十大标准叙事积木渲染器
  // =========================================================================

  /**
   * 积木 1：hero（首屏叙事）
   */
  function renderHeroSection(sec, assetsMap) {
    const layout = sec.layout === "stacked" ? "stacked" : "split";
    const badges = Array.isArray(sec.badges) ? sec.badges : [];
    const badgesHtml = badges.length
      ? `<div class="ps-hero-badges">${badges
          .map((b) => {
            const text = typeof b === "string" ? b : b && (b.label || b.text || "");
            return text ? `<span class="ps-badge">${escapeHtml(text)}</span>` : "";
          })
          .join("")}</div>`
      : "";

    // 处理标题与高亮片段（先切分再分别转义，严防破坏 DOM）
    const headline = String(sec.headline || sec.title || "");
    const highlight = typeof sec.highlight_text === "string" ? sec.highlight_text : "";
    let titleInnerHtml = escapeHtml(headline);
    if (highlight) {
      const idx = headline.indexOf(highlight);
      if (idx !== -1) {
        const before = headline.slice(0, idx);
        const after = headline.slice(idx + highlight.length);
        titleInnerHtml = `${escapeHtml(before)}<span class="ps-hero-highlight">${escapeHtml(
          highlight
        )}</span>${escapeHtml(after)}`;
      } else {
        titleInnerHtml = `${escapeHtml(headline)}${
          headline ? " " : ""
        }<span class="ps-hero-highlight">${escapeHtml(highlight)}</span>`;
      }
    }

    const subheadline = sec.subheadline || sec.subtitle || "";
    const actions = Array.isArray(sec.actions) ? sec.actions : [];
    const actionsHtml = actions.length
      ? `<div class="ps-hero-actions">${actions.map(renderActionButton).join("")}</div>`
      : "";

    // 渲染视觉舞台区
    const visual = sec.visual && typeof sec.visual === "object" ? sec.visual : null;
    let visualBodyHtml = "";
    if (visual) {
      if (visual.kind === "custom-stage" && visual.stage_id) {
        visualBodyHtml = `<div class="ps-custom-stage" data-stage-id="${escapeAttr(
          visual.stage_id
        )}"></div>`;
      } else if (visual.kind === "image") {
        visualBodyHtml = renderWindowImage(visual.asset_key, assetsMap, visual.caption || headline);
      } else if (visual.kind === "code") {
        visualBodyHtml = renderCodePanel(visual);
      }
    }

    const visualHtml = visualBodyHtml
      ? `<div class="ps-hero-visual">
          ${visualBodyHtml}
          ${
            visual && visual.caption
              ? `<p class="ps-hero-caption">${escapeHtml(visual.caption)}</p>`
              : ""
          }
        </div>`
      : "";

    return `<div class="ps-hero-grid ps-hero-grid--${layout}">
      <div class="ps-hero-copy">
        ${badgesHtml}
        <h1 class="ps-hero-title">${titleInnerHtml}</h1>
        ${
          subheadline
            ? `<p class="ps-hero-subheadline">${escapeHtml(subheadline)}</p>`
            : ""
        }
        ${actionsHtml}
      </div>
      ${visualHtml}
    </div>`;
  }

  /**
   * 渲染对比面板内部内容（支持代码块、图片或要点列表）
   */
  function renderCompareSideContent(side, assetsMap) {
    if (!side || typeof side !== "object") return "";
    const parts = [];
    if (side.title) {
      parts.push(`<h3 class="ps-versus-title">${escapeHtml(side.title)}</h3>`);
    }
    if (side.summary) {
      parts.push(`<p class="ps-compare-summary">${escapeHtml(side.summary)}</p>`);
    }
    if (typeof side.code === "string" && side.code.length > 0) {
      parts.push(
        renderCodePanel({
          code: side.code,
          filename: side.filename || side.lang || side.label || "code",
          highlight_lines: side.highlight_lines,
        })
      );
    }
    if (side.asset_key) {
      const asset = resolveAsset(assetsMap, side.asset_key);
      if (asset.uri) {
        parts.push(
          `<img class="ps-compare-img" src="${escapeAttr(sanitizeUrl(asset.uri))}" alt="${escapeAttr(
            asset.alt || side.label || ""
          )}" loading="lazy" />`
        );
      }
    }
    if (Array.isArray(side.points) && side.points.length > 0) {
      parts.push(
        `<ul class="ps-versus-list">${side.points
          .map((pt) => `<li>${escapeHtml(typeof pt === "string" ? pt : pt.text || "")}</li>`)
          .join("")}</ul>`
      );
    }
    return parts.join("");
  }

  /**
   * 积木 2：pain-contrast（痛点对比：滑块对比 / 左右对照卡）
   */
  function renderPainContrastSection(sec, assetsMap) {
    const headerHtml = renderSectionHeader(sec);
    const before = sec.before || {};
    const after = sec.after || {};

    if (sec.variant === "slider") {
      return `${headerHtml}
      <div class="ps-compare-slider" style="--split-pos: 50%;" data-split-pos="50">
        <div class="ps-compare-pane ps-compare-before">
          <span class="ps-compare-tag">${escapeHtml(before.label || "Before")}</span>
          <div class="ps-compare-content">${renderCompareSideContent(before, assetsMap)}</div>
        </div>
        <div class="ps-compare-pane ps-compare-after">
          <span class="ps-compare-tag">${escapeHtml(after.label || "After")}</span>
          <div class="ps-compare-content">${renderCompareSideContent(after, assetsMap)}</div>
        </div>
        <div class="ps-compare-handle" role="slider" tabindex="0" aria-label="拖动或按左右方向键调节对比位置" aria-valuemin="5" aria-valuemax="95" aria-valuenow="50">
          <div class="ps-compare-knob" aria-hidden="true">${renderIcon("sliders")}</div>
        </div>
      </div>`;
    }

    // 默认 versus 左右对照卡片模式
    return `${headerHtml}
    <div class="ps-versus-grid">
      <article class="ps-versus-card is-before">
        <span class="ps-versus-badge">${escapeHtml(before.badge || before.label || "痛点现状")}</span>
        ${before.title ? `<h3 class="ps-versus-title">${escapeHtml(before.title)}</h3>` : ""}
        ${
          typeof before.code === "string" && before.code.length > 0
            ? renderCodePanel({ code: before.code, filename: before.filename || before.lang || "before" })
            : ""
        }
        ${
          Array.isArray(before.points) && before.points.length
            ? `<ul class="ps-versus-list">${before.points
                .map((p) => `<li>${escapeHtml(typeof p === "string" ? p : p.text || "")}</li>`)
                .join("")}</ul>`
            : ""
        }
      </article>
      <article class="ps-versus-card is-after">
        <span class="ps-versus-badge">${escapeHtml(after.badge || after.label || "革新方案")}</span>
        ${after.title ? `<h3 class="ps-versus-title">${escapeHtml(after.title)}</h3>` : ""}
        ${
          typeof after.code === "string" && after.code.length > 0
            ? renderCodePanel({ code: after.code, filename: after.filename || after.lang || "after" })
            : ""
        }
        ${
          Array.isArray(after.points) && after.points.length
            ? `<ul class="ps-versus-list">${after.points
                .map((p) => `<li>${escapeHtml(typeof p === "string" ? p : p.text || "")}</li>`)
                .join("")}</ul>`
            : ""
        }
      </article>
    </div>`;
  }

  /**
   * 积木 3：live-stage（多标签实时交互舞台）
   */
  function renderLiveStageSection(sec, assetsMap) {
    const headerHtml = renderSectionHeader(sec);
    const tabs = Array.isArray(sec.tabs) ? sec.tabs : [];
    if (tabs.length === 0) {
      return `${headerHtml}${renderFallbackHtml("未配置可展示的舞台标签页")}`;
    }

    const tabsHtml = tabs
      .map((tab, idx) => {
        const activeCls = idx === 0 ? " is-active" : "";
        return `<button type="button" class="ps-stage-tab${activeCls}" role="tab" aria-selected="${
          idx === 0 ? "true" : "false"
        }" data-tab-index="${idx}" data-tab-caption="${escapeAttr(
          tab.caption || tab.description || ""
        )}">${escapeHtml(tab.label || tab.title || `视图 ${idx + 1}`)}</button>`;
      })
      .join("");

    const panelsHtml = tabs
      .map((tab, idx) => {
        const activeCls = idx === 0 ? " is-active" : "";
        let inner = "";
        if (tab.kind === "custom-stage" && tab.stage_id) {
          inner = `<div class="ps-custom-stage" data-stage-id="${escapeAttr(tab.stage_id)}"></div>`;
        } else if (tab.kind === "html-demo") {
          const asset = resolveAsset(assetsMap, tab.asset_key);
          const frameTitle = escapeAttr(tab.label || asset.title || "实时演示");
          if (asset.srcdoc) {
            inner = `<iframe class="ps-demo-iframe" sandbox="allow-scripts allow-downloads" title="${frameTitle}" srcdoc="${escapeAttr(
              asset.srcdoc
            )}"></iframe>`;
          } else if (asset.uri) {
            inner = `<iframe class="ps-demo-iframe" loading="lazy" title="${frameTitle}" src="${escapeAttr(
              sanitizeUrl(asset.uri)
            )}"></iframe>`;
          } else {
            inner = renderFallbackHtml("未找到可加载的 HTML 演示资源");
          }
        } else if (tab.kind === "image") {
          const asset = resolveAsset(assetsMap, tab.asset_key);
          if (asset.uri) {
            inner = `<img class="ps-stage-image" src="${escapeAttr(
              sanitizeUrl(asset.uri)
            )}" alt="${escapeAttr(asset.alt || tab.label || "")}" loading="lazy" />`;
          } else {
            inner = renderFallbackHtml("未找到对应的舞台图片资源");
          }
        } else if (tab.kind === "code") {
          inner = renderCodePanel(tab);
        } else {
          inner = renderFallbackHtml("不支持的舞台内容类型：" + (tab.kind || "未知"));
        }

        return `<div class="ps-stage-panel${activeCls}" role="tabpanel" data-tab-index="${idx}">${inner}</div>`;
      })
      .join("");

    const firstCaption = tabs[0].caption || tabs[0].description || "";

    return `${headerHtml}
    <div class="ps-stage-shell">
      <div class="ps-stage-toolbar">
        <div class="ps-window-dots" aria-hidden="true"><span></span><span></span><span></span></div>
        <div class="ps-stage-tabs" role="tablist">${tabsHtml}</div>
        <div class="ps-stage-caption">${escapeHtml(firstCaption)}</div>
      </div>
      <div class="ps-stage-viewport">${panelsHtml}</div>
    </div>`;
  }

  /**
   * 积木 4：scrolly-walkthrough（滚屏联动导览）
   */
  function renderScrollyWalkthroughSection(sec, assetsMap) {
    const headerHtml = renderSectionHeader(sec);
    const steps = Array.isArray(sec.steps) ? sec.steps : [];
    if (steps.length === 0) {
      return `${headerHtml}${renderFallbackHtml("未配置导览步骤")}`;
    }

    const stepsHtml = steps
      .map((step, idx) => {
        const activeCls = idx === 0 ? " is-active" : "";
        const numLabel = step.index || String(idx + 1).padStart(2, "0");
        return `<article class="ps-step-card${activeCls}" tabindex="0" data-step-index="${idx}">
          <div class="ps-step-index">${escapeHtml(numLabel)}</div>
          <h3 class="ps-step-title">${escapeHtml(step.title || "")}</h3>
          <p class="ps-step-body">${escapeHtml(step.body || step.description || "")}</p>
        </article>`;
      })
      .join("");

    const panesHtml = steps
      .map((step, idx) => {
        const activeCls = idx === 0 ? " is-active" : "";
        const pane = step.pane && typeof step.pane === "object" ? step.pane : step;
        let inner = "";
        if (pane.kind === "code") {
          inner = renderCodePanel(pane);
        } else if (pane.kind === "terminal") {
          const lines = Array.isArray(pane.lines)
            ? pane.lines
            : typeof pane.code === "string"
            ? pane.code.split(/\r?\n/).map((text) => ({ kind: "output", text }))
            : [];
          inner = `<div class="ps-term-window">
            <div class="ps-term-bar">
              <div class="ps-window-dots" aria-hidden="true"><span></span><span></span><span></span></div>
              <div class="ps-term-title">${escapeHtml(pane.title || "terminal")}</div>
            </div>
            <div class="ps-term-body">${lines
              .map((ln) => {
                const kind = typeof ln === "object" && ln.kind ? ln.kind : "output";
                const text = typeof ln === "string" ? ln : ln.text || "";
                const safeKind = ["prompt", "output", "success", "warn", "agent"].includes(kind)
                  ? kind
                  : "output";
                return `<div class="ps-term-line is-${safeKind}">${escapeHtml(text)}</div>`;
              })
              .join("")}</div>
          </div>`;
        } else if (pane.kind === "image") {
          const imgHtml = renderWindowImage(pane.asset_key, assetsMap, step.title);
          const capHtml = pane.caption
            ? `<p class="ps-hero-caption">${escapeHtml(pane.caption)}</p>`
            : "";
          inner = imgHtml + capHtml;
        } else if (pane.kind === "custom-stage" && pane.stage_id) {
          inner = `<div class="ps-custom-stage" data-stage-id="${escapeAttr(pane.stage_id)}"></div>`;
        } else {
          inner = renderFallbackHtml("该步骤未提供可展示的右侧视图");
        }
        return `<div class="ps-scrolly-pane${activeCls}" data-step-index="${idx}">${inner}</div>`;
      })
      .join("");

    return `${headerHtml}
    <div class="ps-scrolly-layout">
      <div class="ps-scrolly-steps">${stepsHtml}</div>
      <div class="ps-scrolly-sticky">${panesHtml}</div>
    </div>`;
  }

  /**
   * 积木 5：bento-grid（便当盒能力矩阵）
   */
  function renderBentoGridSection(sec, assetsMap) {
    const headerHtml = renderSectionHeader(sec);
    const cards = Array.isArray(sec.cards)
      ? sec.cards
      : Array.isArray(sec.items)
      ? sec.items
      : [];

    const cardsHtml = cards
      .map((card) => {
        if (!card || typeof card !== "object") return "";
        const span = clamp(card.span || 6, 3, 12);
        const mediaHtml = card.asset_key
          ? (() => {
              const asset = resolveAsset(assetsMap, card.asset_key);
              return asset.uri
                ? `<div class="ps-bento-media"><img src="${escapeAttr(
                    sanitizeUrl(asset.uri)
                  )}" alt="${escapeAttr(asset.alt || card.title || "")}" loading="lazy" /></div>`
                : "";
            })()
          : "";

        let metricHtml = "";
        if (card.metric) {
          const val = typeof card.metric === "object" ? card.metric.value : card.metric;
          const lbl = typeof card.metric === "object" ? card.metric.label : "";
          metricHtml = `<div class="ps-bento-metric">
            <span class="ps-bento-metric-val">${escapeHtml(val)}</span>
            ${lbl ? `<span class="ps-bento-metric-lbl">${escapeHtml(lbl)}</span>` : ""}
          </div>`;
        }

        const chipsHtml =
          Array.isArray(card.chips) && card.chips.length > 0
            ? `<div class="ps-bento-chips">${card.chips
                .map((chip) => `<span class="ps-chip">${escapeHtml(chip)}</span>`)
                .join("")}</div>`
            : "";

        const rawSnippet =
          typeof card.code_snippet === "string" && card.code_snippet.length > 0
            ? card.code_snippet
            : typeof card.code === "string" && card.code.length > 0
            ? card.code
            : "";
        const codeHtml = rawSnippet
          ? `<pre class="ps-bento-code"><code>${escapeHtml(rawSnippet)}</code></pre>`
          : "";
        const badgeTag = card.tag || card.badge || "";

        return `<article class="ps-bento-card ps-span-${span}">
          <div class="ps-bento-head">
            <span class="ps-bento-icon">${renderIcon(card.icon || "sparkles")}</span>
            ${badgeTag ? `<span class="ps-bento-tag">${escapeHtml(badgeTag)}</span>` : ""}
          </div>
          ${card.title ? `<h3 class="ps-bento-title">${escapeHtml(card.title)}</h3>` : ""}
          ${
            card.description || card.desc
              ? `<p class="ps-bento-desc">${escapeHtml(card.description || card.desc)}</p>`
              : ""
          }
          ${metricHtml}
          ${mediaHtml}
          ${codeHtml}
          ${chipsHtml}
        </article>`;
      })
      .join("");

    return `${headerHtml}<div class="ps-bento">${cardsHtml}</div>`;
  }

  /**
   * 积木 6：hotspot-gallery（多视图热点标注画廊）
   */
  function renderHotspotGallerySection(sec, assetsMap) {
    const headerHtml = renderSectionHeader(sec);
    const views = Array.isArray(sec.views) && sec.views.length > 0
      ? sec.views
      : sec.asset_key
      ? [{ label: sec.title || "视图", asset_key: sec.asset_key, hotspots: sec.hotspots || [] }]
      : [];

    if (views.length === 0) {
      return `${headerHtml}${renderFallbackHtml("未配置热点画廊视图")}`;
    }

    const tabsHtml =
      views.length > 1
        ? `<div class="ps-gallery-tabs" role="tablist">${views
            .map(
              (v, idx) =>
                `<button type="button" class="ps-gallery-tab${
                  idx === 0 ? " is-active" : ""
                }" role="tab" aria-selected="${idx === 0 ? "true" : "false"}" data-view-index="${idx}">${escapeHtml(
                  v.label || v.title || `视图 ${idx + 1}`
                )}</button>`
            )
            .join("")}</div>`
        : "";

    const firstView = views[0];
    const firstAsset = resolveAsset(assetsMap, firstView.asset_key);
    const firstHotspots = Array.isArray(firstView.hotspots) ? firstView.hotspots : [];
    const firstPin = firstHotspots[0] || null;

    const pinsHtml = firstHotspots
      .map((hs, idx) => {
        const x = clamp(hs.x, 2, 98);
        const y = clamp(hs.y, 2, 98);
        return `<button type="button" class="ps-hotspot-pin${
          idx === 0 ? " is-active" : ""
        }" style="left:${x}%;top:${y}%;" data-pin-index="${idx}" aria-label="${escapeAttr(
          hs.title || `热点 ${idx + 1}`
        )}">${idx + 1}</button>`;
      })
      .join("");

    return `${headerHtml}
    ${tabsHtml}
    <div class="ps-hotspot-stage">
      <div class="ps-hotspot-canvas">
        ${
          firstAsset.uri
            ? `<img class="ps-hotspot-img" src="${escapeAttr(
                sanitizeUrl(firstAsset.uri)
              )}" alt="${escapeAttr(firstAsset.alt || firstView.label || "")}" loading="lazy" />`
            : renderFallbackHtml("未找到画廊图片资源")
        }
        ${pinsHtml}
      </div>
      <aside class="ps-hotspot-inspector" aria-live="polite">
        <h3 class="ps-hotspot-title">${escapeHtml(
          firstPin ? firstPin.title || "" : "点击图片上的热点查看说明"
        )}</h3>
        <p class="ps-hotspot-detail">${escapeHtml(
          firstPin ? firstPin.detail || firstPin.description || "" : ""
        )}</p>
      </aside>
    </div>`;
  }

  /**
   * 积木 7：terminal-replay（零依赖终端回放播放器）
   */
  function renderTerminalReplaySection(sec) {
    const headerHtml = renderSectionHeader(sec);
    const termTitle =
      sec.terminal_title || sec.window_title || sec.title_bar || sec.title || "terminal";

    return `${headerHtml}
    <div class="ps-term-window">
      <div class="ps-term-bar">
        <div class="ps-window-dots" aria-hidden="true"><span></span><span></span><span></span></div>
        <div class="ps-term-title">${escapeHtml(termTitle)}</div>
        <div class="ps-term-controls">
          <button type="button" class="ps-term-btn" data-term-action="toggle" aria-label="播放或暂停">
            ${renderIcon("play")}<span>播放</span>
          </button>
          <button type="button" class="ps-term-btn" data-term-action="replay" aria-label="重新播放">
            ${renderIcon("rotate-ccw")}<span>重播</span>
          </button>
          <button type="button" class="ps-term-btn" data-term-action="speed" aria-label="切换播放倍速">
            <span>1x</span>
          </button>
        </div>
      </div>
      <div class="ps-term-body" aria-live="polite"></div>
    </div>`;
  }

  /**
   * 截断超长 SVG 标签文本，防止溢出节点框
   * @param {string} text 原始文本
   * @param {number} maxLen 最大字符数
   * @returns {string}
   */
  function truncateSvgText(text, maxLen) {
    const str = String(text || "");
    if (str.length <= maxLen) return str;
    return str.slice(0, Math.max(1, maxLen - 1)) + "…";
  }

  /**
   * 积木 8：arch-flow（动态分层架构流向图）
   */
  function renderArchFlowSection(sec, sectionIndex) {
    const headerHtml = renderSectionHeader(sec);
    const nodes = Array.isArray(sec.nodes) ? sec.nodes : [];
    const edges = Array.isArray(sec.edges) ? sec.edges : [];
    const notes = Array.isArray(sec.notes) ? [...sec.notes] : [];
    if (typeof sec.callout === "string" && sec.callout.trim()) {
      notes.push(sec.callout.trim());
    }

    if (nodes.length === 0) {
      return `${headerHtml}${renderFallbackHtml("未配置架构图节点")}`;
    }

    // 按 layer 分组并保持声明顺序（数值层优先按升序排列）
    const layerBuckets = new Map();
    for (const node of nodes) {
      if (!node || !node.id) continue;
      const layerKey = node.layer !== undefined && node.layer !== null ? node.layer : 0;
      if (!layerBuckets.has(layerKey)) {
        layerBuckets.set(layerKey, []);
      }
      layerBuckets.get(layerKey).push(node);
    }

    const sortedLayers = Array.from(layerBuckets.keys()).sort((a, b) => {
      const na = Number(a);
      const nb = Number(b);
      if (Number.isFinite(na) && Number.isFinite(nb)) return na - nb;
      return String(a).localeCompare(String(b));
    });

    const nodeW = 192;
    const nodeH = 66;
    const colGap = 92;
    const rowGap = 28;
    const padX = 36;
    const padY = 36;

    const maxRows = Math.max(
      1,
      ...sortedLayers.map((k) => layerBuckets.get(k).length)
    );
    const svgW = Math.max(
      640,
      padX * 2 + sortedLayers.length * nodeW + Math.max(0, sortedLayers.length - 1) * colGap
    );
    const contentH = maxRows * nodeH + Math.max(0, maxRows - 1) * rowGap;
    const svgH = Math.max(240, padY * 2 + contentH);

    // 计算每个节点的中心与边框坐标
    const posMap = new Map();
    sortedLayers.forEach((layerKey, colIdx) => {
      const group = layerBuckets.get(layerKey);
      const groupH = group.length * nodeH + Math.max(0, group.length - 1) * rowGap;
      const startY = padY + (contentH - groupH) / 2;
      const x = padX + colIdx * (nodeW + colGap);

      group.forEach((node, rowIdx) => {
        const y = startY + rowIdx * (nodeH + rowGap);
        posMap.set(node.id, {
          node,
          colIdx,
          x,
          y,
          cx: x + nodeW / 2,
          cy: y + nodeH / 2,
        });
      });
    });

    const markerId = `ps-arch-arrow-${sectionIndex}`;
    const markerAccentId = `ps-arch-arrow-accent-${sectionIndex}`;

    // 绘制有向贝塞尔曲线边
    const edgesSvg = edges
      .map((edge) => {
        if (!edge) return "";
        const src = posMap.get(edge.from);
        const dst = posMap.get(edge.to);
        if (!src || !dst) return "";

        let x1;
        let y1;
        let x2;
        let y2;
        let pathD;

        if (src.colIdx < dst.colIdx) {
          x1 = src.x + nodeW;
          y1 = src.cy;
          x2 = dst.x;
          y2 = dst.cy;
          const dx = Math.max(40, (x2 - x1) * 0.5);
          pathD = `M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`;
        } else if (src.colIdx > dst.colIdx) {
          x1 = src.x;
          y1 = src.cy;
          x2 = dst.x + nodeW;
          y2 = dst.cy;
          const dx = Math.max(40, (x1 - x2) * 0.5);
          pathD = `M ${x1} ${y1} C ${x1 - dx} ${y1}, ${x2 + dx} ${y2}, ${x2} ${y2}`;
        } else {
          // 同层垂直连接
          const down = src.cy <= dst.cy;
          x1 = src.cx;
          y1 = down ? src.y + nodeH : src.y;
          x2 = dst.cx;
          y2 = down ? dst.y : dst.y + nodeH;
          const dy = Math.max(24, Math.abs(y2 - y1) * 0.45);
          pathD = `M ${x1} ${y1} C ${x1} ${down ? y1 + dy : y1 - dy}, ${x2} ${
            down ? y2 - dy : y2 + dy
          }, ${x2} ${y2}`;
        }

        const isAnimated = Boolean(edge.animated);
        const isDashed = Boolean(edge.dashed);
        const edgeCls = isAnimated ? "ps-arch-edge ps-arch-edge-anim" : "ps-arch-edge";
        const strokeColor = isAnimated ? "var(--ps-accent, #6366f1)" : "var(--ps-border-strong, #64748b)";
        const markerRef = isAnimated ? markerAccentId : markerId;
        const dashAttr = !isAnimated && isDashed ? ' stroke-dasharray="5 4"' : "";

        const midX = (x1 + x2) / 2;
        const midY = (y1 + y2) / 2 - 8;
        const labelSvg = edge.label
          ? `<text x="${midX.toFixed(1)}" y="${midY.toFixed(
              1
            )}" text-anchor="middle" font-size="11" fill="var(--ps-text-muted, #94a3b8)">${escapeHtml(
              truncateSvgText(edge.label, 22)
            )}</text>`
          : "";

        return `<g>
          <path class="${edgeCls}" d="${pathD}" fill="none" stroke="${strokeColor}" stroke-width="${
            isAnimated ? "2" : "1.5"
          }"${dashAttr} marker-end="url(#${markerRef})" />
          ${labelSvg}
        </g>`;
      })
      .join("");

    // 绘制圆角节点
    const nodesSvg = Array.from(posMap.values())
      .map(({ node, x, y, cx, cy }) => {
        const isHighlight = Boolean(node.highlight || node.accent);
        const stroke = isHighlight
          ? "var(--ps-accent, #6366f1)"
          : "var(--ps-border-strong, #64748b)";
        const title = truncateSvgText(node.label || node.title || node.id, 20);
        const sub = truncateSvgText(
          node.subtitle || node.sublabel || node.role || node.detail || "",
          26
        );

        return `<g class="ps-arch-node">
          <rect x="${x}" y="${y}" width="${nodeW}" height="${nodeH}" rx="12" fill="var(--ps-surface-elevated, #1e293b)" stroke="${stroke}" stroke-width="${
            isHighlight ? "2" : "1.4"
          }" />
          <text x="${cx}" y="${
            sub ? cy - 5 : cy + 5
          }" text-anchor="middle" font-size="13.5" font-weight="600" fill="var(--ps-text, #f8fafc)">${escapeHtml(
            title
          )}</text>
          ${
            sub
              ? `<text x="${cx}" y="${
                  cy + 14
                }" text-anchor="middle" font-size="11.5" fill="var(--ps-text-muted, #94a3b8)">${escapeHtml(
                  sub
                )}</text>`
              : ""
          }
        </g>`;
      })
      .join("");

    const notesHtml = notes.length
      ? `<div class="ps-arch-notes">${notes
          .map((n) => {
            if (typeof n === "string") {
              return `<div class="ps-arch-note-card"><p>${escapeHtml(n)}</p></div>`;
            }
            return `<div class="ps-arch-note-card">
              ${n.title ? `<h4>${escapeHtml(n.title)}</h4>` : ""}
              ${
                n.body || n.detail || n.description
                  ? `<p>${escapeHtml(n.body || n.detail || n.description)}</p>`
                  : ""
              }
            </div>`;
          })
          .join("")}</div>`
      : "";

    return `${headerHtml}
    <div class="ps-arch-wrap">
      <div class="ps-arch-canvas">
        <svg class="ps-arch-svg" viewBox="0 0 ${svgW} ${svgH}" role="img" aria-label="${escapeAttr(
      sec.title || "系统架构流向图"
    )}">
          <defs>
            <marker id="${markerId}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
              <path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="var(--ps-border-strong, #64748b)" />
            </marker>
            <marker id="${markerAccentId}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
              <path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="var(--ps-accent, #6366f1)" />
            </marker>
          </defs>
          ${edgesSvg}
          ${nodesSvg}
        </svg>
      </div>
      ${notesHtml}
    </div>`;
  }

  /**
   * 积木 9：metrics-proof（量化指标实证）
   */
  function renderMetricsProofSection(sec) {
    const headerHtml = renderSectionHeader(sec);
    const metrics = Array.isArray(sec.metrics)
      ? sec.metrics
      : Array.isArray(sec.items)
      ? sec.items
      : [];

    const cardsHtml = metrics
      .map((m) => {
        if (!m || typeof m !== "object") return "";
        return `<article class="ps-metric-card">
          <div class="ps-metric-value-row">
            <span class="ps-metric-value">${escapeHtml(m.value ?? "")}</span>
            ${m.unit ? `<span class="ps-metric-unit">${escapeHtml(m.unit)}</span>` : ""}
          </div>
          ${m.label ? `<div class="ps-metric-label">${escapeHtml(m.label)}</div>` : ""}
          ${m.delta ? `<div class="ps-bento-chips"><span class="ps-chip">${escapeHtml(m.delta)}</span></div>` : ""}
          ${
            m.evidence || m.detail
              ? `<p class="ps-metric-evidence">${escapeHtml(m.evidence || m.detail)}</p>`
              : ""
          }
        </article>`;
      })
      .join("");

    const footnoteHtml =
      typeof sec.footnote === "string" && sec.footnote.trim()
        ? `<p class="ps-hero-caption">${escapeHtml(sec.footnote.trim())}</p>`
        : "";

    return `${headerHtml}<div class="ps-metrics-grid">${cardsHtml}</div>${footnoteHtml}`;
  }

  /**
   * 渲染快速上手单个可复制代码块
   */
  function renderQuickstartCodeBlock(cmd) {
    if (typeof cmd !== "string" || !cmd.trim()) return "";
    return `<div class="ps-qs-codeblock">
      <pre><code>${escapeHtml(cmd)}</code></pre>
      <button type="button" class="ps-copy-btn" data-copy-text="${escapeAttr(
        cmd
      )}" aria-label="复制命令">
        ${renderIcon("copy")}
        <span data-copy-label>复制</span>
      </button>
    </div>`;
  }

  /**
   * 积木 10：quickstart-dock（支持分步安装+触发流水线的快速上手坞）
   */
  function renderQuickstartDockSection(sec) {
    const headerHtml = renderSectionHeader(sec);
    const prereqs = Array.isArray(sec.prerequisites) ? sec.prerequisites : [];
    const tabs = Array.isArray(sec.tabs) ? sec.tabs : [];
    const nextLinks = Array.isArray(sec.next_links) ? sec.next_links : [];

    const prereqHtml = prereqs.length
      ? `<div class="ps-qs-prereq">${prereqs
          .map((item) => `<span class="ps-chip">${escapeHtml(item)}</span>`)
          .join("")}</div>`
      : "";

    const tabsHtml =
      tabs.length > 0
        ? `<div class="ps-qs-tabs" role="tablist">${tabs
            .map(
              (tab, idx) =>
                `<button type="button" class="ps-qs-tab${
                  idx === 0 ? " is-active" : ""
                }" role="tab" aria-selected="${idx === 0 ? "true" : "false"}" data-qs-index="${idx}">${escapeHtml(
                  tab.label || tab.title || `方式 ${idx + 1}`
                )}</button>`
            )
            .join("")}</div>`
        : "";

    const panelsHtml = tabs
      .map((tab, idx) => {
        const activeCls = idx === 0 ? " is-active" : "";
        const rawSteps = Array.isArray(tab.steps) ? tab.steps : [];
        const tabCode = typeof tab.code === "string" ? tab.code : "";
        const allPlainStrings =
          rawSteps.length > 0 && rawSteps.every((s) => typeof s === "string");

        let bodyInnerHtml = "";
        if (allPlainStrings) {
          // 兼容纯文字操作清单 + 底部统一命令块（如 Orbit-Note 写法，绝不丢弃 tab.code）
          const listItems = rawSteps
            .map((s) => `<li>${escapeHtml(s)}</li>`)
            .join("");
          bodyInnerHtml = `<ol class="ps-qs-checklist">${listItems}</ol>${renderQuickstartCodeBlock(
            tabCode
          )}`;
        } else if (rawSteps.length > 0) {
          // 结构化多步引导（如 Step 1 安装挂载 Skill -> Step 2 自然语言触发提示词）
          const structHtml = rawSteps
            .map((step, sIdx) => {
              if (typeof step === "string") {
                return `<div class="ps-qs-step"><div class="ps-qs-step-title"><span class="ps-qs-step-num">${
                  sIdx + 1
                }</span><span>${escapeHtml(step)}</span></div></div>`;
              }
              const stepTitle = step.title || step.label || "";
              const stepNote = step.note || step.description || step.desc || "";
              const cmd = step.code || step.command || "";
              const cleanTitle = stepTitle.replace(/^\s*\d+[\.\、\)\s]+/, "");
              return `<div class="ps-qs-step">
                ${
                  cleanTitle
                    ? `<div class="ps-qs-step-title"><span class="ps-qs-step-num">${
                        sIdx + 1
                      }</span><span>${escapeHtml(cleanTitle)}</span></div>`
                    : ""
                }
                ${stepNote ? `<p class="ps-qs-step-note">${escapeHtml(stepNote)}</p>` : ""}
                ${renderQuickstartCodeBlock(cmd)}
              </div>`;
            })
            .join("");
          bodyInnerHtml = structHtml + (tabCode ? renderQuickstartCodeBlock(tabCode) : "");
        } else {
          bodyInnerHtml = renderQuickstartCodeBlock(tabCode);
        }

        const descText = tab.description || tab.desc || tab.notes || "";
        return `<div class="ps-qs-panel${activeCls}" role="tabpanel" data-qs-index="${idx}">
          ${descText ? `<p class="ps-qs-desc">${escapeHtml(descText)}</p>` : ""}
          <div class="ps-qs-steps">${bodyInnerHtml}</div>
        </div>`;
      })
      .join("");

    const nextLinksHtml = nextLinks.length
      ? `<div class="ps-qs-next-links">${nextLinks
          .map((nl) => {
            if (!nl || !nl.label) return "";
            const href = sanitizeUrl(nl.href || "#");
            const ext = nl.external === true || isExternalUrl(href);
            return `<a class="ps-qs-next-item" href="${escapeAttr(href)}"${
              ext ? ' target="_blank" rel="noopener noreferrer"' : ""
            }><strong>${escapeHtml(nl.label)}</strong>${
              nl.description ? `<span>${escapeHtml(nl.description)}</span>` : ""
            }</a>`;
          })
          .join("")}</div>`
      : "";

    return `${headerHtml}
    <div class="ps-qs-shell">
      ${prereqHtml}
      ${tabsHtml}
      ${panelsHtml}
      ${nextLinksHtml}
    </div>`;
  }

  /**
   * 依据章节类型分发渲染 HTML
   */
  function renderSectionInner(sec, assetsMap, sectionIndex) {
    switch (sec.type) {
      case "hero":
        return renderHeroSection(sec, assetsMap);
      case "pain-contrast":
        return renderPainContrastSection(sec, assetsMap);
      case "live-stage":
        return renderLiveStageSection(sec, assetsMap);
      case "scrolly-walkthrough":
        return renderScrollyWalkthroughSection(sec, assetsMap);
      case "bento-grid":
        return renderBentoGridSection(sec, assetsMap);
      case "hotspot-gallery":
        return renderHotspotGallerySection(sec, assetsMap);
      case "terminal-replay":
        return renderTerminalReplaySection(sec);
      case "arch-flow":
        return renderArchFlowSection(sec, sectionIndex);
      case "metrics-proof":
        return renderMetricsProofSection(sec);
      case "quickstart-dock":
        return renderQuickstartDockSection(sec);
      default:
        return `${renderSectionHeader(sec)}${renderFallbackHtml(
          "未识别的章节积木类型：" + (sec.type || "未知")
        )}`;
    }
  }

  // =========================================================================
  // 7. 十大积木交互控制器与状态机绑定
  // =========================================================================

  /**
   * 绑定 pain-contrast 滑块拖拽与键盘调节交互
   */
  function bindCompareSlider(sectionEl) {
    const slider = sectionEl.querySelector(".ps-compare-slider");
    const handle = sectionEl.querySelector(".ps-compare-handle");
    if (!slider || !handle) return;

    let dragging = false;

    const setSplitPos = (pct) => {
      const clamped = clamp(Math.round(pct * 10) / 10, 5, 95);
      slider.style.setProperty("--split-pos", `${clamped}%`);
      slider.dataset.splitPos = String(clamped);
      handle.setAttribute("aria-valuenow", String(Math.round(clamped)));
    };

    const updateFromClientX = (clientX) => {
      const rect = slider.getBoundingClientRect();
      if (rect.width <= 0) return;
      const pct = ((clientX - rect.left) / rect.width) * 100;
      setSplitPos(pct);
    };

    const onPointerDown = (evt) => {
      // 点击复制按钮时不触发拖拽
      if (evt.target && evt.target.closest(".ps-copy-btn")) return;
      dragging = true;
      slider.classList.add("is-dragging");
      if (typeof slider.setPointerCapture === "function") {
        try {
          slider.setPointerCapture(evt.pointerId);
        } catch (_err) {
          // 忽略不支持捕获的指针设备
        }
      }
      updateFromClientX(evt.clientX);
    };

    const onPointerMove = (evt) => {
      if (!dragging) return;
      updateFromClientX(evt.clientX);
    };

    const onPointerUp = (evt) => {
      if (!dragging) return;
      dragging = false;
      slider.classList.remove("is-dragging");
      if (typeof slider.releasePointerCapture === "function") {
        try {
          slider.releasePointerCapture(evt.pointerId);
        } catch (_err) {
          // 忽略释放异常
        }
      }
    };

    slider.addEventListener("pointerdown", onPointerDown);
    slider.addEventListener("pointermove", onPointerMove);
    slider.addEventListener("pointerup", onPointerUp);
    slider.addEventListener("pointercancel", onPointerUp);

    handle.addEventListener("keydown", (evt) => {
      const current = Number(slider.dataset.splitPos || 50);
      const step = evt.shiftKey ? 10 : 5;
      if (evt.key === "ArrowLeft") {
        evt.preventDefault();
        setSplitPos(current - step);
      } else if (evt.key === "ArrowRight") {
        evt.preventDefault();
        setSplitPos(current + step);
      } else if (evt.key === "Home") {
        evt.preventDefault();
        setSplitPos(5);
      } else if (evt.key === "End") {
        evt.preventDefault();
        setSplitPos(95);
      }
    });
  }

  /**
   * 绑定 live-stage 多标签页切换
   */
  function bindLiveStage(sectionEl) {
    const tabs = Array.from(sectionEl.querySelectorAll(".ps-stage-tab"));
    const panels = Array.from(sectionEl.querySelectorAll(".ps-stage-panel"));
    const captionEl = sectionEl.querySelector(".ps-stage-caption");
    if (tabs.length === 0) return;

    const activate = (targetIdx) => {
      tabs.forEach((btn, idx) => {
        const active = idx === targetIdx;
        btn.classList.toggle("is-active", active);
        btn.setAttribute("aria-selected", active ? "true" : "false");
        if (active && captionEl) {
          captionEl.textContent = btn.dataset.tabCaption || "";
        }
      });
      panels.forEach((panel, idx) => {
        panel.classList.toggle("is-active", idx === targetIdx);
      });
    };

    tabs.forEach((btn, idx) => {
      btn.addEventListener("click", () => activate(idx));
    });
  }

  /**
   * 绑定 scrolly-walkthrough 滚屏与点击双向同步
   */
  function bindScrollyWalkthrough(sectionEl) {
    const cards = Array.from(sectionEl.querySelectorAll(".ps-step-card"));
    const panes = Array.from(sectionEl.querySelectorAll(".ps-scrolly-pane"));
    if (cards.length === 0 || panes.length === 0) return;

    const activateStep = (targetIdx) => {
      cards.forEach((card, idx) => {
        card.classList.toggle("is-active", idx === targetIdx);
      });
      panes.forEach((pane, idx) => {
        pane.classList.toggle("is-active", idx === targetIdx);
      });
    };

    cards.forEach((card, idx) => {
      card.addEventListener("click", () => activateStep(idx));
      card.addEventListener("keydown", (evt) => {
        if (evt.key === "Enter" || evt.key === " ") {
          evt.preventDefault();
          activateStep(idx);
        }
      });
    });

    if (typeof window.IntersectionObserver === "function") {
      const observer = new window.IntersectionObserver(
        (entries) => {
          for (const entry of entries) {
            if (entry.isIntersecting) {
              const idx = Number(entry.target.dataset.stepIndex);
              if (Number.isFinite(idx)) {
                activateStep(idx);
              }
            }
          }
        },
        { rootMargin: "-30% 0px -45% 0px", threshold: 0.01 }
      );
      cards.forEach((card) => observer.observe(card));
    }
  }

  /**
   * 绑定 hotspot-gallery 多视图切换与热点检视器
   */
  function bindHotspotGallery(sectionEl, sec, assetsMap) {
    const views = Array.isArray(sec.views) && sec.views.length > 0
      ? sec.views
      : sec.asset_key
      ? [{ label: sec.title || "视图", asset_key: sec.asset_key, hotspots: sec.hotspots || [] }]
      : [];
    if (views.length === 0) return;

    const tabBtns = Array.from(sectionEl.querySelectorAll(".ps-gallery-tab"));
    const canvasEl = sectionEl.querySelector(".ps-hotspot-canvas");
    const titleEl = sectionEl.querySelector(".ps-hotspot-title");
    const detailEl = sectionEl.querySelector(".ps-hotspot-detail");
    if (!canvasEl) return;

    let activeViewIdx = 0;

    const activatePin = (pinIdx) => {
      const view = views[activeViewIdx] || {};
      const hotspots = Array.isArray(view.hotspots) ? view.hotspots : [];
      const pins = Array.from(canvasEl.querySelectorAll(".ps-hotspot-pin"));
      pins.forEach((btn, idx) => {
        btn.classList.toggle("is-active", idx === pinIdx);
      });
      const hs = hotspots[pinIdx];
      if (titleEl) {
        titleEl.textContent = hs ? hs.title || "" : "点击图片上的热点查看说明";
      }
      if (detailEl) {
        detailEl.textContent = hs ? hs.detail || hs.description || "" : "";
      }
    };

    const bindPinsInCanvas = () => {
      const pins = Array.from(canvasEl.querySelectorAll(".ps-hotspot-pin"));
      pins.forEach((btn, idx) => {
        btn.addEventListener("click", () => activatePin(idx));
        btn.addEventListener("mouseenter", () => activatePin(idx));
        btn.addEventListener("focus", () => activatePin(idx));
      });
    };

    const switchView = (viewIdx) => {
      activeViewIdx = viewIdx;
      const view = views[viewIdx] || {};
      const asset = resolveAsset(assetsMap, view.asset_key);
      const hotspots = Array.isArray(view.hotspots) ? view.hotspots : [];

      tabBtns.forEach((btn, idx) => {
        const active = idx === viewIdx;
        btn.classList.toggle("is-active", active);
        btn.setAttribute("aria-selected", active ? "true" : "false");
      });

      const imgHtml = asset.uri
        ? `<img class="ps-hotspot-img" src="${escapeAttr(
            sanitizeUrl(asset.uri)
          )}" alt="${escapeAttr(asset.alt || view.label || "")}" loading="lazy" />`
        : renderFallbackHtml("未找到画廊图片资源");

      const pinsHtml = hotspots
        .map((hs, idx) => {
          const x = clamp(hs.x, 2, 98);
          const y = clamp(hs.y, 2, 98);
          return `<button type="button" class="ps-hotspot-pin${
            idx === 0 ? " is-active" : ""
          }" style="left:${x}%;top:${y}%;" data-pin-index="${idx}" aria-label="${escapeAttr(
            hs.title || `热点 ${idx + 1}`
          )}">${idx + 1}</button>`;
        })
        .join("");

      canvasEl.innerHTML = imgHtml + pinsHtml;
      bindPinsInCanvas();
      activatePin(0);
    };

    tabBtns.forEach((btn, idx) => {
      btn.addEventListener("click", () => switchView(idx));
    });

    bindPinsInCanvas();
  }

  /**
   * 绑定 terminal-replay 零依赖终端状态机播放器
   */
  function bindTerminalReplay(sectionEl, sec) {
    const winEl = sectionEl.querySelector(".ps-term-window");
    const bodyEl = sectionEl.querySelector(".ps-term-body");
    const toggleBtn = sectionEl.querySelector('[data-term-action="toggle"]');
    const replayBtn = sectionEl.querySelector('[data-term-action="replay"]');
    const speedBtn = sectionEl.querySelector('[data-term-action="speed"]');
    if (!winEl || !bodyEl) return;

    const frames = Array.isArray(sec.frames) ? sec.frames : [];
    const state = {
      playing: false,
      completed: false,
      hasAutoStarted: false,
      speed: 1,
      frameIdx: 0,
      charIdx: 0,
      timerId: null,
      activeLineEl: null,
      activeTextNode: null,
      activeCursorEl: null,
    };

    const updateToggleBtn = () => {
      if (!toggleBtn) return;
      toggleBtn.innerHTML = state.playing
        ? `${renderIcon("pause")}<span>暂停</span>`
        : `${renderIcon("play")}<span>${state.completed ? "重播" : "播放"}</span>`;
    };

    const clearTimer = () => {
      if (state.timerId !== null) {
        window.clearTimeout(state.timerId);
        state.timerId = null;
      }
    };

    const scrollToBottom = () => {
      bodyEl.scrollTop = bodyEl.scrollHeight;
    };

    const removeCursor = () => {
      if (state.activeCursorEl && state.activeCursorEl.parentNode) {
        state.activeCursorEl.parentNode.removeChild(state.activeCursorEl);
      }
      state.activeCursorEl = null;
    };

    const resetReplay = () => {
      clearTimer();
      removeCursor();
      bodyEl.innerHTML = "";
      state.frameIdx = 0;
      state.charIdx = 0;
      state.completed = false;
      state.activeLineEl = null;
      state.activeTextNode = null;
    };

    const scheduleNext = (delayMs) => {
      clearTimer();
      if (!state.playing) return;
      const effectiveDelay = Math.max(16, Math.round(delayMs / state.speed));
      state.timerId = window.setTimeout(stepMachine, effectiveDelay);
    };

    const stepMachine = () => {
      if (!state.playing) return;
      if (state.frameIdx >= frames.length) {
        state.playing = false;
        state.completed = true;
        updateToggleBtn();
        return;
      }

      const frame = frames[state.frameIdx] || {};
      const kind = ["prompt", "output", "success", "warn", "agent"].includes(frame.kind)
        ? frame.kind
        : "output";
      const text = String(frame.text ?? "");

      if (kind === "prompt") {
        if (!state.activeLineEl) {
          removeCursor();
          const lineEl = document.createElement("div");
          lineEl.className = "ps-term-line is-prompt";
          if (frame.prefix) {
            const prefixSpan = document.createElement("span");
            prefixSpan.className = "ps-term-prefix";
            prefixSpan.textContent = String(frame.prefix);
            lineEl.appendChild(prefixSpan);
          }
          const textNode = document.createTextNode("");
          const cursorEl = document.createElement("span");
          cursorEl.className = "ps-term-cursor";
          cursorEl.setAttribute("aria-hidden", "true");
          lineEl.appendChild(textNode);
          lineEl.appendChild(cursorEl);
          bodyEl.appendChild(lineEl);

          state.activeLineEl = lineEl;
          state.activeTextNode = textNode;
          state.activeCursorEl = cursorEl;
          state.charIdx = 0;
          scrollToBottom();
        }

        if (state.charIdx < text.length) {
          state.activeTextNode.nodeValue += text.charAt(state.charIdx);
          state.charIdx += 1;
          scrollToBottom();
          scheduleNext(34);
          return;
        }

        // 当前命令行打字完成，推进到下一帧
        removeCursor();
        state.activeLineEl = null;
        state.activeTextNode = null;
        state.frameIdx += 1;
        scheduleNext(Number.isFinite(Number(frame.delay_ms)) ? Number(frame.delay_ms) : 360);
        return;
      }

      // 非 prompt 帧直接整行弹出
      const lineEl = document.createElement("div");
      lineEl.className = `ps-term-line is-${kind}`;
      lineEl.textContent = text;
      bodyEl.appendChild(lineEl);
      scrollToBottom();

      state.frameIdx += 1;
      const delay = Number.isFinite(Number(frame.delay_ms)) ? Number(frame.delay_ms) : 420;
      scheduleNext(delay);
    };

    const startPlayback = () => {
      if (frames.length === 0) return;
      if (state.completed) {
        resetReplay();
      }
      state.playing = true;
      updateToggleBtn();
      stepMachine();
    };

    const pausePlayback = () => {
      state.playing = false;
      clearTimer();
      updateToggleBtn();
    };

    if (toggleBtn) {
      toggleBtn.addEventListener("click", () => {
        if (state.playing) {
          pausePlayback();
        } else {
          startPlayback();
        }
      });
    }

    if (replayBtn) {
      replayBtn.addEventListener("click", () => {
        resetReplay();
        startPlayback();
      });
    }

    if (speedBtn) {
      speedBtn.addEventListener("click", () => {
        state.speed = state.speed === 1 ? 2 : 1;
        speedBtn.innerHTML = `<span>${state.speed}x</span>`;
      });
    }

    // 滚入视口自动首次回放（除非显式关闭 autoplay）
    if (sec.autoplay !== false && frames.length > 0) {
      if (typeof window.IntersectionObserver === "function") {
        const observer = new window.IntersectionObserver(
          (entries) => {
            for (const entry of entries) {
              if (entry.isIntersecting && !state.hasAutoStarted) {
                state.hasAutoStarted = true;
                startPlayback();
                observer.disconnect();
              }
            }
          },
          { threshold: 0.25 }
        );
        observer.observe(winEl);
      } else {
        state.hasAutoStarted = true;
        startPlayback();
      }
    }
  }

  /**
   * 绑定 quickstart-dock 标签切换
   */
  function bindQuickstartDock(sectionEl) {
    const tabs = Array.from(sectionEl.querySelectorAll(".ps-qs-tab"));
    const panels = Array.from(sectionEl.querySelectorAll(".ps-qs-panel"));
    if (tabs.length === 0) return;

    tabs.forEach((btn, idx) => {
      btn.addEventListener("click", () => {
        tabs.forEach((t, i) => {
          const active = i === idx;
          t.classList.toggle("is-active", active);
          t.setAttribute("aria-selected", active ? "true" : "false");
        });
        panels.forEach((p, i) => {
          p.classList.toggle("is-active", i === idx);
        });
      });
    });
  }

  /**
   * 为单个已渲染章节绑定交互行为
   */
  function bindSectionInteractions(sectionEl, sec, assetsMap) {
    switch (sec.type) {
      case "pain-contrast":
        if (sec.variant === "slider") bindCompareSlider(sectionEl);
        break;
      case "live-stage":
        bindLiveStage(sectionEl);
        break;
      case "scrolly-walkthrough":
        bindScrollyWalkthrough(sectionEl);
        break;
      case "hotspot-gallery":
        bindHotspotGallery(sectionEl, sec, assetsMap);
        break;
      case "terminal-replay":
        bindTerminalReplay(sectionEl, sec);
        break;
      case "quickstart-dock":
        bindQuickstartDock(sectionEl);
        break;
      default:
        break;
    }
  }

  // =========================================================================
  // 8. 顶栏、页脚与定制舞台安全沙盒挂载
  // =========================================================================

  /**
   * 渲染顶栏品牌区、导航链接与主 CTA
   */
  function renderChrome(spec) {
    const meta = (spec && spec.meta) || {};
    const sections = Array.isArray(spec && spec.sections) ? spec.sections : [];

    // 品牌标识（严格对齐 meta.project_name 主契约，兼容 title / name）
    const projectName = meta.project_name || meta.title || meta.name || "Project Showcase";
    const brandEl = document.getElementById("ps-brand");
    if (brandEl) {
      const mark = meta.brand_mark || projectName.trim().charAt(0).toUpperCase() || "P";
      const version = meta.version || "";
      brandEl.innerHTML = `<span class="ps-brand-mark">${escapeHtml(
        mark
      )}</span><span class="ps-brand-name">${escapeHtml(projectName)}</span>${
        version ? `<span class="ps-brand-version">${escapeHtml(version)}</span>` : ""
      }`;
    }

    // 导航目录（仅包含提供 nav_label 的章节）
    const navEl = document.getElementById("ps-nav");
    if (navEl) {
      const navItems = sections.filter(
        (sec) => sec && typeof sec.id === "string" && sec.id && sec.nav_label
      );
      navEl.innerHTML = navItems
        .map(
          (sec) =>
            `<a class="ps-nav-link" href="#${escapeAttr(sec.id)}" data-nav-target="${escapeAttr(
              sec.id
            )}">${escapeHtml(sec.nav_label)}</a>`
        )
        .join("");
    }

    // 顶栏主行动按钮
    const ctaEl = document.getElementById("ps-topbar-cta");
    if (ctaEl) {
      const cta = meta.primary_cta;
      if (cta && typeof cta === "object" && (cta.label || cta.text)) {
        ctaEl.hidden = false;
        ctaEl.style.display = "";
        if (ctaEl.tagName === "A") {
          const href = sanitizeUrl(cta.href || "#");
          ctaEl.setAttribute("href", href);
          if (cta.external === true || isExternalUrl(href)) {
            ctaEl.setAttribute("target", "_blank");
            ctaEl.setAttribute("rel", "noopener noreferrer");
          }
          ctaEl.textContent = cta.label || cta.text;
        } else {
          ctaEl.innerHTML = renderActionButton({
            variant: cta.variant || "primary",
            label: cta.label || cta.text,
            href: cta.href,
            copy_text: cta.copy_text,
            external: cta.external,
          });
        }
      } else {
        ctaEl.hidden = true;
        ctaEl.style.display = "none";
      }
    }

    // 页脚渲染（自动整合 meta.project_name、meta.license 与 meta.repo_url）
    const footerEl = document.getElementById("ps-footer");
    if (footerEl) {
      const rawLinks = Array.isArray(meta.footer_links)
        ? [...meta.footer_links]
        : Array.isArray(meta.links)
        ? [...meta.links]
        : [];
      if (
        typeof meta.repo_url === "string" &&
        meta.repo_url.trim() &&
        !rawLinks.some((l) => l && l.href === meta.repo_url)
      ) {
        rawLinks.unshift({ label: "源码仓库", href: meta.repo_url.trim(), external: true });
      }

      const note =
        meta.footer_note ||
        [projectName, meta.tagline].filter(Boolean).join(" · ") ||
        "Built with Project Showcase";

      const licenseBadgeHtml =
        typeof meta.license === "string" && meta.license.trim()
          ? `<span class="ps-chip">${escapeHtml(meta.license.trim())}</span>`
          : "";

      const linksHtml =
        rawLinks.length || licenseBadgeHtml
          ? `<div class="ps-footer-links">${licenseBadgeHtml}${rawLinks
              .map((lnk) => {
                if (!lnk || !lnk.label) return "";
                const href = sanitizeUrl(lnk.href || "#");
                const ext = lnk.external === true || isExternalUrl(href);
                return `<a href="${escapeAttr(href)}"${
                  ext ? ' target="_blank" rel="noopener noreferrer"' : ""
                }>${escapeHtml(lnk.label)}</a>`;
              })
              .join("")}</div>`
          : "";

      footerEl.innerHTML = `<div class="ps-footer-inner">
        <div class="ps-footer-note">${escapeHtml(note)}</div>
        ${linksHtml}
      </div>`;
    }
  }

  /**
   * 挂载页面中所有定制交互舞台并做异常隔离与缺脚本探测
   */
  function mountCustomStages(spec, assetsMap) {
    const stagesSpec =
      spec && spec.custom_stages && typeof spec.custom_stages === "object"
        ? spec.custom_stages
        : {};
    const stageNodes = Array.from(document.querySelectorAll(".ps-custom-stage[data-stage-id]"));

    for (const root of stageNodes) {
      const stageId = root.dataset.stageId;
      const stageDef = stagesSpec[stageId];
      if (!stageDef || typeof stageDef !== "object") {
        root.innerHTML = renderFallbackHtml(`未找到定制舞台定义：${stageId || "未知"}`);
        continue;
      }

      if (stageDef.has_js && !stageRegistry.has(stageId)) {
        console.error(`[project-showcase] 定制舞台 "${stageId}" 声明了交互脚本但未能完成注册。`);
        root.innerHTML = renderFallbackHtml(
          stageDef.fallback_note || `定制舞台 "${stageId}" 脚本未就绪，已切换为安全降级提示。`
        );
        continue;
      }

      try {
        // 受控定制舞台模板按契约原样挂载到专属容器
        root.innerHTML = typeof stageDef.html === "string" ? stageDef.html : "";
        if (stageRegistry.has(stageId)) {
          const setupFn = stageRegistry.get(stageId);
          const ctx = {
            root,
            assets: assetsMap,
            getColorMode,
            onColorModeChange,
          };
          setupFn(ctx);
        }
      } catch (err) {
        console.error(`[project-showcase] 定制舞台 "${stageId}" 初始化异常:`, err);
        root.innerHTML = renderFallbackHtml(
          stageDef.fallback_note || `定制舞台 "${stageId}" 运行异常，已切换为降级展示。`
        );
      }
    }
  }

  // =========================================================================
  // 9. 全局事件委托、导航高亮与滚动揭示动效
  // =========================================================================

  /**
   * 绑定全局复制按钮事件委托（覆盖 hero、代码面板、quickstart 等所有复制触发器）
   */
  function bindGlobalCopyDelegation() {
    if (document.documentElement.dataset.psCopyBound) return;
    document.documentElement.dataset.psCopyBound = "1";

    document.addEventListener("click", (evt) => {
      const target = evt.target && evt.target.closest("[data-copy-text]");
      if (!target) return;
      evt.preventDefault();
      handleCopyAction(target, target.dataset.copyText || "");
    });
  }

  /**
   * 初始化顶部导航章节高亮监听
   */
  function initNavSpy() {
    const navLinks = Array.from(document.querySelectorAll(".ps-nav-link[data-nav-target]"));
    if (navLinks.length === 0) return;

    const linkMap = new Map();
    const observedSections = [];
    for (const link of navLinks) {
      const id = link.dataset.navTarget;
      const secEl = id ? document.getElementById(id) : null;
      if (secEl) {
        linkMap.set(id, link);
        observedSections.push(secEl);
      }
    }

    if (observedSections.length === 0) return;

    const setActiveNav = (activeId) => {
      navLinks.forEach((link) => {
        link.classList.toggle("is-active", link.dataset.navTarget === activeId);
      });
    };

    if (typeof window.IntersectionObserver !== "function") {
      setActiveNav(observedSections[0].id);
      return;
    }

    const observer = new window.IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((e) => e.isIntersecting)
          .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (visible.length > 0 && visible[0].target && visible[0].target.id) {
          setActiveNav(visible[0].target.id);
        }
      },
      { rootMargin: "-20% 0px -55% 0px", threshold: 0.01 }
    );

    observedSections.forEach((el) => observer.observe(el));
  }

  /**
   * 初始化章节滚动揭示动画（.ps-reveal -> .is-visible）
   */
  function initScrollReveal() {
    const revealNodes = Array.from(document.querySelectorAll(".ps-reveal"));
    if (revealNodes.length === 0) return;

    const reduceMotion =
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (reduceMotion || typeof window.IntersectionObserver !== "function") {
      revealNodes.forEach((el) => el.classList.add("is-visible"));
      return;
    }

    const observer = new window.IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
          }
        }
      },
      { rootMargin: "0px 0px -8% 0px", threshold: 0.05 }
    );

    revealNodes.forEach((el) => observer.observe(el));
  }

  // =========================================================================
  // 10. 全局暴露协议：__PS_REGISTER_STAGE__ 与 __PS_BOOT__
  // =========================================================================

  /**
   * 注册定制交互舞台初始化函数
   * @param {string} stageId 舞台唯一标识
   * @param {(ctx: { root: HTMLElement, assets: Record<string, any>, getColorMode: () => "dark" | "light", onColorModeChange: (cb: (mode: "dark" | "light") => void) => () => void }) => void} setupFn 初始化函数
   */
  window.__PS_REGISTER_STAGE__ = function (stageId, setupFn) {
    if (typeof stageId !== "string" || !stageId || typeof setupFn !== "function") {
      console.warn("[project-showcase] 无效的定制舞台注册参数:", stageId);
      return;
    }
    stageRegistry.set(stageId, setupFn);
  };

  /**
   * 整站启动入口：解析数据、渲染全部积木、挂载定制舞台并激活交互
   */
  window.__PS_BOOT__ = function () {
    const dataScript = document.getElementById("ps-showcase-data");
    const mainEl = document.getElementById("ps-main");

    if (!dataScript) {
      console.error("[project-showcase] 未找到 #ps-showcase-data 数据脚本节点");
      if (mainEl) {
        mainEl.innerHTML = renderFallbackHtml("未找到展示页数据配置（#ps-showcase-data）。");
      }
      return;
    }

    let spec;
    try {
      spec = JSON.parse(dataScript.textContent || "{}");
    } catch (err) {
      console.error("[project-showcase] 解析 #ps-showcase-data JSON 失败:", err);
      if (mainEl) {
        mainEl.innerHTML = renderFallbackHtml("展示页数据格式解析失败，请检查编译产物。");
      }
      return;
    }

    initColorModeController(spec);
    bindGlobalCopyDelegation();

    const assetsMap = buildAssetsMap(spec.assets);

    try {
      renderChrome(spec);
    } catch (err) {
      console.error("[project-showcase] 顶栏或页脚渲染异常:", err);
    }

    if (mainEl) {
      mainEl.innerHTML = "";
      const sections = Array.isArray(spec.sections) ? spec.sections : [];

      sections.forEach((sec, index) => {
        if (!sec || typeof sec !== "object") return;
        const secId = typeof sec.id === "string" && sec.id ? sec.id : `section-${index + 1}`;
        const secType = typeof sec.type === "string" && sec.type ? sec.type : "unknown";

        const sectionEl = document.createElement("section");
        sectionEl.className = `ps-section ps-sec-${secType} ps-reveal`;
        sectionEl.id = secId;
        sectionEl.dataset.secType = secType;

        const containerEl = document.createElement("div");
        containerEl.className = "ps-container";

        try {
          containerEl.innerHTML = renderSectionInner(sec, assetsMap, index);
        } catch (err) {
          console.error(`[project-showcase] 章节 "${secId}" (${secType}) 渲染失败:`, err);
          containerEl.innerHTML = renderFallbackHtml(
            `章节 "${sec.title || secId}" 渲染异常，已安全降级。`
          );
        }

        sectionEl.appendChild(containerEl);
        mainEl.appendChild(sectionEl);

        try {
          bindSectionInteractions(sectionEl, sec, assetsMap);
        } catch (err) {
          console.error(`[project-showcase] 章节 "${secId}" (${secType}) 交互绑定失败:`, err);
        }
      });
    }

    mountCustomStages(spec, assetsMap);
    initNavSpy();
    initScrollReveal();
  };
})();
