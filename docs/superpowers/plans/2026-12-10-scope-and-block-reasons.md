# Kế hoạch: nhận biết câu ngoài luồng và báo rõ lý do chặn

Spec: `docs/superpowers/specs/2026-12-10-scope-and-block-reasons-design.md`

1. `block_reasons.py`: hằng loại chặn, lời báo, `cost_message`. Test trước.
2. `sql_policy.py`: `PolicyDenied(kind=...)` ở từng chỗ chặn; cột QC-09 → sensitive, cột công khai đang tắt → disabled, luật `events` → event_detail, câu lệnh ghi → write.
3. `warehouse.py`: `ScanPreview.message`; `run()` giữ `kind`, trả `message` khi vượt trần.
4. `query_plan.py`: dùng `message` ở plan, revise, execute; planner `denied` + `reason`, `out_of_scope`.
5. `preview_model.py`: prompt phân loại ngoài phạm vi, ngôn ngữ người dùng, không lộ tên cột.
6. Bộ câu test: nhóm K; script nhận mã K; chạy lại bằng luna, kiểm tra lời báo không chứa tên cột.
7. `ruff`, `pytest`, WORKLOG, commit.
