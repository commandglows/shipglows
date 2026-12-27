---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: ShipGlows
created: "2026-12-08"
updated: "2026-12-27"
status: active
source_skill: 900-shipglows-core
scope: editorial-pr-and-authority-outreach-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: none
docs_impact: yes
linked_systems:
  - skills/009-sg-marketing/SKILL.md
  - skills/009-sg-marketing/references/gtm-audit-playbook.md
  - skills/406-sg-seo/references/seo-ai-visibility-review.md
  - skills/406-sg-seo/references/seo-project-audit.md
  - skills/202-sg-emailing/SKILL.md
  - skills/references/operator-roles/traffic-manager.md
  - skills/references/offer-and-gtm-growth-doctrine.md
  - skills/references/pre-gtm-launch-readiness-gate.md
  - skills/references/public-author-and-social-identity-contract.md
  - skills/references/editorial-anti-slop-contract.md
  - skills/references/launches-organic-and-partnerships-playbook.md
  - shipglows_data/business/affiliate-programs.md
  - tools/shipglows_openpagerank.py
depends_on: []
supersedes: []
evidence:
  - "Operator choice O1 2026-12-08: separate conditional playbook covering listicle outreach, reactive PR (including Press Ranger Pro MCP), podcast guesting, directories/comparators/alternative pages/newsletters, and EN/FR newswire guardrails."
next_review: "2027-06-08"
next_step: "python -m unittest tools.test_acquisition_outreach_playbooks_contract"
---

# Editorial PR And Authority Outreach Playbook

Direct conditional leaf; it chains to no skill-local sibling references. Load only when GTM, SEO/AEO, or traffic arbitration covers listicle inclusion, reactive PR, podcast guesting, curated directories/comparators, on-site alternative pages, niche newsletter partnerships, or press-release/newswire guardrails.

## Prerequisites & Human-Send Gate

Before planning or drafting editorial outreach:

- Enforce the Offer-Before-Growth (`$SHIPGLOWS_ROOT/skills/references/offer-and-gtm-growth-doctrine.md`, `offer-gate: incomplete (soft-blocked)` if 7 Offer pillars or AI-compounding thesis are unresolved) and Pre-GTM (`$SHIPGLOWS_ROOT/skills/references/pre-gtm-launch-readiness-gate.md`, `pre-gtm: ready` or explicit operator override for bounded pilots) gates.
- Enforce truth and persona discipline against `shipglows_data/editorial/claim-register.md`, `$SHIPGLOWS_ROOT/skills/references/editorial-anti-slop-contract.md`, and `$SHIPGLOWS_ROOT/skills/references/public-author-and-social-identity-contract.md`. Never fabricate credentials, metrics, customer counts, or press mentions.
- **Draft-only / Human-send rule**: agents research targets, triage fit, verify citations, and produce copy-ready drafts; humans approve and send every outreach email, journalist reply, podcast pitch, or directory/PR submission.

## 1. Listicle & Comparison-Article Outreach

Manual, high-intent placement in existing ranking articles (`"Best X tools"`, `"Top X"`, `"X alternatives"`):

1. **Discover ranking targets**: collect live SERP/AI-cited listicles and comparison posts matching the exact ICP use case; verify freshness and real editorial ownership (skip dead blogs and pure scraper farms). When `OPENPAGERANK_API_KEY` or cached monthly entries exist, optionally triage domain link authority (0–10 spam-filtered score and 2018+ trend) with `shipglows-seo-audit authority`, never as the sole inclusion/exclusion criterion.
2. **Identify real authors/editors**: find the named writer, managing editor, or site owner (article byline, masthead, LinkedIn, public contact page) instead of generic `info@` blasts or scraped lists.
3. **Draft one single short hand-written email**:
   - open with one concrete, accurate observation from their specific article;
   - explain the honest fit for their readers (`Outcomes > Features`, clear differentiation from listed tools, exact pricing/plan state);
   - offer **free product access** (review sandbox or full trial) plus an optional **10-minute founder walkthrough call**.
4. **Zero mass blasting & zero aggressive follow-up**: send individually only; never deploy automated multi-step drip sequences (at most one brief polite check-in if explicitly requested by the operator).

## 2. Reactive PR & Journalist Queries

Sources: HARO, Featured, SOS (Source of Sources), X (`#journorequest` / `#PRrequest`), niche vertical press calls, and **Press Ranger Pro + MCP** when connected (falling back gracefully to manual/operator-supplied queries when MCP tools are absent).

1. **MCP & source triage**: when Press Ranger Pro MCP is connected, pull live queries read-only and filter strictly by ICP match, publication credibility, remaining deadline margin, and market/language fit before drafting (optionally enrich publication domain-authority triage with `shipglows-seo-audit authority` as a supporting signal alongside editorial quality).
2. **Evidence & compliance verification**: back every factual claim or number with verifiable primary sources. For psychology, health, sleep, stress, or addiction offers (e.g., Claiire, NoCocaine), verify claims against peer-reviewed evidence and project guidelines with zero cure promises or invented statistics.
3. **Draft-only expert quotes**: write concise, quote-ready answers as **drafts only**, tailored to the journalist's exact question and attributed strictly using declared bio/identity fields from `public-author-and-social-identity-contract.md`, for **human-only send/submission**.

## 3. Podcast Guesting & Founder Interviews

1. **Shortlist active ICP shows**: verify recent episode cadence, host style, listener ICP overlap, and matching language/region.
2. **Prepare 2–3 concrete angles**: propose specific non-promotional topics, lived domain stories, or data-backed lessons relevant to the audience rather than a product sales pitch.
3. **Bespoke pitch & follow-up**: cite one real recent episode and state the exact listener takeaway; keep pitches and any single polite follow-up human-sent.
4. **Conversion & repurposing bridge**: provide one dedicated tracked resource/UTM link for show notes and capture published interviews for downstream clips/articles via ContentGlows (`contentglows` MCP) or `007-sg-content`.

## 4. Directories, Comparators, Alternative Pages & Niche Newsletter Partnerships

- **Curated directories & comparators**: submit only to high-signal, ICP-relevant directories and SaaS/app comparators (no mass-directory spam); keep product labels, prices, and entitlements aligned with `shipglows_data/business/commercial-offer-catalog.md`.
- **On-site alternative & comparison pages** (`Alternative to X`, `Product vs X`): produce factual, dated BOFU SEO/AEO pages with honest trade-offs, verifiable competitor pricing/feature dates, valid structured data, locale parity where multi-locale applies, and anti-slop prose.
- **Niche newsletter partnerships**: target newsletters trusted by the exact ICP for tool spotlights, cross-promotions, or bounded sponsorships; verify audience fit first, track every placement via dedicated UTM/short links, and record commercial terms plus mandatory public disclosure in `shipglows_data/business/affiliate-programs.md` (never storing secrets). For coordinated organic launches and partner playbooks, load `$SHIPGLOWS_ROOT/skills/references/launches-organic-and-partnerships-playbook.md`.

## 5. Press Release & Newswire Guardrails

Distinguish earned coverage from paid syndication before committing budget or expectations:

- **Earned editorial PR vs paid newswire syndication**: paid press-release wires (e.g., Wholesale PR, AIWire, generic syndication networks) publish duplicate boilerplate carrying predominantly **`nofollow`** links and vanity logo strips that rarely drive lasting SEO authority or qualified buyers.
- **Usage rule**: reject paid newswires as a core SEO, link-building, or acquisition channel; allow them only for bounded operator-approved corporate milestones with explicit ROI/cost caveats.
- **Market & Language Fit Gate**: EN/US PR platforms and directories (HARO, Featured, SOS, Press Ranger EN feeds) serve EN/US/international offers; FR/francophone brands (such as Claiire or NoCocaine) must prioritize **specialized FR press, francophone podcasts, and FR vertical newsletters/directories** over irrelevant EN syndication.

## 6. Measurement, WIP-3 & Proven-Winner Discipline

- Track authority and outreach bets within the project's **WIP-3** experiment cap (`contentglows` MCP cockpit by default for managed editorial campaigns; `shipglows_data/business/gtm.md` `## Experiments` fallback for non-editorial outreach tests).
- Evaluate on observed outcomes: reply rate, earned placements, referral/UTM sessions, activated signups, and paid conversions (`missing data != 0`; raw links or views != conversions).
- Run **Kill / Improve / Keep** reviews changing **1 `changed_variable`** per iteration, and **never automate cold pitches, listicle emails, or journalist submissions** — standardize only proven research, triage, or attribution checklists.
