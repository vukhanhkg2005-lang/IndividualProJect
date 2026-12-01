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

Mỗi sự kiện tạo một giao dịch. Khi điều kiện thay đổi, phương án đang chạy bị đình chỉ ngay. Từ chối đề xuất đưa chuyến về trạng thái dừng. Yêu cầu mang revision cũ trả HTTP 409. Tại mỗi mốc mô phỏng, tài xế có thể tiến một chặng đã duyệt. Trạng thái được phục hồi từ SQLite khi tải lại.

API trả lời câu hỏi chỉ có bộ phân loại tại máy và câu mẫu thuộc hành trình. Không cấu hình nhà cung cấp hội thoại bên ngoài. Các chủ đề chính trị, thể chế, lịch sử lãnh thổ và nội dung ngoài nghiệp vụ không có công cụ trả lời hay truyền dữ liệu tới API Trung Quốc.

Tạo tác pstack và project tham khảo chỉ phục vụ phát triển. Máy chủ chỉ phục vụ tập tệp giao diện cho phép, không công khai checkout hoặc dữ liệu phiên.
