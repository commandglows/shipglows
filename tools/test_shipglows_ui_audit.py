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


if __name__ == "__main__":
    unittest.main()
