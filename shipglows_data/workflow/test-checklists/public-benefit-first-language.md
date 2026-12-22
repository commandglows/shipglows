---
artifact: test_checklist
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-22"
updated: "2026-12-22"
status: active
source_skill: sg-content
scope: public-benefit-first-language
owner: Diane
confidence: high
risk_level: medium
security_impact: none
docs_impact: yes
linked_systems:
  - shipglows_data/editorial/public-benefit-language.md
depends_on: []
supersedes: []
evidence:
  - "ShipGlows App 76defab8, f24888d2 and 92cc4b9b. Local Astro and Chromium."
next_step: "Repeat when the shared promise changes."
---

# Public language verification, 2026-12-22

| Scenario | Result | Observation and repeatable check |
| --- | --- | --- |
| PBL-FOUNDATION | pass | Read the first heading of / and /fr/. Both put choosing work and reviewing checks first. Follow /docs and /fr/docs for the decision and verification trail. |
| PBL-PARITY | pass | Compare /why-not-just-prompts with /fr/pourquoi-pas-de-simples-prompts. Both retain form fields and their rationale. The two skill-modes pages describe local improvements and exclude publication. |
| PBL-CLAIM | pass | Review /faq, /fr/faq and the two docs pages against the language guide. Reject guaranteed security or certification. Proportionate checks are described. The automated mode no longer promises unlimited time or credits. |
| PBL-LEGACY | pass | Scan shared copy, active pages and skill records for old sf-spec, sf-ready, sf-start and sf-verify commands. Zero hits. No obsolete sf- commands seen in the rendered route set. |
| PBL-SKILL | pass | Compare all 46 card jobs with 40 numbered skills and six public routers. Keep diagnosis separate from repair, verification separate from guaranteed results and approval separate from deployment. Check /skills/sg-auth-debug, /skills/sg-prod and /skills/sg-ship for these boundaries. |
| PBL-RENDER | pass | Chromium at 360 and 1280 px on 46 skill pages and eight EN/FR pairs (home, docs, skills, FAQ, about, status, modes, comparison). All 124 observations returned HTTP 200 with a heading and no horizontal document overflow. Local pnpm build, Vercel header checks and Studio exclusion passed. |

The French status URL is /fr/statut. Skill details remain in English. No deployment, external login, production traffic or measured user outcome is required for these checks.
