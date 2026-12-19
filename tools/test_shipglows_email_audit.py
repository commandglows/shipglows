#!/usr/bin/env python3
"""Unit tests for tools/shipglows_email_audit.py (100% stdlib, zero real network)."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import shipglows_email_audit as audit  # noqa: E402

FIXED_NOW = datetime(2026, 12, 19, 10, 0, 0, tzinfo=timezone.utc)


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


class ShipGlowsEmailAuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="sg-email-audit-test-")
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _make_site(
        self,
        name: str,
        *,
        deps: dict[str, str] | None = None,
        astro_config: str | None = None,
        vercel_json: dict | None = None,
        files: dict[str, str] | None = None,
    ) -> Path:
        site = self.root / name / "site"
        site.mkdir(parents=True, exist_ok=True)
        _write(
            site / "package.json",
            json.dumps({"name": name, "dependencies": {"astro": "^7.5.2", **(deps or {})}}),
        )
        _write(
            site / "astro.config.mjs",
            astro_config
            or f'import {{ defineShipGlowsSite }} from "@shipglows/astro-perf"; export default defineShipGlowsSite({{ site: "https://{name}.example" }});',
        )
        if vercel_json is not None:
            _write(site / "vercel.json", json.dumps(vercel_json))
        for rel, body in (files or {}).items():
            _write(site / rel, body)
        return site

    def test_compliant_shared_newsletter_site_is_ready(self) -> None:
        site = self._make_site(
            "readynews",
            deps={"@shipglows/astro-email": "link:../../shipglows-astro-engine/packages/email"},
            astro_config=(
                'import { shipglowsEmailGate } from "@shipglows/astro-email/verify";\n'
                'export default { site: "https://www.readynews.example", integrations: [shipglowsEmailGate()] };\n'
            ),
            vercel_json={
                "headers": [
                    {
                        "source": "/(.*)",
                        "headers": [
                            {
                                "key": "Content-Security-Policy",
                                "value": "default-src 'self'; script-src 'self' https://challenges.cloudflare.com; frame-src https://challenges.cloudflare.com; connect-src 'self' https://www.commandglows.com; form-action 'self' https://www.commandglows.com",
                            }
                        ],
                    }
                ]
            },
            files={
                "src/components/Newsletter.astro": """---
import NewsletterSection from '@shipglows/astro-email/NewsletterSection.astro';
import { resolveNewsletterConfig } from '@shipglows/astro-email/config';
const cfg = resolveNewsletterConfig({
  businessId: 'readynews',
  audienceId: 'newsletter',
  source: 'readynews_site',
  site: Astro.site,
  turnstileSiteKey: import.meta.env.PUBLIC_TURNSTILE_SITE_KEY,
  privacyHref: '/confidentialite#newsletter',
});
---
<NewsletterSection config={cfg} id="inscription" />
""",
                "src/pages/newsletter.astro": """---
import NewsletterArchive from '@shipglows/astro-email/NewsletterArchive.astro';
import Newsletter from '../components/Newsletter.astro';
---
<Newsletter />
<NewsletterArchive businessId="readynews" locale="fr" subscribeHref="/newsletter#inscription" />
""",
            },
        )
        report = audit.audit_site(site, now=FIXED_NOW)
        self.assertEqual(report["mode"], "newsletter")
        self.assertEqual(report["status"], "ready")
        self.assertEqual(report["health_score"], 100)
        self.assertEqual(report["csp_status"], "ok")
        self.assertEqual(report["broken_archive_anchors"], [])
        self.assertEqual(report["business_id"], "readynews")

    def test_sequence_only_site_marks_archive_not_applicable(self) -> None:
        site = self._make_site(
            "guideonly",
            deps={"@shipglows/astro-email": "link:../../shipglows-astro-engine/packages/email"},
            files={
                "src/components/GuideSignup.astro": """---
import NewsletterSignup from '@shipglows/astro-email/NewsletterSignup.astro';
const BUSINESS_ID = 'jarretelacoke';
const AUDIENCE_ID = 'guide-7-jours';
const TURNSTILE_SITE_KEY = (import.meta.env.PUBLIC_TURNSTILE_SITE_KEY ?? '').trim();
const formEnabled = TURNSTILE_SITE_KEY !== '';
---
{formEnabled && <NewsletterSignup businessId={BUSINESS_ID} audienceId={AUDIENCE_ID} source="home" turnstileSiteKey={TURNSTILE_SITE_KEY}><a slot="consent" href="/confidentialite">Données</a></NewsletterSignup>}
""",
            },
        )
        report = audit.audit_site(site, now=FIXED_NOW)
        self.assertEqual(report["mode"], "sequence")
        self.assertEqual(report["status"], "ready")
        self.assertEqual(report["adoption_status"]["shared_archive"], "not_applicable")
        self.assertEqual(report["business_id"], "jarretelacoke")

    def test_no_newsletter_site_is_not_applicable(self) -> None:
        site = self._make_site(
            "bistro",
            files={
                "src/pages/admin/index.astro": '<form method="post"><input type="email" name="email" /></form>',
                "src/pages/index.astro": "<main><h1>Menu</h1></main>",
            },
        )
        report = audit.audit_site(site, now=FIXED_NOW)
        self.assertEqual(report["mode"], "none")
        self.assertEqual(report["status"], "not_applicable")
        self.assertIsNone(report["health_score"])
        self.assertEqual(report["adoption_status"]["shared_package"], "not_applicable")

    def test_blocking_csp_like_contentglows_is_critical(self) -> None:
        site = self._make_site(
            "cgbad",
            deps={"@shipglows/astro-email": "link:../../shipglows-astro-engine/packages/email"},
            vercel_json={
                "headers": [
                    {
                        "source": "/(.*)",
                        "headers": [
                            {
                                "key": "Content-Security-Policy",
                                "value": "default-src 'none'; script-src 'self' https://cdn.onthe.io; connect-src https://www.commandglows.com; form-action 'self' https://www.commandglows.com",
                            }
                        ],
                    }
                ]
            },
            files={
                "src/components/Newsletter.astro": """---
import NewsletterSignup from '@shipglows/astro-email/NewsletterSignup.astro';
const enabled = import.meta.env.PUBLIC_NEWSLETTER_ENABLED === 'true';
---
{enabled && <NewsletterSignup businessId="cgbad" audienceId="newsletter" source="cgbad_site" turnstileSiteKey={import.meta.env.PUBLIC_TURNSTILE_SITE_KEY} />}
""",
            },
        )
        report = audit.audit_site(site, now=FIXED_NOW)
        self.assertEqual(report["csp_status"], "blocked")
        self.assertEqual(report["status"], "critical")
        self.assertTrue(any("script-src" in i for i in report["csp_issues"]))
        self.assertTrue(any("frame-src" in i for i in report["csp_issues"]))

    def test_communityglows_like_csp_passes_and_broken_anchor_warns(self) -> None:
        site = self._make_site(
            "comm",
            deps={"@shipglows/astro-email": "link:../../shipglows-astro-engine/packages/email"},
            vercel_json={
                "headers": [
                    {
                        "source": "/(.*)",
                        "headers": [
                            {
                                "key": "Content-Security-Policy",
                                "value": "frame-ancestors 'self'; form-action 'self' https://www.commandglows.com https://checkout.stripe.com; base-uri 'self'",
                            }
                        ],
                    }
                ]
            },
            files={
                "src/pages/newsletter.astro": """---
import NewsletterArchive from '@shipglows/astro-email/NewsletterArchive.astro';
---
<NewsletterArchive businessId="comm" locale="en" subscribeHref="/newsletter#subscribe" />
""",
            },
        )
        report = audit.audit_site(site, now=FIXED_NOW)
        self.assertEqual(report["csp_status"], "ok")
        self.assertEqual(report["status"], "warning")
        self.assertEqual(len(report["broken_archive_anchors"]), 1)
        self.assertIn("#subscribe", report["broken_archive_anchors"][0])

    def test_custom_central_and_third_party_forms_detected(self) -> None:
        site = self._make_site(
            "legacy",
            files={
                "src/components/OldForm.astro": '<form method="post" action="https://www.commandglows.com/api/v1/email/public/subscriptions"><input type="email" /></form>',
                "src/components/McEmbed.astro": '<form action="https://example.us1.list-manage.com/subscribe/post"></form>',
            },
        )
        report = audit.audit_site(site, now=FIXED_NOW)
        self.assertEqual(report["status"], "critical")
        self.assertEqual(report["custom_central_forms"], ["src/components/OldForm.astro"])
        self.assertIn("mailchimp", report["third_party_providers"])

    def test_env_config_cross_check_never_leaks_secrets(self) -> None:
        site = self._make_site(
            "mybiz",
            deps={"@shipglows/astro-email": "link:../../shipglows-astro-engine/packages/email"},
            files={
                "src/components/Newsletter.astro": """---
import NewsletterSection from '@shipglows/astro-email/NewsletterSection.astro';
import { resolveNewsletterConfig } from '@shipglows/astro-email/config';
const cfg = resolveNewsletterConfig({
  businessId: 'mybiz',
  audienceId: 'newsletter',
  source: 'mybiz_site',
  site: 'https://mybiz.example',
  turnstileSiteKey: '0xSECRET_PUBLIC_KEY',
  privacyHref: '/privacy',
});
---
<NewsletterSection config={cfg} />
""",
                "src/pages/newsletter.astro": '<NewsletterArchive businessId="mybiz" locale="fr" />',
            },
        )
        old_env = os.environ.copy()
        try:
            os.environ["EMAIL_CONTROL_CONFIG"] = json.dumps(
                {
                    "environment": "production",
                    "businesses": [
                        {
                            "id": "mybiz",
                            "activated": True,
                            "delivery": {"provider": "postmark", "mode": "live"},
                            "allowedRecipients": ["secret-person@example.com"],
                            "audiences": [{"id": "newsletter", "purpose": "marketing", "sources": ["mybiz_site"]}],
                            "publicSubscribe": {
                                "allowedOrigins": ["https://mybiz.example"],
                                "audiences": ["newsletter"],
                                "turnstile": True,
                            },
                            "sequences": [{"id": "welcome", "audienceId": "newsletter", "steps": []}],
                        }
                    ],
                }
            )
            os.environ["EMAIL_TURNSTILE_SECRET_KEY"] = "TOP_SECRET_TOKEN_VALUE"
            report = audit.audit_site(site, use_env_config=True, now=FIXED_NOW)
        finally:
            os.environ.clear()
            os.environ.update(old_env)

        serialized = json.dumps(report)
        self.assertNotIn("TOP_SECRET_TOKEN_VALUE", serialized)
        self.assertNotIn("secret-person@example.com", serialized)
        self.assertNotIn("0xSECRET_PUBLIC_KEY", serialized)
        self.assertTrue(report["central_match"]["registered"])
        self.assertTrue(report["central_match"]["origin_allowed"])
        self.assertEqual(report["central_match"]["sequences_count"], 1)

    def test_live_probes_detect_403_unguarded_form_and_numeric_issue_dates(self) -> None:
        site = self._make_site(
            "livecheck",
            deps={"@shipglows/astro-email": "link:../../shipglows-astro-engine/packages/email"},
            files={
                "src/components/Newsletter.astro": """---
import NewsletterSignup from '@shipglows/astro-email/NewsletterSignup.astro';
const enabled = import.meta.env.PUBLIC_NEWSLETTER_ENABLED === 'true';
---
{enabled && <NewsletterSignup businessId="livecheck" audienceId="newsletter" source="livecheck_site" turnstileSiteKey={import.meta.env.PUBLIC_TURNSTILE_SITE_KEY} />}
""",
                "src/pages/newsletter.astro": '<NewsletterArchive businessId="livecheck" locale="en" />',
            },
        )
        epoch_ms = int(datetime(2026, 12, 10, 12, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)

        def fake_probe(url: str, *, method: str = "GET", headers: dict | None = None, timeout: int = 10):
            if method == "OPTIONS":
                return 403, {}, ""
            if "/api/v1/email/public/issues" in url:
                return (
                    200,
                    {},
                    json.dumps({"issues": [{"id": "i1", "subject": "Hi", "publishedAt": epoch_ms}]}),
                )
            return (
                200,
                {"content-security-policy": "default-src 'none'; connect-src https://www.commandglows.com"},
                '<form method="post" action="https://www.commandglows.com/api/v1/email/public/subscriptions"><div data-sitekey="NEVER_EXPOSED_KEY"></div></form>',
            )

        report = audit.audit_site(site, live=True, http_probe_fn=fake_probe, now=FIXED_NOW)
        serialized = json.dumps(report)
        self.assertNotIn("NEVER_EXPOSED_KEY", serialized)
        self.assertEqual(report["status"], "critical")
        self.assertEqual(report["live"]["cors_preflight_status"], 403)
        self.assertEqual(report["live"]["issues_count"], 1)
        self.assertEqual(report["live"]["days_since_last_issue"], 8)
        self.assertTrue(report["live"]["live_custom_central_form"])
        self.assertEqual(report["live"]["live_csp_status"], "blocked")

    def test_portfolio_ranking_snapshot_and_markdown(self) -> None:
        self._make_site("empty")
        self._make_site(
            "badcsp",
            deps={"@shipglows/astro-email": "link:../../shipglows-astro-engine/packages/email"},
            vercel_json={"headers": [{"source": "/(.*)", "headers": [{"key": "Content-Security-Policy", "value": "default-src 'none'"}]}]},
            files={"src/pages/newsletter.astro": "<NewsletterArchive businessId='badcsp' />"},
        )
        self._make_site(
            "pending",
            deps={"@shipglows/astro-email": "link:../../shipglows-astro-engine/packages/email"},
            astro_config="export default {};",
            files={
                "src/components/Newsletter.astro": """---
import NewsletterSignup from '@shipglows/astro-email/NewsletterSignup.astro';
const enabled = import.meta.env.PUBLIC_NEWSLETTER_ENABLED === 'true';
---
{enabled && <NewsletterSignup businessId="pending" audienceId="newsletter" source="p" turnstileSiteKey={import.meta.env.PUBLIC_TURNSTILE_SITE_KEY}><a slot="consent" href="/privacy">Privacy</a></NewsletterSignup>}
""",
                "src/pages/newsletter.astro": "<NewsletterArchive businessId='pending' />",
            },
        )
        portfolio = audit.audit_portfolio([], workspace=self.root, now=FIXED_NOW)
        self.assertEqual(portfolio["totals"]["sites_count"], 3)
        self.assertEqual(portfolio["totals"]["applicable_count"], 2)
        self.assertEqual(portfolio["totals"]["critical_count"], 1)
        self.assertEqual(portfolio["totals"]["pending_count"], 1)
        self.assertEqual(portfolio["totals"]["not_applicable_count"], 1)
        self.assertEqual([s["name"] for s in portfolio["sites"]], ["badcsp", "pending", "empty"])

        snap = self.root / "history" / "email-audit.v1.json"
        saved = audit.save_portfolio_snapshot(portfolio, snap)
        self.assertEqual(saved, snap)
        self.assertTrue(snap.is_file())

        md = audit._render_portfolio_markdown(portfolio)
        self.assertIn("Newsletter & Central Email Portfolio Audit", md)
        self.assertIn("Shared Bricks Adoption", md)

    def test_central_host_self_csp_ts_config_not_form_and_site_domain_template(self) -> None:
        # 1) Central host CSP with 'self' must pass
        cg = self._make_site(
            "commandglows",
            astro_config='export default { site: "https://www.commandglows.com" };',
            vercel_json={
                "headers": [
                    {
                        "source": "/(.*)",
                        "headers": [
                            {
                                "key": "Content-Security-Policy",
                                "value": "default-src 'self'; script-src 'self' https://challenges.cloudflare.com; frame-src 'self' https://challenges.cloudflare.com; connect-src 'self'; form-action 'self'",
                            }
                        ],
                    }
                ]
            },
            files={
                "src/pages/newsletter.astro": '<NewsletterArchive businessId="commandglows" />',
            },
        )
        cg_report = audit.audit_site(cg, now=FIXED_NOW)
        self.assertEqual(cg_report["csp_status"], "ok")
        self.assertEqual(cg_report["status"], "ready")

        # 2) TS config mentioning central URL is NOT a custom <form>
        gc = self._make_site(
            "gocharbon_like",
            deps={"@shipglows/astro-email": "link:../../shipglows-astro-engine/packages/email"},
            files={
                "src/config/newsletter.ts": 'export const URL = "https://www.commandglows.com/api/v1/email/public/subscriptions";',
                "src/components/Newsletter.astro": """---
import NewsletterSignup from '@shipglows/astro-email/NewsletterSignup.astro';
const formEnabled = Boolean(import.meta.env.PUBLIC_TURNSTILE_SITE_KEY);
---
{formEnabled && <NewsletterSignup businessId="gocharbon" audienceId="newsletter" source="gocharbon_site" turnstileSiteKey={import.meta.env.PUBLIC_TURNSTILE_SITE_KEY}><a slot="consent" href="/fr/confidentialite#newsletter">Données</a></NewsletterSignup>}
""",
            },
        )
        gc_report = audit.audit_site(gc, now=FIXED_NOW)
        self.assertEqual(gc_report["custom_central_forms"], [])

        # 3) site.mjs with siteDomain + app.* URL resolves www.<siteDomain>
        nc = self._make_site(
            "nococaine_like",
            deps={"@shipglows/astro-email": "link:../../shipglows-astro-engine/packages/email"},
            astro_config="export default { output: 'static' };",
            files={
                "src/config/site.mjs": "export const siteDomain = 'jarretelacoke.fr';\nexport const siteHost = `www.${siteDomain}`;\nexport const appUrl = 'https://app.jarretelacoke.fr';\n",
                "src/components/GuideSignup.astro": """---
import NewsletterSignup from '@shipglows/astro-email/NewsletterSignup.astro';
const AUDIENCE_ID = 'guide-7-jours';
const formEnabled = Boolean(import.meta.env.PUBLIC_TURNSTILE_SITE_KEY);
---
{formEnabled && <NewsletterSignup businessId="jarretelacoke" audienceId={AUDIENCE_ID} source="home" turnstileSiteKey={import.meta.env.PUBLIC_TURNSTILE_SITE_KEY} />}
""",
            },
        )
        nc_report = audit.audit_site(nc, now=FIXED_NOW)
        self.assertEqual(nc_report["site_url"], "https://www.jarretelacoke.fr")
        self.assertEqual(nc_report["mode"], "sequence")

    def test_reads_parent_vercel_csp_and_ignores_api_rules(self) -> None:
        site = self._make_site(
            "parentcsp",
            deps={"@shipglows/astro-email": "link:../../shipglows-astro-engine/packages/email"},
            files={
                "src/components/Newsletter.astro": """---
import NewsletterSignup from '@shipglows/astro-email/NewsletterSignup.astro';
---
<NewsletterSignup businessId="parentcsp" audienceId="newsletter" source="home" turnstileSiteKey={import.meta.env.PUBLIC_TURNSTILE_SITE_KEY} />
""",
            },
        )
        _write(
            site.parent / "vercel.json",
            json.dumps(
                {
                    "headers": [
                        {
                            "source": "/api/(.*)",
                            "headers": [
                                {"key": "Content-Security-Policy", "value": "default-src 'none'"}
                            ],
                        },
                        {
                            "source": "/(.*)",
                            "headers": [
                                {
                                    "key": "Content-Security-Policy",
                                    "value": (
                                        "default-src 'self'; "
                                        "script-src 'self' https://challenges.cloudflare.com; "
                                        "frame-src https://challenges.cloudflare.com; "
                                        "connect-src 'self' https://www.commandglows.com; "
                                        "form-action 'self' https://www.commandglows.com"
                                    ),
                                }
                            ],
                        },
                    ]
                }
            ),
        )
        report = audit.audit_site(site, now=FIXED_NOW)
        self.assertEqual(report["csp_status"], "ok")
        self.assertEqual(report["csp_issues"], [])


if __name__ == "__main__":
    unittest.main()
