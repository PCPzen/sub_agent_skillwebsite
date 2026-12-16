# v3 -> v4 (Speed, Intelligence & Compatibility Upgrade)

## ความเร็ว & ประหยัด Token (Speed & Efficiency)
1. **Parallel Gate Execution (`tools/gate_check.py`):** รัน check ภายในแต่ละ Gate พร้อมกันด้วย `ThreadPoolExecutor` (ตั้งค่า `parallel_gates.max_workers` ใน `webteam.config.json`) โดยยังคงลำดับรายงานเดิม
2. **Git-Tree Evidence Cache (`.webteam/state/gate-cache.json`):** แคชผล `PASS` ของ `cmd` และ `impeccable` ผูกกับ workspace fingerprint ลดการรัน `build`/`test` ซ้ำหลายรอบ (รองรับ `--no-cache` เพื่อบังคับรันใหม่)
3. **Inline Task Pack + Tagged Lessons (`webteam.py context`):** ฝังกฎหลักจาก `PROTOCOL.md` และคัดเฉพาะบทเรียนที่ติดแท็กตรงกับสายงาน (`[frontend]`, `[backend]`, `[security]`, `[all]`) ลงใน `docs/context/<agent>.md` ทำให้ Agent อ่านไฟล์เดียวจบ ลด Turn และ Input Token
4. **โหมด `feature` (Fast-Track):** เพิ่มโหมด `feature` (`F1 -> G4 -> G6`) สำหรับเพิ่มฟีเจอร์ใหม่ในโปรเจกต์ที่มีอยู่แล้ว โดยไม่ต้องวนครบ 10 Gates

## ความฉลาด & ความเข้ากันได้ (Intelligence & Compatibility)
5. **Antigravity Tool & Windows Compatibility:**
   - เพิ่มชื่อ Tool ปัจจุบันของ Antigravity (`read_file`, `write_file`, `edit_file`) และคีย์ `Path` ใน `build.py` และ `tools/ownership_guard.py` (ยังคงรองรับชื่อเดิมด้วย)
   - `build.py --python auto` เลือก `python` บน Windows และ `python3` บน macOS/Linux อัตโนมัติ
6. **3-Tier Smart Model Routing (`critical | deep | fast`):**
   - `solution-architect`, `security-reviewer`, `code-reviewer`, `debugger` ใช้ `critical` (`pro` / `opus`)
   - `frontend-dev`, `backend-dev`, `ux-ui-designer` ใช้ `deep` (`inherit`)
   - `gate-verifier`, `qa-tester`, `researcher`, `diagram-designer` ฯลฯ ใช้ `fast` (`flash` / `sonnet`)
7. **Stack Preset (`nextjs-app-router` / `rest-openapi` / `static`):**
   - เพิ่ม `src/actions/**` เข้า lane ของ `backend-dev` และ `exclusive` ใน `ownership.json`
   - รองรับ Next.js App Router + Server Actions + Prisma โดยไม่บังคับ OpenAPI เมื่อตั้ง `stack: "nextjs-app-router"` และรองรับปิด `i18n.enabled: false`
8. **Auto-Route Failures (`webteam.py route-failures <gate>`):** อ่าน `docs/gates/<gate>.json` แล้วสร้าง Fix Task Pack ส่งตรงถึงเจ้าของไฟล์ที่พังอัตโนมัติ
9. **Built-in Browser Subagent Support:** อัปเดต `design-critic` และ `qa-tester` ให้รองรับการตรวจ UI/E2E จริงด้วย Browser Subagent ของ Antigravity ควบคู่กับ Playwright
