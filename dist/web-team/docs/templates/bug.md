---
id: BUG-000
title: ""
status: OPEN              # OPEN | IN_PROGRESS | RESOLVED | VERIFIED | CLOSED | WONT_FIX
severity: S2              # S1 blocker | S2 major | S3 minor
layer: frontend           # frontend | backend | contract | design | content | infra | test
story: US-000
found_by: qa-tester
assigned_to: debugger
attempts: 0
root_cause_category: ""   # contract-drift | state | i18n | a11y | layout | security | perf | config | tooling | copy | design-slop
files_changed:
  - ""
lesson: ""
---
# BUG-000: title

## Steps to reproduce

## Expected

## Actual

## Evidence
```
$ <command that shows the failure>
exit: 1
```

## Suspected area

## Root cause (debugger)

## Fix (debugger)

## Regression test (debugger)
Test file and name. It must fail before the fix and pass after.
```
$ <command running the regression test after the fix>
exit: 0
```

## Verification (qa-tester)
Re-run result and neighbouring tests.
