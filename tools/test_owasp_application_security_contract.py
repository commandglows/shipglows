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


if __name__ == "__main__":
    unittest.main()
