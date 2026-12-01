# Bản đồ quanh trạm sạc

Mỗi điểm sạc trong `data/corridor.json` giữ nguyên tọa độ. Snapshot `data/places.json` lấy mạng đường và các địa điểm có tên trong OpenStreetMap quanh từng tọa độ. Ứng dụng có thể vẽ bản đồ từ dữ liệu này ngay cả khi mất mạng. Xem [nguồn tọa độ trạm](DATA.md).

| Trạm | Ăn uống và mua thực phẩm | Vui chơi | Nghỉ ngơi | Đoạn hình học đường |
| --- | ---: | ---: | ---: | ---: |
| Thảo Điền | 248 | 7 | 10 | 2.920 |
| Thủ Đức | 37 | 10 | 2 | 2.154 |
| Long Thành | 5 | 0 | 2 | 1.536 |
| Long Khánh | 4 | 2 | 3 | 1.066 |
| Xuân Lộc | 0 | 0 | 0 | 629 |
| Tân Nghĩa | 0 | 0 | 0 | 260 |

Hai số 0 ở Xuân Lộc và Tân Nghĩa phản ánh độ phủ của các thẻ và tên OSM trong bán kính đã chọn. Tài xế có thể gặp cơ sở kinh doanh ngoài thực địa chưa có trong snapshot.

## Phương pháp và giới hạn

- Một truy vấn OSM Map cho mỗi trạm lấy ô bao hình tròn bán kính 2,25 km. Mỗi địa điểm gồm tên công khai, tọa độ, loại và liên kết OSM giữ nguyên mã đối tượng. Bỏ các đối tượng riêng tư và chỉ chọn danh mục được mô tả trong `GROUPS`. Tọa độ vùng là trung bình các đỉnh. Phép trích xuất hiện đọc node và way.
- Khoảng cách là đường chim bay. Thời gian đi bộ một chiều là khoảng cách nhân 1,4 chia 65 m/phút, làm tròn lên, tối thiểu 1 phút. Quy tắc chọn gợi ý cần dành đủ thời gian cho cả lượt về và thời lượng ghé. Thời gian ghé là giả định theo loại. Giờ mở cửa, lối sang đường, quyền vào cửa thực tế và khả năng tiếp cận cần được kiểm tra tại chỗ.
- Đường được lấy từ các OSM way có thẻ highway trong tập được hỗ trợ. Hình học dùng cặp kinh độ, vĩ độ; có thêm lề hiển thị khoảng 120 m. Đường dài chạy qua vùng mà cả hai đầu đoạn đều ở ngoài có thể bị bỏ sót. Phạm vi này phục vụ xem vị trí và tương quan giữa trạm với tiện ích.
- Ngày thu thập, URL và SHA-256 của phản hồi gốc nằm trong snapshot. Chỉ lưu thuộc tính cần hiển thị. Tất cả truy vấn làm mới dùng tâm trạm công khai cố định từ snapshot hành lang.

## Cập nhật và kiểm tra

```powershell
python -B scripts/fetch_places.py
python -B -m unittest discover -s tests -p test_places.py
```

Lệnh tải lần lượt 6 vùng, mỗi lần cách nhau ít nhất một giây. Chỉ thay snapshot sau khi đọc thành công tất cả vùng. Nếu nguồn không phản hồi, lệnh trả mã 1 và ứng dụng tiếp tục dùng bản offline hiện có. Khởi động lại dịch vụ sau khi cập nhật.

Dữ liệu © OpenStreetMap contributors. Snapshot dẫn xuất được cung cấp theo [ODbL 1.0](https://www.openstreetmap.org/copyright). Có thể kiểm tra hoặc đề xuất cập nhật trên [OpenStreetMap](https://www.openstreetmap.org/fixthemap).
