---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-04"
updated: "2026-12-04"
status: active
source_skill: 302-sg-help
scope: help-mode-detection
owner: Diane
confidence: high
risk_level: low
security_impact: no
docs_impact: yes
linked_systems: [skills/302-sg-help/SKILL.md]
depends_on: []
supersedes: []
evidence: ["Question-route bullets moved verbatim from the compacted help Mode Detection section."]
next_step: "/103-sg-verify compact monolithic skill references"
---

# Help Mode Detection Routes

These routes answer question classes that `SKILL.md` does not keep inline. Each bullet is one route, applied after the mode checks in `SKILL.md`.

## Question Routes

- If the user asks why ShipGlows asked, did not ask, or should have asked a question, load `skills/references/question-contract.md`.
- If the user asks about passivity, autonomy, collaboration style, business framing, or what the operator is expected to provide, load `skills/references/operator-partnership-contract.md`.
- If the user asks about a named profile such as `Victoire`, `SEO Specialist`, or `Tariq`, or asks who should answer a business/growth/search/acquisition question, load the matching profile plus its operator role and answer from that distinction.
- If the user asks whether `%Victoire` or `#Victoire` should be used, answer: `%<Profile>` is the canonical named-profile syntax at the router/governance layer; `#<Tag>` stays for focus tags.
- If the user asks about `#local`, `#nolocal`, `#ci`, or the difference between a mode and an execution tag, load `skills/references/execution-posture-tags.md` and preserve the authority boundary.
- If the user asks about `#feature:<term>`, explain it as an optional technical-navigation hint for behavior-index recovery before broad search, not a command language, and note that the free-text request still matters.
- If the user asks what `#rules`, `#docs`, `#public-docs`, or `#internal-docs` mean, load the matching governance reference and explain the distinction rather than answering from local shorthand.
- If the user asks about `~/.shipglows/data/`, the private memory repo, versioned private data, why it is separate from public repos, or why a skill must name a private-data namespace, load `skills/references/private-data-repo-contract.md` and explain the storage, clone, and explicit-capability distinctions.
- If the user asks about reference/playbook discovery, semantic resource IDs, starter packs, expansion, or the resolver, resolve `shared:resource-discovery` and explain its authority boundary without presenting recommendations as mandatory gates.
- Use `$SHIPGLOWS_ROOT/skills/references/chantier-tracking.md` for canonical trace/process role doctrine instead of maintaining a duplicate role matrix here.
