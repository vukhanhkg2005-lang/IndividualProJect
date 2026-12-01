# Hành lang TP.HCM – Vũng Tàu

Snapshot `data/vungtau.json` được lấy ngày 01/12/2026 UTC từ bốn địa điểm có thật trên OpenStreetMap: [Chợ Bến Thành](https://www.openstreetmap.org/way/39514795), [Chợ Long Thành](https://www.openstreetmap.org/way/322590412), [Chợ Bà Rịa](https://www.openstreetmap.org/way/253054343) và [Chợ Vũng Tàu](https://www.openstreetmap.org/way/215166910). Đường đi qua các mốc dài 100,581 km theo chiều đi. Chiều về được định tuyến riêng; từng chặng giữ quãng đường, phút lái, hình học và cao độ độc lập.

Hai vị trí sạc ở Long Thành và Bà Rịa **chỉ giả lập**. Công suất, tình trạng trụ và thời gian chờ không được xác nhận thực địa. Bản đồ khu vực quanh hai vị trí có 15 và 191 địa điểm có tên từ OSM trong bán kính 2,25 km. Tên địa điểm và đường dẫn node/way gốc nằm trong snapshot; có địa điểm có thể đóng cửa hoặc cần đi đường vòng.

Đường và thời gian lái đến từ [OSRM Route API](https://project-osrm.org/docs/v5.24.0/api/#route-service) trên đồ thị OSM. Cao độ đến từ [Open-Meteo Elevation API](https://open-meteo.com/en/docs/elevation-api) dùng Copernicus DEM GLO-90. Mỗi phản hồi nguồn có URL và SHA-256 trong `sources`. Phương pháp ước tính đi bộ, thời gian ghé và hạn chế của dữ liệu được ghi tại [tiện ích quanh trạm](places.md). Dữ liệu OSM và phần cơ sở dữ liệu dẫn xuất được ghi công © OpenStreetMap contributors, [ODbL 1.0](https://www.openstreetmap.org/copyright).

Làm mới rồi kiểm tra tại máy:

```powershell
python -B scripts/fetch_vungtau.py
python -B -m unittest tests.test_vungtau -v
```

Lệnh chỉ thay snapshot sau khi hoàn thành tất cả nguồn; nếu API lỗi thì giữ tệp đang dùng. Khởi động lại máy chủ local sau khi cập nhật dữ liệu.
