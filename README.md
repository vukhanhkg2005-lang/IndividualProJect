# Dặm điện

PoC trợ lý lập kế hoạch sạc cho tài xế xe điện trên hành lang TP.HCM – Phan Thiết. Nhập pin đầu chuyến và thời tiết để xem lịch sạc, mức pin dự phòng, thời gian lái và điểm nghỉ vừa với thời gian sạc. Khi trạm đầy hoặc pin tụt nhanh, phương án mới cần một lần duyệt.

## Chạy tại máy

Tại thư mục dự án, dùng Python **3.11+**. Ứng dụng chạy từ bộ dữ liệu và trọng số đi kèm.

```powershell
python -m src.server
```

Mở **http://127.0.0.1:8765**. Dừng bằng Ctrl+C. Muốn dùng cổng khác, thêm `--port 8766`. Trạng thái chuyến nằm dưới `.local/`, được Git bỏ qua. Hệ thống chỉ lắng nghe loopback.

## Kịch bản kiểm duyệt khoảng hai phút

1. Giữ pin **58%**, chọn **Trời khô** và **Lập kế hoạch sạc**. Xem trạm được chọn, mức pin đến nơi, thời gian sạc và gợi ý nghỉ.
2. Trong **Mô phỏng diễn biến chuyến đi**, chọn **Trạm đầy**. Xem trạm thay thế, tải lại trang, sau đó bấm **Duyệt phương án**. Tiến từng chặng đến đích.
3. Tạo chuyến mới. Thử **Pin tụt nhanh**, **Kẹt đường**, **Trạm hỏng** hoặc **Mất kết nối trạm**. Khi không đủ dự phòng, hệ thống dừng. Từ chối một phương án cũng dừng chuyến.
4. Hỏi “Pin còn bao nhiêu?” và thử **Chế độ lái xe** để xem thông tin ngắn. Dùng cửa sổ riêng tư để kiểm tra việc tách phiên.

## Chạy lại kiểm thử

```powershell
python -m unittest discover -s tests -v
python eval/benchmark.py
python eval/http_latency.py
```

- [Brief, nhu cầu và tiêu chuẩn nghiệm thu](docs/brief.md)
- [Kiến trúc, quyền truy cập và vòng đời hành trình](docs/architecture.md)
- [Nguồn dữ liệu, giấy phép và cách tạo snapshot](docs/DATA.md)
- [Huấn luyện mô hình local](docs/model.md)
- [Vận hành, bảo vệ dữ liệu và khôi phục](docs/operations.md)
- [Báo cáo nghiệm thu](docs/acceptance.md)

Mức pin và thời gian là kết quả mô phỏng cho cấu hình xe tham chiếu. Địa điểm có nguồn mở, tình trạng trụ, công suất mô phỏng và dữ liệu trạm thật được phân biệt trong bảng nguồn dữ liệu. PoC phục vụ duyệt tại máy.
