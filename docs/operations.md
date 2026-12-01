# Vận hành tại máy

Dùng Python 3.11 trở lên. Chạy từ thư mục gốc. Tiến trình HTTP lắng nghe loopback. Cookie HttpOnly/SameSite=Strict gắn chuyến với phiên trình duyệt. SQLite chỉ lưu băm token sở hữu và trạng thái mô phỏng. Nhật ký dùng danh sách trường cho phép gồm loại hành động và mã trạng thái. Nội dung hỏi, tên người, số điện thoại, cookie và mã chuyến không được ghi vào log.

Các điểm kiểm soát gồm lọc Host và Origin, giới hạn JSON, allowlist tệp tĩnh, CSP, truy vấn tham số, kiểm tra chủ chuyến theo từng thao tác, giao dịch khóa ghi và so revision. Planner và mô hình hỏi đáp không có thông tin đăng nhập hoặc lệnh shell. Bộ giả lập có sự kiện mất API trụ sạc. Khi đó chỉ xét khả năng đi thẳng an toàn và yêu cầu duyệt, hoặc dừng nếu thiếu pin.

## Sao lưu và khôi phục

```powershell
python scripts/vault.py backup
python scripts/vault.py restore <ma-vua-in> --slot restored
python -m src.server --slot restored --port 8765
```

Dừng máy chủ cũ trước khi sử dụng lại cùng cổng. Bản sao online nằm ở .local/backups cùng manifest SHA-256. Khi khôi phục, CLI đối chiếu hash, kiểm tra cấu trúc SQLite và tạo slot mới. Slot đích phải chưa tồn tại. Giữ nguyên trình duyệt và địa chỉ cũ để tiếp tục với cookie phiên. Bản sao gồm trạng thái hành trình và băm quyền sở hữu; bảo vệ thư mục này bằng quyền của tài khoản hệ điều hành. SHA-256 phát hiện hỏng dữ liệu; bất kỳ ai kiểm soát cả DB và manifest vẫn có thể thay đổi nội dung. Bản sao cùng ổ đĩa phục vụ thử rollback, chưa bảo vệ trước mất ổ đĩa.
