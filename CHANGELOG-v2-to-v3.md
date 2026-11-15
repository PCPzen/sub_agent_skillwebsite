# v2 -> v3

## แก้ข้อบกพร่อง
- โฟลเดอร์ `.agent/agents` -> `.agents/agents`
- tools: ชื่อที่ไม่มีจริง (`read_file` ฯลฯ) -> ชื่อตามเอกสาร (`view_file`, `run_command`, ...) เป็น YAML list
- model: `flash_lite` / ชื่อ Gemini -> `inherit | flash | pro`
- `.claude/` ไม่ใช่ก๊อปปี้ของ `.agent/` อีกต่อไป (ใช้ tools และ hook format ของ Claude Code)
- เพิ่ม `commandExecutionPolicy` ต่อ agent (ไม่มี shell = off, security-reviewer = sandbox)

## ฟีเจอร์ใหม่
1. File ownership บังคับด้วย hook (`ownership_guard.py`) + audit (`ownership_audit.py`), lane แบบ exclusive ของ backend, global deny (.env, .git, harness config)
2. Parallel แบบแยก branch + audit ก่อน merge
3. Contract tooling: Spectral lint + typegen จาก OpenAPI, drift = gate ตก, `contract_log` จำกัด 2 amendment/gate
4. Gate เป็นสคริปต์ (`gate_check.py`) เขียน JSON, checkpoint = tag `webteam/<G>-pass`
5. Evidence format + `verify_handoff.py` รันคำสั่งซ้ำ (allow-list) + agent `gate-verifier`
6. Agent ใหม่: `design-critic`, `researcher`, `gate-verifier`
7. `docs/LESSONS.md` + task pack ต่อ agent (`webteam.py context`)
8. Impeccable: PRODUCT.md (G0), ux-ui-designer ใช้ skill ทั้ง flow, detector gate ที่ G3/G4/G6, critique score gate
9. โหมด lean/full/bugfix ผูกกับ gate จริง (`mode_gates`)

## ไม่เปลี่ยน
บทบาทหลัก 13 ตัวเดิม, handoff แบบมีโครงสร้าง, bug lifecycle (เพิ่ม lesson), หลักการ contracts-before-code
