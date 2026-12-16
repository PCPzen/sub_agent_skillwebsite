# Web Team v4 (Antigravity + Claude Code) พร้อม Impeccable กัน AI slop

ทีม subagent 16 ตัวสำหรับสร้างเว็บ สร้างจากต้นฉบับเดียว (`src/`) แล้ว `build.py` สร้างให้ทั้ง `.agents/` (Antigravity) และ `.claude/` (Claude Code) — **v4 อัปเกรด Parallel Gates, Git-Tree Cache, Inline Task Packs, โหมด `feature`, Auto `route-failures`, 3-Tier Models และรองรับ Next.js App Router + Windows เต็มรูปแบบ** (ดูรายละเอียดใน `CHANGELOG-v3-to-v4.md`)

## ติดตั้ง
```bash
python3 build.py                     # ได้ dist/web-team/ (Windows ใช้ python build.py; --python auto)
cp -r dist/web-team/. /path/to/your-project/      # merge เข้า root โปรเจกต์
cd /path/to/your-project
git init && git add -A && git commit -m "web-team v4"
python3 .webteam/tools/setup_impeccable.py --providers antigravity   # หรือ claude
```
- ลบโฟลเดอร์เก่า `.agent/agents` ของ v2 ทิ้ง (โฟลเดอร์ที่ถูกต้องคือ `.agents/agents`)
- เปิด Antigravity แล้วพิมพ์ `/agents` เพื่อเช็กว่าเห็นครบ 16 ตัว
- แก้ `webteam.config.json` ให้ `stack` (`rest-openapi` | `nextjs-app-router` | `static`) และคำสั่ง (lint/test/build/e2e) ตรงกับโปรเจกต์จริง
- ตัวเลือก build: `--harness antigravity|claude`, `--profile default|economy|max` (3-tier model routing), `--python auto|python|python3`

เริ่มงาน: บอก Antigravity ว่า "ใช้ skill web-orchestrator แล้วสร้างเว็บ ... " ตัว orchestrator จะถามรายละเอียด เลือกโหมด `lean` / `full` / `feature` / `bugfix` แล้วเดินตาม gate (เมื่อ gate ตกใช้ `webteam.py route-failures <gate>` แตกงานซ่อมให้เจ้าของไฟล์อัตโนมัติ)

## อะไรเปลี่ยนจาก v2 (สรุป)
| เรื่อง | v2 | v3 |
|---|---|---|
| โฟลเดอร์/format | `.agent/agents`, tools ชื่อผิด, model แปลก | `.agents/agents`, tools เป็น YAML list ชื่อตามเอกสาร, model `inherit/flash/pro`, `commandExecutionPolicy` ต่อ agent |
| Claude Code | copy เหมือน Antigravity (ใช้ไม่ได้) | สร้างแยก: tools `Read, Write, Bash...` |
| ไฟล์ใครไฟล์มัน | เขียนในกระดาษ | hook บล็อกตอนเขียน + `audit` เทียบ git ทุก gate + เส้นทางของ agent ที่รัน parallel |
| Contract | ให้ agent ระวังเอง | lint (Spectral) + typegen จาก OpenAPI ถ้า drift gate ตก, แก้ได้ 2 ครั้ง/gate |
| Gate | checklist | สคริปต์ `webteam.py gate Gx` เขียนผลลง `docs/gates/*.json`, checkpoint = git tag |
| หลักฐาน | "ผมทดสอบแล้ว" | handoff ต้องมี `$ cmd` + `exit: N`, `gate-verifier` รันซ้ำเอง |
| ความจำ | ไม่มี | `docs/LESSONS.md` (≤40 บรรทัด) + task pack ต่อ agent |
| Agent ใหม่ | | `design-critic`, `researcher`, `gate-verifier` |
| Design | ux-ui-designer ล้วน | Impeccable ทั้งสายงาน (ด้านล่าง) |

## Impeccable ใช้ตรงไหน
1. **G0** orchestrator รัน `init` ได้ `PRODUCT.md` (ผู้ใช้ งาน โทน แพลตฟอร์ม)
2. **G3** `ux-ui-designer` ทำ `shape` → brief, `DESIGN.md`, tokens, spec และ **HTML prototype**, แล้วรัน `impeccable detect` + `critique` ก่อนส่ง
3. **G3/G6** `design-critic` ถ่าย screenshot จริง (360/768/1280) ทำ critique/audit ออกรายงานที่ gate อ่าน: P0=0, P1=0, score_pct ≥ 70
4. **G4/G6** gate รัน `impeccable detect` กับ prototype และ `src`: เจอ anti-pattern (gradient text, glass, การ์ด 3 ใบเหมือนกัน, ฟอนต์ที่ใช้กันจนเกลื่อน, คำโฆษณาฟุ้ง ฯลฯ) → gate ตก; ข้ามได้เฉพาะผู้ใช้สั่งเป็นลายลักษณ์อักษร
5. `frontend-dev` ต้องสร้างจาก tokens + prototype และห้าม hex ดิบ (gate เช็ก)

## ผลทดสอบ (รันจริงในเครื่องที่สร้าง)
`python3 tests/selftest.py` → **34 ผ่าน / 0 ตก**: build ทั้งสอง harness, frontmatter ถูก format, guard (payload ทั้งสองแบบ, .env, นอก workspace, force-push), activate/state, audit กับ git, handoff verify + จับ exit code ที่โกหก, gate G0/G3/G4, และ detector จับ HTML slop ได้ (12 findings) และ HTML สะอาดผ่าน (0 findings)

## ที่ "ยังไม่ได้ยืนยัน" (พูดตรงๆ)
- **ติดตั้ง Impeccable ผ่าน installer** (`npx impeccable install`) ในแซนด์บ็อกซ์ของผมเชื่อม `impeccable.style` ไม่ได้ จึงไม่เคยรันจริง; ส่วนที่ทดสอบจริงคือ `impeccable detect` ผ่าน npm ถ้า installer ล้ม ให้ใช้ fallback ที่สคริปต์พิมพ์บอก (git submodule + `npx impeccable link`) ตัว agent จะรายงาน `fallback:` และ gate detector ยังทำงานได้
- **Antigravity runtime**: format ของ `hooks.json` และ key ใน payload, ความหมายจริงของ `commandExecutionPolicy`, การ merge เมื่อใช้ workspace `branch`, ว่า hook ถูกเรียกกับ subagent จริงหรือไม่ ทำตามเอกสารแต่ไม่ได้รันบน Antigravity จริง ถ้า hook ไม่ทำงาน ชั้น `audit` ตอนปิด gate ยังจับการเขียนนอก lane ได้ (แค่ช้ากว่า)
- ถ้า hook ระบุตัว agent ไม่ได้ จะใช้ `activate` (state file) ซึ่งเหมาะกับ parallel แบบ branch มากกว่าแบบ share
- ผล `critique` ของ design-critic เป็นการตัดสินของ LLM: เป็นด่านเสริมจาก detector ไม่ใช่ตัวแทนสายตาคน ควรดูหน้าจริงเองอย่างน้อยที่ G3
- Playwright/Lighthouse/mermaid-cli ต้องมี browser ถ้าไม่มี agent จะบันทึก `fallback:` ไม่แกล้งผ่าน

## ความเป็นส่วนตัวของ Impeccable
- ตั้ง `telemetry:false` ไว้ใน `.impeccable/config.json` แล้ว และ detector รันด้วย `DO_NOT_TRACK=1`
- skill อาจดึงรายการทิศทางดีไซน์จาก impeccable.style ตอนเริ่มงานใหม่ (ปิด telemetry ไม่ได้ปิดการดึงนี้)
- `--hooks` ของ installer (Claude Code) เพิ่ม command hook ที่รันนอกการอนุมัติของโมเดล สคริปต์นี้ปิดไว้เป็นค่าเริ่มต้น
- Impeccable ใช้สัญญาอนุญาต Apache-2.0 ตรวจ NOTICE ก่อนแจกจ่ายต่อ

## ข้อควรระวังเวลาใช้
- Agent แก้ `.agents/`, `.claude/`, `.webteam/tools`, `ownership.json`, `gates.json` ไม่ได้ (ตั้งใจ) ถ้าอยากปรับ agent ให้แก้ที่ `src/agents/*.md` แล้ว build ใหม่
- `gate G6` ฯลฯ ต้องตั้ง commands ใน `webteam.config.json` ก่อน ไม่งั้นขึ้นว่า command ไม่ถูกตั้งค่า (FAIL ไม่ใช่ผ่านเงียบๆ)
- ฟรีแพลน/ออฟไลน์: ถ้า npm เข้าไม่ได้ ขั้นตอนที่ใช้ `npx` (detector, spectral, typegen) จะเป็น WARN/FAIL ตามค่า `required`

## โครงสร้าง
```
src/agents/*.md        ต้นฉบับ agent 16 ตัว     src/ownership.json   สิทธิ์ไฟล์
src/gates.json         นิยาม gate               src/skills/web-orchestrator
tools/*.py             guard, audit, gate, verify, webteam CLI, setup_impeccable
build.py               สร้างทั้งสอง harness      tests/selftest.py    เทสต์ทั้งระบบ
```
