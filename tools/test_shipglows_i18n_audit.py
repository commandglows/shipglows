#!/usr/bin/env python3
"""Unit tests for tools/shipglows_i18n_audit.py."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import shipglows_i18n_audit as audit  # noqa: E402

FIXED_NOW = datetime(2026, 12, 22, 12, 0, 0, tzinfo=timezone.utc)


def _write_files(root: Path, files: dict[str, str]) -> Path:
    for rel, content in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    return root


class ShipGlowsI18nAuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="sg-i18n-audit-test-")
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_compliant_shared_bilingual_site_scores_100_ready(self) -> None:
        repo = _write_files(
            self.root / "compliant",
            {
                "site/package.json": json.dumps(
                    {
                        "name": "compliant",
                        "dependencies": {
                            "astro": "^7.5.2",
                            "@shipglows/astro-i18n": "link:../../shipglows-astro-engine/packages/i18n",
                        },
                    }
                ),
                "site/src/i18n.config.ts": (
                    "import { defineI18nConfig } from '@shipglows/astro-i18n';\n"
                    "export const i18n = defineI18nConfig({\n"
                    "  locales: { en: {}, fr: {} },\n"
                    "  defaultLocale: 'en',\n"
                    "  routes: [\n"
                    "    { en: '/', fr: '/fr' },\n"
                    "    { en: '/privacy', fr: '/fr/confidentialite', legacy: { fr: ['/fr/privacy'] } },\n"
                    "  ],\n"
                    "});\n"
                ),
                "site/astro.config.mjs": (
                    "import { astroRedirects, sitemapLinks } from '@shipglows/astro-i18n';\n"
                    "import { i18n } from './src/i18n.config.ts';\n"
                    "export default {\n"
                    "  output: 'static',\n"
                    "  i18n: { defaultLocale: 'en', locales: ['en', 'fr'], routing: { prefixDefaultLocale: false } },\n"
                    "  redirects: { ...astroRedirects(i18n) },\n"
                    "  integrations: [sitemap({ serialize: (item) => ({ ...item, links: sitemapLinks(i18n, '/', { site: 'https://x.com' }) }) })],\n"
                    "};\n"
                ),
                "site/src/layouts/BaseLayout.astro": (
                    "---\n"
                    "import { alternates } from '@shipglows/astro-i18n';\n"
                    "import LanguageSelector from '@shipglows/astro-i18n/LanguageSelector.astro';\n"
                    "import { i18n } from '../i18n.config';\n"
                    "const alts = alternates(i18n, Astro.url.pathname, { site: Astro.site });\n"
                    "---\n"
                    "<html lang='en'><head></head><body><LanguageSelector config={i18n} /></body></html>\n"
                ),
                "site/src/content/articles/en/hello.md": (
                    "---\ntranslationKey: hello\ntitle: Hello\ndraft: false\n---\nBody\n"
                ),
                "site/src/content/articles/fr/bonjour.md": (
                    "---\ntranslationKey: hello\ntitle: Bonjour\ndraft: false\n---\nCorps\n"
                ),
            },
        )
        report = audit.audit_site(repo, now=FIXED_NOW)
        self.assertEqual(report["mode"], "multilingual")
        self.assertEqual(report["status"], "ready")
        self.assertEqual(report["health_score"], 100)
        self.assertTrue(report["uses_shared_package"])
        self.assertTrue(report["uses_define_i18n_config"])
        self.assertTrue(report["uses_shared_language_selector"])
        self.assertTrue(report["uses_shared_alternates"])
        self.assertTrue(report["has_hreflang_in_html"])
        self.assertTrue(report["has_x_default"])
        self.assertTrue(report["has_sitemap_hreflang"])
        self.assertTrue(report["unprefixed_default_ok"])
        self.assertEqual(report["declared_routes_count"], 2)
        self.assertEqual(report["paired_routes_count"], 2)
        self.assertEqual(report["incomplete_routes_count"], 0)
        self.assertEqual(report["articles_parity_pct"], 100)
        self.assertEqual(report["articles_missing_count"], 0)
        self.assertEqual(report["legacy_routes_defined_count"], 1)
        self.assertFalse(report["unwired_legacy_redirects"])

    def test_prefixed_default_locale_violation_is_critical(self) -> None:
        repo = _write_files(
            self.root / "prefixed-default",
            {
                "site/package.json": json.dumps({"name": "prefixed-default", "dependencies": {"astro": "^7.5.2"}}),
                "site/astro.config.mjs": (
                    "export default {\n"
                    "  i18n: { defaultLocale: 'fr', locales: ['fr', 'en'], routing: { prefixDefaultLocale: true } },\n"
                    "};\n"
                ),
                "site/src/pages/fr/blog.astro": "<html></html>\n",
                "site/src/pages/en/blog.astro": "<html></html>\n",
                "site/src/layouts/Base.astro": "<html lang='fr'><link rel='alternate' hreflang='fr' href='/' /></html>\n",
            },
        )
        report = audit.audit_site(repo, now=FIXED_NOW)
        self.assertEqual(report["status"], "critical")
        self.assertFalse(report["unprefixed_default_ok"])
        self.assertTrue(report["prefix_default_locale_true"])
        self.assertEqual(report["default_locale_prefixed_pages_count"], 1)
        self.assertTrue(any("préfixée" in msg for msg in report["critical_issues"]))

    def test_custom_multilingual_partial_article_parity_and_missing_x_default(self) -> None:
        repo = _write_files(
            self.root / "partial",
            {
                "site/package.json": json.dumps({"name": "partial", "dependencies": {"astro": "^7.5.2"}}),
                "site/src/lib/i18n.ts": (
                    "export const locales = ['en', 'fr'] as const;\n"
                    "export const defaultLocale = 'en';\n"
                ),
                "site/src/layouts/Base.astro": (
                    "<html lang='en'><link rel='alternate' hreflang='en' href='/en' /></html>\n"
                ),
                "site/src/pages/index.astro": "<h1>Home</h1>\n",
                "site/src/pages/about.astro": "<h1>About</h1>\n",
                "site/src/pages/fr/index.astro": "<h1>Accueil</h1>\n",
                "site/src/content/articles/en/_content-library.md": "---\ntitle: Index\n---\n",
                "site/src/content/articles/en/a1.md": "---\ntranslationKey: a1\ndraft: false\n---\n",
                "site/src/content/articles/en/a2.md": "---\ntranslationKey: a2\ndraft: false\n---\n",
                "site/src/content/articles/en/a3.md": "---\ntranslationKey: a3\ndraft: false\n---\n",
                "site/src/content/articles/en/a4.md": "---\ntranslationKey: a4\ndraft: false\n---\n",
                "site/src/content/articles/en/a5.md": "---\ntranslationKey: a5\ndraft: false\n---\n",
                "site/src/content/articles/fr/a1.md": "---\ntranslationKey: a1\ndraft: false\n---\n",
                "site/src/content/articles/fr/a2.md": "---\ntranslationKey: a2\ndraft: true\n---\n",
                "site/src/content/articles/en/hub.md": "---\nhubFor: seo\ntitle: Hub\n---\n",
            },
        )
        report = audit.audit_site(repo, now=FIXED_NOW)
        self.assertEqual(report["mode"], "multilingual")
        self.assertEqual(report["status"], "critical")
        self.assertFalse(report["has_x_default"])
        self.assertEqual(report["articles_total_groups"], 5)
        self.assertEqual(report["articles_paired_count"], 1)
        self.assertEqual(report["articles_missing_count"], 4)
        self.assertEqual(report["articles_parity_pct"], 20)
        self.assertEqual(report["articles_draft_mismatch_count"], 1)
        self.assertEqual(len(report["articles_missing_translations"]), 4)
        self.assertEqual(report["route_parity_gap"], 1)

    def test_generic_define_i18n_config_and_stem_and_alternate_slug_pairing(self) -> None:
        repo = _write_files(
            self.root / "generic",
            {
                "site/package.json": json.dumps(
                    {
                        "name": "generic",
                        "dependencies": {
                            "astro": "^7.5.2",
                            "@shipglows/astro-i18n": "link:../../shipglows-astro-engine/packages/i18n",
                        },
                    }
                ),
                "site/src/i18n.config.ts": (
                    "import { defineI18nConfig, type I18nConfig } from '@shipglows/astro-i18n';\n"
                    "const i18nNarrow = defineI18nConfig<'en' | 'fr'>({\n"
                    "  locales: { en: {}, fr: {} },\n"
                    "  defaultLocale: 'en',\n"
                    "  routes: [\n"
                    "    { en: '/', fr: '/fr' },\n"
                    "    { en: '/about', fr: '/fr/a-propos', legacy: { fr: ['/fr/about'] } },\n"
                    "  ],\n"
                    "});\n"
                    "export const i18n = i18nNarrow as I18nConfig;\n"
                ),
                "site/src/layouts/Base.astro": (
                    "---\n"
                    "import { alternates } from '@shipglows/astro-i18n';\n"
                    "import LanguageSelector from '@shipglows/astro-i18n/LanguageSelector.astro';\n"
                    "const alts = alternates(i18n, '/');\n"
                    "---\n"
                    "<html lang='en'><LanguageSelector config={i18n} /></html>\n"
                ),
                "site/src/content/articles/en/shared-stem.md": "---\ntitle: Shared\ndraft: false\n---\n",
                "site/src/content/articles/fr/shared-stem.md": "---\ntitle: Partagé\ndraft: false\n---\n",
                "site/src/content/articles/en/english-slug.md": (
                    "---\ntitle: EN\nalternateSlug: slug-francais\ndraft: false\n---\n"
                ),
                "site/src/content/articles/fr/slug-francais.md": (
                    "---\ntitle: FR\nalternateSlug: english-slug\ndraft: false\n---\n"
                ),
            },
        )
        report = audit.audit_site(repo, now=FIXED_NOW)
        self.assertTrue(report["uses_define_i18n_config"])
        self.assertEqual(report["configured_locales"], ["en", "fr"])
        self.assertEqual(report["declared_routes_count"], 2)
        self.assertEqual(report["paired_routes_count"], 2)
        self.assertEqual(report["articles_total_groups"], 2)
        self.assertEqual(report["articles_paired_count"], 2)
        self.assertEqual(report["articles_parity_pct"], 100)
        self.assertTrue(report["unwired_legacy_redirects"])

    def test_staged_site_and_monolingual_site(self) -> None:
        staged = _write_files(
            self.root / "staged",
            {
                "site/package.json": json.dumps(
                    {
                        "name": "staged",
                        "dependencies": {
                            "astro": "^7.5.2",
                            "@shipglows/astro-i18n": "link:../../shipglows-astro-engine/packages/i18n",
                        },
                    }
                ),
                "site/src/i18n.config.ts": (
                    "import { defineI18nConfig } from '@shipglows/astro-i18n';\n"
                    "export const i18n = defineI18nConfig({\n"
                    "  locales: { fr: {}, en: {}, es: {} },\n"
                    "  defaultLocale: 'fr',\n"
                    "  published: ['fr'],\n"
                    "  routes: [],\n"
                    "});\n"
                ),
                "site/src/content/articles/fr/un.md": "---\ntitle: Un\ndraft: false\n---\n",
            },
        )
        r_staged = audit.audit_site(staged, now=FIXED_NOW)
        self.assertEqual(r_staged["mode"], "staged")
        self.assertEqual(r_staged["status"], "staged")
        self.assertEqual(r_staged["health_score"], 95)
        self.assertEqual(r_staged["published_locales"], ["fr"])
        self.assertEqual(r_staged["configured_locales"], ["fr", "en", "es"])
        self.assertEqual(r_staged["critical_issues"], [])

        mono = _write_files(
            self.root / "mono",
            {
                "site/package.json": json.dumps({"name": "mono", "dependencies": {"astro": "^7.5.2"}}),
                "site/src/pages/index.astro": "<html></html>\n",
                "site/src/content/articles/fr/guide.md": "---\ntitle: Guide\ndraft: false\n---\n",
            },
        )
        r_mono = audit.audit_site(mono, now=FIXED_NOW)
        self.assertEqual(r_mono["mode"], "monolingual")
        self.assertEqual(r_mono["status"], "monolingual")
        self.assertIsNone(r_mono["health_score"])
        self.assertTrue(all(v == "not_applicable" for v in r_mono["adoption_status"].values()))

    def test_incomplete_routes_and_temporary_vercel_redirect(self) -> None:
        repo = _write_files(
            self.root / "incomplete",
            {
                "site/package.json": json.dumps(
                    {
                        "name": "incomplete",
                        "dependencies": {
                            "astro": "^7.5.2",
                            "@shipglows/astro-i18n": "link:../../shipglows-astro-engine/packages/i18n",
                        },
                    }
                ),
                "site/src/i18n.config.ts": (
                    "import { defineI18nConfig } from '@shipglows/astro-i18n';\n"
                    "export const i18n = defineI18nConfig({\n"
                    "  locales: { en: {}, fr: {} },\n"
                    "  defaultLocale: 'en',\n"
                    "  routes: [\n"
                    "    { en: '/', fr: '/fr' },\n"
                    "    { en: '/solo' },\n"
                    "  ],\n"
                    "});\n"
                ),
                "site/vercel.json": json.dumps(
                    {
                        "redirects": [
                            {"source": "/fr/old", "destination": "/fr/new", "permanent": False},
                        ]
                    }
                ),
                "site/src/layouts/Base.astro": (
                    "---\n"
                    "import { alternates } from '@shipglows/astro-i18n';\n"
                    "import LanguageSelector from '@shipglows/astro-i18n/LanguageSelector.astro';\n"
                    "const alts = alternates(i18n, '/');\n"
                    "---\n"
                    "<html lang='en'><LanguageSelector config={i18n} /></html>\n"
                ),
            },
        )
        report = audit.audit_site(repo, now=FIXED_NOW)
        self.assertEqual(report["incomplete_routes_count"], 1)
        self.assertEqual(report["route_parity_pct"], 50)
        self.assertEqual(len(report["temporary_i18n_redirects"]), 1)
        self.assertEqual(report["status"], "warning")

    def test_portfolio_ranking_matrix_markdown_and_persistence(self) -> None:
        ws = self.root / "ws"
        _write_files(
            ws / "bad",
            {
                "site/package.json": json.dumps({"name": "bad", "dependencies": {"astro": "^7.5.2"}}),
                "site/astro.config.mjs": (
                    "export default { i18n: { defaultLocale: 'fr', locales: ['fr', 'en'], routing: { prefixDefaultLocale: true } } };\n"
                ),
                "site/src/pages/fr/index.astro": "<html></html>\n",
            },
        )
        _write_files(
            ws / "mono",
            {
                "site/package.json": json.dumps({"name": "mono", "dependencies": {"astro": "^7.5.2"}}),
                "site/src/pages/index.astro": "<html></html>\n",
            },
        )
        _write_files(
            ws / "good",
            {
                "site/package.json": json.dumps(
                    {
                        "name": "good",
                        "dependencies": {
                            "astro": "^7.5.2",
                            "@shipglows/astro-i18n": "link:../../shipglows-astro-engine/packages/i18n",
                        },
                    }
                ),
                "site/src/i18n.config.ts": (
                    "import { defineI18nConfig } from '@shipglows/astro-i18n';\n"
                    "export const i18n = defineI18nConfig({\n"
                    "  locales: { en: {}, fr: {} },\n"
                    "  defaultLocale: 'en',\n"
                    "  routes: [{ en: '/', fr: '/fr' }],\n"
                    "});\n"
                ),
                "site/astro.config.mjs": (
                    "import { astroRedirects, sitemapLinks } from '@shipglows/astro-i18n';\n"
                    "export default { i18n: { defaultLocale: 'en', locales: ['en', 'fr'], routing: { prefixDefaultLocale: false } } };\n"
                ),
                "site/src/layouts/Base.astro": (
                    "---\n"
                    "import { alternates } from '@shipglows/astro-i18n';\n"
                    "import LanguageSelector from '@shipglows/astro-i18n/LanguageSelector.astro';\n"
                    "const alts = alternates(i18n, '/');\n"
                    "---\n"
                    "<html lang='en'><LanguageSelector config={i18n} /></html>\n"
                ),
            },
        )

        snapshot_file = self.root / "history" / "i18n-audit.v1.json"
        old_env = os.environ.get(audit.I18N_AUDIT_HISTORY_ENV)
        os.environ[audit.I18N_AUDIT_HISTORY_ENV] = str(snapshot_file)
        try:
            self.assertEqual(audit._legacy_main(["portfolio", "--workspace", str(ws)], now=FIXED_NOW), 0)
            self.assertFalse(snapshot_file.exists())

            self.assertEqual(audit._legacy_main(["portfolio", "--workspace", str(ws), "--save"], now=FIXED_NOW), 0)
            self.assertTrue(snapshot_file.is_file())
            saved = json.loads(snapshot_file.read_text(encoding="utf-8"))
            self.assertEqual(saved["schema"], audit.PORTFOLIO_SCHEMA)
            self.assertEqual([s["name"] for s in saved["sites"]], ["bad", "good", "mono"])
            self.assertEqual(len(saved["adoption_matrix"]), 8)
            # Monolingual site is excluded from adoption matrix totals.
            pkg_brick = next(b for b in saved["adoption_matrix"] if b["key"] == "shared_package")
            self.assertEqual(pkg_brick["total_sites"], 2)
            self.assertEqual(pkg_brick["adopted_count"], 1)

            md = audit._render_portfolio_markdown(saved)
            self.assertIn("i18n & Locale Parity Portfolio Audit", md)
            self.assertIn("Shared Bricks Adoption", md)

            single = audit.audit_site(ws / "good", now=FIXED_NOW)
            audit.upsert_site_snapshot(single)
            after_upsert = json.loads(snapshot_file.read_text(encoding="utf-8"))
            self.assertEqual(len(after_upsert["sites"]), 3)
        finally:
            if old_env is None:
                os.environ.pop(audit.I18N_AUDIT_HISTORY_ENV, None)
            else:
                os.environ[audit.I18N_AUDIT_HISTORY_ENV] = old_env


if __name__ == "__main__":
    unittest.main()
