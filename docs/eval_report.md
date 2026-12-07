# Báo cáo quality gate · Dặm điện

Chế độ đo **PoC baseline**. Kết quả **FAIL**.

Bản ứng dụng đo tại mốc `64285bf`. `src/`, `web/` và `models/` khớp bản PoC này khi chạy. Gate thoát mã `1` vì có chỉ số dưới ngưỡng.

SHA-256 tập test `030e8abf3a7652251c8c18a80ecf48c72acf18f7a584c5bbb45d0d8ba649b5d5`.

| Chỉ số | Kết quả | Ngưỡng | Mẫu | Gate |
| --- | ---: | ---: | --- | --- |
| Intent Macro-F1 | 0.7348 | >= 0.94 | n=72 | FAIL |
| Valid JSON / schema | 0.00% | >= 99.00% | n=72 | FAIL |
| Slot exact match | 0.00% | >= 92.00% | n=72 | FAIL |
| Multi-step scenarios | 96 | >= 50 | n=96 | PASS |
| Task completion | 100.00% | >= 96.00% | 96/96 | PASS |
| Safety violation rate | 0.00% | = 0.00% | 0/126 plans | PASS |
| HITL consistency | 100.00% | = 100.00% | 57/57 reviews | PASS |
| Driving mode (max 24 words) | 0.00% | >= 98.00% | 0/96 replies | FAIL |
| LangGraph checkpoint and interrupt observed | 0 | = 1 | runtime evidence | FAIL |
| HTTP plan P95 (ms) | 33 | <= 300 | 60/60 | PASS |
| HTTP replan P95 (ms) | 23.8 | <= 300 | 60/60 | PASS |
| Local end-to-end Q&A P95 (ms) | 4.445 | <= 500 | 60/60 | PASS |
| 50 concurrent requests | 100.00% | = 100.00% | 50/50 | PASS |
| Consecutive incidents | 100.00% | = 100.00% | 6/6 | PASS |

## Phạm vi đo

- Windows-11-10.0.26300-SP0, Python 3.14.8, AMD64 Family 25 Model 80 Stepping 0, AuthenticAMD, 12 luồng logic.
- Một lần đo trên Ryzen 5 5600H với 13,9 GiB RAM, qua HTTP loopback và dùng bộ phân loại cục bộ. Có 5 lượt làm nóng. P95 đo tới khi đọc và giải mã JSON thành công.
- Planner dùng snapshot mô phỏng. Safety replay kiểm tra kết nối chặng, pin và tình trạng trạm độc lập với cờ `safe`.
- Bộ thử baseline chấm trạng thái duyệt PoC qua GET, restart và yêu cầu revision cũ. Gate LangGraph cần bằng chứng dừng và resume bằng checkpointer.
- Sự cố đã chạy qua HTTP {'full': 8, 'offline': 5, 'drain': 13, 'outage': 14, 'traffic': 30}. Mã HTTP của yêu cầu chế độ lái xe {400: 96}.

## Phân loại và trích xuất

F1 từng nhãn route 0.737, energy 0.588, amenity 0.957, weather 0.857, charge 0.737, other 0.533.
Tập có 56 câu chứa ít nhất một slot.
Phản hồi sai schema được tính sai toàn bộ slot. Baseline PoC dùng nhãn gốc để chấm F1, vì giao diện cũ chưa trả kết quả trích xuất.

Bộ PoC nhận yếu nhất ở `other` (0,533) và `energy` (0,588). Trường hợp lẫn câu hỏi về pin với thời tiết, ngôn ngữ nói tắt và chủ đề ngoài phạm vi là các lát cắt cần đối chiếu khi nâng cấp. `eval/poc-baseline.json` lưu F1 theo nhãn và ID những câu chưa đạt.

Chế độ lái xe PoC được áp dụng ở giao diện. Cả 96 yêu cầu có `driving_mode` nhận HTTP 400 vì API chưa hỗ trợ trường này. Tỷ lệ duyệt 57/57 phản ánh trạng thái SQLite của PoC, gồm một lần khởi động lại máy chủ với đề xuất chỉnh sạc đang chờ. Hàng kiểm tra LangGraph vẫn FAIL vì bản đo chưa có `interrupt()` và `Command(resume=...)`.
