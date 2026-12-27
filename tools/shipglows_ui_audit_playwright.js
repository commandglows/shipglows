#!/usr/bin/env node
"use strict";

const { createRequire } = require("node:module");

function write(payload, exitCode = 0) {
  process.stdout.write(JSON.stringify(payload));
  process.exitCode = exitCode;
}

async function readInput() {
  let input = "";
  for await (const chunk of process.stdin) input += chunk;
  return JSON.parse(input);
}

async function collectModeMetrics(page, mode) {
  return page.evaluate((colorMode) => {
    const colorCache = new Map();
    let colorCanvas = null;
    let colorCtx = null;

    function parseRgba(raw) {
      if (!raw || typeof raw !== "string") return null;
      const trimmed = raw.trim();
      if (!trimmed) return null;
      if (trimmed.toLowerCase() === "transparent") return { r: 0, g: 0, b: 0, a: 0 };
      const m = trimmed.match(/^rgba?\(\s*([0-9.]+)[,\s]+([0-9.]+)[,\s]+([0-9.]+)(?:[,\s/]+([0-9.]+)(%)?)?\s*\)$/i);
      if (m) {
        const rawAlpha = m[4] === undefined ? 1 : m[5] ? Number(m[4]) / 100 : Number(m[4]);
        return {
          r: Math.max(0, Math.min(255, Number(m[1]))),
          g: Math.max(0, Math.min(255, Number(m[2]))),
          b: Math.max(0, Math.min(255, Number(m[3]))),
          a: Math.max(0, Math.min(1, rawAlpha)),
        };
      }
      if (colorCache.has(trimmed)) return colorCache.get(trimmed);
      if (typeof document === "undefined") return null;
      if (typeof CSS !== "undefined" && typeof CSS.supports === "function" && !CSS.supports("color", trimmed)) {
        colorCache.set(trimmed, null);
        return null;
      }
      if (!colorCtx) {
        try {
          colorCanvas = document.createElement("canvas");
          colorCanvas.width = 1;
          colorCanvas.height = 1;
          colorCtx = colorCanvas.getContext("2d", { willReadFrequently: true });
        } catch {
          colorCtx = null;
        }
      }
      if (!colorCtx) return null;
      try {
        colorCtx.clearRect(0, 0, 1, 1);
        colorCtx.fillStyle = trimmed;
        colorCtx.fillRect(0, 0, 1, 1);
        const d = colorCtx.getImageData(0, 0, 1, 1).data;
        const resolved = {
          r: d[0],
          g: d[1],
          b: d[2],
          a: Math.round((d[3] / 255) * 1000) / 1000,
        };
        colorCache.set(trimmed, resolved);
        return resolved;
      } catch {
        colorCache.set(trimmed, null);
        return null;
      }
    }

    function composite(fg, bg) {
      const a = fg.a + bg.a * (1 - fg.a);
      if (a <= 0) return { r: 255, g: 255, b: 255, a: 1 };
      return {
        r: (fg.r * fg.a + bg.r * bg.a * (1 - fg.a)) / a,
        g: (fg.g * fg.a + bg.g * bg.a * (1 - fg.a)) / a,
        b: (fg.b * fg.a + bg.b * bg.a * (1 - fg.a)) / a,
        a,
      };
    }

    function toHex(rgb) {
      const h = (n) => Math.round(Math.max(0, Math.min(255, n))).toString(16).padStart(2, "0");
      return `#${h(rgb.r)}${h(rgb.g)}${h(rgb.b)}`.toUpperCase();
    }

    function luminance(rgb) {
      const lin = (v) => {
        const c = v / 255;
        return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
      };
      return 0.2126 * lin(rgb.r) + 0.7152 * lin(rgb.g) + 0.0722 * lin(rgb.b);
    }

    function contrastRatio(fg, bg) {
      const l1 = luminance(fg);
      const l2 = luminance(bg);
      const lighter = Math.max(l1, l2);
      const darker = Math.min(l1, l2);
      return Math.round(((lighter + 0.05) / (darker + 0.05)) * 100) / 100;
    }

    function resolveBgInfo(el) {
      const layers = [];
      let hasPhotoBg = false;
      let cur = el;
      while (cur && cur.nodeType === 1) {
        const cs = getComputedStyle(cur);
        const bg = parseRgba(cs.backgroundColor);
        if (bg && bg.a > 0) {
          layers.push(bg);
          if (bg.a >= 0.99) break;
        }
        if (cs.backgroundImage && cs.backgroundImage !== "none") {
          if (/gradient\(/i.test(cs.backgroundImage)) {
            const stops = cs.backgroundImage.match(/(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\([^()]+\)/gi) || [];
            const stop = stops.map(parseRgba).find((c) => c && c.a > 0.2);
            if (stop) {
              layers.push(stop);
              if (stop.a >= 0.99) break;
            }
          }
          const urlMatches = cs.backgroundImage.match(/url\(\s*(['"]?)([^'")]+)\1\s*\)/gi) || [];
          if (urlMatches.some((match) => !/^url\(\s*['"]?data:image\/svg\+xml/i.test(match))) {
            hasPhotoBg = true;
          }
        }
        cur = cur.parentElement;
      }
      let base = { r: 255, g: 255, b: 255, a: 1 };
      for (let i = layers.length - 1; i >= 0; i -= 1) {
        base = composite(layers[i], base);
      }
      return { color: base, hasPhotoBg };
    }

    function resolveBg(el) {
      return resolveBgInfo(el).color;
    }

    function isVisible(el) {
      if (!el || el.nodeType !== 1) return false;
      const cs = getComputedStyle(el);
      if (cs.display === "none" || cs.visibility === "hidden" || Number(cs.opacity) <= 0.05) return false;
      const rect = el.getBoundingClientRect();
      return rect.width >= 2 && rect.height >= 2;
    }

    function hasDirectText(el) {
      for (const child of el.childNodes) {
        if (child.nodeType === 3 && child.textContent && child.textContent.trim().length > 0) {
          return true;
        }
      }
      return false;
    }

    function shortSelector(el) {
      const tag = el.tagName.toLowerCase();
      if (el.id) return `${tag}#${el.id}`.slice(0, 48);
      const cls = typeof el.className === "string" ? el.className.trim().split(/\s+/).filter(Boolean).slice(0, 2).join(".") : "";
      return (cls ? `${tag}.${cls}` : tag).slice(0, 48);
    }

    const bodyStyle = getComputedStyle(document.body);
    const bodyBg = resolveBg(document.body);
    const bodyFg = parseRgba(bodyStyle.color) || { r: 17, g: 24, b: 39, a: 1 };
    const h1El = document.querySelector("h1");
    const linkEl = document.querySelector("a[href]");
    const buttonEl = document.querySelector("button, [role='button'], a.btn, a.button");
    const borderEl = document.querySelector("header, nav, main section, article, button, input");

    let accentHex = null;
    if (linkEl) {
      const linkColor = parseRgba(getComputedStyle(linkEl).color);
      if (linkColor && linkColor.a > 0.2) accentHex = toHex(composite(linkColor, resolveBg(linkEl)));
    }
    if (!accentHex && buttonEl) {
      const btnBg = parseRgba(getComputedStyle(buttonEl).backgroundColor);
      if (btnBg && btnBg.a > 0.4) accentHex = toHex(composite(btnBg, resolveBg(buttonEl)));
    }

    let borderHex = null;
    if (borderEl) {
      const bc = parseRgba(getComputedStyle(borderEl).borderTopColor || getComputedStyle(borderEl).borderBottomColor);
      if (bc && bc.a > 0.05) borderHex = toHex(composite(bc, resolveBg(borderEl)));
    }

    const candidates = document.querySelectorAll("h1,h2,h3,h4,p,a,button,label,li,nav span,header span,footer span");
    let passed = 0;
    let failed = 0;
    let worstRatio = null;
    const failures = [];
    const seenTexts = new Set();

    for (const el of candidates) {
      if (seenTexts.size > 160 && failures.length >= 10) break;
      if (!isVisible(el) || !hasDirectText(el)) continue;
      const text = (el.textContent || "").replace(/\s+/g, " ").trim();
      if (text.length < 2) continue;
      const key = `${shortSelector(el)}:${text.slice(0, 24)}`;
      if (seenTexts.has(key)) continue;
      seenTexts.add(key);

      const cs = getComputedStyle(el);
      const fgRaw = parseRgba(cs.color);
      if (!fgRaw || fgRaw.a <= 0.05) continue;
      const bgInfo = resolveBgInfo(el);
      if (bgInfo.hasPhotoBg) continue;
      const bg = bgInfo.color;
      const fg = composite(fgRaw, bg);
      const ratio = contrastRatio(fg, bg);
      const fontSize = parseFloat(cs.fontSize) || 16;
      const fontWeight = parseInt(cs.fontWeight, 10) || 400;
      const isLarge = fontSize >= 24 || (fontSize >= 18.66 && fontWeight >= 700);
      const required = isLarge ? 3.0 : 4.5;

      if (worstRatio === null || ratio < worstRatio) worstRatio = ratio;
      if (ratio >= required) {
        passed += 1;
      } else {
        failed += 1;
        failures.push({
          selector: shortSelector(el),
          text: text.slice(0, 52),
          fg: toHex(fg),
          bg: toHex(bg),
          ratio,
          required,
          mode: colorMode,
        });
      }
    }

    failures.sort((a, b) => a.ratio - b.ratio);

    return {
      mode: colorMode,
      surface: toHex(bodyBg),
      text: toHex(composite(bodyFg, bodyBg)),
      accent: accentHex,
      border: borderHex,
      fontHeading: h1El ? getComputedStyle(h1El).fontFamily.split(",")[0].replace(/["']/g, "").trim() : null,
      fontBody: bodyStyle.fontFamily.split(",")[0].replace(/["']/g, "").trim(),
      contrastPassed: passed,
      contrastFailed: failed,
      worstRatio,
      failures: failures.slice(0, 5),
    };
  }, mode);
}

async function collectAccessibilityAndMobile(page) {
  return page.evaluate(() => {
    function isVisible(el) {
      if (!el || el.nodeType !== 1) return false;
      const cs = getComputedStyle(el);
      if (cs.display === "none" || cs.visibility === "hidden" || Number(cs.opacity) <= 0.05) return false;
      const rect = el.getBoundingClientRect();
      return rect.width >= 1 && rect.height >= 1;
    }

    function accessibleName(el) {
      const ariaLabel = (el.getAttribute("aria-label") || "").trim();
      if (ariaLabel) return ariaLabel;
      const labelledBy = (el.getAttribute("aria-labelledby") || "").trim();
      if (labelledBy) {
        const text = labelledBy
          .split(/\s+/)
          .map((id) => document.getElementById(id)?.textContent || "")
          .join(" ")
          .trim();
        if (text) return text;
      }
      const txt = (el.textContent || "").replace(/\s+/g, " ").trim();
      if (txt) return txt;
      const title = (el.getAttribute("title") || "").trim();
      if (title) return title;
      const img = el.querySelector("img[alt]");
      if (img && (img.getAttribute("alt") || "").trim()) return img.getAttribute("alt").trim();
      return "";
    }

    function isVisuallyHidden(cs, rect) {
      return (
        (rect.width <= 1 && rect.height <= 1) ||
        cs.clip === "rect(0px, 0px, 0px, 0px)" ||
        cs.clipPath === "inset(50%)"
      );
    }

    // Touch targets (mobile 390px, excluding inline links inside paragraphs/lists)
    let smallTargets24 = 0;
    let smallTargets44 = 0;
    const smallSamples = [];
    for (const el of document.querySelectorAll("a[href], button, summary, input:not([type='hidden']), select, [role='button']")) {
      if (!isVisible(el)) continue;
      const cs = getComputedStyle(el);
      const isInlineLink =
        el.tagName === "A" &&
        cs.display === "inline" &&
        el.closest("p, li, td, blockquote") !== null &&
        el.closest("nav, header") === null;
      if (isInlineLink) continue;
      const rect = el.getBoundingClientRect();
      if (isVisuallyHidden(cs, rect)) continue;
      let effWidth = rect.width;
      let effHeight = rect.height;
      if (el.tagName === "INPUT" && (el.type === "checkbox" || el.type === "radio")) {
        const labelEl =
          el.closest("label") ||
          (el.id ? document.querySelector(`label[for="${CSS.escape(el.id)}"]`) : null);
        if (labelEl && isVisible(labelEl)) {
          const lRect = labelEl.getBoundingClientRect();
          effWidth = Math.max(effWidth, lRect.width);
          effHeight = Math.max(effHeight, lRect.height);
        }
      }
      if (effWidth < 24 || effHeight < 24) {
        smallTargets24 += 1;
        smallTargets44 += 1;
        smallSamples.push({
          tag: el.tagName.toLowerCase(),
          label: accessibleName(el).slice(0, 42) || el.getAttribute("href") || "(sans nom)",
          width: Math.round(effWidth),
          height: Math.round(effHeight),
        });
      } else if (effWidth < 44 || effHeight < 44) {
        smallTargets44 += 1;
        if (smallSamples.length < 10) {
          smallSamples.push({
            tag: el.tagName.toLowerCase(),
            label: accessibleName(el).slice(0, 42) || el.getAttribute("href") || "(sans nom)",
            width: Math.round(effWidth),
            height: Math.round(effHeight),
          });
        }
      }
    }
    smallSamples.sort((a, b) => Math.min(a.width, a.height) - Math.min(b.width, b.height));

    // Skip link & landmarks
    const firstLinks = Array.from(document.querySelectorAll("a[href]")).slice(0, 6);
    const hasSkipLink = firstLinks.some((a) => {
      const href = (a.getAttribute("href") || "").trim();
      const txt = (a.textContent || "").toLowerCase();
      return (href.startsWith("#") && href.length > 1) && /skip|contenu|main|aller/.test(txt + " " + href.toLowerCase());
    });
    const landmarks = {
      main: document.querySelectorAll("main, [role='main']").length > 0,
      header: document.querySelectorAll("header, [role='banner']").length > 0,
      nav: document.querySelectorAll("nav, [role='navigation']").length > 0,
      footer: document.querySelectorAll("footer, [role='contentinfo']").length > 0,
    };

    // Headings hierarchy
    const headings = Array.from(document.querySelectorAll("h1,h2,h3,h4,h5,h6"));
    let h1Count = 0;
    let skippedHeadingLevels = 0;
    let prevLevel = 0;
    for (const h of headings) {
      const lvl = Number(h.tagName.slice(1));
      if (lvl === 1) h1Count += 1;
      if (prevLevel > 0 && lvl > prevLevel + 1) skippedHeadingLevels += 1;
      prevLevel = lvl;
    }

    // Images without alt
    let imagesMissingAlt = 0;
    for (const img of document.querySelectorAll("img")) {
      if (!img.hasAttribute("alt")) imagesMissingAlt += 1;
    }

    // Unlabeled controls
    let unlabeledControls = 0;
    for (const el of document.querySelectorAll("button, a[href]")) {
      if (!isVisible(el)) continue;
      if (!accessibleName(el)) unlabeledControls += 1;
    }

    // Unlabeled inputs
    let unlabeledInputs = 0;
    for (const inp of document.querySelectorAll("input:not([type='hidden']):not([type='submit']):not([type='button']), select, textarea")) {
      if (!isVisible(inp)) continue;
      const hasAria = Boolean((inp.getAttribute("aria-label") || inp.getAttribute("aria-labelledby") || "").trim());
      const hasIdLabel = inp.id ? document.querySelector(`label[for="${CSS.escape(inp.id)}"]`) !== null : false;
      const wrappedLabel = inp.closest("label") !== null;
      if (!hasAria && !hasIdLabel && !wrappedLabel) unlabeledInputs += 1;
    }

    // Loaded fonts & Google Fonts external links
    const loadedFonts = [];
    if (document.fonts && typeof document.fonts.forEach === "function") {
      const seen = new Set();
      document.fonts.forEach((font) => {
        if (font.status === "loaded") {
          const clean = String(font.family || "").replace(/["']/g, "").trim();
          if (clean && !seen.has(clean)) {
            seen.add(clean);
            loadedFonts.push(clean);
          }
        }
      });
    }
    const googleFontsDetected = Array.from(document.querySelectorAll("link[href]")).some((l) =>
      /fonts\.googleapis\.com|fonts\.gstatic\.com/i.test(l.getAttribute("href") || ""),
    );

    // Reduced motion rule check
    let hasReducedMotionCss = false;
    for (const sheet of Array.from(document.styleSheets || [])) {
      try {
        for (const rule of Array.from(sheet.cssRules || [])) {
          if (rule.cssText && /prefers-reduced-motion/i.test(rule.cssText)) {
            hasReducedMotionCss = true;
            break;
          }
        }
      } catch {
        // Cross-origin stylesheet cannot be inspected.
      }
      if (hasReducedMotionCss) break;
    }

    return {
      htmlLang: (document.documentElement.getAttribute("lang") || "").trim() || null,
      hasSkipLink,
      landmarks,
      h1Count,
      skippedHeadingLevels,
      imagesMissingAlt,
      unlabeledControls,
      unlabeledInputs,
      smallTargets24,
      smallTargets44,
      smallTargetSamples: smallSamples.slice(0, 5),
      mobileOverflowPx: Math.max(0, Math.round(document.documentElement.scrollWidth - window.innerWidth)),
      loadedFonts: loadedFonts.slice(0, 12),
      googleFontsDetected,
      hasReducedMotionCss,
    };
  });
}

async function checkFocusIndicators(page) {
  let checked = 0;
  let visible = 0;
  for (let i = 0; i < 5; i += 1) {
    try {
      await page.keyboard.press("Tab");
      const info = await page.evaluate(() => {
        const el = document.activeElement;
        if (!el || el === document.body || el === document.documentElement) return null;
        const cs = getComputedStyle(el);
        const outlineWidth = parseFloat(cs.outlineWidth) || 0;
        const outlineVisible = cs.outlineStyle !== "none" && outlineWidth >= 1;
        const shadowVisible = cs.boxShadow && cs.boxShadow !== "none";
        return { ok: Boolean(outlineVisible || shadowVisible) };
      });
      if (!info) continue;
      checked += 1;
      if (info.ok) visible += 1;
    } catch {
      break;
    }
  }
  return { checked, visible };
}

async function collectResponsiveViewport(page, key, width, height) {
  const cur = page.viewportSize();
  if (!cur || cur.width !== width || cur.height !== height) {
    await page.setViewportSize({ width, height });
  }
  await page.waitForTimeout(100).catch(() => {});
  const metrics = await page.evaluate((vw) => {
    function isVisible(el) {
      if (!el || el.nodeType !== 1) return false;
      if (el.getAttribute("aria-hidden") === "true") return false;
      const cs = getComputedStyle(el);
      if (cs.display === "none" || cs.visibility === "hidden" || Number(cs.opacity) <= 0.05) return false;
      const rect = el.getBoundingClientRect();
      return rect.width >= 1 && rect.height >= 1;
    }

    function isVisuallyHidden(cs, rect) {
      return (
        (rect.width <= 1 && rect.height <= 1) ||
        cs.clip === "rect(0px, 0px, 0px, 0px)" ||
        cs.clipPath === "inset(50%)"
      );
    }

    function shortSelector(el) {
      const tag = el.tagName.toLowerCase();
      if (el.id) return `${tag}#${el.id}`.slice(0, 48);
      const cls = typeof el.className === "string" ? el.className.trim().split(/\s+/).filter(Boolean).slice(0, 2).join(".") : "";
      return (cls ? `${tag}.${cls}` : tag).slice(0, 48);
    }

    function inHorizontalScroller(el) {
      let cur = el.parentElement;
      while (cur && cur !== document.body && cur !== document.documentElement) {
        const pcs = getComputedStyle(cur);
        if (pcs.overflowX === "auto" || pcs.overflowX === "scroll") return true;
        cur = cur.parentElement;
      }
      return false;
    }

    const overflowPx = Math.max(0, Math.round(document.documentElement.scrollWidth - window.innerWidth));
    const leafTags = new Set(["H1", "H2", "H3", "BUTTON", "A"]);
    const candidates = document.querySelectorAll(
      "header, nav, main section, article, h1, h2, h3, button, a[href], input:not([type='hidden']), [role='button']",
    );
    let clippedCount = 0;
    const clippedSamples = [];
    const seen = new Set();

    for (const el of candidates) {
      if (!isVisible(el)) continue;
      const cs = getComputedStyle(el);
      const rect = el.getBoundingClientRect();
      if (isVisuallyHidden(cs, rect)) continue;
      if (inHorizontalScroller(el)) continue;

      const edgeBleed = Math.max(rect.right - window.innerWidth, -rect.left);
      const isLeaf = leafTags.has(el.tagName) || el.getAttribute("role") === "button";
      const internalClip =
        isLeaf &&
        (cs.overflowX === "hidden" || cs.overflowX === "clip") &&
        cs.textOverflow !== "ellipsis" &&
        el.clientWidth > 0 &&
        el.scrollWidth - el.clientWidth > 4;

      if (edgeBleed > 3 || internalClip) {
        const sel = shortSelector(el);
        if (seen.has(sel)) continue;
        seen.add(sel);
        clippedCount += 1;
        if (clippedSamples.length < 5) {
          clippedSamples.push({
            selector: sel,
            text: (el.textContent || "").replace(/\s+/g, " ").trim().slice(0, 48),
            reason: edgeBleed > 3 ? "viewport_bleed" : "internal_clip",
            overflowPx: Math.round(edgeBleed > 3 ? edgeBleed : el.scrollWidth - el.clientWidth),
          });
        }
      }
    }

    let headerHeightPx = null;
    let navWrapped = false;
    const header = document.querySelector("header");
    if (header && isVisible(header)) {
      headerHeightPx = Math.round(header.getBoundingClientRect().height);
      if (vw >= 1024) {
        const links = Array.from(header.querySelectorAll("nav a[href]")).filter((el) => {
          if (!isVisible(el)) return false;
          const cs = getComputedStyle(el);
          const rect = el.getBoundingClientRect();
          return !isVisuallyHidden(cs, rect);
        });
        if (links.length >= 3) {
          let minTop = Infinity;
          let maxTop = -Infinity;
          const rows = new Set();
          for (const a of links) {
            const top = a.getBoundingClientRect().top;
            if (top < minTop) minTop = top;
            if (top > maxTop) maxTop = top;
            rows.add(Math.round(top / 8));
          }
          if (rows.size >= 2 && maxTop - minTop >= 18) {
            navWrapped = true;
          }
        }
      }
    }

    return {
      overflowPx,
      clippedCount,
      clippedSamples,
      headerHeightPx,
      navWrapped,
    };
  }, width);

  return { key, width, height, ...metrics };
}

async function runUiAudit(browser, url, timeoutMs) {
  let mobileContext;
  let desktopContext;
  try {
    mobileContext = await browser.newContext({
      viewport: { width: 390, height: 844 },
      deviceScaleFactor: 2,
      isMobile: true,
      hasTouch: true,
      colorScheme: "light",
      acceptDownloads: false,
      serviceWorkers: "block",
    });
    const mPage = await mobileContext.newPage();
    mPage.on("dialog", (d) => d.dismiss().catch(() => {}));
    const response = await mPage.goto(url, { waitUntil: "domcontentloaded", timeout: timeoutMs });
    try {
      await mPage.waitForLoadState("networkidle", { timeout: Math.max(1000, Math.min(5000, timeoutMs)) });
    } catch {
      await mPage.waitForTimeout(300).catch(() => {});
    }
    await mPage.evaluate(() => document.fonts?.ready).catch(() => {});

    const light = await collectModeMetrics(mPage, "light");
    const mobileA11y = await collectAccessibilityAndMobile(mPage);
    const sweepMobile = await collectResponsiveViewport(mPage, "mobile", 390, 844);
    const focus = await checkFocusIndicators(mPage);

    await mPage.emulateMedia({ colorScheme: "dark" });
    await mPage.waitForTimeout(150).catch(() => {});
    const dark = await collectModeMetrics(mPage, "dark");

    await mPage.emulateMedia({ colorScheme: "light" });
    const sweepReflow320 = await collectResponsiveViewport(mPage, "reflow320", 320, 640);

    desktopContext = await browser.newContext({
      viewport: { width: 1366, height: 900 },
      deviceScaleFactor: 1,
      colorScheme: "light",
      acceptDownloads: false,
      serviceWorkers: "block",
    });
    const dPage = await desktopContext.newPage();
    dPage.on("dialog", (d) => d.dismiss().catch(() => {}));
    await dPage.goto(url, { waitUntil: "domcontentloaded", timeout: timeoutMs });
    await dPage.waitForTimeout(250).catch(() => {});
    const desktopOverflowPx = await dPage.evaluate(() =>
      Math.max(0, Math.round(document.documentElement.scrollWidth - window.innerWidth)),
    );
    const sweepDesktop = await collectResponsiveViewport(dPage, "desktop", 1366, 900);
    const sweepLaptop = await collectResponsiveViewport(dPage, "laptop", 1024, 768);
    const sweepTablet = await collectResponsiveViewport(dPage, "tablet", 768, 1024);

    const responsiveSweep = [sweepReflow320, sweepMobile, sweepTablet, sweepLaptop, sweepDesktop];
    const responsiveOverflowViewports = responsiveSweep.filter((v) => v.overflowPx > 2).map((v) => v.width);
    const responsiveClippedCount = responsiveSweep.reduce((sum, v) => sum + v.clippedCount, 0);
    const desktopNavWrapped = responsiveSweep.some((v) => v.width >= 1024 && v.navWrapped);

    const hasDarkShift =
      dark.surface !== light.surface || dark.text !== light.text;

    write({
      ok: true,
      url,
      finalUrl: mPage.url(),
      statusCode: response ? response.status() : null,
      light,
      dark,
      hasDarkShift,
      desktopOverflowPx,
      responsiveSweep,
      responsiveOverflowViewports,
      responsiveClippedCount,
      desktopNavWrapped,
      focusChecked: focus.checked,
      focusVisible: focus.visible,
      ...mobileA11y,
    });
  } finally {
    if (mobileContext) {
      try { await mobileContext.close(); } catch { /* cleanup */ }
    }
    if (desktopContext) {
      try { await desktopContext.close(); } catch { /* cleanup */ }
    }
  }
}

async function main() {
  const [, , packageJson] = process.argv;
  if (!packageJson) {
    write({ ok: false, code: "playwright_package_unavailable", message: "Playwright package path was not provided." }, 2);
    return;
  }

  let playwright;
  try {
    playwright = createRequire(packageJson)("playwright");
  } catch {
    try {
      playwright = createRequire(packageJson)("@playwright/test");
    } catch {
      write({
        ok: false,
        code: "playwright_package_unavailable",
        message: "Shared local Playwright package could not be loaded by Node.",
      }, 2);
      return;
    }
  }

  let input;
  try {
    input = await readInput();
  } catch {
    write({ ok: false, code: "browser_error", message: "Invalid JSON input sent to Playwright UI audit helper." }, 2);
    return;
  }

  const url = typeof input.url === "string" ? input.url : "";
  const timeoutMs = Number.isFinite(Number(input.timeoutMs)) && Number(input.timeoutMs) > 0
    ? Math.min(Number(input.timeoutMs), 45_000)
    : 20_000;
  if (!url) {
    write({ ok: false, code: "browser_error", message: "Target URL is required." }, 2);
    return;
  }

  let browser;
  try {
    try {
      browser = await playwright.chromium.launch({ headless: true });
    } catch (launchError) {
      write({
        ok: false,
        code: "playwright_browser_unavailable",
        message: launchError && launchError.message ? String(launchError.message).slice(0, 240) : "Chromium binary is unavailable.",
      }, 2);
      return;
    }
    await runUiAudit(browser, url, timeoutMs);
  } catch (error) {
    const isTimeout = error && error.name === "TimeoutError";
    write({
      ok: false,
      code: isTimeout ? "network_timeout" : "browser_error",
      message: error && error.message ? String(error.message).slice(0, 240) : "Playwright UI audit failed.",
    }, 2);
  } finally {
    if (browser) {
      try { await browser.close(); } catch { /* cleanup */ }
    }
  }
}

main();
