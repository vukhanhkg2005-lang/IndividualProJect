# Nghiệm thu PoC local · Dặm điện

## Tuyến TP.HCM – Cần Thơ

Đã thêm năm mốc theo hai chiều, tạo thêm 20 cặp điểm đi–đến; tổng danh mục là 100 cặp. Snapshot OSRM chiều TP.HCM → Cần Thơ dài 194,2 km, đi qua các mốc Mỹ Tho, Cái Bè và Vĩnh Long với ba vị trí sạc **giả lập**. Bộ kiểm thử kiểm tra tính liên tục hình học, nguồn OSM của từng mốc, dữ liệu từng chặng, khả năng chọn qua API và dự phòng pin theo cả hai chiều. Dữ liệu OSRM của chuỗi mốc này đi chủ yếu theo Quốc lộ 1 và không gắn loại cao tốc, nên trường `highway_km` bằng 0 trong snapshot; không suy diễn rằng ngoài thực địa không có cao tốc.

## Bổ sung xe VF 3, VF 7 và VF 9

API và gara có sáu mẫu xe, mỗi mẫu dùng pin và thời gian sạc theo cấu hình được ghi trong [hồ sơ xe](vehicles.md). Ảnh VF 8 mới có đầu xe hướng về bên phải, cùng chiều với VF 5 và VF 6. Các ảnh xe có nền trong suốt và nguồn gốc được liên kết ngay trên giao diện. Suất tiêu hao cho các mẫu mới là tham số PoC; kết quả của từng chuyến chỉ có ý nghĩa trong phạm vi mô hình. Kiểm thử chọn xe duyệt mọi cặp điểm trong bốn khu vực và kiểm tra dự phòng nếu planner trả phương án an toàn.

## Điều chỉnh các lần sạc chưa phải cuối

Bộ kiểm thử hiện tại có 33 bài và đã qua. Với VF 5 Plus, pin 25% trên tuyến TP.HCM → Phan Thiết, giảm lần sạc Thảo Điền từ 34 xuống 10 phút làm pin dự kiến rời trạm là 32,4%; planner thêm Long Thành và vẫn giữ tối thiểu 10%. Thử rút còn 5 phút cho thấy chuỗi Thảo Điền → Thủ Đức → Long Khánh; lần chỉnh tiếp ở Thủ Đức giữ nguyên thời gian đã duyệt tại Thảo Điền. Trường hợp đóng các trạm trung gian dẫn tới phương án không an toàn và bị chặn. API thử không ghi trạng thái; API áp dụng đưa chuyến sang chờ tài xế duyệt. Trình duyệt loopback đã được kiểm tra cho thao tác 10 phút, thẻ trạm thêm, duyệt và quay lại trạng thái đang theo dõi.

Kiểm toán hành lang gốc chạy lại trên 320 tình huống: 216/216 chuyến khả thi giữ dự phòng, 104/104 tình huống bất khả thi bị chặn, 0 lần hết pin theo mô hình. Đây là mô phỏng với trạng thái trụ và tiêu hao ước tính; chưa xác nhận bằng xe thật. Thời gian đo trong `planner-results.json` là một lượt chạy để tham khảo, không phải kết luận về thay đổi hiệu năng.

## Bản nghiệm thu trước khi mở rộng từ ba khu vực và ba mẫu xe

Kiểm thử duyệt 80 cặp điểm có hướng với 3 cấu hình xe, tổng cộng 240 tổ hợp. Với từng phương án khả thi, bài kiểm tra đối chiếu điểm đầu, điểm cuối và pin dự phòng tối thiểu 10%. Qua HTTP, kiểm tra danh mục xe và khu vực, xem trước chặng Hội An → Đà Nẵng, lưu lựa chọn vào chuyến và từ chối cặp điểm khác vùng. Tuyến TP.HCM ↔ Vũng Tàu được kiểm tra thêm theo cả hai chiều và ba cấu hình xe.

Trong lần duyệt giao diện trước, với pin đầu chuyến 58% và trời khô, tuyến TP.HCM → Phan Thiết đổi từ VF 6 Eco sang VF 5 Plus làm tầm đi ước tính đến ngưỡng 10% đổi từ 138 xuống 98 km. Trên chiều Hội An → Đà Nẵng, giao diện hiện 29,6 km và dự kiến VF 5 tới đích còn 44,7%. Đã chọn trạm Ngũ Hành Sơn, lọc được 4 điểm vui chơi và tải lại chuyến để kiểm tra lựa chọn xe và hành trình đã lưu.

## Số đo gốc trên hành lang TP.HCM – Phan Thiết

Đã chạy trên Windows, Python 3.14.8, với snapshot hành lang lưu trong Git. Chạy các lệnh trong README để tạo lại số đo. Các lần đo mới có thể có độ trễ khác.

| Phép kiểm | Kết quả | Mẫu số và ý nghĩa |
| --- | --- | --- |
| Hoàn thành hành trình khả thi, giữ dự phòng | 216/216 | Replay theo mô hình tiêu hao cùng bộ tham số, với cách kiểm tra khả năng đến đích độc lập với thuật toán tìm lịch sạc. |
| Số chuyến nhận mà hết pin | 0/216 (0%) | Mọi lần đến trạm và đích đều còn ≥10% theo mô hình. |
| Từ chối đúng hành trình bất khả thi | 104/104 | Bao gồm SOC xuất phát dưới ngưỡng và các cấu hình trạm đóng. Tổng cộng 320 tình huống. |
| Đúng chuỗi gọi công cụ | 320/320 | So thứ tự gọi thực tế với chuỗi mong đợi theo nhánh thành công hoặc dừng. Đây là workflow xác định. |
| API tái lập kế hoạch | p50 10,59 ms · p95 29,80 ms | 35/35 yêu cầu thành công sau 3 lượt làm nóng; từ gửi sự kiện trạm đầy tới đọc xong JSON chờ duyệt, gồm commit SQLite. |
| Nhận dạng câu hỏi tiếng Việt ở bản gốc | 16/18 (88,9%) | 18 câu nội bộ giữ riêng trước đợt huấn luyện bổ sung. Bản hiện tại đạt 22/22 trên tập nhỏ mới, xem [hồ sơ mô hình](model.md). |
| Kiểm thử tự động ở bản gốc | 16/16 | Snapshot, planner, mô hình, API, fallback, concurrent approval, phân quyền, log và restore. Số kiểm thử hiện tại xem kết quả chạy mới. |

Bộ 320 ca là tích của 2 mốc xuất phát, 8 mức pin, 2 chế độ thời tiết, 2 trạng thái giao thông và 5 cấu hình trạm. Mỗi tuyến được kiểm lại tính liên tục, năng lượng khi rời và đến, tình trạng trụ, và thời gian ghé tiện ích. Chạy trên một hành lang và một cấu hình xe; các tỷ lệ này chưa được đo từ xe thật. Khi sự kiện đến từ client khác, tab đang mở kiểm tra phiên bản mỗi 2 giây. Thời gian chờ lịch kiểm tra và vẽ thẻ nằm ngoài số đo API.

## Kịch bản gốc với cấu hình xe tham chiếu

1. Lập chuyến 58%, trời khô. Màn hình hiện TP.HCM – Phan Thiết, 205,7 km, 6 vị trí sạc thử nghiệm.
2. Tuyến chọn Long Khánh, tới nơi còn 21,9%, sạc 18 phút. Gợi ý nghỉ ở Công viên Phường Xuân An.
3. Phát sự kiện **Trạm đầy**. Thẻ mới đề xuất Long Thành, sạc 21 phút, có Công viên Trung tâm Long Thành. Tới trạm dự kiến còn 39,7%.
4. Tải lại trang khi đang chờ. Nút duyệt và đề xuất vẫn còn. Duyệt một chạm, tiến qua hai chặng. Màn hình hiện **Đã đến Phan Thiết**, pin 10%.
5. Chạy CLI sao lưu khi server còn hoạt động, restore sang slot riêng rồi đọc lại hai DB. Cả hai có chuyến ở trạng thái hoàn tất, pin 10%.

## Tiêu chí trước khi dùng trên đường

Cần đo sai số pin với telemetry có đồng ý, đối soát tình trạng và tương thích đầu sạc với nhà vận hành, kiểm tra giờ mở cửa và đường đi bộ thực tế. Chủ dự án duyệt PoC local trước khi mở phạm vi triển khai. Guardrail pin và giới hạn câu trả lời được triển khai ngay trong repo. Việc dùng chung package với “Dự án 1” cần xác định kho và hợp đồng của package đó.

Các kết quả gốc nằm ở [planner-results.json](../eval/planner-results.json), [http-results.json](../eval/http-results.json) và [intent-results.json](../eval/intent-results.json).
