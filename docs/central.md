# Hành lang Đà Nẵng – Hội An

Bốn điểm đi và đến nối ba chặng dọc hành lang qua Bắc Mỹ An và Ngũ Hành Sơn. Snapshot có 12 cặp điểm có thứ tự. Toàn tuyến dài 29,315 km chiều Đà Nẵng đi Hội An và 29,589 km chiều trở về. Số liệu là kết quả định tuyến qua các mốc đã chọn.

| Điểm | Đối tượng công khai | Trạm và bản đồ tiện ích |
| --- | --- | --- |
| Đà Nẵng | [Chợ Hàn](https://www.openstreetmap.org/way/204885903) | Điểm đầu/cuối |
| Bắc Mỹ An | [Chợ Bắc Mỹ An](https://www.openstreetmap.org/way/118614280) | Trạm giả lập 60 kW, 618 tiện ích OSM trong 2,25 km |
| Ngũ Hành Sơn | [Chợ Non Nước](https://www.openstreetmap.org/way/1326324217) | Trạm giả lập 50 kW, 41 tiện ích OSM trong 2,25 km |
| Hội An | [Chợ Hội An](https://www.openstreetmap.org/way/35952504) | Điểm đầu/cuối |

Trình tải lấy tâm xấp xỉ từ các đỉnh OSM của từng chợ. OSRM đưa các tâm về đường xe chạy và tính lộ trình riêng cho từng chiều. Địa điểm thật được dùng để neo bản đồ; trạng thái, công suất và sự hiện diện của trụ sạc đều thuộc kịch bản. Nguồn chưa xác nhận quyền đỗ xe hay tiếp cận khi chợ hoạt động. Tại Đà Nẵng – Hội An, xe với mức pin cao có thể hoàn thành toàn tuyến mà không cần sạc.

Các trường nguồn, thời điểm và SHA-256 nằm ở `data/central.json`. Quãng đường cao tốc, hình học, thời gian và tổng độ cao tăng được tính cùng phương pháp với tuyến phía Nam. Mỗi chặng lấy cao độ tại hai đầu và bốn điểm giữa cách đều theo chiều dài đường. Ước lượng đi bộ và thời lượng ghé dùng [phương pháp tiện ích quanh trạm](places.md).

```powershell
python -B scripts/fetch_central.py
python -B -m unittest discover -s tests -p test_central.py
```

Bản cập nhật thay thế snapshot sau khi đủ dữ liệu của hai chiều và cả hai trạm. Dữ liệu bản đồ và cơ sở dữ liệu dẫn xuất © OpenStreetMap contributors theo [ODbL 1.0](https://www.openstreetmap.org/copyright). OSRM cung cấp kết quả định tuyến. Độ cao Copernicus DEM GLO-90 do Open-Meteo cung cấp. [Nguồn cao độ và ghi công](DATA.md)
