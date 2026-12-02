# Hành lang TP.HCM – Phan Thiết

Hành lang mới TP.HCM – Cần Thơ có năm mốc OSM, đường OSRM hai chiều, cao độ Copernicus và địa điểm ăn/chơi/nghỉ quanh ba điểm dừng. Xem [nguồn, giới hạn và các trụ giả lập](cantho.md). Snapshot đặt tại `data/cantho.json` và được nạp cùng các vùng khác khi máy chủ khởi động.

Snapshot tại `data/corridor.json` chứa đường xe chạy qua 8 mốc, dài 205,685 km, trong đó có 6 vị trí sạc để thử nghiệm. Thời điểm thu thập theo UTC, URL nguồn và SHA-256 của từng phản hồi nằm ngay trong snapshot. Độ dài là của hành lang đi qua các mốc này. Bản đồ vẽ hình học đường do OSRM trả về.

| Trường | Nguồn và cách sử dụng |
| --- | --- |
| Tọa độ trụ Thủ Đức | Bản ghi [Open Charge Map 461659](https://openchargemap.org/site/poi/details/461659), được lấy từ [phiên bản export cố định](https://github.com/openchargemap/ocm-export/blob/8e3bedca48ca94807d96b2f5e7ee02cffe63ae54/data/VN/OCM-461659.json). Bản ghi có ngày xác minh 02/10/2025. Dùng vị trí công bố. Chưa xác minh thực địa hoặc quyền tiếp cận hiện tại. |
| Năm điểm sạc khác | Các vị trí giả lập tại Thảo Điền, Long Thành, Long Khánh, Xuân Lộc và Tân Nghĩa. Nếu có địa điểm dịch vụ phù hợp trong OSM thì lấy tọa độ gần đó làm vị trí thử. Mỗi node có station_location. |
| Quán ăn và công viên | Trích địa điểm có tên từ bản đồ OSM qua API map giới hạn vùng. Mỗi địa điểm giữ đường dẫn node/way gốc. Khoảng đi bộ được ước tính bằng khoảng cách thẳng nhân 1,4 với tốc độ 65 m/phút, tối thiểu 1 phút. Thời gian ghé được giả định theo loại địa điểm. Không có giờ mở cửa đã xác minh. |
| Cự ly, hình học, phút lái | [OSRM Route API](https://project-osrm.org/docs/v5.24.0/api/#route-service) dùng đồ thị OpenStreetMap. Khoảng cách từng chặng, thời gian và đường nối thuộc snapshot. Xe trong demo đi trên hành lang một chiều này. |
| Cao độ | [Open-Meteo Elevation API](https://open-meteo.com/en/docs/elevation-api) dùng Copernicus DEM GLO-90. Lấy 5 khoảng mẫu trên hình học mỗi đoạn, cộng phần tăng giữa các mẫu và bỏ qua hồi năng khi xuống dốc. Dốc ngắn giữa các mẫu có thể bị bỏ sót. |
| Công suất sạc, pin và giao thông | Giả lập cho mọi trạm, gồm cả vị trí có hồ sơ OCM. Xe tham chiếu 55 kWh, 18 kWh/100 km, dự phòng 10%, cộng 8% vào tiêu hao mô hình. Tài xế chọn mưa/khô và phát sự kiện. |

## Làm mới

```powershell
python scripts/fetch_corridor.py
```

Chỉ chạy khi cần làm mới dữ liệu trước phiên demo. Công cụ truy vấn OSM, OCM, OSRM, Open-Meteo bằng các URL cố định, thay tệp bằng thao tác nguyên tử sau khi đủ dữ liệu. Nếu nguồn lỗi, lệnh trả mã lỗi và giữ snapshot hiện có. Máy chủ đọc snapshot khi khởi động. Sau khi làm mới, khởi động lại và chạy lại nghiệm thu vì dữ liệu nguồn có thể thay đổi.

## Ghi công

- Dữ liệu OSM và hình học/cự ly định tuyến dẫn xuất từ © OpenStreetMap contributors, theo [ODbL 1.0](https://www.openstreetmap.org/copyright). Phần cơ sở dữ liệu dẫn xuất OSM trong snapshot cũng được cung cấp theo ODbL 1.0.
- Tọa độ bản ghi 461659 thuộc Open Charge Map Contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Đã lọc các trường và làm tròn tọa độ. Công suất giả lập được dự án gán.
- Cao độ do Open-Meteo cung cấp, dựa trên Copernicus DEM GLO-90. © DLR e.V. 2010–2014 và © Airbus Defence and Space GmbH 2014–2018, cung cấp theo COPERNICUS Programme bởi EU/ESA. Dữ liệu được lấy mẫu và tính tổng cao độ tăng theo chặng. [Nguồn và điều khoản DEM](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM)
- Dữ liệu huấn luyện tiếng Việt có nguồn và giấy phép riêng trong [hồ sơ mô hình](model.md).
