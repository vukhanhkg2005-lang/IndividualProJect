# Kiến trúc và workflow

Hai thiết kế đã xét là cho mô hình gọi công cụ rồi tự quyết định tuyến, hoặc để planner số học sở hữu quyết định tuyến và giới hạn mô hình ở việc hiểu câu hỏi. PoC dùng thiết kế thứ hai để có thể kiểm tra từng chặng và tái hiện mọi quyết định trên máy cá nhân.

```mermaid
flowchart LR
    Driver[Tài xế] --> UI[Giao diện local]
    UI --> API[HTTP loopback]
    API --> DB[(SQLite theo phiên)]
    API --> Planner[Planner đa ràng buộc]
    Planner --> Geo[Snapshot hành lang]
    Planner --> Sim[Trạng thái trụ giả lập]
    API --> Intent[Mô hình ý định tiếng Việt]
    Intent --> Reply[Mẫu câu có giới hạn]
```

| Vai trò | Được đọc | Được ghi |
| --- | --- | --- |
| Planner | Snapshot, thời tiết, trạng thái trạm, telemetry giả lập | Kết quả tính trong bộ nhớ |
| Trợ lý câu hỏi | Trọng số local và hành trình thuộc phiên gửi câu hỏi | Một câu trả lời theo mẫu |
| Tài xế | Chuyến thuộc cookie phiên | Tạo chuyến, phát sự kiện và duyệt đề xuất của chính mình |
| Người vận hành tại máy | Kho dữ liệu ứng dụng | Backup và restore qua CLI |

Mỗi sự kiện tạo một giao dịch. Khi điều kiện thay đổi, hệ thống hủy lựa chọn giữ lịch cũ nếu đang thử thời gian sạc và tính phương án theo điều kiện mới. Từ chối phương án sau sự cố đưa chuyến về trạng thái dừng. Yêu cầu mang revision cũ trả HTTP 409. Tại mỗi mốc mô phỏng, tài xế có thể tiến một chặng đã duyệt. Trạng thái được phục hồi từ SQLite khi tải lại.

`POST /api/trips/{id}/charge-preview` tính thử thời gian sạc mà không ghi chuyến. `POST /api/trips/{id}/charge` tính lại toàn bộ hành trình trong giao dịch SQLite, lưu kế hoạch đã duyệt vào `previous_plan` và mở phương án mới để tài xế chọn. Hai API đòi cookie sở hữu chuyến, revision hiện hành, ID của trạm chưa phải lần sạc cuối và số phút nguyên từ 5 đến 120. Planner giữ các lần chỉnh đã được duyệt còn ở phía trước, tự chọn trạm trung gian nếu cần, và chặn phương án dưới 10% pin. Ước tính quãng đường trong thẻ chỉnh sạc dùng suất tiêu hao trung bình của đoạn còn lại. Kiểm tra an toàn dùng năng lượng của từng chặng.

API trả lời câu hỏi kiểm tra phiên trước khi chọn ý định. Bộ phân loại cục bộ xử lý câu rõ nghĩa. Module OpenRouter tùy chọn chỉ gửi các tín hiệu cố định đến NVIDIA miễn phí. Máy chủ ghép câu trả lời từ kế hoạch của chuyến và áp dụng giới hạn nội dung trước khi xuất. [Quy tắc và phạm vi chatbot](model.md)

Tạo tác pstack và project tham khảo chỉ phục vụ phát triển. Máy chủ chỉ phục vụ tập tệp giao diện cho phép, không công khai checkout hoặc dữ liệu phiên.

## Nâng cấp production-grade · Phase 1

Mốc audit là commit `64285bf`. Đã đọc các phần triển khai, vận hành và kiểm thử trong `src/`, `eval/`, `models/`, `scripts/`, `tests/`, `docs/`, `web/` và `AGENTS.md`. Luồng hiện tại đi từ giao diện qua HTTP loopback đến `Trips`, planner số học và SQLite. Trình duyệt nhớ ID chuyến trong `sessionStorage`. Nút chế độ lái xe đổi CSS tại trình duyệt. Chat dùng nhãn cục bộ hoặc OpenRouter rồi dựng câu bằng dữ liệu chuyến. Kiểm toán cũ kiểm 320 tình huống một hành lang, còn phép đo HTTP cũ chỉ chạy lần lượt sự cố trạm đầy.

| Lệnh kiểm tra ở mốc PoC | Kết quả |
| --- | --- |
| `python -B -m unittest discover -s tests -q` | 45/45 |
| `python -B -m pytest -q -p no:cacheprovider` | 45/45 |
| `python -B -c "from eval.benchmark import run; print(run())"` | 216/216 ca khả thi hoàn thành và 104/104 ca bất khả thi bị chặn. 0 vi phạm dự phòng theo mô hình. |
| `python -B -c "from eval.http_latency import run; print(run())"` | 35/35 HTTP event xác thực nội dung thành công sau 3 lần làm nóng. P95 là 32,23 ms trong một lần đo loopback, gồm ghi SQLite. |

Máy audit dùng Windows, Python 3.14.8, Ryzen 5 5600H 6 nhân/12 luồng, RAM 13,9 GiB và RTX 3050 Laptop 4 GiB. PyTorch 2.15.0+cpu báo CUDA không khả dụng. Snapshot đường, trạm và sự cố vẫn mang phạm vi mô phỏng đã công bố trong [hồ sơ dữ liệu](DATA.md).

### Quyền sở hữu trạng thái

Hai phương án được xét. Dùng checkpoint làm kho chuyến duy nhất sẽ đưa quyền sở hữu, truy vấn phiên và so revision vào lớp lưu trữ của graph. Giữ bảng chuyến hiện hữu làm nguồn có thẩm quyền cho quyền sở hữu và kết quả đã commit sẽ giữ được giao dịch SQLite, API, bản sao lưu và các phiên PoC. Hai thiết kế độc lập cùng chọn phương án thứ hai. Checkpointer SQLite quản lý trạng thái thực thi, còn bảng chuyến quản lý sự kiện đã nhận và kế hoạch được phép dùng.

| Thành phần | Trạng thái và quyền |
| --- | --- |
| `TripStore` | Xác thực cookie, kiểm tra chủ chuyến và revision, quản lý trạng thái đã commit. Ghi quyết định một lần theo khóa chuyến và revision của đề xuất. |
| `AgentState(TypedDict)` | `vehicle_profile`, `soc_current`, `route_segments`, `weather`, `active_incident`, `proposed_plan`, `user_approval_status`, `driving_mode`, `conversation_history`. Thêm hành động đang chạy, số lần thử và lý do bị từ chối. Dùng ID mốc và số liệu chặng thay cho sao chép hình học bản đồ. |
| `AgentRuntime` | Nhận snapshot, danh mục xe, planner và bộ suy luận cục bộ. Câu hỏi nguyên văn chỉ nằm trong ngữ cảnh chạy của request. Checkpoint giữ tối đa sáu lượt đã rút gọn thành nhãn, trường dữ liệu hợp lệ và thông tin trả lời đã kiểm tra. |
| SQLite checkpointer | Lưu điểm dừng và tiếp tục theo `thread_id` do máy chủ cấp, gắn với revision và fingerprint của phương án. Khôi phục được sau restart. Dùng `MemorySaver` cho test cô lập. |

`intent_router_node` thực hiện guardrail cục bộ và phân loại/trích xuất theo schema. `telemetry_and_planner_node` chuẩn hóa xe, pin và đoạn tuyến rồi gọi planner hiện hữu. `incident_replan_node` dùng trạng thái trạm và pin đã xác thực. `safety_validator_node` kiểm lại tính liên tục, năng lượng theo từng đoạn, công suất/thời gian sạc và trạm có thể dùng. Phương án vi phạm sẽ quay lại lập kế hoạch với lý do cụ thể và loại lựa chọn gây vi phạm. Tổng cộng tối đa ba lần tính cho một hành động. Khi không còn ứng viên khả thi, trả trạng thái dừng an toàn.

`human_approval_interrupt` ghi checkpoint qua `interrupt()`. Cùng revision và chủ chuyến mới được gửi `Command(resume=...)`. Lần chỉnh sạc tự nguyện giữ lựa chọn quay về kế hoạch trước đó. Sự cố thay đổi tình trạng pin hoặc trạm sẽ tạo revision mới và vô hiệu hóa lựa chọn cũ. `response_synthesizer_node` chỉ dùng dữ kiện đã xác minh. Chế độ lái xe giữ giới hạn 24 từ phân tách bằng khoảng trắng và giữ lại thông tin hành động an toàn.

Các node trước và sau điểm dừng tạo kết quả thuần dữ liệu. HTTP ghi một quyết định được xác thực vào SQLite trước khi tiếp tục graph, sau đó chỉ commit kết quả khớp revision và fingerprint. Nếu tiến trình dừng giữa hai lần ghi, lần khởi động sau tiếp tục checkpoint hoặc dùng lại kết quả đã ghi của đúng quyết định. Nếu đã có sự cố mới, kết quả cũ hết hiệu lực. Chuyến cũ hoặc chuyến khôi phục thiếu checkpoint sẽ được tạo lại điểm dừng từ đề xuất đã lưu và đã kiểm tra. Đổi tab, reload hoặc khởi động lại vẫn dùng cùng quyền sở hữu. Cookie của chủ chuyến khác tiếp tục nhận 404. [LangGraph Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) · [LangGraph Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)

Trace JSON dùng danh sách trường cố định gồm loại hành động, luồng node, độ trễ node, số vòng tính, lý do dừng và nguồn nhận dạng. Nhật ký và giao diện debug chỉ hiển thị thông tin kỹ thuật đã lọc. Không lưu câu hỏi nguyên văn, cookie, khóa, ID chuyến hoặc tọa độ người dùng vào trace.

### Dữ liệu và suy luận LoRA

- Tạo tập kiểm tra trước khi tạo tập train. Mỗi dòng có ID, nhóm diễn đạt, nhiệm vụ, văn bản tiếng Việt, đầu ra kỳ vọng và nguồn gốc. Chia theo nhóm diễn đạt và lượt hội thoại, loại bản trùng sau chuẩn hóa, kiểm tra biến thể gần trùng. Bao phủ sáu mẫu xe, bốn tuyến, câu nói tắt, phần trăm thập phân, địa danh trùng, sự cố, chưa có chuyến, ngoài phạm vi và câu lẫn chỉ dẫn giả.
- Trích xuất theo JSON schema đóng gồm `intent`, `vehicle_id`, `soc`, `incident` và `place_id`. Trường thiếu dùng `null`, pin nằm trong 0–100 và ID đối chiếu danh mục. Task sinh câu nhận gói dữ kiện từ planner gồm trạng thái duyệt, mức pin, lý do đổi trạm và giới hạn độ dài. Dữ kiện quyết định vẫn do planner kiểm tra. Hệ thống chỉ hiển thị câu sinh nếu các dữ kiện và điều kiện an toàn đối chiếu được. Nếu chưa đủ căn cứ, dùng bộ dựng câu hiện hữu.
- Dùng base SLM cố định và PEFT. Quy trình dự kiến dùng Qwen2.5-1.5B-Instruct, QLoRA cho T4/L4, loss trên phần đáp án, checkpoint theo validation loss và xuất adapter bằng safetensors. Khóa revision model, seed, dependency, fingerprint dữ liệu, tham số LoRA và log loss. Xác nhận riêng khả năng dùng GPU local trước khi chạy dài. Tập huấn luyện chứa ít nhất 1.000 mẫu trên cả ba tệp, có kiểm kê phân bố. [Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) · [Hướng dẫn PEFT của Hugging Face](https://huggingface.co/docs/trl/main/peft_integration)
- Khi adapter hợp lệ có sẵn và bộ nhớ đáp ứng, ưu tiên inference local. Khi quá tải hoặc không nạp được, dùng bộ phân loại PoC và tùy chọn OpenRouter vốn chỉ nhận tín hiệu cố định. Câu trả lời cần giữ nguyên vùng quyền sở hữu và quy trình duyệt.

### Quality gate và điểm đo

Phase 2 đóng băng tập kiểm tra và chạy baseline trước khi viết graph và train. Cả ba biến thể chạy cùng mẫu test theo cùng thứ tự. Base và adapter dùng cùng revision, prompt, giới hạn đầu ra và giải mã. Đo mẫu đã sinh trước mọi lớp sửa JSON. Mẫu sai schema tính là sai cho intent và slot. Báo cáo cả các mẫu không thể chấm. Kết quả thiếu adapter, fingerprint hoặc bằng chứng chạy sẽ làm gate thất bại.

| Nhóm kiểm tra | Ngưỡng |
| --- | --- |
| LoRA trên test giữ riêng | Macro-F1 ≥ 0,94. JSON đúng schema ≥ 99%. Exact match toàn bộ slot ≥ 92%. Tăng ≥ 15 điểm phần trăm so với base ở F1 hoặc schema. Công bố chênh lệch với cả baseline PoC. |
| LangGraph, ít nhất 50 kịch bản | Hoàn thành ≥ 96%. Vi phạm an toàn = 0%. Giữ nhất quán khi duyệt, từ chối hoặc tải lại = 100%. Tuân thủ độ ngắn trong chế độ lái xe ≥ 98%. |
| Độ trễ và đồng thời | P95 lập và đổi kế hoạch qua HTTP ≤ 300 ms, loại trừ LLM. P95 HTTP hỏi đáp với LoRA local ≤ 1.500 ms, ghi phần cứng và backend. Đợt 50 request đồng thời và chuỗi sự cố 100% pass. |

Bộ kịch bản giữ tám thao tác trong README và thêm kiểm tra nhiều hành động qua HTTP, mở lại kho trạng thái, tranh chấp quyết định, vòng sửa và dừng. Kiểm toán dự phòng độc lập với cờ `safe`. Bộ đo HTTP đọc hết JSON, xác nhận kết quả từng mẫu và ghi số lỗi bên cạnh P95. Cần ghi rõ mẫu đo làm nóng, mức đồng thời, cấu hình phần cứng, lỗi và đường suy luận thực tế. Baseline Phase 1 ở trên không thay cho số đo chung trong Phase 2.
