# Kiến trúc Dặm điện

Dặm điện chạy trên HTTP loopback, SQLite và planner số học. Trạng thái trạm dùng dữ liệu mô phỏng, đường và tiện ích lấy từ snapshot nguồn mở. [Nguồn dữ liệu](DATA.md)

## 1. LangGraph, checkpoint SQLite và duyệt của tài xế

| Thành phần | Trách nhiệm |
| --- | --- |
| TripStore | Giữ quyền sở hữu chuyến, revision, phương án đã được phép dùng và nhật ký quyết định. Xác thực cookie và so revision trước khi ghi SQLite. |
| AgentState | Giữ cấu hình xe, mức pin, dữ liệu chặng, thời tiết, sự cố, đề xuất, trạng thái duyệt, chế độ lái xe, lượt hội thoại rút gọn và số lần tính. |
| SQLite Checkpointer | Lưu trạng thái chạy ở `.local/<slot>.graph.sqlite3` theo thread ID do máy chủ cấp, gắn với revision và fingerprint của đề xuất. |
| Planner | Tính tiêu hao, hành trình, sạc và tiện ích từ snapshot và dữ liệu đã xác thực. |

`intent_router_node` kiểm tra phạm vi và trích xuất ý định. `telemetry_and_planner_node` lập kế hoạch ban đầu. `incident_replan_node` tính lại theo trạng thái trạm, mức pin và sự cố. `safety_validator_node` kiểm tra tính liên tục, năng lượng từng chặng, trạm khả dụng và dự phòng 10%. Khi vi phạm, validator trả lý do và chuyển ngược về `incident_replan_node` để loại lựa chọn sai và tính lại. Tối đa ba lần tính cho một hành động. Nếu vẫn bất khả thi, chuyển sang dừng an toàn.

`human_approval_interrupt` dừng bằng `interrupt()`. Chỉ chủ chuyến có revision đúng mới được gửi `Command(resume=...)`. TripStore ghi quyết định một lần và chỉ áp dụng kết quả khớp revision cùng fingerprint. Khi tiến trình dừng giữa lúc duyệt và commit, lần chạy sau tiếp tục checkpoint hoặc đối chiếu kết quả đã ghi của quyết định đó. Sự cố mới vô hiệu hóa đề xuất cũ. Tài xế có thể giữ kế hoạch trước khi chỉ thử chỉnh sạc và điều kiện vẫn hợp lệ. Reload và restart giữ trạng thái. Phiên có chủ sở hữu khác nhận 404. [LangGraph Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) · [LangGraph Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)

`response_synthesizer_node` dùng dữ kiện đã kiểm tra và giới hạn 24 từ khi `/api/ask` nhận `driving_mode: true`. Giao diện giữ công tắc trong phiên tab, TripStore giữ chế độ gần nhất và tối đa sáu nhãn ý định theo chuyến. Trace JSON ghi thứ tự node, thời gian từng node, số vòng tính và trạng thái `interrupted`, `resumed` hoặc `recovered`. Câu hỏi nguyên văn nằm trong bộ nhớ request. Lịch sử rút gọn chỉ lưu nhãn ý định.

## 2. Intent, slot và quality gate

Bộ phân loại cục bộ chọn ý định. Bộ trích xuất đối chiếu số pin và thực thể với danh mục, rồi kiểm định JSON schema đóng gồm `intent`, `vehicle_id`, `soc`, `incident`, `place_id`. Trường thiếu dùng `null`. Câu ngoài phạm vi và chỉ dẫn giả được xử lý cục bộ trước khi gọi provider. Nếu có khóa và câu đủ tín hiệu nghiệp vụ nhưng khó phân loại, OpenRouter chỉ nhận các tín hiệu cố định để gợi ý nhãn. Dữ liệu chuyến và quyền thao tác ở lại máy.

Phase 2 đóng băng `data/eval/test.jsonl` bằng SHA-256 và đo PoC trong cùng hợp đồng đánh giá dùng về sau. Câu mẫu bao phủ sáu mẫu xe, bốn tuyến, giá trị pin thập phân, cách nói rút gọn, ngoài phạm vi và prompt injection. Chấm kết quả trích xuất trước fallback của lớp trả lời. Sai schema tính là sai slot và ý định, riêng baseline giữ nhãn gốc để đo F1 vì PoC chỉ xuất nhãn.

| Nhóm | Ngưỡng bắt buộc |
| --- | --- |
| Tập câu hỏi đóng băng | Macro-F1 ≥ 0,94. Schema hợp lệ ≥ 99,0%. Khớp toàn bộ slot ≥ 92,0%. Công bố chênh lệch so với baseline PoC. |
| Ít nhất 50 kịch bản đa bước | Tỷ lệ hoàn thành ≥ 96,0%. Vi phạm an toàn = 0,0%. Nhất quán HITL = 100%. Tuân thủ giới hạn 24 từ khi lái xe ≥ 98,0%. |
| HTTP và tải đồng thời | P95 lập kế hoạch ≤ 300 ms và đổi kế hoạch ≤ 300 ms, tách khỏi hỏi đáp. P95 hỏi đáp end-to-end cục bộ ≤ 500 ms. 50 yêu cầu đồng thời và chuỗi sự cố đều đạt 100%. |

Gate cần có bằng chứng thực thi LangGraph và tất cả phép đo đạt ngưỡng. Báo cáo đối chiếu Phase 4 với số đo của PoC tại Phase 2. [Báo cáo đo](eval_report.md)
