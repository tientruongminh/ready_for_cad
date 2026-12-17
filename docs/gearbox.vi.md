# ready_for_cad: hộp giảm tốc (tiếng Việt)

Đề bài bằng lời → tính toán → bốn bản vẽ (DXF, PDF), mô hình 3D (STEP) và thuyết minh (Word) → mở lại file để đối chiếu.

Phạm vi: hộp giảm tốc một cấp bánh răng trụ răng thẳng, 0,5–30 kW, 500–3000 vòng/phút, tỉ số truyền 2–6.

```bash
uv sync
uv run rfcad run examples/de01.txt -o out/de01   # cần Claude CLI đã đăng nhập
uv run rfcad run examples/de01.json -o out/de01  # không dùng LLM
uv run rfcad chat out/de01 "cho trục chỗ khớp nối to lên 40" -o out/de01-b
uv run rfcad web                                 # http://127.0.0.1:8765
uv run pytest
```

## Trang giới thiệu

Trang tĩnh và video nằm trong `docs/`. Xem tại máy: `python3 -m http.server -d docs 8000`. Bản vẽ, mô hình và số liệu trên trang lấy từ một lượt chạy thật (`scripts/site_model.py`, `scripts/site_data.py`).

## Cách hoạt động

| File | Việc |
|---|---|
| `brief.py` | Claude chỉ trích số từ đề. Đề thiếu số thì dừng, không đoán |
| `chat.py` | Claude đổi lời nhắn thành đầu vào mới, hoặc giải thích số đã tính. Mọi thay đổi đều chạy lại `calc.py`; số lạ trong câu trả lời bị đánh dấu |
| `llm.py` | Gọi Claude CLI, không công cụ, kết quả theo khuôn JSON |
| `calc.py`, `tables.py` | Tính bằng công thức cố định; mỗi trị số kèm cách tính và cờ "giả định" |
| `body.py` | Trục vào, bánh răng lớn, vỏ hộp, bảng kê chi tiết |
| `sheet.py`, `wheel.py`, `assembly.py`, `render.py` | Vẽ trục ra, trục vào, bánh răng lớn và bản lắp từ hồ sơ tính |
| `model.py` | Dựng mô hình 3D bằng CadQuery, xuất STEP và GLB |
| `viewer.py` | Đổi DXF đã lưu thành SVG bấm được. Tên chi tiết nằm trong dữ liệu mở rộng `RFCAD` của từng nét DXF |
| `report.py` | Viết thuyết minh từ cùng hồ sơ đó |
| `verify.py` | Đọc lại DXF, DOCX và STEP đã lưu, so với hồ sơ tính; tìm chi tiết 3D đè lên nhau |

## Chỉnh được bằng chat

Bốn số đầu vào của đề, khoảng cách trục, ψba, đường kính lắp khớp nối của hai trục, đường kính lắp bánh răng, chiều dài đoạn khớp nối trục ra, ổ lăn của hai trục, vật liệu (thép 45 hoặc 40X). Lựa chọn không đạt bền hoặc ngoài dãy đang có thì bị từ chối kèm lý do. Mỗi lần sửa là một phiên bản mới, bản cũ giữ nguyên.

## Giới hạn

- Chọn giá trị quá lớn so với tải có thể làm chữ trên bản vẽ đè nhau hoặc tràn khung. `verify.py` báo lỗi các bản này.
- Các bảng tra trong `tables.py` và hệ số giả định **chưa được đối chiếu với tiêu chuẩn và catalogue**. Cần kỹ sư cơ khí kiểm trước khi chế tạo.
- Dung sai hình học và độ nhám trên bản vẽ là trị số cố định, chưa chọn theo kích thước.
- Hệ số quá tải khi mở máy là giả định. Vỏ hộp, nắp ổ và bu lông lấy theo kết cấu, chưa tính bền. Chưa tính nhiệt và bôi trơn.
- Đề trong `examples/` là đề tự đặt. Chưa so kết quả với đồ án hay hộp giảm tốc có thật.
- `verify.py` chứng minh file khớp hồ sơ tính, không chứng minh thiết kế đúng.
- Chưa xuất DWG. Phần mềm CAD mở được DXF và lưu lại thành DWG.
- Bản vẽ chi tiết mới có hai trục và bánh răng lớn. Vỏ hộp và nắp ổ chỉ có trên bản lắp và mô hình 3D.

`src/rfcad/vendor/three` là three.js 0.170.0, giấy phép MIT.
