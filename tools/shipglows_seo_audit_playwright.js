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

async function runSnapshotMode(browser, input, timeoutMs) {
  const url = String(input.url);
  let context;
  try {
    context = await browser.newContext({
      viewport: { width: 1366, height: 900 },
      deviceScaleFactor: 1,
      acceptDownloads: false,
      serviceWorkers: "block",
    });
    const page = await context.newPage();
    page.on("dialog", dialog => dialog.dismiss().catch(() => {}));

    const startedAt = Date.now();
    let response = null;
    try {
      response = await page.goto(url, {
        waitUntil: "domcontentloaded",
        timeout: timeoutMs,
      });
    } catch (error) {
      const isTimeout = error && error.name === "TimeoutError";
      write({
        ok: false,
        code: isTimeout ? "network_timeout" : "browser_error",
        message: error && error.message ? String(error.message).slice(0, 240) : "Page navigation failed.",
      }, 2);
      return;
    }

    const elapsedMs = Date.now() - startedAt;
    const idleTimeoutMs = Math.max(1000, Math.min(6000, timeoutMs - elapsedMs));
    let networkIdleReached = false;
    try {
      await page.waitForLoadState("networkidle", { timeout: idleTimeoutMs });
      networkIdleReached = true;
    } catch (_idleError) {
      try {
        await page.waitForTimeout(300);
      } catch (_waitError) {
        // Ignore post-load wait interruption.
      }
    }

    const snapshot = await page.evaluate(() => {
      const rawText = (document.body && typeof document.body.innerText === "string")
        ? document.body.innerText
        : "";
      const trimmed = rawText.trim();
      const collapsed = trimmed.replace(/\s+/g, " ");
      const words = collapsed ? collapsed.split(" ").filter(Boolean).length : 0;
      const h1Texts = Array.from(document.querySelectorAll("h1"))
        .map(el => (el.innerText || el.textContent || "").replace(/\s+/g, " ").trim())
        .filter(Boolean);
      let canonicalHref = null;
      for (const link of document.querySelectorAll("link[rel]")) {
        const rel = (link.getAttribute("rel") || "").toLowerCase().split(/\s+/);
        if (rel.includes("canonical")) {
          const href = (link.getAttribute("href") || "").trim();
          if (href) {
            canonicalHref = href;
            break;
          }
        }
      }
      let metaRobots = null;
      for (const meta of document.querySelectorAll("meta[name]")) {
        if ((meta.getAttribute("name") || "").trim().toLowerCase() === "robots") {
          const content = (meta.getAttribute("content") || "").trim();
          if (content) {
            metaRobots = content;
            break;
          }
        }
      }
      const jsonLdRaw = [];
      for (const script of document.querySelectorAll("script[type]")) {
        const typeAttr = (script.getAttribute("type") || "").split(";")[0].trim().toLowerCase();
        if (typeAttr === "application/ld+json") {
          const body = (script.textContent || "").trim();
          if (body) jsonLdRaw.push(body);
        }
      }
      return {
        finalUrl: window.location.href,
        title: (document.title || "").replace(/\s+/g, " ").trim(),
        visibleTextLength: trimmed.length,
        wordCount: words,
        visibleTextExcerpt: collapsed.slice(0, 1200),
        h1Texts,
        canonicalHref,
        metaRobots,
        jsonLdRaw,
      };
    });

    write({
      ok: true,
      finalUrl: snapshot.finalUrl,
      statusCode: response ? response.status() : null,
      networkIdleReached,
      title: snapshot.title,
      visibleTextLength: snapshot.visibleTextLength,
      wordCount: snapshot.wordCount,
      visibleTextExcerpt: snapshot.visibleTextExcerpt,
      h1Texts: snapshot.h1Texts,
      canonicalHref: snapshot.canonicalHref,
      metaRobots: snapshot.metaRobots,
      jsonLdRaw: snapshot.jsonLdRaw,
    });
  } finally {
    if (context) {
      try { await context.close(); } catch (_closeCtxErr) { /* best-effort cleanup */ }
    }
  }
}

async function measureSinglePerfRun(browser, { url, device, throttle, timeoutMs }) {
  const isMobile = device !== "desktop";
  let initialHost = "";
  try {
    initialHost = new URL(url).hostname.toLowerCase();
  } catch {
    initialHost = "";
  }

  let context;
  try {
    context = await browser.newContext({
      viewport: isMobile ? { width: 390, height: 844 } : { width: 1366, height: 900 },
      deviceScaleFactor: isMobile ? 2 : 1,
      isMobile,
      hasTouch: isMobile,
      acceptDownloads: false,
      serviceWorkers: "block",
    });
    const page = await context.newPage();
    page.on("dialog", dialog => dialog.dismiss().catch(() => {}));

    const cdp = await context.newCDPSession(page);
    await cdp.send("Network.enable");
    await cdp.send("Network.setCacheDisabled", { cacheDisabled: true });
    if (throttle && isMobile) {
      await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
      await cdp.send("Network.emulateNetworkConditions", {
        offline: false,
        latency: 150,
        downloadThroughput: Math.round((1.6 * 1024 * 1024) / 8),
        uploadThroughput: Math.round((750 * 1024) / 8),
        connectionType: "cellular4g",
      });
    }

    const reqMap = new Map();
    const finishedRequests = [];
    const failedSubresources = [];

    cdp.on("Network.requestWillBeSent", (ev) => {
      reqMap.set(ev.requestId, {
        url: ev.request && ev.request.url ? ev.request.url : "",
        type: ev.type || "Other",
        status: null,
      });
    });
    cdp.on("Network.responseReceived", (ev) => {
      const rec = reqMap.get(ev.requestId) || { url: "", type: "Other", status: null };
      rec.url = (ev.response && ev.response.url) ? ev.response.url : rec.url;
      rec.type = ev.type || rec.type;
      rec.status = (ev.response && typeof ev.response.status === "number") ? ev.response.status : rec.status;
      reqMap.set(ev.requestId, rec);
    });
    cdp.on("Network.loadingFinished", (ev) => {
      const rec = reqMap.get(ev.requestId) || { url: "", type: "Other", status: null };
      const bytes = Number.isFinite(ev.encodedDataLength) && ev.encodedDataLength > 0 ? ev.encodedDataLength : 0;
      finishedRequests.push({
        url: rec.url,
        type: String(rec.type || "Other"),
        status: rec.status,
        bytes,
      });
      if (rec.status !== null && rec.status >= 400 && failedSubresources.length < 20) {
        failedSubresources.push({ url: rec.url, status: rec.status, type: String(rec.type || "Other") });
      }
    });
    cdp.on("Network.loadingFailed", (ev) => {
      if (ev.canceled) return;
      const rec = reqMap.get(ev.requestId) || { url: "", type: "Other", status: null };
      if (failedSubresources.length < 20) {
        failedSubresources.push({
          url: rec.url,
          status: null,
          error: ev.errorText || "loading_failed",
          type: String(ev.type || rec.type || "Other"),
        });
      }
    });

    await page.addInitScript(() => {
      const state = {
        lcpMs: null,
        lcpElement: null,
        lcpUrl: null,
        cls: 0,
        tbtMs: 0,
        fcpMs: null,
      };
      const observers = [];
      const handleLcp = (entries) => {
        for (const entry of entries) {
          if (typeof entry.startTime === "number") {
            state.lcpMs = entry.startTime;
            state.lcpElement = entry.element && entry.element.tagName
              ? entry.element.tagName.toLowerCase()
              : null;
            state.lcpUrl = entry.url || null;
          }
        }
      };
      const handleCls = (entries) => {
        for (const entry of entries) {
          if (!entry.hadRecentInput && typeof entry.value === "number") {
            state.cls += entry.value;
          }
        }
      };
      const handleLongTask = (entries) => {
        for (const entry of entries) {
          if (typeof entry.duration === "number" && entry.duration > 50) {
            state.tbtMs += entry.duration - 50;
          }
        }
      };
      const handlePaint = (entries) => {
        for (const entry of entries) {
          if (entry.name === "first-contentful-paint" && state.fcpMs === null) {
            state.fcpMs = entry.startTime;
          }
        }
      };
      const attach = (type, cb) => {
        try {
          const obs = new PerformanceObserver((list) => cb(list.getEntries()));
          obs.observe({ type, buffered: true });
          observers.push({ obs, cb });
        } catch (_unsupported) {
          // Ignore unsupported entry types.
        }
      };
      attach("largest-contentful-paint", handleLcp);
      attach("layout-shift", handleCls);
      attach("longtask", handleLongTask);
      attach("paint", handlePaint);
      window.__sgPerfSnapshot = () => {
        for (const { obs, cb } of observers) {
          try { cb(obs.takeRecords()); } catch (_err) { /* ignore */ }
        }
        return state;
      };
    });

    const startedAt = Date.now();
    const response = await page.goto(url, {
      waitUntil: "domcontentloaded",
      timeout: timeoutMs,
    });

    const elapsedAfterDom = Date.now() - startedAt;
    const loadBudget = Math.max(1000, Math.min(8000, timeoutMs - elapsedAfterDom));
    try {
      await page.waitForLoadState("load", { timeout: loadBudget });
    } catch (_loadTimeout) {
      // Allow measurement to finish cleanly even when slow third-party resources stall load.
    }

    const elapsedAfterLoad = Date.now() - startedAt;
    const idleBudget = Math.max(800, Math.min(2500, timeoutMs - elapsedAfterLoad));
    try {
      await page.waitForLoadState("networkidle", { timeout: idleBudget });
    } catch (_idleTimeout) {
      // Continue cleanly on pages with background activity.
    }
    try {
      await page.waitForTimeout(450);
    } catch (_waitErr) {
      // Ignore settle interruption.
    }

    const perfMetrics = await page.evaluate(() => {
      const nav = performance.getEntriesByType("navigation")[0];
      const paints = performance.getEntriesByType("paint");
      const fcpEntry = paints.find(p => p.name === "first-contentful-paint");
      const snap = typeof window.__sgPerfSnapshot === "function" ? window.__sgPerfSnapshot() : {};
      const fcpRaw = fcpEntry ? fcpEntry.startTime : snap.fcpMs;
      return {
        finalUrl: window.location.href,
        ttfbMs: nav ? Math.max(0, Math.round(nav.responseStart)) : null,
        fcpMs: typeof fcpRaw === "number" ? Math.round(fcpRaw) : null,
        lcpMs: typeof snap.lcpMs === "number" ? Math.round(snap.lcpMs) : null,
        lcpElement: snap.lcpElement || null,
        lcpUrl: snap.lcpUrl || null,
        cls: Number((snap.cls || 0).toFixed(4)),
        tbtMs: Math.round(snap.tbtMs || 0),
        domContentLoadedMs: nav ? Math.max(0, Math.round(nav.domContentLoadedEventEnd)) : null,
        loadMs: nav && nav.loadEventEnd > 0 ? Math.round(nav.loadEventEnd) : null,
      };
    });

    let finalHost = initialHost;
    try {
      finalHost = new URL(perfMetrics.finalUrl).hostname.toLowerCase();
    } catch {
      finalHost = initialHost;
    }

    let totalBytes = 0;
    let documentBytes = 0;
    let jsBytes = 0;
    let cssBytes = 0;
    let imageBytes = 0;
    let fontBytes = 0;
    let otherBytes = 0;
    let thirdPartyRequestCount = 0;
    const thirdPartyHostSet = new Set();

    for (const req of finishedRequests) {
      totalBytes += req.bytes;
      if (req.type === "Document") documentBytes += req.bytes;
      else if (req.type === "Script") jsBytes += req.bytes;
      else if (req.type === "Stylesheet") cssBytes += req.bytes;
      else if (req.type === "Image") imageBytes += req.bytes;
      else if (req.type === "Font") fontBytes += req.bytes;
      else otherBytes += req.bytes;

      if (req.url && /^https?:\/\//i.test(req.url)) {
        try {
          const reqHost = new URL(req.url).hostname.toLowerCase();
          if (reqHost && reqHost !== finalHost && reqHost !== initialHost) {
            thirdPartyRequestCount += 1;
            thirdPartyHostSet.add(reqHost);
          }
        } catch {
          // Ignore unparseable subresource URL.
        }
      }
    }

    return {
      finalUrl: perfMetrics.finalUrl,
      statusCode: response ? response.status() : null,
      ttfbMs: perfMetrics.ttfbMs,
      fcpMs: perfMetrics.fcpMs,
      lcpMs: perfMetrics.lcpMs,
      lcpElement: perfMetrics.lcpElement,
      lcpUrl: perfMetrics.lcpUrl,
      cls: perfMetrics.cls,
      tbtMs: perfMetrics.tbtMs,
      domContentLoadedMs: perfMetrics.domContentLoadedMs,
      loadMs: perfMetrics.loadMs,
      totalBytes,
      documentBytes,
      jsBytes,
      cssBytes,
      imageBytes,
      fontBytes,
      otherBytes,
      requestCount: finishedRequests.length,
      thirdPartyRequestCount,
      thirdPartyHosts: Array.from(thirdPartyHostSet).sort(),
      failedSubresources,
    };
  } finally {
    if (context) {
      try { await context.close(); } catch (_closeErr) { /* best-effort cleanup */ }
    }
  }
}

async function runPerfMode(browser, input, timeoutMs) {
  const url = String(input.url);
  const device = input.device === "desktop" ? "desktop" : "mobile";
  const requestedRuns = Number(input.runs);
  const runs = Number.isFinite(requestedRuns)
    ? Math.min(Math.max(Math.trunc(requestedRuns), 1), 5)
    : 3;
  const throttle = input.throttle !== false;
  const measuredRuns = [];

  for (let i = 0; i < runs; i += 1) {
    try {
      const sample = await measureSinglePerfRun(browser, { url, device, throttle, timeoutMs });
      measuredRuns.push(sample);
    } catch (error) {
      const isTimeout = error && error.name === "TimeoutError";
      write({
        ok: false,
        code: isTimeout ? "network_timeout" : "browser_error",
        message: error && error.message ? String(error.message).slice(0, 240) : "Performance measurement failed.",
      }, 2);
      return;
    }
  }

  write({
    ok: true,
    mode: "perf",
    device,
    throttled: Boolean(throttle && device === "mobile"),
    runs: measuredRuns,
  });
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
  } catch (_playwrightError) {
    try {
      playwright = createRequire(packageJson)("@playwright/test");
    } catch (_testPackageError) {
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
  } catch (_parseError) {
    write({ ok: false, code: "browser_error", message: "Invalid JSON input sent to Playwright audit helper." }, 2);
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

    if (input.mode === "perf") {
      await runPerfMode(browser, input, timeoutMs);
    } else {
      await runSnapshotMode(browser, input, timeoutMs);
    }
  } catch (error) {
    write({
      ok: false,
      code: "browser_error",
      message: error && error.message ? String(error.message).slice(0, 240) : "Playwright audit failed.",
    }, 2);
  } finally {
    if (browser) {
      try { await browser.close(); } catch (_closeBrowserErr) { /* best-effort cleanup */ }
    }
  }
}

main();
