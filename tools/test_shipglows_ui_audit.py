from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shipglows_ui_audit as ui_audit  # noqa: E402


SVG_FAVICON_OK = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" fill="#10b981"/></svg>'


def _make_astro_repo(
    root: Path,
    name: str,
    *,
    css: str = "",
    tokens_json: dict | None = None,
    with_authority: bool = False,
    with_brand_sheet: bool = False,
    with_astro_ui: bool = False,
    with_drift_cfg: bool = False,
    with_favicon: bool = True,
    index_astro: str = "<html><body><h1>Hello</h1></body></html>",
    astro_config: str = 'export default { site: "https://demo.example.org" };',
) -> Path:
    repo = root / name
    site = repo / "site"
    (site / "src" / "styles").mkdir(parents=True)
    (site / "src" / "pages").mkdir(parents=True)
    deps = {"astro": "^7.5.2"}
    if with_astro_ui:
        deps["@shipglows/astro-ui"] = "link:../../shipglows-astro-engine/packages/ui"
    (site / "package.json").write_text(json.dumps({"name": name, "dependencies": deps}), encoding="utf-8")
    (site / "astro.config.mjs").write_text(astro_config, encoding="utf-8")
    (site / "src" / "styles" / "tokens.css").write_text(css, encoding="utf-8")
    (site / "src" / "pages" / "index.astro").write_text(index_astro, encoding="utf-8")
    if tokens_json is not None:
        (repo / "design-system").mkdir(parents=True)
        (repo / "design-system" / "tokens.json").write_text(json.dumps(tokens_json), encoding="utf-8")
    if with_authority:
        (repo / "shipglows_data" / "technical").mkdir(parents=True)
        (repo / "shipglows_data" / "technical" / "design-system-authority.md").write_text("# Authority\n", encoding="utf-8")
    if with_brand_sheet:
        (repo / "shipglows_data" / "branding" / "assets").mkdir(parents=True)
        (repo / "shipglows_data" / "branding" / "branding.md").write_text("# Brand\nAccent #3B82F6\n", encoding="utf-8")
        (repo / "shipglows_data" / "branding" / "visual-identity.md").write_text("# Visual\n", encoding="utf-8")
        (repo / "shipglows_data" / "branding" / "assets" / "planche-marque.html").write_text("<html></html>", encoding="utf-8")
    if with_drift_cfg:
        (repo / ".shipglows").mkdir(parents=True)
        (repo / ".shipglows" / "design-system-drift.json").write_text(json.dumps({"rules": []}), encoding="utf-8")
    if with_favicon:
        logo_dir = repo / "shipglows_data" / "branding" / "assets" / "logo"
        logo_dir.mkdir(parents=True, exist_ok=True)
        (logo_dir / "favicon.svg").write_text(SVG_FAVICON_OK, encoding="utf-8")
        pub_dir = site / "public"
        pub_dir.mkdir(parents=True, exist_ok=True)
        (pub_dir / "favicon.svg").write_text(SVG_FAVICON_OK, encoding="utf-8")
    return repo


class ShipglowsUiAuditTests(unittest.TestCase):
    def test_wcag_contrast_ratio_exact(self) -> None:
        self.assertEqual(ui_audit.wcag_contrast_ratio("#000000", "#FFFFFF"), 21.0)
        self.assertEqual(ui_audit.wcag_contrast_ratio("#FFFFFF", "#FFFFFF"), 1.0)
        self.assertAlmostEqual(ui_audit.wcag_contrast_ratio("#767676", "#FFFFFF") or 0.0, 4.54, places=2)

    def test_extracts_css_vars_dark_mode_fonts_and_governance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            css = """
            :root {
              --raw-ink: #111827;
              --sg-surface: #FFFFFF;
              --sg-text: var(--raw-ink);
              --sg-accent: #1D4ED8;
              --sg-font-display: "Cal Sans", sans-serif;
              --sg-font-sans: "Inter", system-ui, sans-serif;
            }
            [data-theme="dark"] {
              --sg-surface: #0F172A;
              --sg-text: #F8FAFC;
              --sg-accent: #60A5FA;
            }
            @media (prefers-reduced-motion: reduce) { * { transition: none; } }
            :focus-visible { outline: 2px solid var(--sg-accent); }
            """
            index_src = """
            ---
            import SkipLink from "@shipglows/astro-ui/components/SkipLink.astro";
            import "@shipglows/astro-ui/tokens.css";
            import "@shipglows/astro-ui/a11y.css";
            import ThemeToggle from "@shipglows/astro-ui/theme/ThemeToggle.astro";
            import Icon from "@shipglows/astro-ui/icons/Icon.astro";
            import ShipGlowsFonts from "@shipglows/astro-ui/fonts/ShipGlowsFonts.astro";
            ---
            <SkipLink /><ThemeToggle /><Icon name="info" /><ShipGlowsFonts />
            """
            repo = _make_astro_repo(
                root,
                "alpha",
                css=css,
                with_authority=True,
                with_brand_sheet=True,
                with_astro_ui=True,
                with_drift_cfg=True,
                index_astro=index_src,
            )
            report = ui_audit.audit_site(repo, live=False)
            self.assertEqual(report["schema"], ui_audit.UI_AUDIT_SCHEMA)
            self.assertEqual(report["brand"]["light_palette"]["surface"], "#FFFFFF")
            self.assertEqual(report["brand"]["light_palette"]["text"], "#111827")
            self.assertEqual(report["brand"]["dark_palette"]["surface"], "#0F172A")
            self.assertEqual(report["brand"]["font_heading"], "Cal Sans")
            self.assertEqual(report["brand"]["font_body"], "Inter")
            self.assertTrue(report["brand"]["supports_dark_mode"])
            self.assertGreaterEqual(report["health_score"], 95)
            self.assertFalse(report["is_priority"])
            self.assertTrue(all(report["adoption"].values()))

    def test_portfolio_ranks_worst_first_merges_live_and_persists_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good = _make_astro_repo(
                root,
                "good-site",
                css=":root { --surface: #FFFFFF; --text: #111827; --accent: #1D4ED8; } :focus-visible { outline: 2px solid #1D4ED8; } @media (prefers-reduced-motion: reduce) {}",
                with_authority=True,
                with_brand_sheet=True,
                with_astro_ui=True,
                index_astro='<a href="#main-content">Aller au contenu</a><main id="main-content"></main>',
                astro_config='export default { site: "https://good.example.org" };',
            )
            weak = _make_astro_repo(
                root,
                "weak-site",
                css="body { color: #ccc; background: #fff; font-size: 13px; }",
                tokens_json={"brand": {"primary": {"$value": "#E11D48"}}},
                index_astro='<link href="https://fonts.googleapis.com/css2?family=Inter" rel="stylesheet"><div>no landmark</div>',
                astro_config='export default { site: "https://weak.example.org" };',
            )

            def fake_live(url: str) -> dict:
                if "weak" in url:
                    return {
                        "ok": True,
                        "light": {"surface": "#FFFFFF", "text": "#CCCCCC", "accent": "#E11D48", "contrastPassed": 3, "contrastFailed": 4, "worstRatio": 1.6, "failures": [{"selector": "p", "ratio": 1.6}]},
                        "dark": {"surface": "#FFFFFF", "text": "#CCCCCC", "accent": "#E11D48", "contrastPassed": 3, "contrastFailed": 4, "worstRatio": 1.6, "failures": []},
                        "hasDarkShift": False,
                        "smallTargets24": 2,
                        "smallTargets44": 6,
                        "mobileOverflowPx": 18,
                        "hasSkipLink": False,
                        "imagesMissingAlt": 1,
                        "unlabeledControls": 1,
                        "googleFontsDetected": True,
                        "hasReducedMotionCss": False,
                        "focusChecked": 3,
                        "focusVisible": 1,
                    }
                return {
                    "ok": True,
                    "light": {"surface": "#FFFFFF", "text": "#111827", "accent": "#1D4ED8", "contrastPassed": 12, "contrastFailed": 0, "worstRatio": 6.4, "failures": []},
                    "dark": {"surface": "#0F172A", "text": "#F8FAFC", "accent": "#60A5FA", "contrastPassed": 12, "contrastFailed": 0, "worstRatio": 7.1, "failures": []},
                    "hasDarkShift": True,
                    "smallTargets24": 0,
                    "smallTargets44": 0,
                    "mobileOverflowPx": 0,
                    "hasSkipLink": True,
                    "imagesMissingAlt": 0,
                    "unlabeledControls": 0,
                    "googleFontsDetected": False,
                    "hasReducedMotionCss": True,
                    "focusChecked": 3,
                    "focusVisible": 3,
                }

            payload = ui_audit.audit_portfolio(
                [good, weak],
                live=True,
                live_runner=lambda _u: fake_live("weak" if "weak" in _u else "good"),
            )
            # Note: both fixtures share https://demo.example.org; assert schema + worst-first by passing site names via url_override below.
            self.assertEqual(payload["schema"], ui_audit.UI_PORTFOLIO_SCHEMA)
            self.assertEqual(payload["totals"]["sites_count"], 2)
            self.assertEqual(payload["sites"][0]["name"], "weak-site")
            self.assertLess(payload["sites"][0]["health_score"], payload["sites"][1]["health_score"])
            self.assertEqual(payload["totals"]["contrast_failures"], 8)
            self.assertEqual(payload["totals"]["small_targets_24"], 2)
            self.assertEqual(payload["totals"]["contrast_clean_sites"], 1)
            self.assertEqual(len(payload["adoption_matrix"]), 8)

            out_file = root / "ui-audit.v1.json"
            ui_audit.save_snapshot_atomic(payload, out_file)
            loaded = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual(loaded["schema"], ui_audit.UI_PORTFOLIO_SCHEMA)

    def test_brand_sheet_html_escapes_name_and_has_print_media(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = _make_astro_repo(
                root,
                "brand-demo",
                css=":root { --surface: #FFFFFF; --text: #111827; --accent: #1D4ED8; }",
            )
            report = ui_audit.audit_site(repo, live=False)
            report["brand"]["name"] = "brand<demo>"
            rendered = ui_audit.render_brand_sheet_html(report)
            self.assertIn("@media print", rendered)
            self.assertIn("brand&lt;demo&gt;", rendered)
            self.assertNotIn("brand<demo>", rendered)

    def test_resolve_bg_info_handles_semitransparent_inline_svg_and_photo_urls(self) -> None:
        js_path = Path(__file__).resolve().parent / "shipglows_ui_audit_playwright.js"
        source = js_path.read_text(encoding="utf-8")
        start = source.index("function resolveBgInfo(el)")
        end = source.index("function resolveBg(el)")
        fn_src = source[start:end]
        self.assertNotIn("else if (cs.backgroundImage", fn_src)
        self.assertIn("data:image\\/svg\\+xml", fn_src)

        node = shutil.which("node")
        if not node:
            return
        harness = f"""
const assert = require('node:assert/strict');
function parseRgba(s) {{
  const m = /^rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)(?:,\\s*([0-9.]+))?\\)$/.exec(s || '');
  if (!m) return null;
  return {{ r: +m[1], g: +m[2], b: +m[3], a: m[4] === undefined ? 1 : +m[4] }};
}}
function composite(fg, bg) {{
  const a = fg.a + bg.a * (1 - fg.a);
  return {{
    r: Math.round((fg.r * fg.a + bg.r * bg.a * (1 - fg.a)) / a),
    g: Math.round((fg.g * fg.a + bg.g * bg.a * (1 - fg.a)) / a),
    b: Math.round((fg.b * fg.a + bg.b * bg.a * (1 - fg.a)) / a),
    a,
  }};
}}
let styles = new Map();
function getComputedStyle(el) {{ return styles.get(el); }}
{fn_src}
const svgEl = {{ nodeType: 1, parentElement: null }};
styles.set(svgEl, {{ backgroundColor: 'rgba(15, 23, 42, 0.5)', backgroundImage: 'url("data:image/svg+xml,<svg></svg>")' }});
assert.equal(resolveBgInfo(svgEl).hasPhotoBg, false);

const photoEl = {{ nodeType: 1, parentElement: null }};
styles.set(photoEl, {{ backgroundColor: 'rgba(15, 23, 42, 0.5)', backgroundImage: 'url("/images/hero.webp")' }});
assert.equal(resolveBgInfo(photoEl).hasPhotoBg, true);
console.log('OK');
"""
        proc = subprocess.run([node, "-e", harness], capture_output=True, text=True, timeout=15)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), "OK")

    def test_extract_site_url_prefers_site_config_over_history(self) -> None:
        from unittest import mock

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            history_dir = root / "history"
            history_dir.mkdir(parents=True)
            history_file = history_dir / "audit-metrics.v1.jsonl"
            history_file.write_text(
                json.dumps({"site": "tsbrand", "url": "https://stale-ts.example"}) + "\n"
                + json.dumps({"site": "mjsbrand", "url": "https://stale-mjs.example"}) + "\n",
                encoding="utf-8",
            )
            fake_ui_history = history_dir / "ui-audit.v1.json"

            repo_ts = _make_astro_repo(
                root,
                "tsbrand",
                astro_config="export default { output: 'static' };\n",
            )
            (repo_ts / "site" / "src" / "config").mkdir(parents=True)
            (repo_ts / "site" / "src" / "config" / "site.ts").write_text(
                'export const SITE = { url: "https://tsbrand.fr" };\n',
                encoding="utf-8",
            )

            repo_mjs = _make_astro_repo(
                root,
                "mjsbrand",
                astro_config="export default { output: 'static' };\n",
            )
            (repo_mjs / "site" / "src" / "config").mkdir(parents=True)
            (repo_mjs / "site" / "src" / "config" / "site.mjs").write_text(
                "export const siteDomain = 'mjsbrand.fr';\nexport const siteHost = `www.${siteDomain}`;\n",
                encoding="utf-8",
            )

            with mock.patch.object(ui_audit, "resolve_history_path", return_value=fake_ui_history):
                self.assertEqual(ui_audit._extract_site_url(repo_ts / "site"), "https://tsbrand.fr")
                self.assertEqual(ui_audit._extract_site_url(repo_mjs / "site"), "https://www.mjsbrand.fr")

    def test_parse_rgba_and_gradient_stops_support_css_color_4(self) -> None:
        js_path = Path(__file__).resolve().parent / "shipglows_ui_audit_playwright.js"
        source = js_path.read_text(encoding="utf-8")
        parse_start = source.index("const colorCache = new Map();")
        parse_end = source.index("function composite(fg, bg)")
        parse_src = source[parse_start:parse_end]

        bg_start = source.index("function resolveBgInfo(el)")
        bg_end = source.index("function resolveBg(el)")
        bg_src = source[bg_start:bg_end]

        node = shutil.which("node")
        if node:
            harness = f"""
const assert = require('node:assert/strict');
const fakePixels = new Map([
  ['oklch(0.145 0 0)', [10, 10, 10, 255]],
  ['oklab(0.6 0.1 -0.1)', [130, 120, 200, 255]],
  ['color(srgb 0.2 0.4 0.6 / 0.5)', [51, 102, 153, 128]],
]);
const CSS = {{ supports: (prop, val) => prop === 'color' && fakePixels.has(val) }};
let lastFill = null;
const ctx = {{
  clearRect() {{}},
  set fillStyle(v) {{ lastFill = v; }},
  fillRect() {{}},
  getImageData() {{
    const d = fakePixels.get(lastFill) || [0, 0, 0, 0];
    return {{ data: d }};
  }},
}};
const document = {{ createElement: () => ({{ width: 0, height: 0, getContext: () => ctx }}) }};
function composite(fg, bg) {{
  const a = fg.a + bg.a * (1 - fg.a);
  if (a <= 0) return {{ r: 255, g: 255, b: 255, a: 1 }};
  return {{
    r: (fg.r * fg.a + bg.r * bg.a * (1 - fg.a)) / a,
    g: (fg.g * fg.a + bg.g * bg.a * (1 - fg.a)) / a,
    b: (fg.b * fg.a + bg.b * bg.a * (1 - fg.a)) / a,
    a,
  }};
}}
{parse_src}
let styles = new Map();
function getComputedStyle(el) {{ return styles.get(el); }}
{bg_src}
assert.deepEqual(parseRgba('transparent'), {{ r: 0, g: 0, b: 0, a: 0 }});
assert.deepEqual(parseRgba('rgb(10 20 30 / 50%)'), {{ r: 10, g: 20, b: 30, a: 0.5 }});
assert.deepEqual(parseRgba('oklch(0.145 0 0)'), {{ r: 10, g: 10, b: 10, a: 1 }});
assert.deepEqual(parseRgba('oklab(0.6 0.1 -0.1)'), {{ r: 130, g: 120, b: 200, a: 1 }});
assert.deepEqual(parseRgba('color(srgb 0.2 0.4 0.6 / 0.5)'), {{ r: 51, g: 102, b: 153, a: 0.502 }});
assert.equal(parseRgba('not-a-color'), null);

const gradEl = {{ nodeType: 1, parentElement: null }};
styles.set(gradEl, {{
  backgroundColor: 'transparent',
  backgroundImage: 'linear-gradient(oklch(0.145 0 0), oklab(0.6 0.1 -0.1))',
}});
const info = resolveBgInfo(gradEl);
assert.equal(info.hasPhotoBg, false);
assert.equal(Math.round(info.color.r), 10);
assert.equal(Math.round(info.color.g), 10);
assert.equal(Math.round(info.color.b), 10);
console.log('OK');
"""
            proc = subprocess.run([node, "-e", harness], capture_output=True, text=True, timeout=15)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stdout.strip(), "OK")

        # Real headless Chromium smoke test when local Playwright is installed.
        try:
            node_path, pkg_json = ui_audit._discover_node_playwright_runtime()
        except ui_audit.UiAuditError:
            return
        html_doc = (
            "data:text/html;charset=utf-8,"
            "<!doctype html><html lang='fr'><head><meta charset='utf-8'></head>"
            "<body style='margin:0;background:oklch(0.2 0.04 250);color:oklch(0.95 0.02 250)'>"
            "<main><h1 style='color:oklch(0.95 0.02 250)'>Titre</h1>"
            "<p style='color:color(srgb 0.9 0.92 0.95)'>Texte lisible</p>"
            "<a href='%23main' style='color:oklab(0.85 -0.05 -0.08)'>Lien</a></main></body></html>"
        )
        proc = subprocess.run(
            [str(node_path), str(js_path), str(pkg_json)],
            input=json.dumps({"url": html_doc, "timeoutMs": 15000}),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        if proc.returncode != 0:
            payload = json.loads(proc.stdout) if proc.stdout.strip().startswith("{") else {}
            if payload.get("code") == "playwright_browser_unavailable":
                return
            self.fail(f"Playwright probe failed: {proc.stdout} {proc.stderr}")
        payload = json.loads(proc.stdout)
        self.assertTrue(payload["ok"])
        self.assertNotEqual(payload["light"]["surface"], "#FFFFFF")
        self.assertNotEqual(payload["light"]["text"], "#000000")
        self.assertIsNotNone(payload["light"]["accent"])
        self.assertEqual(payload["light"]["contrastFailed"], 0)
        self.assertGreaterEqual(payload["light"]["contrastPassed"], 3)

    def test_static_token_parsing_avoids_false_positives(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            css = """
            :root {
              --site-bg: #F6F1E8;
              --site-surface-muted: #F1E8DC;
              --muted: #EDE9E3;
              --site-text: #201B18;
              --site-muted: #6B6054;
              --site-accent: #176B5A;
              --live-brand: #FF0000;
              --btn-primary-bg: #111827;
              --btn-primary-text: #FFFFFF;
              --site-link-underline: #E8843C;
              --sg-dark-surface-raised: #19221B;
              --sg-dark-outline: #657367;
              --sg-font-display: var(--font-space-grotesk);
              --font-family-body: "Inter", sans-serif;
            }
            """
            repo = _make_astro_repo(root, "false-pos", css=css)
            report = ui_audit.audit_site(repo, live=False)
            light = report["brand"]["light_palette"]
            self.assertEqual(light["surface"], "#F6F1E8")
            self.assertEqual(light["text"], "#201B18")
            self.assertEqual(light["text_muted"], "#6B6054")
            self.assertEqual(light["accent"], "#176B5A")
            self.assertIsNone(light["surface_raised"])
            self.assertIsNone(light["border"])
            self.assertIsNone(report["brand"]["font_heading"])
            self.assertEqual(report["brand"]["font_body"], "Inter")

            # Also verify shadcn --muted alone never leaks into text_muted.
            repo_muted = _make_astro_repo(
                root,
                "shadcn-muted",
                css=":root { --background: #FFFFFF; --foreground: #111827; --muted: #F4F4F5; --live-brand: #FF0000; --btn-primary-bg: #111827; }",
            )
            r_muted = ui_audit.audit_site(repo_muted, live=False)
            self.assertIsNone(r_muted["brand"]["light_palette"]["text_muted"])
            self.assertIsNone(r_muted["brand"]["light_palette"]["accent"])
            self.assertIsNone(r_muted["brand"]["dark_palette"]["surface"])

    def test_dark_first_root_with_explicit_light_and_top_level_index_css(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            css = """
            :root {
              --site-bg: #1A110B;
              --site-surface-strong: #2A1A0E;
              --site-text: #FEF3E2;
              --site-muted: #D6C4AE;
              --site-accent: #F4AE52;
              --site-font-display: "Fraunces", serif;
            }
            :root[data-theme="light"] {
              --site-bg: #FFF2E1;
              --site-surface-strong: #FFF9F0;
              --site-text: #2E2318;
              --site-muted: #6B5642;
              --site-accent: #8E4413;
            }
            html[data-theme="light"] body[data-admin-shell="true"] {
              --site-bg: #F5F5F4;
              --site-text: #202124;
            }
            :root:not([data-theme="light"]) {
              --site-bg: #121212;
            }
            """
            repo = _make_astro_repo(root, "dark-first", css=css)
            report = ui_audit.audit_site(repo, live=False)
            self.assertEqual(report["brand"]["light_palette"]["surface"], "#FFF2E1")
            self.assertEqual(report["brand"]["dark_palette"]["surface"], "#1A110B")
            self.assertEqual(report["brand"]["font_heading"], "Fraunces")

            repo_idx = _make_astro_repo(root, "top-index", css="")
            (repo_idx / "site" / "src" / "styles" / "tokens.css").unlink()
            (repo_idx / "site" / "src" / "index.css").write_text(
                ":root { --sg-surface: #F9FAFB; --sg-text: #1D2530; --sg-text-muted: #627084; --sg-accent: #0C7497; }",
                encoding="utf-8",
            )
            r_idx = ui_audit.audit_site(repo_idx, live=False)
            self.assertEqual(r_idx["brand"]["light_palette"]["surface"], "#F9FAFB")
            self.assertEqual(r_idx["brand"]["light_palette"]["accent"], "#0C7497")

    def test_favicon_missing_and_stock_placeholder_penalize_and_logo_path_captured(self) -> None:
        import hashlib
        from unittest import mock
        import project_favicon_audit as favicon_audit

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ok_repo = _make_astro_repo(
                root,
                "fav-ok",
                css=":root { --sg-surface: #FFFFFF; --sg-text: #111827; --sg-accent: #1D4ED8; } :focus-visible { outline: 2px solid #1D4ED8; } @media (prefers-reduced-motion: reduce) {}",
                with_authority=True,
                with_brand_sheet=True,
                with_astro_ui=True,
                with_favicon=True,
                index_astro='<a href="#main-content">Aller au contenu</a><main id="main-content"></main>',
            )
            ok_report = ui_audit.audit_site(ok_repo, live=False)
            self.assertTrue(ok_report["favicon"]["has_real_favicon"])
            self.assertTrue(ok_report["favicon"]["has_canonical_master"])
            self.assertIn("shipglows_data/branding/assets/logo/favicon.svg", ok_report["brand"]["logo_paths"])
            self.assertIn("Favicon :", ui_audit._render_markdown_site(ok_report))

            missing_repo = _make_astro_repo(
                root,
                "fav-missing",
                css=":root { --sg-surface: #FFFFFF; --sg-text: #111827; --sg-accent: #1D4ED8; } :focus-visible { outline: 2px solid #1D4ED8; } @media (prefers-reduced-motion: reduce) {}",
                with_authority=True,
                with_brand_sheet=True,
                with_astro_ui=True,
                with_favicon=False,
                index_astro='<a href="#main-content">Aller au contenu</a><main id="main-content"></main>',
            )
            missing_report = ui_audit.audit_site(missing_repo, live=False)
            self.assertFalse(missing_report["favicon"]["has_real_favicon"])
            self.assertEqual(missing_report["health_score"], ok_report["health_score"] - 6)
            self.assertIn("Favicon de marque manquant", missing_report["priority_issues"])

            stock_repo = _make_astro_repo(
                root,
                "fav-stock",
                css=":root { --sg-surface: #FFFFFF; --sg-text: #111827; --sg-accent: #1D4ED8; } :focus-visible { outline: 2px solid #1D4ED8; } @media (prefers-reduced-motion: reduce) {}",
                with_authority=True,
                with_brand_sheet=True,
                with_astro_ui=True,
                with_favicon=False,
                index_astro='<a href="#main-content">Aller au contenu</a><main id="main-content"></main>',
            )
            fake_stock = b"\x89PNG\r\n\x1a\nstock-vite-logo"
            fake_hash = hashlib.sha256(fake_stock).hexdigest()
            pub = stock_repo / "site" / "public"
            pub.mkdir(parents=True, exist_ok=True)
            (pub / "logo.png").write_bytes(fake_stock)
            with mock.patch.dict(favicon_audit.STOCK_PLACEHOLDER_SHA256, {fake_hash: "Vite stock logo.png"}):
                stock_report = ui_audit.audit_site(stock_repo, live=False)
            self.assertEqual(stock_report["health_score"], ok_report["health_score"] - 10)
            self.assertTrue(stock_report["is_priority"])
            self.assertEqual(len(stock_report["favicon"]["stock_placeholders"]), 1)
            self.assertTrue(any("Icône par défaut Flutter/Vite" in i for i in stock_report["priority_issues"]))

    def test_responsive_sweep_scoring_markdown_and_legacy_fallback(self) -> None:
        base_report = {
            "name": "resp-demo",
            "brand": {"primary_colors": [], "font_heading": "Inter", "font_body": "Inter"},
            "governance": {
                "has_design_system_authority": True,
                "has_brand_sheet": True,
                "has_visual_identity": True,
            },
            "static_a11y": {},
            "drift": {"defects": 0},
            "favicon": {"has_real_favicon": True, "stock_placeholders": [], "status": "ok", "master_path": "favicon.svg"},
        }
        base_live = {
            "ok": True,
            "light": {"contrastFailed": 0},
            "dark": {"contrastFailed": 0},
            "smallTargets24": 0,
            "smallTargets44": 0,
            "mobileOverflowPx": 0,
            "hasSkipLink": True,
            "imagesMissingAlt": 0,
            "unlabeledControls": 0,
            "googleFontsDetected": False,
            "hasReducedMotionCss": True,
            "focusChecked": 3,
            "focusVisible": 3,
        }

        clean_report = {
            **base_report,
            "live": {
                **base_live,
                "responsiveSweep": [
                    {"key": "reflow320", "width": 320, "height": 640, "overflowPx": 0, "clippedCount": 0, "navWrapped": False},
                    {"key": "mobile", "width": 390, "height": 844, "overflowPx": 0, "clippedCount": 0, "navWrapped": False},
                    {"key": "tablet", "width": 768, "height": 1024, "overflowPx": 0, "clippedCount": 0, "navWrapped": False},
                    {"key": "laptop", "width": 1024, "height": 768, "overflowPx": 0, "clippedCount": 0, "navWrapped": False},
                    {"key": "desktop", "width": 1366, "height": 900, "overflowPx": 0, "clippedCount": 0, "navWrapped": False},
                ],
                "desktopNavWrapped": False,
            },
        }
        clean_score, _, clean_issues, clean_insight = ui_audit._score_and_insight(clean_report)
        self.assertEqual(clean_score, 100)
        self.assertEqual(clean_issues, [])
        clean_report.update({"health_score": clean_score, "is_priority": False, "priority_issues": clean_issues, "insight": clean_insight})
        self.assertIn("- Responsive (320/390/768/1024/1366px) : propre", ui_audit._render_markdown_site(clean_report))

        broken_report = {
            **base_report,
            "live": {
                **base_live,
                "responsiveSweep": [
                    {"key": "reflow320", "width": 320, "height": 640, "overflowPx": 48, "clippedCount": 2, "navWrapped": False},
                    {"key": "mobile", "width": 390, "height": 844, "overflowPx": 0, "clippedCount": 1, "navWrapped": False},
                    {"key": "tablet", "width": 768, "height": 1024, "overflowPx": 22, "clippedCount": 0, "navWrapped": False},
                    {"key": "laptop", "width": 1024, "height": 768, "overflowPx": 0, "clippedCount": 0, "navWrapped": True},
                    {"key": "desktop", "width": 1366, "height": 900, "overflowPx": 0, "clippedCount": 0, "navWrapped": False},
                ],
                "desktopNavWrapped": True,
            },
        }
        broken_score, _, broken_issues, broken_insight = ui_audit._score_and_insight(broken_report)
        # 100 - 14 (multi-width overflow) - min(10, 4 + 3*2) (clipped=3) - 4 (nav wrap) = 72
        self.assertEqual(broken_score, 72)
        self.assertTrue(any("Débordement horizontal (320px, 768px, max 48px)" in i for i in broken_issues))
        self.assertTrue(any("3 élément(s) coupé(s)" in i for i in broken_issues))
        self.assertTrue(any("Navigation d’en-tête sur plusieurs lignes" in i for i in broken_issues))
        broken_report.update({"health_score": broken_score, "is_priority": True, "priority_issues": broken_issues, "insight": broken_insight})
        md = ui_audit._render_markdown_site(broken_report)
        self.assertIn("- Responsive (320/390/768/1024/1366px) :", md)
        self.assertIn("débordement (320px, 768px)", md)
        self.assertIn("3 élément(s) coupé(s)", md)
        self.assertIn("en-tête sur plusieurs lignes", md)

        legacy_report = {
            **base_report,
            "live": {**base_live, "mobileOverflowPx": 18},
        }
        legacy_score, _, legacy_issues, legacy_insight = ui_audit._score_and_insight(legacy_report)
        self.assertEqual(legacy_score, 90)
        self.assertIn("Débordement horizontal mobile (18px)", legacy_issues)
        legacy_report.update({"health_score": legacy_score, "is_priority": False, "priority_issues": legacy_issues, "insight": legacy_insight})
        self.assertNotIn("Responsive (320/390/768/1024/1366px)", ui_audit._render_markdown_site(legacy_report))

    def test_playwright_responsive_sweep_clean_and_masked_overflow(self) -> None:
        js_path = Path(__file__).resolve().parent / "shipglows_ui_audit_playwright.js"
        try:
            node_path, pkg_json = ui_audit._discover_node_playwright_runtime()
        except ui_audit.UiAuditError:
            return

        def run_probe(html_doc: str) -> dict | None:
            proc = subprocess.run(
                [str(node_path), str(js_path), str(pkg_json)],
                input=json.dumps({"url": html_doc, "timeoutMs": 15000}),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            if proc.returncode != 0:
                payload = json.loads(proc.stdout) if proc.stdout.strip().startswith("{") else {}
                if payload.get("code") == "playwright_browser_unavailable":
                    return None
                self.fail(f"Playwright probe failed: {proc.stdout} {proc.stderr}")
            return json.loads(proc.stdout)

        from urllib.parse import quote

        clean_doc = (
            "<!doctype html><html lang='fr'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<style>"
            "body{margin:0;font-family:sans-serif;background:#fff;color:#111}"
            "header{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:12px 16px}"
            "nav{display:flex;flex-wrap:wrap;gap:12px}"
            "main{padding:16px;max-width:960px;margin:0 auto}"
            ".grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:16px}"
            ".card{padding:16px;border:1px solid #ddd}"
            "</style></head>"
            "<body><header><strong>Marque</strong><nav>"
            "<a href='#a'>Offre</a><a href='#b'>Tarifs</a><a href='#c'>Guides</a>"
            "</nav></header><main><h1>Accueil</h1>"
            "<div class='grid'><article class='card'><h2>Un</h2></article>"
            "<article class='card'><h2>Deux</h2></article></div></main></body></html>"
        )
        clean_payload = run_probe("data:text/html;charset=utf-8," + quote(clean_doc, safe=""))
        if clean_payload is None:
            return
        self.assertTrue(clean_payload["ok"])
        self.assertTrue(clean_payload["landmarks"]["header"])
        self.assertTrue(clean_payload["landmarks"]["main"])
        sweep = clean_payload["responsiveSweep"]
        self.assertEqual([v["width"] for v in sweep], [320, 390, 768, 1024, 1366])
        self.assertEqual(clean_payload["responsiveOverflowViewports"], [])
        self.assertEqual(clean_payload["responsiveClippedCount"], 0)
        self.assertFalse(clean_payload["desktopNavWrapped"])

        masked_doc = (
            "<!doctype html><html lang='fr' style='overflow-x:hidden'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<style>html,body{margin:0;overflow-x:hidden;background:#fff;color:#111}"
            "#wide-cta{display:block;width:520px;height:48px}</style></head>"
            "<body><main><button id='wide-cta'>Action beaucoup trop large</button></main></body></html>"
        )
        masked_payload = run_probe("data:text/html;charset=utf-8," + quote(masked_doc, safe=""))
        self.assertIsNotNone(masked_payload)
        assert masked_payload is not None
        self.assertTrue(masked_payload["landmarks"]["main"])
        by_width = {v["width"]: v for v in masked_payload["responsiveSweep"]}
        self.assertEqual(by_width[320]["overflowPx"], 0)
        self.assertEqual(by_width[390]["overflowPx"], 0)
        self.assertGreaterEqual(by_width[320]["clippedCount"], 1)
        self.assertGreaterEqual(by_width[390]["clippedCount"], 1)
        self.assertEqual(by_width[768]["clippedCount"], 0)
        self.assertEqual(by_width[1024]["clippedCount"], 0)
        self.assertEqual(by_width[1366]["clippedCount"], 0)


if __name__ == "__main__":
    unittest.main()
