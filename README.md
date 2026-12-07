# Dặm điện

PoC trợ lý lập kế hoạch sạc cho tài xế xe điện. Chọn khu vực, điểm đi, điểm đến, một trong sáu mẫu xe VF 3/5/6/7/8/9, mức pin và thời tiết. Bản đồ hỗ trợ 100 cặp điểm có hướng trong bốn khu vực TP.HCM – Phan Thiết, TP.HCM – Vũng Tàu, TP.HCM – Cần Thơ và Đà Nẵng – Hội An. Tầm đi, lịch sạc và gợi ý nghỉ thay đổi theo hành trình. Khi trạm đầy hoặc pin tụt nhanh, phương án mới cần một lần duyệt.

## Chạy tại máy

Tại thư mục dự án, dùng Python **3.11+**. Ứng dụng chạy từ bộ dữ liệu và trọng số đi kèm.

```powershell
python -m src.server
```

Mở **http://127.0.0.1:8765**. Dừng bằng Ctrl+C. Muốn dùng cổng khác, thêm `--port 8766`. Trạng thái chuyến nằm dưới `.local/`, được Git bỏ qua. Hệ thống chỉ lắng nghe loopback.

Để bật phân loại bổ sung bằng NVIDIA, sao chép `.env.example` thành `.env`, điền `OPENROUTER_API_KEY` rồi khởi động lại server. Cấu hình dùng `nvidia/nemotron-3.5-lightning:free`. Khi thiếu khóa hoặc dịch vụ gián đoạn, chatbot dùng bộ phân loại cục bộ. [Cách giới hạn dữ liệu gửi đi](docs/model.md)

## Kịch bản kiểm duyệt khoảng hai phút

1. Chọn **TP.HCM – Phan Thiết**, VF 6 Eco, pin **58%** và **Trời khô**. Xem tầm đi tới khi còn 10% pin. Đổi sang VF 5 Plus để so sánh rồi bấm **Lập kế hoạch sạc**.
2. Trong **Mô phỏng diễn biến chuyến đi**, chọn **Trạm đầy**. Xem trạm thay thế, tải lại trang, sau đó bấm **Dùng phương án mới**. Tiến từng chặng đến đích.
3. Tạo chuyến mới. Thử **Pin tụt nhanh**, **Kẹt đường**, **Trạm hỏng** hoặc **Mất kết nối trạm**. Khi không đủ dự phòng, hệ thống dừng. Sau sự cố, tài xế có thể chọn **Dừng hành trình**.
4. Hỏi “Pin còn bao nhiêu?”, “Tổng thời gian chờ và sạc?” hoặc “Trong lúc sạc làm gì?” rồi thử **Chế độ lái xe** để xem thông tin ngắn. Dùng cửa sổ riêng tư để kiểm tra việc tách phiên.
5. Đổi sang khu vực TP.HCM – Vũng Tàu, lập chuyến chiều đi hoặc chiều về. Chọn trạm Bà Rịa trên bản đồ và lọc **Ăn uống**, **Vui chơi** hoặc **Nghỉ ngơi**. Tên địa điểm, quãng đường đi bộ ước tính và thời gian ghé giúp đánh giá khả năng quay lại kịp giờ.
6. Chọn **TP.HCM – Phan Thiết**, VF 5 Plus, pin **25%**. Kéo lần sạc Thảo Điền từ 34 xuống **10 phút** và xem trạm kế tiếp, pin đến trạm, thời gian tới đích và số phút dư để ghé tiện ích. Bấm **Xem phương án mới**, thử **Giữ kế hoạch cũ**, rồi thử lại và chọn **Dùng phương án mới**.
7. Chọn **TP.HCM – Cần Thơ**, đi từ Chợ Bến Thành đến Chợ Cần Thơ. Xem các trạm giả lập tại Mỹ Tho, Cái Bè và Vĩnh Long; thử chiều ngược và lọc tiện ích gần trạm.
8. Trong **Mẫu xe**, chuyển lần lượt VF 3, VF 7, VF 8 và VF 9. Kiểm tra ảnh xe cùng nền, hướng đầu xe, dung lượng pin và tầm đi dự kiến thay đổi theo mẫu.

## Kiểm duyệt với tài xế

Khi kiểm duyệt với người lần đầu dùng, đưa kịch bản ở bước 6 cho 5 tài xế và để họ tự thao tác. Mục tiêu đề xuất là ít nhất 4/5 người tự tìm được trạm tiếp theo, giải thích được lý do đổi trạm và giữ lại được kế hoạch cũ.

## Chạy lại kiểm thử

```powershell
python -m unittest discover -s tests -v
python eval/benchmark.py
python eval/http_latency.py
python eval/quality_gate.py --baseline --report docs/eval_report.md --json eval/poc-baseline.json
```

- [Brief, nhu cầu và tiêu chuẩn nghiệm thu](docs/brief.md)
- [Kiến trúc, quyền truy cập và vòng đời hành trình](docs/architecture.md)
- [Nguồn dữ liệu, giấy phép và cách tạo snapshot](docs/DATA.md)
- [Hồ sơ xe và dữ liệu thử cao tốc](docs/vehicles.md)
- [Đường và tiện ích quanh trạm miền Nam](docs/places.md) · [TP.HCM – Vũng Tàu](docs/vungtau.md) · [TP.HCM – Cần Thơ](docs/cantho.md) · [Đà Nẵng – Hội An](docs/central.md)
- [Huấn luyện mô hình local](docs/model.md)
- [Vận hành, bảo vệ dữ liệu và khôi phục](docs/operations.md)
- [Báo cáo nghiệm thu](docs/acceptance.md)
- [Baseline Phase 2 và quality gate](docs/eval_report.md)

Mức pin và thời gian sạc là ước tính theo mẫu xe đã chọn. Đường và tiện ích lấy từ nguồn mở. Vị trí sạc dùng để thử nghiệm, công suất, tình trạng và hàng chờ trụ được mô phỏng. PoC phục vụ duyệt tại máy.
