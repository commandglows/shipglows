# 708-sg-blitz

Internal engine for the public `shipglows blitz` mode.

It ranks safe, evidence-backed project work by durable value per wall-clock
minute (product impact, customer experience, perceived performance, and software
feel/delight ahead of purely internal refactoring), runs a multi-facet static
opportunity sweep when ready specs run dry, and advances candidates continuously
under the mandatory implicit no-local-execution policy. Adding `live` (`shipglows blitz live`) prompts the operator with concise
educational non-developer product/UX decisions in real time (plus a brief
focus/horizon kickoff only when omitted) while disjoint safe work continues;
without `live`, Blitz stays silent and skips blocked items. It remains one
global mode mapping four high-yield focus lanes (content/SEO, product/UX/feel,
features/tests, specs/security) to existing ShipGlows métier owners. It
freezes the chantier root(s), auto-excludes `.shipglows-blitz/` via repo-local
`.git/info/exclude`, coordinates atomic claims (with `list`, `release`, and
operator-approved `prune`), allows claim-disjoint parallel write workers (2–3
concurrent max) with overlapping read-only static adversarial review, records
slice-by-slice handoffs in `.shipglows-blitz/handoffs/<run-id>.json`, and stays
on the active provider quota. Model effort and agent count remain task-fit
decisions, never ways to consume credits artificially.

It may inspect and edit files inside the frozen root(s), but it never executes
project workloads, installs dependencies, commits, pushes, deploys, changes
client Fast settings, or claims verification.

Operators should use `shipglows blitz`, not the numeric engine name. Add
`#nolocal` to an ordinary métier command when the objective is already selected
and only the no-local-execution restriction is wanted. The former
`shipglows nolocal <objective>` spelling remains a compatibility alias.
