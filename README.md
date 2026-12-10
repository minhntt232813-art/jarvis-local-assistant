# JARVIS, trợ lý AI chạy trên máy cá nhân

Trợ lý chạy model ngôn ngữ ngay trên laptop có GPU 4 GB, không cần gửi dữ liệu ra ngoài. Dùng llama.cpp (CUDA) làm máy chủ model, có giao diện web bằng Gradio và chế độ dòng lệnh.

Dự án cá nhân, làm cùng AI coding agent (08/2026 đến 11/2026).

## Cách hoạt động

1. `TaskRouter` quét yêu cầu và quyết định xử lý ở đâu. Dữ liệu riêng tư hoặc không rõ thì luôn ở lại máy.
2. `Planner` chia yêu cầu thành các bước.
3. `Orchestrator` chạy từng bước, gọi công cụ (chạy code Python, đọc ghi file).
4. `Evaluator` và `Critic` kiểm tra lại kết quả.
5. Hội thoại, lỗi và quy trình đã làm được lưu bằng SQLite.

`PrivacyGateway` lọc API key, token, mật khẩu và số thẻ trước mọi yêu cầu gửi ra cloud.

## Số đo trên máy mình

Model 4B tinh chỉnh tiếng Việt, lượng tử hoá Q4_K_M, GPU 4 GB: khoảng 36 token/giây, dùng 3,2 GB VRAM, ngữ cảnh 8.192 token.

## Chạy thử

```powershell
pip install -r requirements.txt
```

Tải [llama.cpp](https://github.com/ggml-org/llama.cpp/releases) bản CUDA vào thư mục `llama.cpp`, và một model GGUF vào `models/local/model-Q4_K_M.gguf`. Đổi đường dẫn trong `config/JARVIS_CONSTITUTION.yaml` nếu cần.

```powershell
python -m jarvis.main -i                 # dòng lệnh
python -m jarvis.web --port 7860         # giao diện web
python -m unittest discover -s tests     # 9 unit test
```

## Chưa làm

- Phần cloud mới có adapter giả lập để kiểm thử lớp lọc, mặc định tắt. Chưa nối với nhà cung cấp nào.
- Chưa có RAG: chưa đọc và tìm kiếm được tài liệu riêng.
- Bước tự đánh giá chủ yếu dựa trên luật, chưa dùng model để chấm.
