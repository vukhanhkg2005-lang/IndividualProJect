# Kiến trúc và workflow

Hai thiết kế đã xét là cho mô hình gọi công cụ rồi tự quyết định tuyến, hoặc để planner số học sở hữu quyết định tuyến và giới hạn mô hình ở việc hiểu câu hỏi. PoC dùng thiết kế thứ hai để có thể kiểm tra từng chặng và tái hiện mọi quyết định trên máy cá nhân.

```mermaid
flowchart LR
    Driver[Tài xế] --> UI[Giao diện local]
    UI --> API[HTTP loopback]
    API --> DB[(SQLite theo phiên)]
    API --> Planner[Planner đa ràng buộc]
    Planner --> Geo[Snapshot hành lang]
    Planner --> Sim[Trạng thái trụ giả lập]
    API --> Intent[Mô hình ý định tiếng Việt]
    Intent --> Reply[Mẫu câu có giới hạn]
```

| Vai trò | Được đọc | Được ghi |
| --- | --- | --- |
| Planner | Snapshot, thời tiết, trạng thái trạm, telemetry giả lập | Kết quả tính trong bộ nhớ |
| Trợ lý câu hỏi | Trọng số local và hành trình thuộc phiên gửi câu hỏi | Một câu trả lời theo mẫu |
| Tài xế | Chuyến thuộc cookie phiên | Tạo chuyến, phát sự kiện và duyệt đề xuất của chính mình |
| Người vận hành tại máy | Kho dữ liệu ứng dụng | Backup và restore qua CLI |

Mỗi sự kiện tạo một giao dịch. Khi điều kiện thay đổi, hệ thống hủy lựa chọn giữ lịch cũ nếu đang thử thời gian sạc và tính phương án theo điều kiện mới. Từ chối phương án sau sự cố đưa chuyến về trạng thái dừng. Yêu cầu mang revision cũ trả HTTP 409. Tại mỗi mốc mô phỏng, tài xế có thể tiến một chặng đã duyệt. Trạng thái được phục hồi từ SQLite khi tải lại.

`POST /api/trips/{id}/charge-preview` tính thử thời gian sạc mà không ghi chuyến. `POST /api/trips/{id}/charge` tính lại toàn bộ hành trình trong giao dịch SQLite, lưu kế hoạch đã duyệt vào `previous_plan` và mở phương án mới để tài xế chọn. Hai API đòi cookie sở hữu chuyến, revision hiện hành, ID của trạm chưa phải lần sạc cuối và số phút nguyên từ 5 đến 120. Planner giữ các lần chỉnh đã được duyệt còn ở phía trước, tự chọn trạm trung gian nếu cần, và chặn phương án dưới 10% pin. Ước tính quãng đường trong thẻ chỉnh sạc dùng suất tiêu hao trung bình của đoạn còn lại. Kiểm tra an toàn dùng năng lượng của từng chặng.

API trả lời câu hỏi kiểm tra phiên trước khi chọn ý định. Bộ phân loại cục bộ xử lý câu rõ nghĩa. Module OpenRouter tùy chọn chỉ gửi các tín hiệu cố định đến NVIDIA miễn phí. Máy chủ ghép câu trả lời từ kế hoạch của chuyến và áp dụng giới hạn nội dung trước khi xuất. [Quy tắc và phạm vi chatbot](model.md)

Tạo tác pstack và project tham khảo chỉ phục vụ phát triển. Máy chủ chỉ phục vụ tập tệp giao diện cho phép, không công khai checkout hoặc dữ liệu phiên.
