# 🚀 QueryPilot — Backend (`DATA-01`)

> **AI Agent Text-to-SQL Self-Service Analytics cho dữ liệu doanh nghiệp**  
> Cho phép người dùng nghiệp vụ đặt câu hỏi bằng tiếng Việt tự nhiên, tự động lập kế hoạch truy vấn, sinh SQL chuẩn schema, kiểm soát chi phí quét với cổng duyệt **Human-in-the-Loop (HITL)** trên **Google BigQuery**, và trả về Bảng số liệu + Biểu đồ + Lời giải thích.

- 🔗 **Repository Backend & Tài liệu Gốc:** [`thanhpro82/QueryPilot-BE`](https://github.com/thanhpro82/QueryPilot-BE)
- 🔗 **Repository Frontend (Next.js + Recharts):** [`thanhpro82/QueryPilot-FE`](https://github.com/thanhpro82/QueryPilot-FE)
- 📅 **Thời gian thực hiện:** `03/12/2026` → `21/12/2026`

---

## 🛠️ Tech Stack Dự kiến

| Tầng | Công nghệ |
| :--- | :--- |
| **LLM & Orchestration** | GPT-4o / Claude (Function Calling) + **LangGraph** (`Planner → SQL Generator → Validator → Executor`) |
| **Schema & Few-Shot RAG** | **pgvector** trên Supabase Postgres (truy xuất trực tiếp qua PostgREST RPC + `text-embedding-3-small`, xem `docs/rag_design.md` §5.1) |
| **Data Warehouse & Semantic** | **Google BigQuery** + **dbt** Semantic Model |
| **Backend API** | **FastAPI** (Python 3.11+) |
| **Auth & App Storage** | **Supabase Auth** + PostgreSQL |
| **Deployment** | **Render / Railway** (Backend) + **Vercel** (Frontend) |

---

## ⚡ Bước Đầu Tiên Bắt Buộc Sau Khi Clone Repo

Mọi thành viên ngay sau khi `git clone` bắt buộc chạy lệnh cài đặt **Git Hooks tự động ghi log** (chỉ cần chạy 1 lần duy nhất trên máy):

**Windows (PowerShell):**
```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup_hooks.ps1
```

**macOS / Linux / Git Bash:**
```bash
bash scripts/setup_hooks.sh
```

Hệ thống sẽ tự động cập nhật **[PROGRESS.md](PROGRESS.md)** sau mỗi lần `git commit` và thu thập nhật ký sử dụng AI vào `.ai-log/session.jsonl` mỗi khi `git push`.

---

## 📚 Tài liệu Quản trị & Kỹ thuật

Xem mục lục đầy đủ tại **[`docs/README.md`](docs/README.md)**:
- 📄 **[PRD — Yêu cầu Sản phẩm](docs/PRD.md)**
- 🗓️ **[Delivery Plan — Kế hoạch 18 ngày](docs/delivery_plan.md)**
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
