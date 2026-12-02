# Trợ lý sạc đường dài · brief và tiêu chuẩn nghiệm thu

## Quyết định của tài xế
“Khi tới trạm còn bao nhiêu pin?”, “Nếu trạm đầy tôi đi đâu?”, “Đủ thời gian ăn trong lúc sạc không?” và “Tôi có phải xác nhận lại không?” là bốn câu hỏi PoC phải trả lời được ngay trong hành trình.

| Trụ cột | Cách kiểm tra ở PoC |
| --- | --- |
| Cung và cầu | Dùng một hành lang đường dài, nhiều điểm sạc thay thế. Demo từ pin đầu chuyến tới điểm đến, rồi lặp lại với sự cố. Cần phỏng vấn tài xế sau vòng duyệt local để xác minh nhu cầu và tiết kiệm thao tác. |
| Đầu vào | Hành lang có nguồn, mức pin đầu vào, thời tiết, dung lượng giả định, mốc xe hiện tại, trạng thái trạm. Phân biệt số đo nguồn với tham số mô phỏng. |
| Tiêu chuẩn | Mỗi chặng dự báo còn ≥10%; phương án mới chỉ có hiệu lực sau xác nhận. Trả lời ngắn bằng tiếng Việt. Trường hợp bất khả thi phải chặn hành trình. |
| Audit | Lưu mẫu kiểm thử, mẫu số của mỗi tỷ lệ, môi trường và phạm vi đo độ trễ. Chạy khôi phục thử và kiểm tra cách ly phiên. |

## Kế hoạch theo lát cắt

Phạm vi mở rộng gồm bốn khu vực TP.HCM – Phan Thiết, TP.HCM – Vũng Tàu, TP.HCM – Cần Thơ và Đà Nẵng – Hội An. Tài xế chọn hai mốc đã khảo sát trong cùng khu vực và một trong ba phiên bản xe của đợt đầu. Trước khi lập chuyến, màn hình cho biết dung lượng pin, quãng đường cao tốc và tầm đi trước ngưỡng 10%. Bản đồ hỗ trợ tìm địa điểm ăn uống, vui chơi, nghỉ ngơi quanh trạm và xem khả năng quay lại kịp thời gian sạc. Tiêu hao trên cao tốc và nguồn của từng tham số được ghi trong [hồ sơ xe](vehicles.md).

Nếu kế hoạch có từ hai lần sạc, tài xế được chỉnh số phút ở mọi lần sạc chưa phải cuối. Giao diện ước tính pin nạp thêm và quãng đường có thể đi tới ngưỡng 10%; planner tìm thêm trạm trung gian khi thời gian mới không đủ tới trạm kế tiếp. Phương án chỉ thay đổi sau khi tài xế duyệt. Ảnh xe dùng hiệu ứng sáng lặp liên tục, được giới hạn theo hình xe.

1. Cài pstack theo phiên bản, kiểm tra cấu trúc P-082, xác lập hợp đồng dữ liệu.
2. Xuất bản snapshot dữ liệu mở có nguồn, thêm trình nạp có fallback cho demo offline.
3. Xây planner có ngân sách pin, hàng chờ, thời gian sạc, thời gian đi bộ và quay lại xe. Đo các tình huống đủ pin, thiếu pin và sự cố.
4. Đóng gói trạng thái chuyến trong SQLite, chỉ tài xế sở hữu được duyệt thay đổi, phiên bản tăng đơn điệu. Tách quyền sao lưu khỏi agent.
5. Huấn luyện bộ nhận dạng câu hỏi tại máy, kiểm tra trên câu giữ riêng. Nội dung trả về lấy từ kết quả planner. Giới hạn câu trả lời khi lái xe.
6. Nối giao diện, replay sự cố, nghiệm thu API và trải nghiệm trình duyệt. Commit/push từng tính năng. Chủ dự án quyết định triển khai sau khi xem PoC local.

## Tài sản P-082
Tham khảo cách tổ chức src, tests, docs, data và eval, cách tách tính toán khỏi HITL và brief theo cổng nghiệm thu. Tệp pytest.ini được sao chép và điều chỉnh cho bộ test đồng bộ. Giấy phép nguồn nằm tại third_party/P082-MIT.txt. Code và nội dung nghiệp vụ xe điện được viết cho dự án này.
