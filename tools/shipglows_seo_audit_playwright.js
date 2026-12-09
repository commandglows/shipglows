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
  let context;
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
      // Fallback cleanly when background polling prevents networkidle after domcontentloaded.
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
  } catch (error) {
    write({
      ok: false,
      code: "browser_error",
      message: error && error.message ? String(error.message).slice(0, 240) : "Playwright audit failed.",
    }, 2);
  } finally {
    if (context) {
      try { await context.close(); } catch (_closeCtxErr) { /* best-effort cleanup */ }
    }
    if (browser) {
      try { await browser.close(); } catch (_closeBrowserErr) { /* best-effort cleanup */ }
    }
  }
}

main();
