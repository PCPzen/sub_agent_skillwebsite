---
agent: <agent-name>
gate: G4
date: YYYY-MM-DD
status: COMPLETED          # COMPLETED | BLOCKED | NEEDS_CR
next_recommended_agent: gate-verifier
assumptions_count: 0
loc_changed: 0             # Target < 400 LOC per task/PR for effective review
files_created:
  - ""
files_modified:
  - ""
change_requests:
  - target_owner: ""
    file: ""
    reason: ""
---
# Handoff: <agent> / <gate>

## 1. Context: Why & What (max 5 lines)
- **Why (ticket / problem):**
- **What (summary of change):**
- **Visual Aids (UI changes only — Before/After screenshot or prototype path):** `N/A`

## 2. Inputs used
- `path`: why it mattered

## 3. Outputs
| File | New/Edit | Purpose |
|---|---|---|

## 4. Decisions made
(Architectural ones are also appended to docs/DECISIONS.md by the architect.)

## 5. ASSUMPTIONS (need confirmation)
ASSUMPTION-01: ...

## 6. Evidence of verification
```
$ <command>
exit: 0
<short output excerpt>
```
`fallback:` lines go here when a tool could not run, with what remains unverified.

## 7. Blockers / risks

## 8. Change Requests (also in front matter)
| Target owner | File | Change needed | Why |
|---|---|---|---|

## 9. Requests to other agents
| To | Task | Input files | Expected output files | Acceptance check |
|---|---|---|---|---|

## 10. Definition of Done
- [ ] Only touched files I own; every file listed in the front matter
- [ ] Verified by running commands (section 6), exit codes recorded
- [ ] Contracts respected; no unlogged amendments
- [ ] No TODO without a ticket; no invented facts
