import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class OwaspApplicationSecurityContractTest(unittest.TestCase):
    def test_reference_tracks_owasp_2025_and_asvs_5(self):
        text = (ROOT / "skills/references/owasp-application-security-awareness.md").read_text(encoding="utf-8")
        for category in (
            "A01 Broken Access Control",
            "A02 Security Misconfiguration",
            "A03 Software Supply Chain Failures",
            "A04 Cryptographic Failures",
            "A05 Injection",
            "A06 Insecure Design",
            "A07 Authentication Failures",
            "A08 Software or Data Integrity Failures",
            "A09 Security Logging and Alerting Failures",
            "A10 Mishandling of Exceptional Conditions",
        ):
            self.assertIn(category, text)
        self.assertIn("OWASP ASVS v5.0.0", text)
        self.assertIn("not a claim of compliance", text)
        self.assertIn("OWASP Security Gate", text)

    def test_security_lifecycle_consumers_load_the_reference(self):
        consumers = (
            "skills/004-sg-deploy/SKILL.md",
            "skills/010-sg-technical/SKILL.md",
            "skills/100-sg-spec/SKILL.md",
            "skills/101-sg-ready/SKILL.md",
            "skills/102-sg-start/SKILL.md",
            "skills/103-sg-verify/SKILL.md",
            "skills/106-sg-fix/SKILL.md",
            "skills/400-sg-audit/SKILL.md",
        )
        for relative_path in consumers:
            with self.subTest(relative_path=relative_path):
                self.assertIn(
                    "owasp-application-security-awareness.md",
                    (ROOT / relative_path).read_text(encoding="utf-8"),
                )

    def test_readiness_and_verification_require_a_gate(self):
        readiness = (ROOT / "skills/101-sg-ready/references/readiness-review-playbook.md").read_text(encoding="utf-8")
        verification = (ROOT / "skills/103-sg-verify/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("OWASP Security Gate", readiness)
        self.assertIn("OWASP Security Gate", verification)


    def test_stack_class_checklist_is_a_conditional_defensive_leaf(self):
        leaf_name = "owasp-stack-vulnerability-class-checklist.md"
        leaf = (ROOT / "skills/references" / leaf_name).read_text(encoding="utf-8")
        owner = (ROOT / "skills/references/owasp-application-security-awareness.md").read_text(encoding="utf-8")
        frontmatter = leaf.split("\n---", 1)[0]
        self.assertIn("depends_on: []", frontmatter)
        self.assertIn("Sachin Sharma / Claude-BugHunter", frontmatter)
        self.assertIn("https://github.com/elementalsouls/Claude-BugHunter", frontmatter)
        self.assertIn("CC BY 4.0", frontmatter)
        self.assertIn("Sachin Sharma / Claude-BugHunter", leaf.split("\n---", 2)[-1])
        for category in ("A01", "A02", "A03", "A04", "A05", "A06", "A07", "A08", "A09", "A10"):
            self.assertIn(category, leaf)
        for excluded in ("React", "Next.js", "React Native", "Expo", "Svelte", "Firebase Auth", "Auth0"):
            self.assertIn(excluded, leaf.split("Out of scope", 1)[1].split("\n\n", 1)[0])
        for stack in ("Astro", "Flutter", "Convex", "Clerk", "Python", "WXT", "Obsidian", "Tauri", "Supabase", "GitHub Actions"):
            self.assertIn(stack, leaf)
        self.assertIn("our own", leaf)
        self.assertIn("OSVC-001", leaf)
        self.assertIn(leaf_name, owner)
        self.assertIn("do not load it for spec drafting", owner)
        skill_files = sorted((ROOT / "skills").rglob("SKILL.md"))
        eager = [str(p.relative_to(ROOT)) for p in skill_files if leaf_name in p.read_text(encoding="utf-8")]
        self.assertEqual(eager, [])
        registry = (ROOT / "skills/references/skill-invocation-registry.json").read_text(encoding="utf-8")
        self.assertNotIn(leaf_name, registry)
        self.assertNotIn("skills/references/", leaf.split("\n---", 2)[-1])

    def test_hardened_audit_patterns_and_class_22_in_checklist_and_awareness(self):
        leaf = (ROOT / "skills/references/owasp-stack-vulnerability-class-checklist.md").read_text(encoding="utf-8")
        owner = (ROOT / "skills/references/owasp-application-security-awareness.md").read_text(encoding="utf-8")
        for marker in (
            "### 22. Local MCP servers, CLI/OAuth openers, and shared packages",
            "--upload-pack",
            "is_relative_to",
            "re-query the authoritative provider API",
            "unverified or mutable email",
            "live account existence AND active entitlement/subscription",
            "server-token confused deputy",
            "stored admin/back-office/CMS fields",
            "block or proxy auto-loaded remote images",
            "zero third-party analytics, trackers, or pixels",
            "Referrer-Policy: no-referrer",
            "fail-closed app-lock/PIN/biometric/Keystore error handling",
            "deleteAll()",
            "resetOnError: true",
            "job-scoped secrets and least-privilege SSH/deploy keys",
            "minimumReleaseAge",
            "GitLeaks",
            "pinned MCP server packages",
            "structured diagnostic redaction",
            "OSVC-008",
            "OSVC-009",
            "OSVC-010",
            "OSVC-011",
        ):
            self.assertIn(marker, leaf, marker)

        for marker in ("tools/security_pattern_probe.py", "adversarial-code-review-playbook.md", "local MCP servers"):
            self.assertIn(marker, owner, marker)

    def test_security_probe_and_hardened_patterns_wired_across_playbooks(self):
        wired_markers = {
            "skills/references/adversarial-code-review-playbook.md": ("tools/security_pattern_probe.py", "owasp-application-security-awareness.md", "sg-security-ok"),
            "skills/references/implementation-excellence-preflight.md": ("tools/security_pattern_probe.py", "fail closed", "deleteAll()"),
            "skills/010-sg-technical/references/technical-audit-protocol.md": ("tools/security_pattern_probe.py", "owasp-application-security-awareness.md"),
            "skills/010-sg-technical/references/technical-project-audit.md": ("tools/security_pattern_probe.py scan", "GitLeaks", "MCP package pinning"),
            "skills/010-sg-technical/references/technical-file-audit.md": ("tools/security_pattern_probe.py diff", "Mollie"),
            "skills/010-sg-technical/references/technical-global-audit.md": ("tools/security_pattern_probe.py scan", "shared-package blast radius", "GitLeaks"),
            "skills/010-sg-technical/references/dependency-audit-playbook.md": ("Exact-pinned MCP runners", "minimumReleaseAge", "GitLeaks"),
            "skills/002-sg-maintain/references/maintenance-playbooks.md": ("tools/security_pattern_probe.py scan", "owasp-application-security-awareness.md", "GitLeaks"),
            "skills/001-sg-build/references/build-delivery-route.md": ("tools/security_pattern_probe.py diff",),
            "skills/102-sg-start/references/implementation-and-proof.md": ("tools/security_pattern_probe.py diff",),
            "skills/106-sg-fix/references/bug-fix-workflow.md": ("tools/security_pattern_probe.py diff",),
            "skills/103-sg-verify/references/verification-security-ui-runtime.md": ("tools/security_pattern_probe.py",),
            "skills/103-sg-verify/references/verification-ci.md": ("job-scoped", "persist-credentials: false"),
            "skills/references/flutter-engineering-playbook.md": ("FE-SVC-12", "deleteAll()", "FLUTTER-ENG-003"),
            "skills/references/runtime-diagnostics-surface.md": ("Structured redaction contract", "access_token"),
            "skills/references/astro-site-playbook.md": ("zero third-party analytics, trackers, or pixels", "Referrer-Policy: no-referrer"),
            "shipglows_data/workflow/playbooks/cybersecurity-project-readiness-and-maintenance-playbook.md": ("tools/security_pattern_probe.py", "GitLeaks"),
            "shipglows_data/workflow/checklists/cybersecurity-project-readiness-and-maintenance-checklist.md": (
                "security-pattern-probe",
                "security-ci-secrets-and-mcp-pinning",
                "security-supply-chain-cooldown-and-gitleaks",
                "security-fail-closed-and-entitlements",
                "security-sensitive-routes-and-redaction",
            ),
            "shipglows_data/workflow/playbooks/maintenance-freshness-and-dependency-operations-playbook.md": ("tools/security_pattern_probe.py scan", "GitLeaks"),
        }
        for rel_path, markers in wired_markers.items():
            text = (ROOT / rel_path).read_text(encoding="utf-8")
            for marker in markers:
                self.assertIn(marker, text, f"{rel_path}: missing {marker}")

    def test_skillspector_inspired_completeness_local_flow_and_fingerprint_contracts(self):
        awareness = (ROOT / "skills/references/owasp-application-security-awareness.md").read_text(encoding="utf-8")
        checklist = (ROOT / "skills/references/owasp-stack-vulnerability-class-checklist.md").read_text(encoding="utf-8")
        review = (ROOT / "skills/references/adversarial-code-review-playbook.md").read_text(encoding="utf-8")

        for marker in ("--fail-on-incomplete", "completeness", "[fp:<hash>]", "--baseline"):
            self.assertIn(marker, awareness, marker)
            self.assertIn(marker, review, marker)
        self.assertIn("completeness=partial", review)
        self.assertIn("stale_suppression", review)

        for marker in (
            "NVIDIA / SkillSpector",
            "https://github.com/NVIDIA/SkillSpector",
            "Apache 2.0",
            "OSVC-012",
            "completeness=partial",
            "--fail-on-incomplete",
            "PIP_INDEX_URL",
            "NPM_CONFIG_REGISTRY",
            "node-serialize",
            "SafeLoader",
            "--baseline",
            "[fp:...]",
        ):
            self.assertIn(marker, checklist, marker)

    def test_three_tier_gates_byok_and_two_account_isolation_contracts(self) -> None:
        awareness_body = (ROOT / "skills/references/owasp-application-security-awareness.md").read_text(encoding="utf-8").split("\n---", 2)[-1]
        checklist_body = (ROOT / "skills/references/owasp-stack-vulnerability-class-checklist.md").read_text(encoding="utf-8").split("\n---", 2)[-1]

        for marker in (
            "OSVC-013",
            "BYOK",
            "tools/pre_commit_security_gate.py",
            "tools/pre_push_gate.py",
            "bundle-scan",
            "templates/two_account_isolation_test_playbook.md",
        ):
            self.assertIn(marker, checklist_body, marker)

        for marker in (
            "--fail-on-incomplete",
            "completeness",
            "[fp:<hash>]",
            "--baseline",
            "tools/pre_commit_security_gate.py",
            "tools/pre_push_gate.py",
            "bundle-scan",
            "BYOK",
            "templates/two_account_isolation_test_playbook.md",
        ):
            self.assertIn(marker, awareness_body, marker)

        wiring = {
            "skills/005-sg-ship/references/ship-execution-playbook.md": (
                "tools/pre_commit_security_gate.py",
                "tools/security_pattern_probe.py",
            ),
            "skills/004-sg-deploy/references/release-confidence-workflow.md": ("bundle-scan",),
            "skills/103-sg-verify/references/verification-security-ui-runtime.md": (
                "bundle-scan",
                "templates/two_account_isolation_test_playbook.md",
            ),
            "skills/references/implementation-excellence-preflight.md": (
                "BYOK",
                "templates/two_account_isolation_test_playbook.md",
            ),
        }
        for rel_path, markers in wiring.items():
            text = (ROOT / rel_path).read_text(encoding="utf-8")
            for marker in markers:
                self.assertIn(marker, text, f"{rel_path}: missing {marker}")

        playbook = ROOT / "templates/two_account_isolation_test_playbook.md"
        self.assertTrue(playbook.is_file())
        playbook_text = playbook.read_text(encoding="utf-8")
        for stack_marker in ("Convex", "FastAPI", "Supabase / Postgres RLS"):
            self.assertIn(stack_marker, playbook_text, stack_marker)


if __name__ == "__main__":
    unittest.main()
