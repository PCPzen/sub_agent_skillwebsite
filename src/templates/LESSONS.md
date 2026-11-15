# LESSONS (every agent reads this before starting; keep under 40 lines; merge duplicates)

Format: `- [BUG-id | layer | category] RULE (reason)`. Written by the debugger when a ticket is resolved; pruned by the orchestrator at G9.

- [seed | frontend | layout] Thai has no spaces between words: set `lang="th"`, use `overflow-wrap:anywhere` for user content and test the longest real string at 360px.
- [seed | frontend | i18n] Never build sentences by concatenating translated fragments; use placeholders and ICU plurals.
- [seed | all | contract-drift] When code and contract disagree, the contract wins unless a CR amends it; never rename a field on one side only.
- [seed | frontend | design-slop] Raw hex/rgb in components is token drift; use tokens (the gate fails it).
- [seed | backend | security] Validate at the boundary and return the standard error wrapper; never leak stack traces or SQL.
- [seed | qa | flake] A test that needs a retry to pass is a bug in the test or the product; find out why.
- [seed | all | evidence] "It works" needs a command and exit code in the handoff; reading the code is not verification.
