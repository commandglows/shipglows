#!/usr/bin/env python3
"""Offline unit and contract tests for tools/shipglows_content_audit.py."""

from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path, PurePosixPath
import sys
import tempfile
import unittest
from unittest.mock import patch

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
                rc_md = ca.main(["site", str(site), "--format", "markdown", "--no-save"], now=FIXED_NOW)
            self.assertEqual(rc_md, 0)
            self.assertIn("# Content Audit — demo", out_md.getvalue())

            # Success 7-key envelope
            out_env = io.StringIO()
            with redirect_stdout(out_env):
                rc_env = ca.main(["--envelope", "site", str(site), "--no-save"], now=FIXED_NOW)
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
                rc_err = ca.main(["--envelope", "site", str(missing), "--no-save"], now=FIXED_NOW)
            self.assertNotEqual(rc_err, 0)
            err_env = json.loads(out_err.getvalue())
            self.assertEqual(validate_envelope(err_env), [])
            self.assertFalse(err_env["ok"])
            self.assertEqual(err_env["error"]["code"], "NOT_FOUND")

            # Portfolio envelope command id routing
            out_port = io.StringIO()
            with redirect_stdout(out_port):
                rc_port = ca.main(["--envelope", "portfolio", "--workspace", str(tmp), "--no-save"], now=FIXED_NOW)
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
            self.assertEqual(spec.input_schema["properties"]["no_save"], {"type": "boolean"})
            for code in spec.error_codes:
                self.assertIn(code, ERROR_CODES)


class SnapshotAdoptionAndInsightTests(unittest.TestCase):
    def test_snapshot_path_resolution(self) -> None:
        with patch.dict(os.environ, {"SHIPGLOWS_CONTENT_AUDIT_HISTORY_PATH": "  C:/custom/snap.json  "}, clear=True):
            self.assertEqual(ca.resolve_content_audit_snapshot_path(), Path("C:/custom/snap.json"))

        with patch.dict(os.environ, {"LOCALAPPDATA": "C:/Users/Test/AppData/Local"}, clear=True):
            resolved = ca.resolve_content_audit_snapshot_path()
            self.assertEqual(
                resolved,
                Path("C:/Users/Test/AppData/Local") / "ShipGlows" / "AuditHistory" / "content-audit.v1.json",
            )

        class _FakePosixPath(PurePosixPath):
            @classmethod
            def home(cls) -> PurePosixPath:
                return cls("/home/tester")

        with patch.dict(os.environ, {"XDG_STATE_HOME": "/tmp/xdg-state"}, clear=True), patch.object(ca.os, "name", "posix"), patch.object(ca, "Path", _FakePosixPath):
            resolved = ca.resolve_content_audit_snapshot_path()
            self.assertEqual(
                resolved,
                PurePosixPath("/tmp/xdg-state") / "shipglows" / "audit-history" / "content-audit.v1.json",
            )

        with patch.dict(os.environ, {}, clear=True), patch.object(ca.os, "name", "posix"), patch.object(ca, "Path", _FakePosixPath):
            resolved = ca.resolve_content_audit_snapshot_path()
            self.assertEqual(
                resolved,
                PurePosixPath("/home/tester/.local/state/shipglows/audit-history/content-audit.v1.json"),
            )

    def test_portfolio_snapshot_persistence_no_save_and_site_upsert(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            snap = Path(tmp) / "history" / "content-audit.v1.json"

            good = ws / "good-site" / "site"
            _create_manifest(good, ["fr"], default_locale="fr")
            _write(good / "src/content/taxonomy.yaml", "- id: g\n  labels:\n    fr: { slug: g, title: G, description: G }\n")
            filler = " ".join(["word"] * 420)
            _write(good / "src/content/articles/fr/a.md", f"---\ntitle: A\ntopic: g\ntranslationKey: a\npublishDate: 2026-12-10\n---\n## H2\n[[b]] {filler}\n")
            _write(good / "src/content/articles/fr/b.md", f"---\ntitle: B\ntopic: g\ntranslationKey: b\npublishDate: 2026-12-10\n---\n## H2\n[[a]] {filler}\n")
            _write(good / "src/content.config.ts", 'import { defineArticlesCollection } from "@shipglows/astro-content";\n')

            bad = ws / "bad-site" / "site"
            _create_manifest(bad, ["fr"], default_locale="fr")
            _write(bad / "src/content/taxonomy.yaml", "- id: p1\n  labels:\n    fr: { slug: p1, title: P1, description: P1 }\n")
            _write(bad / "src/content/articles/fr/bad-1.md", "---\ntitle: Bad 1\ntopic: p1\ntranslationKey: bad-1\npublishDate: 2024-01-01\n---\n[[nope]]\n")
            _write(bad / "src/pages/content-graph.json.ts", "export const GET = () => new Response('{}');\n")

            unmig = ws / "legacy-astro" / "site"
            _write(unmig / "package.json", json.dumps({"name": "legacy", "dependencies": {"astro": "^7.5.2"}}))

            env = {**os.environ, "SHIPGLOWS_CONTENT_AUDIT_HISTORY_PATH": str(snap)}
            with patch.dict(os.environ, env, clear=False):
                # Read-only by default.
                out_nosave = io.StringIO()
                with redirect_stdout(out_nosave):
                    rc = ca.main(["portfolio", "--workspace", str(ws)], now=FIXED_NOW)
                self.assertEqual(rc, 0)
                self.assertFalse(snap.exists())

                # portfolio saves atomically
                out_save = io.StringIO()
                with redirect_stdout(out_save):
                    rc = ca.main(["portfolio", "--workspace", str(ws), "--save"], now=FIXED_NOW)
                self.assertEqual(rc, 0)
                self.assertTrue(snap.exists())
                saved = json.loads(snap.read_text(encoding="utf-8"))
                self.assertEqual(saved["schema"], "shipglows-content-portfolio-audit/v1")
                self.assertEqual(saved["audited_at"], "2026-12-18T12:00:00Z")
                self.assertEqual([s["name"] for s in saved["sites"]], ["bad-site", "good-site"])
                self.assertEqual(saved["totals"]["sites_count"], 2)
                self.assertEqual(saved["totals"]["published_articles"], 3)
                self.assertEqual(saved["totals"]["broken_wikilinks"], 1)
                self.assertEqual(saved["totals"]["orphans"], 1)
                self.assertEqual(saved["totals"]["dead_ends"], 1)
                self.assertEqual(saved["totals"]["isolated"], 1)
                self.assertEqual(saved["totals"]["hubs_with_intro"], 0)
                self.assertEqual(saved["totals"]["hubs_without_intro"], 2)
                self.assertEqual(saved["totals"]["topics_live"], 2)
                self.assertEqual(saved["totals"]["priority_sites_count"], 1)
                self.assertEqual(saved["totals"]["healthy_sites_count"], 1)
                self.assertEqual(saved["unmigrated_astro_sites"][0]["name"], "legacy-astro")
                self.assertEqual(len(saved["adoption_matrix"]), 8)
                by_key = {row["key"]: row for row in saved["adoption_matrix"]}
                self.assertEqual(by_key["shared_collection_schemas"]["adopted_count"], 1)
                self.assertEqual(by_key["content_graph_endpoint"]["custom_count"], 1)
                self.assertEqual(by_key["content_graph_endpoint"]["adopted_count"], 0)

                # Fix bad-site and run site --no-save first (must not update snapshot)
                _write(bad / "src/content/articles/fr/bad-1.md", f"---\ntitle: Fixed 1\ntopic: p1\ntranslationKey: bad-1\npublishDate: 2026-12-10\n---\n## H2\n[[bad-2]] {filler}\n")
                _write(bad / "src/content/articles/fr/bad-2.md", f"---\ntitle: Fixed 2\ntopic: p1\ntranslationKey: bad-2\npublishDate: 2026-12-10\n---\n## H2\n[[bad-1]] {filler}\n")
                _write(bad / "src/pages/content-graph.json.ts", 'import { createContentGraphEndpoint } from "@shipglows/astro-content";\nexport const GET = createContentGraphEndpoint({});\n')
                later = datetime(2026, 12, 18, 13, 30, 0, tzinfo=timezone.utc)
                with redirect_stdout(io.StringIO()):
                    rc = ca.main(["site", str(bad), "--no-save"], now=later)
                self.assertEqual(rc, 0)
                still_old = json.loads(snap.read_text(encoding="utf-8"))
                self.assertEqual(still_old["audited_at"], "2026-12-18T12:00:00Z")
                self.assertEqual(still_old["totals"]["broken_wikilinks"], 1)

                # Upsert bad-site into existing snapshot
                with redirect_stdout(io.StringIO()):
                    rc = ca.main(["site", str(bad), "--save"], now=later)
                self.assertEqual(rc, 0)
                updated = json.loads(snap.read_text(encoding="utf-8"))
                self.assertEqual(updated["audited_at"], "2026-12-18T13:30:00Z")
                self.assertEqual(updated["totals"]["sites_count"], 2)
                self.assertEqual(updated["totals"]["published_articles"], 4)
                self.assertEqual(updated["totals"]["broken_wikilinks"], 0)
                self.assertEqual(updated["totals"]["orphans"], 0)
                self.assertEqual(updated["totals"]["priority_sites_count"], 0)
                self.assertEqual(updated["totals"]["healthy_sites_count"], 2)
                self.assertEqual(updated["top_orphan_pillars"], [])
                self.assertEqual(updated["unmigrated_astro_sites"][0]["name"], "legacy-astro")
                upd_matrix = {row["key"]: row for row in updated["adoption_matrix"]}
                self.assertEqual(upd_matrix["content_graph_endpoint"]["adopted_count"], 1)
                self.assertEqual(upd_matrix["content_graph_endpoint"]["custom_count"], 0)
                # Ensure no leftover temp files remain
                self.assertEqual([p.name for p in snap.parent.iterdir()], ["content-audit.v1.json"])

    def test_snapshot_write_error_warns_stderr_and_keeps_envelope_clean(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "demo" / "site"
            _create_manifest(site, ["fr"], default_locale="fr")
            _write(site / "src/content/taxonomy.yaml", "- id: core\n  labels:\n    fr: { slug: core, title: Core, description: Desc }\n")
            _write(site / "src/content/articles/fr/hello.md", "---\ntitle: Hello\ntopic: core\ntranslationKey: hello\npublishDate: 2026-12-01\n---\nBonjour.\n")

            out_buf = io.StringIO()
            err_buf = io.StringIO()
            with patch.object(ca, "_atomic_write_json", side_effect=OSError("disk full")):
                with redirect_stdout(out_buf), redirect_stderr(err_buf):
                    rc = ca.main(["--envelope", "site", str(site), "--save"], now=FIXED_NOW)
            self.assertEqual(rc, 0)
            env = json.loads(out_buf.getvalue())
            self.assertEqual(validate_envelope(env), [])
            self.assertTrue(env["ok"])
            self.assertIn("disk full", err_buf.getvalue())

    def test_corrupt_existing_snapshot_is_ignored_with_warning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            snap = Path(tmp) / "content-audit.v1.json"
            _write(snap, "{not valid json")
            site = Path(tmp) / "solo" / "site"
            _create_manifest(site, ["fr"], default_locale="fr")
            _write(site / "src/content/taxonomy.yaml", "- id: core\n  labels:\n    fr: { slug: core, title: Core, description: Desc }\n")
            _write(site / "src/content/articles/fr/hello.md", "---\ntitle: Hello\ntopic: core\ntranslationKey: hello\npublishDate: 2026-12-01\n---\nBonjour.\n")

            report = ca.audit_site(site, now=FIXED_NOW)
            err_buf = io.StringIO()
            with redirect_stderr(err_buf):
                ca.upsert_site_snapshot(report, snap)
            self.assertIn("warning:", err_buf.getvalue())
            repaired = json.loads(snap.read_text(encoding="utf-8"))
            self.assertEqual(repaired["schema"], "shipglows-content-portfolio-audit/v1")
            self.assertEqual(repaired["totals"]["sites_count"], 1)

    def test_all_eight_adoption_bricks_adopted_custom_and_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # 1) Full adoption
            full = Path(tmp) / "full" / "site"
            _write(full / "src/content.config.ts", 'import { defineArticlesCollection } from "@shipglows/astro-content";\n')
            _write(full / "src/pages/content-graph.json.ts", 'import { createContentGraphEndpoint } from "@shipglows/astro-content";\nexport const GET = createContentGraphEndpoint;\n')
            _write(full / "src/components/Article.astro", '---\nimport { getRelatedArticles, formatArticleDate } from "@shipglows/astro-content";\nimport TableOfContents from "@shipglows/astro-content/TableOfContents.astro";\nimport Breadcrumbs from "@shipglows/astro-seo/breadcrumbs";\n---\n')
            _write(full / "src/pages/[hub].astro", '---\nimport { getTopicHubData } from "@shipglows/astro-content";\n---\n')
            _write(full / "src/pages/rss.xml.ts", 'import { buildArticlesFeed } from "@shipglows/astro-content";\nexport const GET = buildArticlesFeed;\n')
            bools, statuses = ca._scan_site_adoption(full)
            self.assertTrue(all(bools.values()), bools)
            self.assertTrue(all(v == "adopted" for v in statuses.values()), statuses)

            # 2) Custom routes for content_graph_endpoint & articles_rss_feed, missing others (and ignored comments/node_modules/updates feed)
            custom = Path(tmp) / "custom" / "site"
            _write(custom / "src/content.config.ts", 'import { defineCollection } from "astro:content";\n// defineArticlesCollection from "@shipglows/astro-content"\n')
            _write(custom / "src/pages/content-graph.json.ts", "export const GET = () => new Response('{}');\n")
            _write(custom / "src/pages/fr/feed.xml.ts", "export const GET = () => new Response('<rss/>');\n")
            _write(custom / "src/lib/local.ts", "export function estimateReadingMinutes(s: string) { return 1; }\n")
            _write(custom / "node_modules/pkg/index.ts", 'import { getTopicHubData, getBacklinks } from "@shipglows/astro-content";\n')
            _write(custom / "src/pages/updates/ignored.ts", 'import { filterTocHeadings } from "@shipglows/astro-content";\n')
            _write(custom / "dist/ignored.ts", 'import "@shipglows/astro-seo/breadcrumbs";\n')
            # Remove filterTocHeadings from src/pages/updates so we also test missing shared_toc cleanly
            (custom / "src/pages/updates/ignored.ts").unlink()
            _write(custom / "src/pages/.astro/ignored.ts", 'import { filterTocHeadings } from "@shipglows/astro-content";\n')
            bools_c, statuses_c = ca._scan_site_adoption(custom)
            self.assertFalse(any(bools_c.values()), bools_c)
            self.assertEqual(statuses_c["content_graph_endpoint"], "custom")
            self.assertEqual(statuses_c["articles_rss_feed"], "custom")
            for k in (
                "shared_collection_schemas",
                "graph_related_articles",
                "shared_hub_data",
                "shared_breadcrumbs",
                "shared_toc",
                "shared_reading_helpers",
            ):
                self.assertEqual(statuses_c[k], "missing", k)

            # 3) Excluded updates/nouveautes feed routes do NOT count as custom articles_rss_feed
            upd = Path(tmp) / "upd" / "site"
            _write(upd / "src/pages/updates/rss.xml.ts", "export const GET = () => null;\n")
            _write(upd / "src/pages/nouveautes/feed.xml.ts", "export const GET = () => null;\n")
            _, statuses_u = ca._scan_site_adoption(upd)
            self.assertEqual(statuses_u["articles_rss_feed"], "missing")

            # 4) Alternate symbols: createArticlesSchema, getBacklinks, contentGraphResponse, filterTocHeadings, estimateReadingMinutes
            alt = Path(tmp) / "alt" / "site"
            _write(alt / "src/content.config.mjs", "import {\n  createArticlesSchema,\n} from '@shipglows/astro-content';\n")
            _write(alt / "src/pages/content-graph.json.js", "export const GET = () => contentGraphResponse({});\n")
            _write(alt / "src/lib/helpers.ts", "import { getBacklinks, filterTocHeadings, estimateReadingMinutes } from '@shipglows/astro-content/reading';\n")
            _, statuses_a = ca._scan_site_adoption(alt)
            self.assertEqual(statuses_a["shared_collection_schemas"], "adopted")
            self.assertEqual(statuses_a["content_graph_endpoint"], "adopted")
            self.assertEqual(statuses_a["graph_related_articles"], "adopted")
            self.assertEqual(statuses_a["shared_toc"], "adopted")
            self.assertEqual(statuses_a["shared_reading_helpers"], "adopted")
            self.assertEqual(statuses_a["shared_hub_data"], "missing")
            self.assertEqual(statuses_a["shared_breadcrumbs"], "missing")
            self.assertEqual(statuses_a["articles_rss_feed"], "missing")

    def test_french_insight_variants(self) -> None:
        base_kwargs = {
            "regular_count": 100,
            "wikilinks": 120,
            "broken_wikilinks": 0,
            "draft_waiting_links": 0,
            "orphans": 0,
            "dead_ends": 0,
            "drafts": 0,
            "by_pillar": {"guide": {"total": 50, "orphans": 0, "dead_ends": 0, "isolated": 0}},
            "active_locales": ["fr"],
            "by_locale": {"fr": 100},
            "missing_translations": 0,
            "hubs_with_intro": 3,
            "topics_live": 4,
            "thin_topics": 0,
            "stale_180": 0,
            "stale_days": 180,
        }

        # Broken wikilinks take priority
        msg = ca._build_site_insight(**{**base_kwargs, "broken_wikilinks": 3, "orphans": 2})
        self.assertIn("3 wikiliens cassés", msg)

        # Concentrated orphans/dead-ends in a single pillar
        msg = ca._build_site_insight(
            **{
                **base_kwargs,
                "orphans": 41,
                "dead_ends": 37,
                "by_pillar": {
                    "questions": {"total": 127, "orphans": 40, "dead_ends": 37, "isolated": 36},
                    "guides": {"total": 10, "orphans": 1, "dead_ends": 0, "isolated": 0},
                },
            }
        )
        self.assertIn("40/41 orphelins et 37/37 culs-de-sac", msg)
        self.assertIn("« questions » (127 fiches)", msg)

        # Spread orphans/dead-ends across pillars with zero hub intros and stale articles
        msg = ca._build_site_insight(
            **{
                **base_kwargs,
                "orphans": 6,
                "dead_ends": 6,
                "hubs_with_intro": 0,
                "stale_180": 40,
                "by_pillar": {
                    "a": {"total": 30, "orphans": 2, "dead_ends": 2, "isolated": 0},
                    "b": {"total": 30, "orphans": 2, "dead_ends": 2, "isolated": 0},
                    "c": {"total": 40, "orphans": 2, "dead_ends": 2, "isolated": 0},
                },
            }
        )
        self.assertIn("6 orphelins et 6 culs-de-sac", msg)
        self.assertIn("1,2", msg)
        self.assertIn("aucun hub avec intro", msg)
        self.assertIn("40 articles anciens", msg)

        # Missing translations
        msg = ca._build_site_insight(
            **{
                **base_kwargs,
                "active_locales": ["fr", "en"],
                "by_locale": {"fr": 80, "en": 20},
                "missing_translations": 60,
            }
        )
        self.assertIn("60 traductions manquantes", msg)
        self.assertIn("fr : 80, en : 20", msg)

        # Draft-rich site
        msg = ca._build_site_insight(**{**base_kwargs, "drafts": 14, "draft_waiting_links": 5})
        self.assertIn("14 brouillons", msg)
        self.assertIn("5 liens en attente", msg)

        # Thin topics
        msg = ca._build_site_insight(**{**base_kwargs, "regular_count": 12, "topics_live": 10, "thin_topics": 5})
        self.assertIn("5/10 sujets fins", msg)

        # Healthy site
        msg = ca._build_site_insight(**base_kwargs)
        self.assertEqual(msg, "Maillage sain (0 orphelin, 0 cassé), 3/4 hubs avec intro.")

    def test_metadata_snippet_budgets_media_and_portfolio_aggregation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "meta-demo" / "site"
            _create_manifest(site, ["fr"], default_locale="fr")
            _write(site / "src/content/taxonomy.yaml", "- id: core\n  labels:\n    fr: { slug: core, title: Core, description: Desc }\n")
            long_title = "T" * 65
            long_desc = "D" * 165
            # Missing description + long title + image only inside code fence (counts as without_media)
            _write(
                site / "src/content/articles/fr/a-long-no-media.md",
                f"---\ntitle: {long_title}\ntopic: core\ntranslationKey: a\npublishDate: 2026-12-01\n---\nText.\n\n```md\n![ignored](fake.png)\n```\n",
            )
            # Long description + frontmatter image (has_media=True)
            _write(
                site / "src/content/articles/fr/b-frontmatter-img.md",
                f"---\ntitle: Short Title\ndescription: {long_desc}\nimage: cover.png\ntopic: core\ntranslationKey: b\npublishDate: 2026-12-01\n---\nText.\n",
            )
            # Valid title/desc + inline markdown image (has_media=True)
            _write(
                site / "src/content/articles/fr/c-body-img.md",
                "---\ntitle: Clean\ndescription: Short valid description.\ntopic: core\ntranslationKey: c\npublishDate: 2026-12-01\n---\n![Proof](proof.png)\n",
            )

            report = ca.audit_site(site, now=FIXED_NOW)
            self.assertEqual(
                report["metadata"],
                {
                    "long_titles": 1,
                    "missing_descriptions": 1,
                    "long_descriptions": 1,
                    "without_media": 1,
                },
            )
            self.assertEqual(report["samples"]["long_titles"], ["fr/a-long-no-media"])
            self.assertEqual(report["samples"]["missing_descriptions"], ["fr/a-long-no-media"])
            self.assertEqual(report["samples"]["long_descriptions"], ["fr/b-frontmatter-img"])
            self.assertEqual(report["samples"]["without_media"], ["fr/a-long-no-media"])
            self.assertEqual(report["thresholds"]["max_title_chars"], 60)
            self.assertEqual(report["thresholds"]["max_description_chars"], 158)

            # Custom thresholds
            custom = ca.audit_site(site, max_title_chars=70, max_description_chars=170, now=FIXED_NOW)
            self.assertEqual(custom["metadata"]["long_titles"], 0)
            self.assertEqual(custom["metadata"]["long_descriptions"], 0)

            # Markdown line renders cleanly
            md = ca._render_site_markdown(report)
            self.assertIn("- **Metadata:** long_titles=1, missing_descriptions=1, long_descriptions=1, without_media=1", md)

            # Portfolio aggregates
            portfolio = ca.audit_portfolio([], workspace=tmp, now=FIXED_NOW)
            self.assertEqual(portfolio["aggregates"]["total_long_titles"], 1)
            self.assertEqual(portfolio["aggregates"]["total_missing_descriptions"], 1)
            self.assertEqual(portfolio["aggregates"]["total_long_descriptions"], 1)
            self.assertEqual(portfolio["aggregates"]["total_without_media"], 1)

    def test_check_flag_site_and_changed_path_modes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "check-demo" / "site"
            _create_manifest(site, ["en", "fr"], default_locale="en")
            _write(
                site / "src/content/taxonomy.yaml",
                "- id: core\n  labels:\n    en: { slug: core, title: Core, description: Desc }\n    fr: { slug: core, title: Core, description: Desc }\n",
            )
            en_clean = site / "src/content/articles/en/clean-en.md"
            fr_clean = site / "src/content/articles/fr/clean-fr.md"
            en_legacy = site / "src/content/articles/en/legacy-bad.md"
            fr_legacy = site / "src/content/articles/fr/legacy-bad-fr.md"
            _write(
                en_clean,
                "---\ntitle: Clean EN\ndescription: Short EN desc.\ntopic: core\ntranslationKey: clean\npublishDate: 2026-12-01\n---\nText.\n",
            )
            _write(
                fr_clean,
                "---\ntitle: Clean FR\ndescription: Short FR desc.\ntopic: core\ntranslationKey: clean\npublishDate: 2026-12-01\n---\nTexte.\n",
            )
            _write(
                en_legacy,
                f"---\ntitle: {'L' * 65}\ndescription: Desc.\ntopic: core\ntranslationKey: legacy\npublishDate: 2026-12-01\n---\n[[missing-target]]\n",
            )
            _write(
                fr_legacy,
                "---\ntitle: Legacy FR\ntopic: core\ntranslationKey: legacy\npublishDate: 2026-12-01\n---\nTexte.\n",
            )

            # Full-site --check fails (long title, missing description, broken wikilink).
            out_site = io.StringIO()
            with redirect_stdout(out_site):
                rc_site = ca.main(["site", str(site), "--no-save", "--check"], now=FIXED_NOW)
            self.assertEqual(rc_site, 1)
            data_site = json.loads(out_site.getvalue())
            self.assertFalse(data_site["check"]["passed"])
            self.assertEqual(data_site["check"]["blocking"]["long_titles"], ["en/legacy-bad"])
            self.assertEqual(data_site["check"]["blocking"]["missing_descriptions"], ["fr/legacy-bad-fr"])
            self.assertEqual(data_site["check"]["blocking"]["broken_wikilinks"], ["en/legacy-bad: [[missing-target]]"])

            # Scoped --check on clean pair passes despite dirty untouched legacy pair; without_media is warning-only.
            out_pair = io.StringIO()
            with redirect_stdout(out_pair):
                rc_pair = ca.main(
                    ["site", str(site), "--no-save", "--check", "--changed-path", str(en_clean), "--changed-path", str(fr_clean), "--format", "markdown"],
                    now=FIXED_NOW,
                )
            self.assertEqual(rc_pair, 0)
            self.assertIn("Check:** PASSED (scope=changed_paths, checked=2, blocking=0, warnings_without_media=2)", out_pair.getvalue())

            # Scoped --check on only one locale of a pair fails with one_sided_updates.
            out_one = io.StringIO()
            with redirect_stdout(out_one):
                rc_one = ca.main(
                    ["site", str(site), "--no-save", "--check", "--changed-path", str(en_clean)],
                    now=FIXED_NOW,
                )
            self.assertEqual(rc_one, 1)
            data_one = json.loads(out_one.getvalue())
            self.assertEqual(data_one["check"]["blocking"]["one_sided_updates"], ["clean: unchanged fr"])


if __name__ == "__main__":
    unittest.main()
