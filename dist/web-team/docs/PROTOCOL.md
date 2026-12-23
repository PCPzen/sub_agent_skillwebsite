# TEAM PROTOCOL v4 (core rules & relevant lessons are inlined into `docs/context/<agent>.md`)

## 1. Golden rules
1. **One owner per file.** Ownership is machine-enforced (hook while working, git audit at every gate). Need a change in someone else's file? Write a Change Request (CR) in your handoff.
2. **Contracts before code.** API (`docs/contracts/api.yaml` or `prisma/schema.prisma` + TS types in `nextjs-app-router` stack), DB, design tokens and shared types are written by their owner before anyone builds on them. Code that disagrees with a contract is a bug in the code unless a CR amends the contract.
3. **Clean start (Inline Pack).** You remember nothing. `webteam.py context` inlines core rules and your tagged lessons from `docs/LESSONS.md` directly into `docs/context/<agent>.md`. Missing pack or missing input = `BLOCKED`, do not guess.
4. **Evidence, not claims.** "Done" means commands were run and their exit codes are in the handoff (section 6). A second agent (`gate-verifier`) re-runs them.
5. **No invented facts.** Versions, APIs, flags, statistics, prices, quotes: check the registry / official docs / source file. Unknown = `ASSUMPTION-nn` (+ `[PLACEHOLDER: ...]` in user-facing copy).
6. **Small reversible steps.** Minimal diffs; no drive-by refactors; new dependencies need a line in `docs/DECISIONS.md`.
7. **Root cause, not patch.** Bugs: reproduce -> isolate -> explain -> fix -> regression test (fails before, passes after) -> lesson.
8. **Design is not decoration.** No generic "AI look". The Impeccable skill defines the craft floor; the detector and the design-critic enforce it (section 9).
9. **Human craft & engineering standards.** Follow `SOLID`, `DRY`, `KISS`, `YAGNI`, `Separation of Concerns`, Feature Colocation, and Readability over Cleverness (`camelCase` vars, `PascalCase` components). Real copy, consistent naming, edge cases (empty, loading, error, long Thai text, 360px), WCAG 2.2 AA accessibility.
10. **Resilient data & observability.** Databases must pass `1NF -> 2NF -> 3NF/BCNF` + Data Dictionary before code, enforce DB-level Foreign Keys, use `TIMESTAMPTZ`, `deleted_at`, `UUIDv7`/Surrogate PKs, `DECIMAL` for money, `VARCHAR` for phone/postal codes, and `IS NULL`/`IS NOT NULL`. Never run destructive DDL (`DROP DATABASE`, `TRUNCATE TABLE`) ad-hoc. Backend uses Structured JSON Logging with PII/Password Data Masking and zero N+1 queries.
11. **Velocity & 3-Round Rule.** Keep tasks/PRs modular (`< 400 LOC` guideline). Review comments use `[Must fix]`, `[Nitpick]`, `[Question]`. If a review dispute exceeds 3 rounds, stop and escalate to `solution-architect` or the user and record the decision.

## 2. Modes (chosen at G0 with `webteam.py mode ...`)
| Mode | Use for | Gates |
|---|---|---|
| `lean` | static sites, landing pages, 1-5 pages, no backend | G0 G1 G3 G4 G6 G9 |
| `full` | greenfield apps with accounts, database, API | G0 ... G9 |
| `feature` | fast-track new feature in an existing project | F1 G4 G6 |
| `bugfix` | fixing/adjusting an existing project | BF |

## 3. Ownership
<!-- OWNERSHIP_TABLE_START -->
| Agent | May edit (enforced by hook + audit) |
|---|---|
| `requirements-analyst` | `docs/01-requirements/**` |
| `researcher` | `docs/00-research/**` |
| `solution-architect` | `docs/02-architecture/**`, `docs/contracts/api.*`, `docs/DECISIONS.md`, `src/types/**` |
| `database-architect` | `docs/contracts/db.*`, `docs/02-architecture/data-dictionary.md`, `docs/02-architecture/normalization-proof.md` |
| `diagram-designer` | `docs/diagrams/**` |
| `ux-ui-designer` | `docs/03-design/**`, `docs/contracts/design-tokens.*`, `DESIGN.md`, `public/assets/icons/**`, `public/favicon.ico` |
| `content-seo-writer` | `docs/04-content/**`, `content/**`, `i18n/messages/**`, `public/images/**` |
| `frontend-dev` | `src/app/**`, `src/pages/**`, `src/layouts/**`, `src/components/**`, `src/features/**`, `src/styles/**`, `src/mocks/**`, `src/hooks/**`, `src/lib/**`, `src/client/**`, `src/store/**`, `src/assets/**`, `index.html`, `public/fonts/**`, `public/*.txt`, `public/*.xml`, `public/*.webmanifest`, `public/manifest.json` |
| `backend-dev` | `src/server/**`, `src/api/**`, `src/app/api/**`, `src/actions/**`, `src/db/**`, `prisma/**`, `db/**`, `drizzle/**`, `migrations/**` |
| `qa-tester` | `tests/**`, `e2e/**`, `docs/05-qa/**`, `__tests__/**` |
| `security-reviewer` | `docs/06-security/**` |
| `a11y-perf-auditor` | `docs/07-audits/**` |
| `design-critic` | `docs/10-design-review/**`, `.webteam/screens/**` |
| `code-reviewer` | `docs/08-reviews/**` |
| `devops-engineer` | `.github/**`, `Dockerfile`, `.dockerignore`, `docker-compose*.yml`, `deploy/**`, `docs/09-ops/**`, `vercel.json`, `netlify.toml`, `wrangler.toml` |
| `gate-verifier` | `docs/11-verification/**` |
| `debugger` | `src/**`, `tests/**`, `e2e/**`, `prisma/**`, `db/**`, `migrations/**`, `docs/05-qa/bugs/**` |
| `orchestrator` (main session) | `docs/handoffs/**`, `docs/context/**`, `docs/gates/**`, `docs/TASKS.md`, `docs/STATUS.md`, `docs/RETRO.md`, `docs/templates/**`, `docs/PROTOCOL.md`, `docs/LESSONS.md`, `PRODUCT.md`, `README.md` |

**Shared files** (the listed agents may edit; everyone else must file a Change Request):

- `package.json`, `package-lock.json`, `pnpm-lock.yaml`, `yarn.lock`, `bun.lockb`, `bun.lock` -> `solution-architect`, `frontend-dev`, `backend-dev`, `devops-engineer`, `debugger`, `qa-tester`
- `tsconfig*.json`, `**/*.config.{js,ts,mjs,cjs,json}`, `.eslintrc*`, `.prettierrc*`, `.editorconfig`, `.gitignore`, `.nvmrc`, `.npmrc` -> `solution-architect`, `frontend-dev`, `devops-engineer`, `qa-tester`, `debugger`
- `.env.example` -> `solution-architect`, `frontend-dev`, `backend-dev`, `devops-engineer`
- `webteam.config.json` -> `solution-architect`, `devops-engineer`
- `docs/contracts/CHANGELOG.md` -> `solution-architect`, `database-architect`, `ux-ui-designer`
- `docs/LESSONS.md` -> `debugger`
- `.impeccable/**` -> `ux-ui-designer`, `design-critic`, `frontend-dev`
- `README.md` -> `devops-engineer`, `content-seo-writer`

**Never writable by any agent:** `.git/**`, `.env`, `.env.*`, `**/node_modules/**`, `.webteam/tools/**`, `.webteam/ownership.json`, `.webteam/gates.json`, `.webteam/state/**`, `.agents/**`, `.agent/**`, `.claude/**` (except `.env.example`)
<!-- OWNERSHIP_TABLE_END -->
Exclusive lanes: `src/app/api/**`, `src/actions/**`, `src/server/**`, `src/api/**`, DB and migrations are backend-only (plus architect/debugger). Unit tests live next to the code they test and belong to that code's owner; `tests/**` and `e2e/**` belong to `qa-tester`. The `debugger` may touch source only for the ticket it was given and must list every file in the ticket and handoff.

## 4. Gates (run by script: `python3 .webteam/tools/webteam.py gate G4`)
```
G0 Intake -> G1 Requirements -> G2 Architecture+Contracts -> G3 Design+Content (anti-slop gate)
-> G4 Build (frontend || backend, against contracts) -> G5 Integrate -> G6 Verify (qa || security || a11y-perf || design-critic)
-> G7 Review -> G8 Release -> G9 Smoke + Retro
```
A gate passes only when `gate` exits 0. The result is written to `docs/gates/<G>.json` and is the single source of truth for "is it done". Passing a gate in `--checkpoint` mode commits and tags `webteam/<G>-pass`, which becomes the base for the next ownership audit and the rollback point.

## 5. Dispatch
The orchestrator writes your task pack, activates you (`webteam.py activate G4 frontend-dev`), runs you, deactivates, then audits. Parallel agents run in isolated branches/worktrees when the harness supports it; the orchestrator merges only after `audit --agent <you> --base <ref> --head <branch>` is clean.

## 6. Handoff and evidence (`docs/handoffs/<NN>-<agent>.md`, template `docs/templates/handoff.md`)
The file starts with YAML front matter (agent, gate, date, status, next_recommended_agent, files_created, files_modified, change_requests). Section "Evidence" holds fenced blocks in exactly this shape:
```
$ npm run build
exit: 0
```
Only plain commands (no `;`, `&&`, pipes, redirects). Output excerpts go on separate lines after `exit:`. If a tool cannot run here, write `fallback:` with what you did instead and what stays unverified. List every file you created or changed.

## 7. Change Requests and contract amendments
- A CR names target owner, file, change, reason. The orchestrator routes it as a small task.
- Contract files are amended only by their owner and each amendment is logged in `docs/contracts/CHANGELOG.md` as `- [G4] api.yaml: what changed and why`. Budget: 2 amendments per gate; a third means the design is wrong, escalate to `solution-architect` for review.

## 8. Bug lifecycle and lessons
`OPEN -> IN_PROGRESS -> RESOLVED -> VERIFIED -> CLOSED` (`WONT_FIX` needs a reason). Severity: S1 blocker, S2 major, S3 minor. Roles: finders open tickets (`docs/templates/bug.md`); `debugger` fixes and writes the `lesson`; `qa-tester` marks `VERIFIED` after re-running; orchestrator closes after the gate. Every verified/closed ticket must carry a one-line **lesson**, copied by the debugger into `docs/LESSONS.md` (merge duplicates, keep the file under 40 lines). Max 3 fix attempts per bug, then `solution-architect` reviews the structure.

## 9. Design quality (Impeccable)
- `PRODUCT.md` (orchestrator, from `impeccable init` at G0) holds product truth: users, jobs, tone, platform.
- `ux-ui-designer` follows the `impeccable` skill: shape the brief, commit to a visual world, write `DESIGN.md`, tokens, component specs and **static HTML prototypes** in `docs/03-design/prototypes/`.
- `frontend-dev` builds from tokens + prototypes, applies the craft floor, runs the detector before handoff.
- `design-critic` reviews prototypes (G3) and the built pages (G6): critique + audit, front-matter score and P0/P1 counts.
- Gate `impeccable` runs `impeccable detect` on prototypes and source: any non-advisory finding fails the gate. A deliberate exception needs a recorded ignore plus a line in the brief; "the model liked it" is not a reason.

## 10. Escalation
Blocked >1 attempt on the same thing: stop, write `BLOCKED` with what you tried. Never loop. Conflicting instructions between pack, protocol and lessons: protocol wins, then the pack, then lessons; report the conflict.

## 11. Language
Talk to the orchestrator in the user's language (Thai if the user writes Thai). Code, identifiers, commit messages: English. Site copy: the languages set in requirements.
