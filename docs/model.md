# Mô hình hiểu câu hỏi tiếng Việt

Bộ phân loại softmax từ đơn/cặp từ băm chạy CPU bằng thư viện chuẩn tại runtime. Giai đoạn đầu học 400 câu tiếng Việt thuộc MASSIVE (Amazon Science), sau đó tiếp tục tối ưu **cùng bộ trọng số** trên 68 câu nghiệp vụ từ sáu tệp Markdown. Hạt giống, thứ tự đầu vào và fingerprint của parquet cố định. Đây là fine-tune mô hình phân loại cỡ nhỏ. Dự án chưa huấn luyện LLM sinh văn bản.

Phần đọc parquet lúc huấn luyện cần pyarrow. Chạy `python scripts/train_intent.py` từ thư mục gốc. Công cụ lấy riêng các cột ý định và câu đã công bố. Tệp nguồn được cache dưới .local/ml; trọng số băm và kết quả nằm ở models và eval. Tập test gồm 22 câu do nhóm phát triển PoC soạn, giữ ngoài tập huấn luyện và đánh giá cả ngưỡng từ chối 0,49. Lần chạy này nhận đúng 22/22 câu mẫu; con số chỉ đo trên tập nhỏ nội bộ. Người dùng thật có thể dùng từ khác.

MASSIVE của Amazon.com, Inc. hoặc các đơn vị liên kết, giấy phép CC BY 4.0. Dữ liệu được lọc theo tiếng Việt và ánh xạ các intent sang nhãn vận hành của dự án. [Dataset card](https://huggingface.co/datasets/AmazonScience/massive) · [Giấy phép](https://creativecommons.org/licenses/by/4.0/)

Bản chạy chỉ trả lời theo mẫu từ kế hoạch trong phiên. Câu về thời gian sạc nêu riêng thời gian chờ trụ, cắm sạc và tổng dừng; câu về việc làm trong lúc sạc chỉ gợi ý địa điểm đã được planner kiểm tra đủ thời gian đi và về. Vì chưa có giờ đến trạm thực tế, câu “mấy giờ xong?” chỉ được trả bằng số phút tương đối, không bịa giờ đồng hồ. Câu ngoài phạm vi và câu về chính trị/lãnh thổ có đường trả lời giới hạn. Trợ lý không được quyền sửa hành trình, truy cập mạng hoặc lưu nguyên văn câu hỏi.
