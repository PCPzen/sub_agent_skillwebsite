# v3 -> v4 (Speed, Intelligence, Compatibility & Unified Engineering/DB Rigor)

## ส่วนที่ 1: ความเร็ว, ความฉลาด & ความเข้ากันได้ (Speed, Intelligence & Compatibility)
1. **Parallel Gate Execution (`tools/gate_check.py`):** รัน check ภายในแต่ละ Gate พร้อมกันด้วย `ThreadPoolExecutor` (ตั้งค่า `parallel_gates.max_workers` ใน `webteam.config.json`) โดยยังคงลำดับรายงานเดิม
2. **Git-Tree Evidence Cache (`.webteam/state/gate-cache.json`):** แคชผล `PASS` ของ `cmd` และ `impeccable` ผูกกับ workspace fingerprint ลดการรัน `build`/`test` ซ้ำหลายรอบ (รองรับ `--no-cache` เพื่อบังคับรันใหม่)
3. **Inline Task Pack + Tagged Lessons (`webteam.py context`):** ฝังกฎหลักจาก `PROTOCOL.md` และคัดเฉพาะบทเรียนที่ติดแท็กตรงกับสายงาน (`[frontend]`, `[backend]`, `[security]`, `[all]`) ลงใน `docs/context/<agent>.md` ทำให้ Agent อ่านไฟล์เดียวจบ ลด Turn และ Input Token
4. **โหมด `feature` (Fast-Track):** เพิ่มโหมด `feature` (`F1 -> G4 -> G6`) สำหรับเพิ่มฟีเจอร์ใหม่ในโปรเจกต์ที่มีอยู่แล้ว โดยไม่ต้องวนครบ 10 Gates
5. **Antigravity Tool & Windows Compatibility:**
   - เพิ่มชื่อ Tool ปัจจุบันของ Antigravity (`read_file`, `write_file`, `edit_file`) และคีย์ `Path` ใน `build.py` และ `tools/ownership_guard.py` (ยังคงรองรับชื่อเดิมด้วย)
   - `build.py --python auto` เลือก `python` บน Windows และ `python3` บน macOS/Linux อัตโนมัติ
6. **3-Tier Smart Model Routing (`critical | deep | fast`):**
   - `solution-architect`, `database-architect`, `security-reviewer`, `code-reviewer`, `debugger` ใช้ `critical` (`pro` / `opus`)
   - `frontend-dev`, `backend-dev`, `ux-ui-designer` ใช้ `deep` (`inherit`)
   - `gate-verifier`, `qa-tester`, `researcher`, `diagram-designer` ฯลฯ ใช้ `fast` (`flash` / `sonnet`)
7. **Stack Preset (`nextjs-app-router` / `rest-openapi` / `static`):**
   - เพิ่ม `src/actions/**` เข้า lane ของ `backend-dev` และ `exclusive` ใน `ownership.json`
   - รองรับ Next.js App Router + Server Actions + Prisma โดยไม่บังคับ OpenAPI เมื่อตั้ง `stack: "nextjs-app-router"` และรองรับปิด `i18n.enabled: false`
8. **Auto-Route Failures (`webteam.py route-failures <gate>`):** อ่าน `docs/gates/<gate>.json` แล้วสร้าง Fix Task Pack ส่งตรงถึงเจ้าของไฟล์ที่พังอัตโนมัติ
9. **Built-in Browser Subagent Support:** อัปเดต `design-critic` และ `qa-tester` ให้รองรับการตรวจ UI/E2E จริงด้วย Browser Subagent ของ Antigravity ควบคู่กับ Playwright

## ส่วนที่ 2: มาตรฐานวิศวกรรม & ฐานข้อมูลระดับเข้มข้น (Unified Engineering & Database Rigor)
10. **แก้บั๊กจาก v3:**
    - แก้ชื่อไฟล์ไม่ตรง gate ใน `requirements-analyst.md` (`prd.md`/`stories.md` -> `PRD.md`/`user-stories.md`)
    - แก้ชื่อไฟล์ไม่ตรง gate ใน `devops-engineer.md` (`release-checklist.md` -> `docs/09-ops/runbook.md`)
11. **Agent ตัวที่ 17: `database-architect`** (`tier: critical`, โหมด `full` ที่ G2) — ดูแล `docs/contracts/db.*`, `docs/02-architecture/data-dictionary.md`, และ `docs/02-architecture/normalization-proof.md` (1NF -> 2NF -> 3NF -> BCNF, สลาย M:N, Master/Transaction + Historical Snapshot, Cascading FK hygiene, Resilient Schema: `UUIDv7`, `TIMESTAMPTZ`, `deleted_at`, `DECIMAL`, `VARCHAR`)
12. **Executable Quality Gates ใหม่ 6 ตัวใน `tools/gate_check.py`:**
    - `db_schema_lint` (G2, G4): ตรวจจับ Fragile Schema (`is_deleted` boolean, `FLOAT/DOUBLE` สำหรับเงิน, `INT` สำหรับเบอร์โทร/รหัสไปรษณีย์, timezone-naive `TIMESTAMP`, random UUIDv4)
    - `sql_safety` (G4): ตรวจจับการเทียบ `= NULL` / `!= NULL` (บังคับ `IS NULL` / `IS NOT NULL`)
    - `vague_requirements` (G1): เตือน Requirement ที่คลุมเครือไม่มีตัวเลขวัดผล (4-Block Formula)
    - `traceability` (G1, G2): ตรวจ Golden Thread (`REQ-xxx`/`US-xxx` -> `pages.md` / `docs/diagrams/*.mmd`)
    - `observability` (G4): บล็อกการ log ข้อมูลอ่อนไหว (PII/Password Data Masking) และเตือน `console.log` ใน backend
    - `diff_size` (G4, G7): เตือนเมื่อ diff เกิน 400 LOC ต่อ task/PR
13. **Destructive SQL DDL Guard ใน `tools/ownership_guard.py`:** บล็อกคำสั่ง `DROP DATABASE`, `DROP SCHEMA`, `TRUNCATE TABLE` ใน shell อัตโนมัติ
14. **อัปเกรด Agent หลัก 8 ตัว + Templates ใหม่ 3 ไฟล์ (`data-dictionary.md`, `normalization-proof.md`, `review.md`):**
    - 4-Block Requirement Formula & Golden Thread (`requirements-analyst`, `diagram-designer`)
    - 4-Checkpoint DB Security (Zod, Env Vars, Least Privilege, TLS+Pool), 5 Core Principles (`SOLID`/`DRY`/`KISS`/`YAGNI`/`SoC`), Feature Colocation (`solution-architect`, `backend-dev`, `frontend-dev`)
    - Shift-Left Boundary, What Bots Miss (Race Conditions, Resource Leaks, PII in Logs, Logic Bypass), 4-Domain Review Matrix, `[Must fix]`/`[Nitpick]`/`[Question]`, และ 3-Round Rule (`security-reviewer`, `code-reviewer`)
    - DB Backup & Recovery ใน `docs/09-ops/runbook.md` (`devops-engineer`)
