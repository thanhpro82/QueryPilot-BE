# Thiết kế: chuyển embedding sang cổng FPT và mở rộng kho few-shot (#48)

## Bối cảnh

- Key OpenAI của dự án không còn hạn mức. `.env` mới chỉ có key cổng FPT, nên `embedding_key()` trả chuỗi rỗng, `build_retriever()` tắt embedder và đặt `examples = 0`. Hệ thống đang chạy như cấu hình `full` của thí nghiệm #21, EX khoảng 61%, thay vì `full_fewshot`, EX 80,4%.
- Thí nghiệm #21 cho thấy 10 câu `full_fewshot` còn sai tập trung vào 6 dạng truy vấn kho ví dụ chưa có. Chi tiết ở #48.

## Quyết định

1. Mô hình embedding là `Alibaba:Qwen3.7-Text-Embedding` qua `https://token-api.fpt.ai/v1`. Gọi thử ngày 11/12/2026: mặc định trả 1024 chiều, gửi `dimensions = 1536` trả 1536 chiều, 29 token cho một câu ngắn. `Vietnamese_Embedding` và `multilingual-e5-large` trả HTTP 400 với body chuẩn OpenAI.
2. Giữ cột `vector(1536)`, không cần migration theo R-01.
3. `OpenAIEmbedder` luôn gửi `dimensions = EMBEDDING_DIM`. Tham số này cũng hợp lệ với `text-embedding-3-small`.
4. Giá trị mặc định trong `config.py` và `.env.example` đổi sang cổng FPT. Khi `EMBEDDING_BASE_URL` cùng địa chỉ với `LLM_BASE_URL`, embedding dùng chung `LLM_API_KEY`.
5. Khóa tệp đệm embedding gồm tên mô hình và văn bản, nên vector của hai mô hình không bị trộn.

## Ca biên

- Mô hình trả sai số chiều: `aembed` ném `RetrievalUnavailableError`, có test.
- Vector cũ của OpenAI còn trên Supabase: phải nhúng lại toàn bộ trước khi bật cấu hình mới, vì vector của hai mô hình không so sánh được với nhau.
- Thang điểm cosine của mô hình mới khác mô hình cũ: đo lại `rag_min_example_score = 0.50` và `rag_min_table_score = 0.30` trên tập đánh giá trước khi nạp.
- Ví dụ mới không được trùng câu trong tập đánh giá hiện tại và tập đánh giá mới ở #49.

## Ngoài phạm vi

- Không đổi mô hình ngôn ngữ, việc này thuộc PR #39.
- Không mở rộng tập đánh giá, việc này thuộc #49.
