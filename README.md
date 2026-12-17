# ready_for_cad

Đề bài bằng lời → tính toán → bản vẽ chi tiết trục ra (DXF, PDF) và thuyết minh (Word) → mở lại file để đối chiếu.

Phạm vi: hộp giảm tốc một cấp bánh răng trụ răng thẳng, 0,5–30 kW, 500–3000 vòng/phút, tỉ số truyền 2–6.

```bash
uv sync
uv run rfcad run examples/de01.txt -o out/de01   # cần Claude CLI đã đăng nhập
uv run rfcad run examples/de01.json -o out/de01  # không dùng LLM
uv run rfcad chat out/de01 "cho trục chỗ khớp nối to lên 40" -o out/de01-b
uv run rfcad web                                 # http://127.0.0.1:8765
uv run pytest
```

## Cách hoạt động

| File | Việc |
|---|---|
| `brief.py` | Claude chỉ trích số từ đề. Đề thiếu số thì dừng, không đoán |
| `chat.py` | Claude đổi lời nhắn thành đầu vào mới, hoặc giải thích số đã tính. Mọi thay đổi đều chạy lại `calc.py`; số lạ trong câu trả lời bị đánh dấu |
| `llm.py` | Gọi Claude CLI, không công cụ, kết quả theo khuôn JSON |
| `calc.py`, `tables.py` | Tính bằng công thức cố định; mỗi trị số kèm cách tính và cờ "giả định" |
| `sheet.py`, `render.py` | Vẽ A3 từ hồ sơ tính |
| `viewer.py` | Đổi DXF đã lưu thành SVG bấm được. Tên chi tiết nằm trong dữ liệu mở rộng `RFCAD` của từng nét DXF |
| `report.py` | Viết thuyết minh từ cùng hồ sơ đó |
| `verify.py` | Đọc lại DXF và DOCX đã lưu, so với hồ sơ tính |

## Chỉnh được bằng chat

Bốn số đầu vào của đề, khoảng cách trục, ψba, đường kính lắp khớp nối và bánh răng, chiều dài đoạn khớp nối, ổ lăn. Lựa chọn không đạt bền hoặc ngoài dãy đang có thì bị từ chối kèm lý do. Mỗi lần sửa là một phiên bản mới, bản cũ giữ nguyên.

## Giới hạn

- Chọn giá trị quá lớn so với tải có thể làm chữ trên bản vẽ đè nhau hoặc tràn khung. `verify.py` báo lỗi các bản này.

- Các bảng tra trong `tables.py` và hệ số giả định **chưa được đối chiếu với tiêu chuẩn và catalogue**. Cần kỹ sư cơ khí kiểm trước khi chế tạo.
- Dung sai hình học và độ nhám trên bản vẽ là trị số cố định, chưa chọn theo kích thước.
- Chưa kiểm độ võng và góc xoay của trục, quá tải khi mở máy, nhiệt, bôi trơn.
- `verify.py` chứng minh file khớp hồ sơ tính, không chứng minh thiết kế đúng.
- Chưa có DWG, bản vẽ lắp và mô hình 3D.
