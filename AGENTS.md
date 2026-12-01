# Hướng dẫn làm việc
Phạm vi ghi là checkout này. Dùng .local/ cho dữ liệu chạy, tệp tạm và cache. Dùng mô hình của phiên cho vai trò dữ liệu, bộ tối ưu và giao diện. Người tích hợp sở hữu hợp đồng API, kiểm thử xuyên lớp, Git và nghiệm thu.

Đọc docs/brief.md trước khi đổi phạm vi. Dùng .agents/skills/architect để quyết định quyền sở hữu trạng thái, tdd cho hành vi an toàn và benchmark-checklist cho số đo. Ghi từng tính năng thành một commit sau khi chạy kiểm tra liên quan. Chỉ chạy loopback cho đến khi chủ dự án duyệt triển khai.

Pstack được sao chép nguyên bản từ https://github.com/backnotprop/pstack tại a9eca6cadf8a4f78eae1e8979bee5570e3ed89fd. Toàn bộ 665 tệp trong skills và agents đã được đọc ở mức byte và đối chiếu SHA-256 với checkout nguồn. Thư mục .agents/skills phục vụ khám phá skill. Hai mô tả agent upstream nằm trong .agents/agents để tham khảo. Các vai trò thực thi trong Codex được giao trực tiếp theo hợp đồng của từng phần.
