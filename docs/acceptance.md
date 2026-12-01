# Nghiệm thu PoC local · Dặm điện

## Kết quả có thể tái hiện

Đã chạy trên Windows, Python 3.14.8, với snapshot hành lang lưu trong Git. Chạy các lệnh trong README để tạo lại số đo. Các lần đo mới có thể có độ trễ khác.

| Phép kiểm | Kết quả | Mẫu số và ý nghĩa |
| --- | --- | --- |
| Hoàn thành hành trình khả thi, giữ dự phòng | 216/216 | Replay theo mô hình tiêu hao cùng bộ tham số, với cách kiểm tra khả năng đến đích độc lập với thuật toán tìm lịch sạc. |
| Số chuyến nhận mà hết pin | 0/216 (0%) | Mọi lần đến trạm và đích đều còn ≥10% theo mô hình. |
| Từ chối đúng hành trình bất khả thi | 104/104 | Bao gồm SOC xuất phát dưới ngưỡng và các cấu hình trạm đóng. Tổng cộng 320 tình huống. |
| Đúng chuỗi gọi công cụ | 320/320 | So thứ tự gọi thực tế với chuỗi mong đợi theo nhánh thành công hoặc dừng. Đây là workflow xác định. |
| API tái lập kế hoạch | p50 10,59 ms · p95 29,80 ms | 35/35 yêu cầu thành công sau 3 lượt làm nóng; từ gửi sự kiện trạm đầy tới đọc xong JSON chờ duyệt, gồm commit SQLite. |
| Nhận dạng câu hỏi tiếng Việt | 16/18 (88,9%) | 18 câu nội bộ giữ riêng. Trước fine-tune, bộ phân loại cơ sở đạt 4/18. |
| Kiểm thử tự động | 16/16 | Snapshot, planner, mô hình, API, fallback, concurrent approval, phân quyền, log và restore. |

Bộ 320 ca là tích của 2 mốc xuất phát, 8 mức pin, 2 chế độ thời tiết, 2 trạng thái giao thông và 5 cấu hình trạm. Mỗi tuyến được kiểm lại tính liên tục, năng lượng khi rời và đến, tình trạng trụ, và thời gian ghé tiện ích. Chạy trên một hành lang và một cấu hình xe; các tỷ lệ này chưa được đo từ xe thật. Khi sự kiện đến từ client khác, tab đang mở kiểm tra phiên bản mỗi 2 giây. Thời gian chờ lịch kiểm tra và vẽ thẻ nằm ngoài số đo API.

## Bằng chứng từ giao diện

1. Lập chuyến 58%, trời khô. Màn hình hiện TP.HCM – Phan Thiết, 205,7 km, 6 vị trí sạc thử nghiệm.
2. Tuyến chọn Long Khánh, tới nơi còn 21,9%, sạc 18 phút. Gợi ý nghỉ ở Công viên Phường Xuân An.
3. Phát sự kiện **Trạm đầy**. Thẻ mới đề xuất Long Thành, sạc 21 phút, có Công viên Trung tâm Long Thành. Tới trạm dự kiến còn 39,7%.
4. Tải lại trang khi đang chờ. Nút duyệt và đề xuất vẫn còn. Duyệt một chạm, tiến qua hai chặng. Màn hình hiện **Đã đến Phan Thiết**, pin 10%.
5. Chạy CLI sao lưu khi server còn hoạt động, restore sang slot riêng rồi đọc lại hai DB. Cả hai có chuyến ở trạng thái hoàn tất, pin 10%.

## Tiêu chí trước khi dùng trên đường

Cần đo sai số pin với telemetry có đồng ý, đối soát tình trạng và tương thích đầu sạc với nhà vận hành, kiểm tra giờ mở cửa và đường đi bộ thực tế. Chủ dự án duyệt PoC local trước khi mở phạm vi triển khai. Guardrail pin và giới hạn câu trả lời được triển khai ngay trong repo. Việc dùng chung package với “Dự án 1” cần xác định kho và hợp đồng của package đó.

Các kết quả gốc nằm ở [planner-results.json](../eval/planner-results.json), [http-results.json](../eval/http-results.json) và [intent-results.json](../eval/intent-results.json).
