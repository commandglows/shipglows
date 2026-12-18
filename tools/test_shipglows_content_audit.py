#!/usr/bin/env python3
"""Offline unit and contract tests for tools/shipglows_content_audit.py."""

from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cli.contract import ERROR_CODES, validate_envelope  # noqa: E402
from cli.contract.schema_catalog import resolve_command_spec  # noqa: E402
import tools.shipglows_content_audit as ca  # noqa: E402

FIXED_NOW = datetime(2026, 12, 18, 12, 0, 0, tzinfo=timezone.utc)


def _write(path: Path, text: str, *, encoding: str = "utf-8") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding=encoding, newline="")


def _create_manifest(site_root: Path, locales: list[str], default_locale: str = "fr", trailing_slash: str | None = "never") -> None:
    payload: dict = {
        "schema": "shipglows-content/v1",
        "locales": locales,
        "defaultLocale": default_locale,
        "prefixDefaultLocale": False,
    }
    if trailing_slash is not None:
        payload["trailingSlash"] = trailing_slash
    _write(site_root / ".shipglows.content.json", json.dumps(payload, indent=2))


class YamlAndFrontmatterParserTests(unittest.TestCase):
    def test_block_mapping_taxonomy_format(self) -> None:
        raw = (
            "\ufeff# Comment header\r\n"
            "- id: marketing # inline comment\r\n"
            "  labels:\r\n"
            "    fr:\r\n"
            "      slug: marketing\r\n"
            '      title: "Marketing #1 \\"Pro\\""\r\n'
            "      description: 'Guide d''achat complet'\r\n"
            "    en:\r\n"
            "      slug: marketing\r\n"
            "      title: Marketing\r\n"
            "      description: L'outil et ses bases\r\n"
            "- id: seo\r\n"
            "  parent: marketing\r\n"
            "  labels:\r\n"
            "    fr:\r\n"
            "      slug: seo\r\n"
            "      title: SEO\r\n"
            "      description: Referencement naturel\r\n"
            "    en:\r\n"
            "      slug: seo\r\n"
            "      title: SEO\r\n"
            "      description: Search engine optimization\r\n"
        )
        nodes = ca.parse_yaml_subset(raw)
        self.assertEqual(len(nodes), 2)
        self.assertEqual(nodes[0]["id"], "marketing")
        self.assertEqual(nodes[0]["labels"]["fr"]["title"], 'Marketing #1 "Pro"')
        self.assertEqual(nodes[0]["labels"]["fr"]["description"], "Guide d'achat complet")
        self.assertEqual(nodes[0]["labels"]["en"]["description"], "L'outil et ses bases")
        self.assertEqual(nodes[1]["parent"], "marketing")

    def test_block_item_with_inline_flow_labels_format(self) -> None:
        raw = (
            "- id: sante\r\n"
            "  labels:\r\n"
            '    fr: { slug: sante, title: "Santé", description: "Repères : sommeil, stress, et alimentation." }\r\n'
            "- id: fatigue\r\n"
            "  parent: sante\r\n"
            "  labels:\r\n"
            "    fr: { slug: fatigue, title: 'Fatigue et l''énergie', description: \"Quand demander un avis #médical.\" }\r\n"
        )
        nodes = ca.parse_yaml_subset(raw)
        self.assertEqual(len(nodes), 2)
        self.assertEqual(nodes[0]["labels"]["fr"]["slug"], "sante")
        self.assertIn("sommeil, stress", nodes[0]["labels"]["fr"]["description"])
        self.assertEqual(nodes[1]["labels"]["fr"]["title"], "Fatigue et l'énergie")
        self.assertEqual(nodes[1]["labels"]["fr"]["description"], "Quand demander un avis #médical.")

    def test_full_inline_flow_list_items_format(self) -> None:
        raw = (
            '# Inline flow taxonomy\n'
            '- { id: core, labels: { fr: { slug: core, title: "Cœur", description: "Pilier principal" }, en: { slug: core, title: "Core", description: "Main pillar" } } }\n'
            '- { id: sub, parent: core, labels: { fr: { slug: sub, title: "Sous-nœud", description: "Détails" }, en: { slug: sub, title: "Sub", description: "Details" } } }\n'
        )
        nodes = ca.parse_yaml_subset(raw)
        self.assertEqual(len(nodes), 2)
        self.assertEqual(nodes[0]["id"], "core")
        self.assertEqual(nodes[0]["labels"]["en"]["title"], "Core")
        self.assertEqual(nodes[1]["parent"], "core")
        self.assertEqual(nodes[1]["labels"]["fr"]["slug"], "sub")

    def test_frontmatter_with_bom_and_crlf(self) -> None:
        raw = (
            "\ufeff---\r\n"
            'title: "Mon titre \\"test\\""\r\n'
            "description: >-\r\n"
            "  Une longue description\r\n"
            "  sur deux lignes.\r\n"
            "plainWrapped: Un texte simple\r\n"
            "  qui continue ici.\r\n"
            "topic: sub\r\n"
            "hubFor: core\r\n"
            "draft: false\r\n"
            "translationKey: intro-core\r\n"
            "publishDate: 2026-01-15\r\n"
            "updatedDate: 2026-10-01T08:30:00Z\r\n"
            "order: 3\r\n"
            "tags:\r\n"
            "  - alpha\r\n"
            "  - beta\r\n"
            "idealPour:\r\n"
            "- Equipes editoriales qui produisent\r\n"
            "  pour Google et les moteurs IA\r\n"
            "sidebar:\r\n"
            '  label: "Intro courte"\r\n'
            "---\r\n"
            "\r\n"
            "Corps de l'article avec [[target|Alias]].\r\n"
        )
        data, body = ca.split_frontmatter(raw)
        self.assertEqual(data["title"], 'Mon titre "test"')
        self.assertEqual(data["description"], "Une longue description sur deux lignes.")
        self.assertEqual(data["plainWrapped"], "Un texte simple qui continue ici.")
        self.assertEqual(data["topic"], "sub")
        self.assertEqual(data["hubFor"], "core")
        self.assertIs(data["draft"], False)
        self.assertEqual(data["translationKey"], "intro-core")
        self.assertEqual(data["publishDate"], "2026-01-15")
        self.assertEqual(data["updatedDate"], "2026-10-01T08:30:00Z")
        self.assertEqual(data["order"], 3)
        self.assertEqual(data["tags"], ["alpha", "beta"])
        self.assertEqual(data["idealPour"], ["Equipes editoriales qui produisent pour Google et les moteurs IA"])
        self.assertEqual(data["sidebar"]["label"], "Intro courte")
        self.assertIn("[[target|Alias]]", body)

    def test_wikilink_extraction_ignores_code_and_handles_escapes(self) -> None:
        body = (
            "Voir [[alpha]], [[beta#section-1|Mon alias]], et en tableau [[gamma\\|Texte]].\n"
            "Inline `[[ignored-inline]]` et bloc :\n"
            "```toml\n"
            "[[ignored-fence]]\n"
            "```\n"
            "~~~\n"
            "[[ignored-tilde]]\n"
            "~~~\n"
            "Fin [[alpha]] doublon.\n"
        )
        links = ca.extract_wikilinks(body)
        self.assertEqual(
            links,
            [
                {"slug": "alpha", "anchor": "", "alias": None},
                {"slug": "beta", "anchor": "#section-1", "alias": "Mon alias"},
                {"slug": "gamma", "anchor": "", "alias": "Texte"},
                {"slug": "alpha", "anchor": "", "alias": None},
            ],
        )


class ContentAuditMetricsTests(unittest.TestCase):
    def test_graph_metrics_pillars_freshness_length_and_locales(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "alpha" / "site"
            _create_manifest(site, ["fr", "en"], default_locale="fr", trailing_slash="never")
            _write(
                site / "src/content/taxonomy.yaml",
                (
                    "- { id: pillar-a, labels: { fr: { slug: pilier-a, title: 'Pilier A', description: 'Desc A' }, en: { slug: pillar-a, title: 'Pillar A', description: 'Desc A' } } }\n"
                    "- { id: pillar-b, labels: { fr: { slug: pilier-b, title: 'Pilier B', description: 'Desc B' }, en: { slug: pillar-b, title: 'Pillar B', description: 'Desc B' } } }\n"
                    "- { id: empty-topic, parent: pillar-b, labels: { fr: { slug: sujet-vide, title: 'Vide', description: 'Sans article' }, en: { slug: empty-topic, title: 'Empty', description: 'No article' } } }\n"
                ),
            )
            _write(site / "src/pages/content-graph.json.ts", "export function GET() {}\n")

            # Underscore and non-markdown files must be skipped.
            _write(site / "src/content/articles/fr/_template.md", "---\ntitle: Tpl\ntopic: pillar-a\n---\n[[missing]]\n")
            _write(site / "src/content/articles/fr/notes.txt", "ignored")

            # Published hub intro linking to art-1 (counts as inbound for art-1).
            _write(
                site / "src/content/articles/fr/pilier-a.md",
                "---\ntitle: Hub A\nhubFor: pillar-a\ntranslationKey: hub-a\npublishDate: 2026-10-01\n---\nIntro [[art-1]] [[missing-from-hub]]\n",
            )
            # art-1 links twice to art-2 (duplicate edges kept!) and once to draft and once to empty-topic (draft).
            long_words = " ".join(["mot"] * 620)
            _write(
                site / "src/content/articles/fr/art-1.md",
                f"---\ntitle: Art 1\ntopic: pillar-a\ntranslationKey: k1\npublishDate: 2025-01-01\nupdatedDate: 2026-12-01\n---\n```md\n## Ignored\n```\n[[art-2]] [[art-2]] [[draft-art]] [[sujet-vide]] {long_words}\n",
            )
            # art-2 links to live topic pilier-a (outbound -> not dead end!), has H2.
            _write(
                site / "src/content/articles/fr/art-2.md",
                "---\ntitle: Art 2\ntopic: pillar-a\ntranslationKey: k2\npublishDate: 2025-06-01\n---\n## Section\nVoir [[pilier-a]] et [[broken-slug]].\n",
            )
            # art-3 in pillar-b is completely isolated (no in, no out) and very stale (>365d).
            _write(
                site / "src/content/articles/fr/art-3.md",
                "---\ntitle: Art 3\ntopic: pillar-b\ntranslationKey: k3\npublishDate: 2024-01-01\n---\nCourt article isolé.\n",
            )
            # Draft article
            _write(
                site / "src/content/articles/fr/draft-art.md",
                "---\ntitle: Draft\ntopic: pillar-a\ndraft: true\ntranslationKey: kd\npublishDate: 2026-12-01\n---\nBrouillon.\n",
            )
            # English peer only for k1 -> active_locales=['fr', 'en'], k2 & k3 missing EN => missing_translations=2.
            _write(
                site / "src/content/articles/en/art-1-en.md",
                "---\ntitle: Art 1 EN\ntopic: pillar-a\ntranslationKey: k1\npublishDate: 2026-11-01\n---\nEnglish content.\n",
            )

            report = ca.audit_site(site, now=FIXED_NOW)
            self.assertEqual(report["articles"]["regular"], 4)
            self.assertEqual(report["articles"]["hub_intros"], 1)
            self.assertEqual(report["articles"]["drafts"], 1)
            # Link edges: hub->art-1 (1), art-1->art-2 (2 duplicates), art-2->hub (1) => 4 total edges.
            self.assertEqual(report["wikilinks"], 4)
            self.assertEqual(report["broken_wikilinks"], 2)
            self.assertEqual(report["draft_waiting_links"], 2)
            self.assertEqual(report["orphans"], 2)  # fr/art-3 and en/art-1-en
            self.assertEqual(report["dead_ends"], 2)  # fr/art-3 and en/art-1-en
            self.assertEqual(report["isolated"], 2)
            self.assertEqual(report["by_pillar"]["pillar-a"], {"total": 3, "orphans": 1, "dead_ends": 1, "isolated": 1})
            self.assertEqual(report["by_pillar"]["pillar-b"], {"total": 1, "orphans": 1, "dead_ends": 1, "isolated": 1})
            self.assertEqual(report["empty_locales"], [])
            self.assertEqual(report["active_locales"], ["fr", "en"])
            self.assertEqual(report["missing_translations"], 2)
            self.assertEqual(report["hubs_with_intro"], 1)
            self.assertEqual(report["topics_live"], 2)
            self.assertEqual(report["thin_topics"], 1)  # pillar-b has 1 regular article (<= 1)
            self.assertEqual(report["freshness"]["stale_365"], 2)  # fr/art-2 (565d) and fr/art-3 (1082d)
            self.assertEqual(report["freshness"]["with_updated_date"], 1)
            self.assertEqual(report["length"]["short_articles"], 3)
            self.assertEqual(report["length"]["long_without_h2"], 1)  # fr/art-1 (## inside code fence ignored)
            self.assertTrue(report["manifest"]["has_content_graph_endpoint"])
            self.assertIsInstance(report["health_score"], int)
            self.assertGreaterEqual(report["health_score"], 0)
            self.assertLessEqual(report["health_score"], 100)

    def test_empty_locale_does_not_count_as_missing_translations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "mono" / "site"
            _create_manifest(site, ["fr", "en"], default_locale="fr")
            _write(
                site / "src/content/taxonomy.yaml",
                "- id: news\n  labels:\n    fr:\n      slug: news\n      title: Actu\n      description: Desc\n    en:\n      slug: news\n      title: News\n      description: Desc\n",
            )
            _write(
                site / "src/content/articles/fr/only-fr.md",
                "---\ntitle: Only FR\ntopic: news\ntranslationKey: only-fr\npublishDate: 2026-12-01\n---\nTexte.\n",
            )
            report = ca.audit_site(site, now=FIXED_NOW)
            self.assertEqual(report["empty_locales"], ["en"])
            self.assertEqual(report["active_locales"], ["fr"])
            self.assertEqual(report["missing_translations"], 0)


class PortfolioCliAndContractTests(unittest.TestCase):
    def test_portfolio_ranks_worst_first_and_discovers_unmigrated_astro_site(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)

            # Good site: 2 articles cross-linked, fresh, long enough with H2.
            good = ws / "good-site" / "site"
            _create_manifest(good, ["fr"], default_locale="fr")
            _write(good / "src/content/taxonomy.yaml", "- id: g\n  labels:\n    fr: { slug: g, title: G, description: G }\n")
            filler = " ".join(["word"] * 420)
            _write(good / "src/content/articles/fr/a.md", f"---\ntitle: A\ntopic: g\ntranslationKey: a\npublishDate: 2026-12-10\n---\n## H2\n[[b]] {filler}\n")
            _write(good / "src/content/articles/fr/b.md", f"---\ntitle: B\ntopic: g\ntranslationKey: b\npublishDate: 2026-12-10\n---\n## H2\n[[a]] {filler}\n")

            # Bad site: 3 isolated short articles + broken wikilinks.
            bad = ws / "bad-site" / "site"
            _create_manifest(bad, ["fr"], default_locale="fr")
            _write(bad / "src/content/taxonomy.yaml", "- id: p1\n  labels:\n    fr: { slug: p1, title: P1, description: P1 }\n")
            for idx in (1, 2, 3):
                _write(
                    bad / f"src/content/articles/fr/bad-{idx}.md",
                    f"---\ntitle: Bad {idx}\ntopic: p1\ntranslationKey: bad-{idx}\npublishDate: 2024-01-01\n---\n[[nope-{idx}]]\n",
                )

            # Unmigrated Astro site without .shipglows.content.json.
            unmig = ws / "legacy-astro" / "site"
            _write(unmig / "package.json", json.dumps({"name": "legacy", "dependencies": {"astro": "^7.5.2"}}))

            report = ca.audit_portfolio([], workspace=ws, max_sites=30, now=FIXED_NOW)
            self.assertEqual(report["aggregates"]["sites_audited"], 2)
            self.assertEqual(report["aggregates"]["unmigrated_astro_count"], 1)
            self.assertEqual([s["name"] for s in report["sites"]], ["bad-site", "good-site"])
            self.assertLess(report["sites"][0]["health_score"], report["sites"][1]["health_score"])
            self.assertEqual(report["top_orphan_pillars"][0]["site"], "bad-site")
            self.assertEqual(report["top_orphan_pillars"][0]["orphans"], 3)
            self.assertEqual(report["unmigrated_astro_sites"][0]["name"], "legacy-astro")

            md = ca._render_portfolio_markdown(report)
            self.assertIn("# Content Portfolio Audit", md)
            self.assertIn("legacy-astro", md)
            self.assertIn("bad-site", md)

    def test_markdown_and_envelope_cli_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "demo" / "site"
            _create_manifest(site, ["fr"], default_locale="fr")
            _write(site / "src/content/taxonomy.yaml", "- id: core\n  labels:\n    fr: { slug: core, title: Core, description: Desc }\n")
            _write(site / "src/content/articles/fr/hello.md", "---\ntitle: Hello\ntopic: core\ntranslationKey: hello\npublishDate: 2026-12-01\n---\nBonjour.\n")

            # Markdown format
            out_md = io.StringIO()
            with redirect_stdout(out_md):
                rc_md = ca.main(["site", str(site), "--format", "markdown"], now=FIXED_NOW)
            self.assertEqual(rc_md, 0)
            self.assertIn("# Content Audit — demo", out_md.getvalue())

            # Success 7-key envelope
            out_env = io.StringIO()
            with redirect_stdout(out_env):
                rc_env = ca.main(["--envelope", "site", str(site)], now=FIXED_NOW)
            self.assertEqual(rc_env, 0)
            env = json.loads(out_env.getvalue())
            self.assertEqual(validate_envelope(env), [])
            self.assertTrue(env["ok"])
            self.assertEqual(env["command"], "web.content_audit_site")
            self.assertEqual(env["data"]["articles"]["regular"], 1)

            # Error 7-key envelope (missing manifest)
            missing = Path(tmp) / "nope"
            out_err = io.StringIO()
            err_buf = io.StringIO()
            with redirect_stdout(out_err), redirect_stderr(err_buf):
                rc_err = ca.main(["--envelope", "site", str(missing)], now=FIXED_NOW)
            self.assertNotEqual(rc_err, 0)
            err_env = json.loads(out_err.getvalue())
            self.assertEqual(validate_envelope(err_env), [])
            self.assertFalse(err_env["ok"])
            self.assertEqual(err_env["error"]["code"], "NOT_FOUND")

            # Portfolio envelope command id routing
            out_port = io.StringIO()
            with redirect_stdout(out_port):
                rc_port = ca.main(["--envelope", "portfolio", "--workspace", str(tmp)], now=FIXED_NOW)
            self.assertEqual(rc_port, 0)
            port_env = json.loads(out_port.getvalue())
            self.assertEqual(validate_envelope(port_env), [])
            self.assertEqual(port_env["command"], "web.content_audit_portfolio")

    def test_schema_catalog_registration(self) -> None:
        site_spec = resolve_command_spec("web.content_audit_site")
        port_spec = resolve_command_spec("web.content_audit_portfolio")

        self.assertEqual(site_spec.tool_name, "shipglows_content_audit_site")
        self.assertEqual(site_spec.cli_command, ("shipglows-content-audit", "site"))
        self.assertEqual(site_spec.execution_target, {"kind": "python", "script": "tools/shipglows_content_audit.py", "subcommand": ["site"]})

        self.assertEqual(port_spec.tool_name, "shipglows_content_audit_portfolio")
        self.assertEqual(port_spec.cli_command, ("shipglows-content-audit", "portfolio"))
        self.assertEqual(port_spec.execution_target, {"kind": "python", "script": "tools/shipglows_content_audit.py", "subcommand": ["portfolio"]})

        for spec in (site_spec, port_spec):
            self.assertTrue(spec.read_only)
            self.assertTrue(spec.replay_safe)
            self.assertFalse(spec.destructive)
            self.assertFalse(spec.approval_required)
            self.assertEqual(spec.side_effects, "none")
            for code in spec.error_codes:
                self.assertIn(code, ERROR_CODES)


if __name__ == "__main__":
    unittest.main()
