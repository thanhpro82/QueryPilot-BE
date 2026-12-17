# 🚀 QueryPilot — Backend (`DATA-01`)

> **AI Agent Text-to-SQL Self-Service Analytics cho dữ liệu doanh nghiệp**  
> Cho phép người dùng nghiệp vụ đặt câu hỏi bằng tiếng Việt tự nhiên, tự động lập kế hoạch truy vấn, sinh SQL chuẩn schema, tự sửa lỗi SQL khi cần, kiểm soát chi phí quét với cổng duyệt **Human-in-the-Loop (HITL)** trên **Google BigQuery**, và trả về **Bảng số liệu + Biểu đồ + Lời giải thích**.

- 🌐 **Ứng dụng Online (Live Demo):** https://query-pilot-fe.vercel.app
- 🩺 **Backend Healthcheck:** https://querypilot-be.onrender.com/api/v1/healthz
- 🔗 **Repository Backend & Tài liệu Gốc:** [`thanhpro82/QueryPilot-BE`](https://github.com/thanhpro82/QueryPilot-BE)
- 🔗 **Repository Frontend (Next.js + Recharts):** [`thanhpro82/QueryPilot-FE`](https://github.com/thanhpro82/QueryPilot-FE)
- 📅 **Thời gian thực hiện:** `03/12/2026` → `21/12/2026`

---

## 🛠️ Tech Stack Thực tế

| Tầng | Công nghệ đang vận hành |
| :--- | :--- |
| **LLM & Orchestration** | **FPT AI Gateway** (`Azure:gpt-5.6-luna`, Prompt Caching) + **LangGraph** (`Phân tích → Truy xuất ngữ cảnh → Sinh SQL → Kiểm tra chính sách & Ước tính chi phí → Duyệt HITL nếu cần → Thực thi`; nhánh tự sửa SQL tối đa 2 lần chỉ kích hoạt sau bước kiểm tra cho lỗi SQL được phép sửa và kiểm tra lại mỗi lần; vi phạm quyền hoặc vượt trần thì dừng ngay) |
| **Schema & Few-Shot RAG** | **pgvector** trên Supabase Postgres (truy xuất trực tiếp qua PostgREST RPC + `Alibaba:Qwen3.7-Text-Embedding`, 1536 chiều) |
| **Data Warehouse & Semantic** | **Google BigQuery** (`TheLook E-Commerce`: 7 bảng, >3,2 triệu dòng) + **Business Glossary v1.3** (`41` ví dụ few-shot đã kiểm duyệt) |
| **An toàn & Guardrails** | 4 lớp phòng thủ: Gateway Prompt Shields + Planner Guardrail + **SQLGlot AST Policy** (chỉ đọc, chặn PII/DML/DDL) + BigQuery Read-Only & `dry_run` HITL |
| **Backend API** | **FastAPI** (Python 3.12) + `ruff` + `pytest` |
| **Auth & App Storage** | **Supabase Auth** (`Analyst` / `Admin`) + PostgreSQL (`migrations/001` → `009`) |
| **Deployment** | **Render** (Backend, Singapore) + **Vercel** (Frontend) + **UptimeRobot** |

---

## ⚙️ Hướng dẫn Chạy Local

### 1. Cài đặt Git Hooks (bắt buộc chạy 1 lần sau khi clone)
**Windows (PowerShell):**
```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup_hooks.ps1
```
**macOS / Linux / Git Bash:**
```bash
bash scripts/setup_hooks.sh
```
Hệ thống tự động cập nhật **[PROGRESS.md](PROGRESS.md)** sau mỗi `git commit` và thu thập nhật ký AI vào `.ai-log/session.jsonl` khi `git push`.

### 2. Cài môi trường & cấu hình `.env`
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```
Điền các biến trong `.env`: `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `GOOGLE_APPLICATION_CREDENTIALS` (trỏ tới file JSON ngoài repo), `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`, `EMBEDDING_BASE_URL`, `EMBEDDING_MODEL`.

### 3. Khởi chạy API & Kiểm thử
```bash
# Chạy máy chủ API local (mặc định cổng 8000)
uvicorn querypilot.main:app --reload --port 8000

# Nạp lại chỉ mục vector Schema + Few-shot lên Supabase (khi cập nhật seed)
python -m querypilot.rag_indexer

# Chạy linter & toàn bộ unit tests
python -m ruff check .
python -m pytest -q
```

---

## 📚 Tài liệu Quản trị & Kỹ thuật

Xem mục lục đầy đủ tại **[`docs/README.md`](docs/README.md)**:
- 📄 **[PRD — Yêu cầu Sản phẩm](docs/PRD.md)**
- 🗓️ **[Delivery Plan — Kế hoạch 18 ngày](docs/delivery_plan.md)**
- 🔌 **[API Spec](docs/api_spec.md)** · 🛡️ **[Safety & HITL](docs/safety_and_hitl.md)** · 📖 **[Business Glossary v1.3](docs/business_glossary.md)**
- 🌿 **[Git Workflow — Quy trình Nhánh & PR](docs/GIT_WORKFLOW.md)**
- 📈 **[PROGRESS.md](PROGRESS.md)** · 📓 **[JOURNAL.md](JOURNAL.md)** · 📝 **[WORKLOG.md](WORKLOG.md)**

---

## 👥 Đội ngũ Phát triển

| Thành viên | Vai trò |
| :--- | :--- |
| **Nguyễn Tuấn Thành** (`@thanhpro82`) | Project Manager (PM) |
| **Từ Hữu Minh Vũ** (`@thmvu`) | Tech Lead + DevOps + Core Backend Dev |
| **Lê Ngọc Hân** (`@Nghanle05`) | Business Analyst + Frontend Dev (`QueryPilot-FE`) |
| **Vũ Thị Ngọc Mai** (`@meo225`) | QA Lead + Data/RAG Engineer (BigQuery Dataset, Data Model, pgvector RAG & Eval) |
