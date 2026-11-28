# Audit Log

> Audit freshness uses `skills/references/audit-cadence-matrix.json`. New traffic-first audit records should include `domain: <matrix-id>` and keep `date`, `overall`, `issues`, and `scope`; historical table and alias-based records remain readable by the cadence checker.

| Date | Scope | Design | Copy | SEO | GTM | Translate | Deps | Perf | Code | Issues |
|------|-------|--------|------|-----|-----|-----------|------|------|------|--------|
| 2026-04-28 | project | — | — | — | — | — | — | — | C | 0 critical / 2 high fixed / 2 high open / 2 medium open |
| 2026-04-29 | file: local/dev-tunnel.sh | — | — | — | — | — | — | — | B | 0 critical / 3 high fixed / 3 medium fixed / 1 high open |
| 2026-04-29 | project | — | — | — | — | — | — | B | — | 0 critical / 2 high fixed / 2 medium fixed / 1 high open / 1 medium open |

🟢 [ShipGlows] audit: Translate public site French locale | date: 2026-06-11 | overall: accepted | issues: main routes translated; skill Markdown intentionally remains English for agent contract reliability | scope: site
🟠 [ShipGlows] audit: Site design tokens | date: 2026-06-12 | overall: D | issues: 3 high / 4 medium | scope: site
🟠 [ShipGlows] audit: Dependency health for site | date: 2026-06-20 | overall: C | issues: 2 high / 1 moderate / 1 low / 1 major upgrade | scope: site
🟡 [ShipGlows] audit: Dependency health for tui | date: 2026-06-20 | overall: C | issues: 1 missing lockfile / 1 unpinned toolchain / 1 proof gap | scope: tui
🟠 [ShipGlows] audit: DevServer startup latency | date: 2026-07-17 | overall: D | issues: 2 high / 2 medium | scope: CLI startup and environment shortcuts | id: perf-devserver-startup-2026-07-17
🟡 [ShipGlows] audit: Workflow docs tidy, lot D2 delivered | domain: workflow-tidy | date: 2026-10-20 | overall: partial | issues: 67 delivered docs, 101 done TASKS rows and 6 closed BUGS rows removed in b724971e; 41 living pointers repaired; 52 archived and 84 dormant items remain for lots D1/D3 | scope: shipglows_data/workflow | next_due: 2026-12-19
🟢 [ShipGlows] audit: Workflow docs tidy, full pass | domain: workflow-tidy | date: 2026-11-28 | overall: done | issues: 123 workflow docs deleted (delivered specs, closed bugs, raw conversations, legacy archives/ tree) plus 1 technical proof doc; 4 done TASKS rows, 8 closed BUGS rows and 7 TEST_LOG sections removed; 26 dormant docs resumed as TASKS rows; 8 contract tests decoupled from delivered specs; recovery commit 9e2e3ee8; 15 dormant and 25 test-pinned items remain | scope: shipglows_data/workflow | next_due: 2027-01-27
