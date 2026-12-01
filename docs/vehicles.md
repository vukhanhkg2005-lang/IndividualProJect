# Chọn mẫu xe và ước tính tầm đi

Gara dùng ba ảnh xe thật từ VinFast với nền trong suốt. Ảnh được cắt sát xe, nén WebP và đặt trên cùng một nền tối có vệt sáng khi chọn xe. Ảnh VF 5, VF 6, VF 8 được lưu trong dự án để chạy local. Mỗi ảnh có liên kết tới ảnh gốc ngay dưới gara. [VF 5 Plus](https://shop.vinfastauto.com/on/demandware.static/-/Sites-app_vinfast_vn-Library/default/dw6ced7913/images/PDP/VF5/vf5-15.png) · [VF 6](https://shop.vinfastauto.com/on/demandware.static/-/Sites-app_vinfast_vn-Library/default/dwf17afb72/images/VF6/JB12V/CE1W.webp) · [VF 8](https://static-cms-prod.vinfastauto.com/img-car_1657263174_1658395669.png)

Hồ sơ xe do máy chủ quản lý, áp dụng cho cả kế hoạch ban đầu và mỗi lần đổi trạm. Trình duyệt chỉ gửi mã xe. API cũ không truyền lựa chọn tiếp tục dùng cấu hình tham chiếu 55 kWh.

| Phiên bản dùng trong PoC | Pin khả dụng | Thời gian sạc nhanh 10–70% theo hãng | Công suất trung bình vào pin suy ra |
| --- | ---: | ---: | ---: |
| [VF 5 Plus](https://vinfastauto.com/vn_vi/dat-coc-xe-dien-vf5) | 37,23 kWh | 33 phút | 40,6 kW |
| [VF 6 Eco](https://shop.vinfastauto.com/on/demandware.static/-/Sites-app_vinfast_vn-Library/default/dwb2a4c157/Document/VF6_Brochure_T072025.pdf) | 59,6 kWh | 25 phút | 85,8 kW |
| [VF 8 Eco](https://vinfastauto.com/vn_vi/dat-coc-xe-vf8) | 87,7 kWh | 31 phút | 101,8 kW |

Cột cuối bằng 60% dung lượng pin chia thời gian công bố. Planner lấy giới hạn thấp hơn giữa giá trị này và 90% công suất trụ mô phỏng, thêm 4 phút thao tác, giảm tốc độ sạc trên 80%. Công suất động cơ có đơn vị kW nhưng không dùng để suy ra tầm đi.

## So sánh tiêu hao qua chu trình thử

| Xe, thị trường Canada, năm mẫu 2024 | Đô thị (kWh/100 km) | Cao tốc (kWh/100 km) | Chênh lệch |
| --- | ---: | ---: | ---: |
| VinFast VF 8 Eco | 26,4 | 29,5 | +11,7% |
| VinFast VF 9 Eco | 26,6 | 29,5 | +10,9% |
| Hyundai IONIQ 5 Long Range | 15,5 | 21,7 | +40,0% |

Các số trên là kết quả chu trình thử chuẩn hóa của mẫu xe tại Canada. Ở tốc độ cao, lực cản không khí tăng. Nhiệt độ, tốc độ, tải trọng và điều hòa có thể thay đổi kết quả của từng chuyến. [Natural Resources Canada, 2024 Fuel Consumption Guide, bảng BEV](https://natural-resources.canada.ca/sites/nrcan/files/oee/pdf/2024%20Fuel%20Consumption%20Guide.pdf)

## Các tham số mô phỏng

VF 8 dùng 90% của hai mức Canada để xấp xỉ năng lượng lấy từ pin (23,76 và 26,55 kWh/100 km). Hệ số 90% là giả định về tổn thất sạc. Với VF 5 và VF 6, mức nền được đặt lần lượt là 15 và 17 kWh/100 km; trên đoạn cao tốc tăng 15%. Hai hệ số này chưa được hiệu chuẩn bằng thử nghiệm riêng cho xe tại Việt Nam.

Mỗi đoạn đường có số km cao tốc trích từ chỉ dẫn OSRM theo từng chiều. Tiêu hao của đoạn là tổng phần cao tốc và đường thường theo hồ sơ xe, cộng ảnh hưởng mưa, ùn tắc, độ cao tăng và biên 8%. Khối lượng xe có tải trong mô phỏng là 1.500, 1.800 và 2.300 kg tương ứng. Pin còn lại đến từng điểm được làm tròn bảo thủ. Nếu điều kiện sạc và ngưỡng dự phòng không cho phép tới đích thì chuyến bị chặn.

Tầm đi hiển thị lấy phần pin trên 10% chia cho tiêu hao trung bình của tuyến. Đây là quãng đường quy đổi nếu tiếp tục ở điều kiện tương tự. Con số có thể dài hơn quãng đường đến đích. Khi quyết định có cần sạc, planner kiểm tra riêng từng chặng và từng điểm dừng.

## Bản đồ local

12 mốc chọn điểm đi/đến gồm 8 mốc ở miền Nam và 4 mốc miền Trung. Mỗi khu vực có dữ liệu đường cho hai chiều; UI chỉ cho ghép các mốc trong cùng khu vực. Có 989 địa điểm OSM có tên trong bán kính 2,25 km quanh 8 vị trí sạc được khảo sát, gồm 928 điểm ăn uống/mua thực phẩm, 38 điểm vui chơi và 23 điểm nghỉ. Tại hai trạm chưa có tiện ích phù hợp, giao diện hiện trạng thái thiếu dữ liệu.

Leaflet 1.9.4 đi kèm mã nguồn và giấy phép BSD. Bản nền offline dùng đường chi tiết OSM ở khu vực trạm và 373 đối tượng bản đồ khu vực từ Natural Earth. Công cụ tạo bản nền là `scripts/fetch_overview.py` (Shapely và pyshp chỉ cần lúc chuẩn bị dữ liệu). Lớp ảnh OSM trực tuyến được tải khi người dùng bấm bật. [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) · [Chính sách bản đồ OSM](https://operations.osmfoundation.org/policies/tiles/)
