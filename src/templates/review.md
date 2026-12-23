---
gate: G7
verdict: APPROVE        # APPROVE | REQUEST_CHANGES
functionality: PASS     # PASS | FAIL
security: PASS          # PASS | FAIL
performance: PASS       # PASS | FAIL
standards: PASS         # PASS | FAIL
must_fix: 0
blockers: 0
majors: 0
minors: 0
nits: 0
questions: 0
rounds_used: 1          # Max 3 rounds (3-Round Rule -> escalate to solution-architect/user)
---
# Code Review Report (G7)

## 1. Summary & What Is Solid (max 3 lines)
- Diff scope: `git diff <base>..HEAD --stat` (`<N>` LOC changed; target `< 400 LOC` per task/PR)
- Solid: ...

## 2. 4-Domain Review Checklist Matrix
| Domain | Status | Verified Checks |
| :--- | :---: | :--- |
| **01. Functionality** | PASS/FAIL | Ticket/PRD completeness, edge cases, robust error handling & return values |
| **02. Security** | PASS/FAIL | Zero secrets/PII in code or logs, external inputs validated (Zod/boundary), least-privilege DB |
| **03. Performance** | PASS/FAIL | No redundant DB queries, zero N+1 problems, execution plan / indexes checked |
| **04. Design & Standards** | PASS/FAIL | SOLID/DRY/KISS/YAGNI/SoC, feature colocation, naming (`camelCase`/`PascalCase`), tests assert behaviour |

## 3. What Bots Miss (Human Security & Architecture Audit)
- [ ] **Race Conditions:** Concurrency / shared state / double-submit checked
- [ ] **Resource Leaks:** DB connections, file handles, listeners properly released
- [ ] **Sensitive Data Exposure:** Zero PII/passwords/tokens in structured logs (Data Masking verified)
- [ ] **Business Logic Bypass:** Authorisation + input validation enforced server-side on every path

## 4. Spot-Checked Handoff Claims (3 Claims Verified)
1. Claim: ... -> Verified via: ...
2. Claim: ... -> Verified via: ...
3. Claim: ... -> Verified via: ...

## 5. Findings (`[Must fix]` | `[Nitpick]` | `[Question]`)
| Prefix | Severity | File:Line | Why It Matters | Suggested Fix |
| :--- | :--- | :--- | :--- | :--- |
| `[Must fix]` | blocker/major | | | |

## 6. Escalation / 3-Round Rule Log
- If any finding exceeds **3 back-and-forth rounds**, stop commenting and escalate to `solution-architect` or the user; record the agreed resolution here.
