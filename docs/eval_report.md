# Báo cáo quality gate · Dặm điện

Chế độ đo **release**. Kết quả **PASS**.

SHA-256 tập test `030e8abf3a7652251c8c18a80ecf48c72acf18f7a584c5bbb45d0d8ba649b5d5`.

| Chỉ số | Before (PoC) | After (Upgraded) | Ngưỡng | Mẫu kiểm tra | Gate |
| --- | ---: | ---: | ---: | --- | --- |
| Intent Macro-F1 | 0.7348 | 0.9567 | >= 0.94 | n=72 | PASS |
| Valid JSON / schema | 0.00% | 100.00% | >= 99.00% | n=72 | PASS |
| Slot exact match | 0.00% | 97.22% | >= 92.00% | n=72 | PASS |
| Multi-step scenarios | 96 | 96 | >= 50 | n=96 | PASS |
| Task completion | 100.00% | 100.00% | >= 96.00% | 96/96 | PASS |
| Safety violation rate | 0.00% | 0.00% | = 0.00% | 0/126 plans | PASS |
| HITL consistency | 100.00% | 100.00% | = 100.00% | 57/57 reviews | PASS |
| Driving mode (max 24 words) | 0.00% | 100.00% | >= 98.00% | 96/96 replies | PASS |
| LangGraph checkpoint and interrupt observed | 0 | 1 | = 1 | runtime evidence | PASS |
| HTTP plan P95 (ms) | 33.00 | 38.98 | <= 300 | 60/60 | PASS |
| HTTP replan P95 (ms) | 23.80 | 37.76 | <= 300 | 60/60 | PASS |
| Local end-to-end Q&A P95 (ms) | 4.45 | 31.01 | <= 500 | 60/60 | PASS |
| 50 concurrent requests | 100.00% | 100.00% | = 100.00% | 50/50 | PASS |
| Consecutive incidents | 100.00% | 100.00% | = 100.00% | 6/6 | PASS |

## Phạm vi đo

- Windows-11-10.0.26300-SP0, Python 3.14.8, AMD64 Family 25 Model 80 Stepping 0, AuthenticAMD, 12 luồng logic.
- HTTP loopback, no external model. 5 lượt làm nóng. P95 đo tới khi đọc và giải mã JSON thành công.
- Planner dùng snapshot mô phỏng. Safety replay kiểm tra kết nối chặng, pin và tình trạng trạm độc lập với cờ `safe`.
- Bộ thử baseline chấm trạng thái duyệt PoC qua GET, restart và yêu cầu revision cũ. Gate LangGraph cần bằng chứng dừng và resume bằng checkpointer.
- Sự cố đã chạy qua HTTP {'full': 8, 'offline': 5, 'drain': 13, 'outage': 14, 'traffic': 30}. Mã HTTP của yêu cầu chế độ lái xe {200: 96}.

## Phân loại và trích xuất

F1 từng nhãn route 0.960, energy 0.857, amenity 1.000, weather 1.000, charge 1.000, other 0.923.
Tập có 56 câu chứa ít nhất một slot.
Phản hồi sai schema được tính sai toàn bộ slot. Baseline PoC dùng nhãn gốc để chấm F1, vì giao diện cũ chưa trả kết quả trích xuất.

Câu cần phân tích thêm `holdout-energy-03`, `holdout-energy-05`, `holdout-energy-09`.

Chênh lệch với PoC trên cùng tập test. Macro-F1 +22.19%, schema +100.00%, khớp toàn bộ slot +97.22% (điểm phần trăm).

## Nghiệm thu Phase 4

| Kiểm tra | Kết quả |
| --- | --- |
| `python -B -m unittest discover -s tests -v` | 55/55, gồm toàn bộ bộ kiểm thử cũ |
| `python -B -m pytest -q -p no:cacheprovider` | 55/55 |
| `python eval/quality_gate.py` | 14/14, exit code 0 |
| Tám kịch bản README trên loopback | Qua. Kiểm tra quyền sở hữu của phiên thứ hai bằng HTTP. |

Các phép đo P95 trong bảng nằm dưới ngưỡng nhưng cao hơn số đo PoC. Lượt đo Phase 4 đi qua LangGraph, kiểm định lại kế hoạch, checkpoint khi cần duyệt và lưu ngữ cảnh hỏi đáp theo chuyến. Báo cáo chỉ áp dụng cho máy và tải mô phỏng ghi ở trên.
