# Hành lang TP.HCM – Cần Thơ

Snapshot trong `data/cantho.json` gồm năm mốc có tên trên OpenStreetMap: Chợ Bến Thành, Chợ Mỹ Tho, Chợ Cái Bè, Chợ Vĩnh Long và Chợ Cần Thơ. Đường đi có bốn chặng theo mỗi chiều. Chiều TP.HCM → Cần Thơ dài **194,2 km** theo OSRM tại thời điểm thu thập; chiều ngược có cự ly riêng. Người dùng có thể chọn bất kỳ hai mốc khác nhau trong khu vực, theo cả hai chiều.

| Thành phần | Nguồn và cách dùng |
| --- | --- |
| Tên và tọa độ năm mốc | Các way [Bến Thành](https://www.openstreetmap.org/way/39514795), [Mỹ Tho](https://www.openstreetmap.org/way/265244994), [Cái Bè](https://www.openstreetmap.org/way/268928557), [Vĩnh Long](https://www.openstreetmap.org/way/1480593159) và [Cần Thơ](https://www.openstreetmap.org/way/89626476). Tọa độ dùng tâm hình học, sau đó được khớp với đường xe chạy của OSRM. |
| Cự ly, phút lái và hình đường | [OSRM Route API](https://project-osrm.org/docs/v26.5.0/http) trên dữ liệu OSM. Hai truy vấn theo chuỗi mốc xuôi và ngược, lưu từng chặng có hướng. Thời gian không phải dự báo giao thông trực tiếp. |
| Cao độ | [Open-Meteo Elevation API](https://open-meteo.com/en/docs/elevation-api), dựa trên Copernicus DEM GLO-90; năm khoảng lấy mẫu trên mỗi chặng, cộng phần tăng cao độ. |
| Địa điểm quanh ba điểm dừng | Trích API map OSM trong bán kính 2,25 km quanh Mỹ Tho, Cái Bè và Vĩnh Long. Snapshot lưu 64, 14 và 37 địa điểm tương ứng, cùng nguồn của từng đối tượng. Thời gian đi bộ ước tính từ đường chim bay nhân 1,4; thời gian ghé là giả định theo loại địa điểm. |
| Trụ sạc tại ba mốc giữa | **Vị trí, công suất 60/65/65 kW, tình trạng và thời gian chờ hoàn toàn giả lập** cho kiểm thử planner; không khẳng định có trụ thật tại các chợ hoặc tương thích với xe. |

Các URL truy vấn, SHA-256 của phản hồi, thời điểm thu thập UTC và thông tin ghi công nằm trong snapshot. OSRM không đánh dấu đoạn cao tốc trong các chặng đã chọn, vì vậy `highway_km` là 0; đây là giới hạn phân loại của snapshot, không phải khẳng định tuyến thực tế không có cao tốc. Dữ liệu được dùng offline sau khi tải, không gọi bản đồ hay định tuyến bên ngoài khi lập chuyến.

Nguồn bản đồ và định tuyến dẫn xuất: © OpenStreetMap contributors, [ODbL 1.0](https://www.openstreetmap.org/copyright). Dữ liệu DEM từ Copernicus qua Open-Meteo, xem [ghi công chi tiết](DATA.md).
