# v3 -> v4 (Unified Engineering & Database Rigor Edition)

อัปเกรดจากองค์ความรู้เชิงวิศวกรรมใน PDF ทั้ง 6 เล่ม (87 หน้า): Requirements Engineering, Database Design, DB Design Case Studies, Normalization (1NF–BCNF), SQL Architecture, และ Unified Code Review Blueprint

## แก้บั๊กจาก v3
- แก้ชื่อไฟล์ไม่ตรง gate ใน `requirements-analyst.md` (`prd.md`/`stories.md` -> `PRD.md`/`user-stories.md`)
- แก้ชื่อไฟล์ไม่ตรง gate ใน `devops-engineer.md` (`release-checklist.md` -> `docs/09-ops/runbook.md`)

## ฟีเจอร์ใหม่ใน v4
1. **Agent ตัวที่ 17: `database-architect`** (โหมด `full` ที่ G2) — ดูแล `docs/contracts/db.*`, `docs/02-architecture/data-dictionary.md`, และ `docs/02-architecture/normalization-proof.md` (1NF -> 2NF -> 3NF -> BCNF, สลาย M:N, Master/Transaction + Historical Snapshot, Cascading FK hygiene, Resilient Schema: `UUIDv7`, `TIMESTAMPTZ`, `deleted_at`, `DECIMAL`, `VARCHAR`)
2. **Executable Quality Gates ใหม่ 6 ตัวใน `tools/gate_check.py`**:
   - `db_schema_lint` (G2, G4): ตรวจจับ Fragile Schema (`is_deleted` boolean, `FLOAT/DOUBLE` สำหรับเงิน, `INT` สำหรับเบอร์โทร/รหัสไปรษณีย์, timezone-naive `TIMESTAMP`, random UUIDv4)
   - `sql_safety` (G4): ตรวจจับการเทียบ `= NULL` / `!= NULL` (บังคับ `IS NULL` / `IS NOT NULL`)
   - `vague_requirements` (G1): เตือน Requirement ที่คลุมเครือไม่มีตัวเลขวัดผล (4-Block Formula)
   - `traceability` (G1, G2): ตรวจ Golden Thread (`REQ-xxx`/`US-xxx` -> `pages.md` / `docs/diagrams/*.mmd`)
   - `observability` (G4): บล็อกการ log ข้อมูลอ่อนไหว (PII/Password Data Masking) และเตือน `console.log` ใน backend
   - `diff_size` (G4, G7): เตือนเมื่อ diff เกิน 400 LOC ต่อ task/PR
3. **Destructive SQL DDL Guard ใน `tools/ownership_guard.py`**: บล็อกคำสั่ง `DROP DATABASE`, `DROP SCHEMA`, `TRUNCATE TABLE` ใน shell อัตโนมัติ
4. **อัปเกรด Agent หลัก 8 ตัว + Protocol v4 + Orchestrator v4**:
   - `requirements-analyst`: 4-Block Formula, NFR (Performance/Security/Reliability), Site Map IA (`Hierarchical`/`Sequential`/`Matrix`), Golden Thread
   - `solution-architect`: 4-Checkpoint DB Security (Zod, Env Vars, Least Privilege, TLS+Pool), Observability Strategy, 5 Core Principles (`SOLID`/`DRY`/`KISS`/`YAGNI`/`SoC`), Feature Colocation
   - `diagram-designer`: Flow Chart TPQI 10303 (Decision >= 2 exits + Loops), Site Map IA, ERD 1:1 กับ Data Dictionary
   - `backend-dev`: 3-Phase SQL Blueprint, 4-Checkpoint DB Security, No N+1 / EXPLAIN, Structured JSON Logs + PII Masking
   - `frontend-dev`: Feature Colocation, Readability over Cleverness, WCAG 2.2 AA, Before/After Visual Aids
   - `security-reviewer`: 4-Checkpoint DB Security + What Bots Miss (Race Conditions, Resource Leaks, PII in Logs, Logic Bypass)
   - `code-reviewer`: Shift-Left boundary, 4-Domain Review Matrix (`functionality`/`security`/`performance`/`standards`), `[Must fix]`/`[Nitpick]`/`[Question]`, 3-Round Rule
   - `devops-engineer`: DB Backup & Recovery ใน `runbook.md`, Least Privilege DB / TLS / Connection Pool ใน `env.md`
5. **Templates ใหม่ 3 ไฟล์ + อัปเกรด `handoff.md`**: `data-dictionary.md`, `normalization-proof.md`, `review.md`
