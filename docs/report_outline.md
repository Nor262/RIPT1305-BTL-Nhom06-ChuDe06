# Dàn ý Báo cáo & Chuẩn bị Vấn đáp — Chủ đề 06

> Tài liệu này bám sát barem chấm điểm: **Lý thuyết & So sánh (20%)**, **Kiến trúc & Luồng dữ liệu (15%)**, **Demo (35%)**, **Kiểm thử & Tái lập (15%)**, **Vấn đáp (15%)**.
>
> Liên kết nhanh: [README](../README.md) | [Sơ đồ kiến trúc](diagrams.md) | [Số liệu thực nghiệm](benchmark_report.md)

---

## Mở đầu (Mục tiêu & Phạm vi)

- **Bài toán:** Minh họa và so sánh định lượng hai phương thức tích hợp giữa hai hệ thống độc lập **Academic** (gửi yêu cầu tạo khoản học phí) và **Finance** (xác nhận, lưu công nợ học phí và ghi nhận nhật ký đối chiếu):
  - **Cách (i) Đồng bộ (SYNC):** Gọi trực tiếp `HTTP POST /api/fees` (FastAPI).
  - **Cách (ii) Bất đồng bộ (ASYNC):** Giao tiếp qua Message-Oriented Middleware (RabbitMQ).
- **Phạm vi thực nghiệm:** Mô hình thử nghiệm chạy lặp lại được trên Docker + Python với dữ liệu giả lập (20 sinh viên, 5 học phần), tập trung chứng minh 3 yêu cầu cốt lõi: tính sẵn sàng khi Finance ngừng, lưu trữ bền vững (`durable` + `persistent` + `manual ack`), và xử lý lặp (*at-least-once* + *idempotency*).

---

## Chương 1. Cơ sở lý thuyết (thuộc mục Lý thuyết & So sánh — 20%)

1. **Middleware & vai trò trong tích hợp hệ thống:** Tách rời ứng dụng gửi/nhận về không gian (*location*), thời gian (*temporal coupling*) và tốc độ xử lý (*load leveling*).
2. **Tích hợp Đồng bộ (Request–Response qua REST API):** Giao tiếp HTTP trực tiếp, client bị block chờ kết quả; phụ thuộc tính sẵn sàng tức thời của hệ thống đích.
3. **Tích hợp Bất đồng bộ (Message-Oriented Middleware — RabbitMQ):**
   - *Persistence kép:* `durable=True` (giữ metadata queue/exchange) + `delivery_mode=2` (ghi nội dung message xuống đĩa) + cố định `hostname`/volume Mnesia.
   - *Publisher Confirms:* Academic chỉ coi là gửi thành công khi broker xác nhận đã nhận và lưu tin.
   - *Manual Acknowledgement (`auto_ack=False`):* Chỉ gọi `basic_ack` **sau khi** giao dịch DB (`fees` + `integration_log`) đã `COMMIT`.
   - *Prefetch (`basic_qos(prefetch_count=1)`):* Giới hạn số tin chưa ack mỗi consumer (lưu ý: bị bỏ qua theo chuẩn AMQP 0-9-1 nếu `auto_ack=True`).
   - *Dead-Letter Exchange/Queue (DLX/DLQ):* `basic_nack(requeue=False)` đẩy thông điệp lỗi sang `fee.create.dlq` thay vì làm kẹt hoặc sập consumer.
4. **Ngữ nghĩa giao tin:** Hệ thống đạt **at-least-once**, không phải **exactly-once** (vì kết hợp mạng + broker + DB không có giao dịch phân tán Two-Phase Commit — `2PC`); do đó **xử lý lặp (redelivery)** là hệ quả tất yếu và phải chống lặp ở tầng đích bằng **Idempotency** (`UNIQUE(message_id)`).

---

## Chương 2. Phân tích bài toán, Hợp đồng dữ liệu & Thiết kế kiến trúc (15%)

1. **Đặc tả hợp đồng dữ liệu (API & Message Contract):**
   - Payload JSON chuẩn gồm 5 trường bắt buộc: `message_id` (UUID), `student_id` (tối đa 20 ký tự), `course_id` (tối đa 20 ký tự), `amount` (`DECIMAL(12,2)`, `> 0`, không `NaN`/`Inf`), `created_at` (ISO-8601 UTC), kèm trường tùy chọn `scenario` (mặc định `"MANUAL"`, dùng gắn nhãn thực nghiệm).
   - Mã phản hồi REST API: `201 Created` (`SUCCESS`), `200 OK` (`DUPLICATE_SKIPPED`), `422 Unprocessable Content` (`INVALID_PAYLOAD`), `503 Service Unavailable` (lỗi DB — mã phòng vệ thiết kế, chưa kích hoạt trong bộ test tự động).
2. **Tách quyền sở hữu dữ liệu & Cô lập tối thiểu (Least Privilege):**
   - `academic_db` (`academic_user`): quản lý `students`, `courses`, `send_log` (`send_status`: `HTTP_OK`, `HTTP_ERROR`, `CONN_REFUSED`, `TIMEOUT`, `PUBLISHED_CONFIRMED`, `PUBLISH_FAILED`).
   - `finance_db` (`finance_user`): quản lý `fees` (có `UNIQUE(message_id)` và `CHECK (amount > 0)`) và `integration_log` (append-only với các trạng thái: `SUCCESS`, `REDELIVERED`, `DUPLICATE_SKIPPED`, `INVALID_PAYLOAD`, `FAILED`).
   - Truy vấn ghép bảng phục vụ báo cáo (`academic_db.send_log` + `finance_db.integration_log`) được tách ra ngoài biên hệ thống trong `tests/report.py` để giữ ranh giới độc lập giữa hai DB.
3. **Nguyên tắc giao dịch nguyên tử (Atomic Transaction) ở Finance:**
   - Ghi `fees` và `integration_log` trong **cùng 1 transaction** (`conn.commit()` duy nhất).
   - Nếu đụng `IntegrityError 1062` (trùng `message_id`), bắt buộc `rollback()` transaction 1 rồi ghi `DUPLICATE_SKIPPED` trong **transaction thứ 2 độc lập**.
4. *(Chèn các sơ đồ từ [diagrams.md](diagrams.md)).*

---

## Chương 3. Trình diễn trực tiếp (Demo — 35%) & Kiểm thử thực nghiệm (15%)

### 3.1. Kịch bản Trình diễn Trực tiếp (Live Demo Runbook — 35%)

1. **Chuẩn bị màn hình:** Terminal 1 (`uvicorn finance.api:app`), Terminal 2 (`python -m finance.consumer`), Terminal 3 (chạy lệnh Academic / script kiểm thử), trình duyệt mở RabbitMQ Management UI (`http://localhost:15672`) và Postman (`tests/postman_collection.json`).
2. **Màn 1 — Demo SYNC qua Postman:** Gửi lần lượt Request #1 (`/health`), #2 (`201 Created`), #3 (cùng `message_id` → `200 DUPLICATE_SKIPPED`), #4 (`amount: -500` → `422 INVALID_PAYLOAD`), #5 & #6 kiểm tra `fees` và `integration_log`.
3. **Màn 2 — So sánh khi Finance ngừng (T3 vs T4):** Tắt API + Consumer → gọi SYNC báo `CONN_REFUSED` → gọi `bash tests/run_t4.sh --pause`, mở Management UI chụp `Ready = 20` trên `fee.create`, nhấn Enter cho Consumer chạy lại và rút sạch hàng đợi về `0`.
4. **Màn 3 — Chống lặp & DLQ (T6/T7/T8):** Chạy `bash tests/run_t7.sh` và `bash tests/run_t8.sh` để chỉ rõ log `DUPLICATE_SKIPPED` và 3 tin lỗi nằm trong `fee.create.dlq`.

### 3.2. Bảng tiêu chí Kiểm thử T1–T9 (15%)

Trình bày số liệu thực tế từ [benchmark_report.md](benchmark_report.md) kèm tiêu chí Đạt/Không đạt:

- **T1 vs T2 (1 & 100 yêu cầu, `FINANCE_DELAY_MS=50`):** Đạt khi 100/100 bản ghi lưu đủ, `academic_ack_ms` của ASYNC nhỏ hơn rõ rệt so với SYNC (~17–20×), và chỉ rõ hiện tượng tích tụ hàng đợi ở `T2_ASYNC_100` khi 1 consumer xử lý burst 100 tin.
- **T3 vs T4 (Finance ngừng):** Đạt khi T3 ghi nhận 5/5 `CONN_REFUSED` (`fees=0`) và T4 đệm đủ `Ready=20` rồi xử lý `20/20` khi Consumer bật lại.
- **T5 (Broker restart):** Đạt khi `docker compose restart rabbitmq` vẫn giữ nguyên `5/5` tin nhờ `durable=True` + `delivery_mode=2`.
- **T6 *(Thí nghiệm có kiểm soát)* vs T7 (Crash trước ack):** T6 tạm gỡ `UNIQUE(message_id)` chỉ để chứng minh hậu quả thiếu idempotency (sinh **2 bản ghi trùng**, `SUCCESS=1`, `REDELIVERED=1`, rồi tự khôi phục `UNIQUE`); T7 bật `UNIQUE` giữ đúng **1 bản ghi** (`DUPLICATE_SKIPPED=1`).
- **T8 (Dữ liệu lỗi):** Nhánh ASYNC gửi 3 tin hỏng (JSON sai cú pháp, thiếu `amount`, `amount=-500`) bị đẩy vào `fee.create.dlq`; nhánh SYNC gửi 3 payload lỗi (thiếu trường, `amount=-500`, UUID sai) trả HTTP `422`; Consumer không sập và vẫn xử lý tin hợp lệ tiếp theo.
- **T9 (`AUTO_ACK=1` vs `AUTO_ACK=0`, lô 5 tin, `CRASH_DURING_PROCESS=1`):** `AUTO_ACK=1` (`delay=400 ms`) mất cả `5/5` tin do `prefetch_count=1` bị bỏ qua; `AUTO_ACK=0` (`delay=200 ms`) bảo toàn đủ `5/5` (`REDELIVERED=1`, `SUCCESS=4`).

---

## Chương 4. Đánh đổi giải pháp & Khuyến nghị (thuộc mục Lý thuyết & So sánh — 20%)

### 4.1. Bảng đánh đổi

| Tiêu chí | Cách (i) Đồng bộ — REST API | Cách (ii) Bất đồng bộ — RabbitMQ |
| :--- | :--- | :--- |
| **Độ trễ phía người gọi (`academic_ack_ms`)** | Cao — chờ Finance xử lý & commit DB xong | Rất thấp — chỉ chờ broker confirm (~5–15 ms) |
| **Độ trễ đầu-cuối (`end_to_end_ms`)** | Tương đương thời gian xử lý trực tiếp | Đơn lẻ (không nghẽn): thêm ~27 ms overhead; tải burst (1 consumer): tích tụ hàng đợi (giảm bằng *Competing Consumers*) |
| **Tính sẵn sàng khi Finance ngừng** | Thấp — lỗi ngay lập tức (`CONN_REFUSED`), phụ thuộc trực tiếp | Cao — tin nằm bền vững trong queue, tự xử lý khi Finance hồi phục |
| **Phản hồi lỗi dữ liệu (Validation feedback)** | Tức thì — người gọi nhận HTTP `422` ngay trong request | Trì hoãn — broker xác nhận nhận tin; lỗi nghiệp vụ/schema được Consumer đẩy sang DLQ để xử lý sau |
| **Tính nhất quán dữ liệu** | Nhất quán tức thời (*Strong consistency*) | Nhất quán cuối cùng (*Eventual consistency*) |
| **Xử lý trùng lặp** | Ít xảy ra trừ khi client retry timeout; vẫn nên idempotent | Bắt buộc có Idempotency (`UNIQUE(message_id)`) do *at-least-once* |
| **Độ phức tạp vận hành** | Thấp — chỉ cần HTTP server/client | Cao hơn — thêm RabbitMQ, DLQ, giám sát hàng đợi, xử lý duplicate |

### 4.2. Khuyến nghị lựa chọn kiến trúc

- Chọn **SYNC (REST API)** khi người dùng cần kết quả ngay tại màn hình (tra cứu công nợ, thanh toán trực tuyến) và dữ liệu cần phản hồi lỗi tức thì.
- Chọn **ASYNC (RabbitMQ)** cho luồng **Academic ghi nhận đăng ký học phần → Finance lập nghĩa vụ học phí** vì đây là xử lý hậu trường theo sự kiện, ưu tiên tính sẵn sàng cao khi bảo trì hoặc tải cao điểm vào mùa đăng ký tín chỉ.

---

## Phụ lục. Thuật ngữ chính & Câu hỏi Vấn đáp (Vấn đáp — 15%)

### Thuật ngữ kỹ thuật sử dụng trong đồ án

- **Pika:** Thư viện Python AMQP 0-9-1 client dùng để giao tiếp với RabbitMQ.
- **DLX / DLQ (Dead-Letter Exchange / Queue):** Exchange và hàng đợi chuyên chứa các thông điệp bị từ chối (`basic_nack(requeue=False)`) để kiểm tra/xử lý sau.
- **`mandatory=True`:** Cờ publish buộc RabbitMQ trả tin về cho publisher nếu không định tuyến được vào bất kỳ hàng đợi nào.
- **`os._exit(1)`:** Thoát tiến trình ngay lập tức ở mức hệ điều hành, bỏ qua cleanup/đóng kết nối lịch sự, dùng để mô phỏng sự cố crash đột ngột.
- **Mnesia:** Hệ quản trị cơ sở dữ liệu phân tán nội bộ của Erlang/RabbitMQ dùng lưu metadata queue/exchange.
- **2PC (Two-Phase Commit):** Giao thức giao dịch phân tán hai pha, không dùng ở đây vì khóa tài nguyên và giảm tính sẵn sàng.
- **Competing Consumers:** Mô hình chạy nhiều Consumer cùng đọc chung một hàng đợi để tăng thông lượng và giảm thời gian chờ.
- **Transactional Outbox:** Mẫu thiết kế ghi sự kiện vào bảng `outbox` trong cùng transaction với dữ liệu nghiệp vụ, sau đó worker riêng đẩy lên RabbitMQ để tránh lỗi Dual-Write.

### Câu hỏi Vấn đáp hay gặp & Gợi ý trả lời

1. **Tại sao bật `durable=True` mà vẫn cần `delivery_mode=2`?**
   - `durable=True` chỉ giữ lại *metadata hàng đợi* khi broker khởi động lại; thiếu `delivery_mode=2`, nội dung *tin nhắn bên trong* vẫn nằm trên RAM và bị xóa sạch khi restart (kiểm chứng ở T5).
2. **Tại sao gọi RabbitMQ là *at-least-once* chứ không phải *exactly-once*?**
   - Vì Consumer có thể commit DB rồi sập trước `basic_ack` (T6). Broker giao lại tin (`redelivered=true`), tạo giao tin "ít nhất một lần". Để đạt hiệu ứng xử lý đúng một lần phải cài đặt **Idempotent Consumer** (`UNIQUE(message_id)` ở T7).
3. **Vì sao trong T9 khi bật `AUTO_ACK=1` lại mất nhiều tin (5/5) chứ không chỉ 1 tin?**
   - Theo AMQP 0-9-1, `basic_qos(prefetch_count=1)` chỉ kiểm soát các tin *chưa được ack*. Khi `auto_ack=True`, broker đánh dấu đã ack ngay lúc đẩy xuống TCP nên bỏ qua `prefetch`, đẩy cả lô 5 tin vào bộ đệm client; khi client sập lúc xử lý tin #1, toàn bộ các tin trong bộ đệm cũng mất vĩnh viễn.
4. **Nếu RabbitMQ sập đúng lúc Academic gửi tin, có phải chỉ dời Single Point of Failure từ Finance sang RabbitMQ?**
   - Đúng nếu chỉ có 1 node RabbitMQ. Trong production cần 2 lớp bảo vệ: (1) **RabbitMQ Cluster + Quorum Queues** để chịu lỗi node broker, và (2) **Transactional Outbox Pattern** tại `academic_db`.
5. **`UNIQUE(message_id)` có chặn được thu trùng học phí nếu Academic sinh 2 `message_id` khác nhau cho cùng một môn học không?**
   - Không. `UNIQUE(message_id)` chỉ giải quyết **Transport-level Idempotency**. Để chống trùng nghiệp vụ (**Business-level Idempotency**) cần thêm khóa nghiệp vụ `UNIQUE(student_id, course_id, semester_id)` hoặc sinh UUIDv5 tất định từ bộ khóa đó.
6. **Nếu gặp lỗi `406 PRECONDITION_FAILED` khi khai báo queue thì xử lý thế nào?**
   - Do queue `fee.create` đã tồn tại trước đó với tham số khác (thiếu `x-dead-letter-exchange`). Chạy `.venv/bin/python tests/db_helper.py --delete-queues` hoặc `docker compose down -v && docker compose up -d`.
7. **Tại sao T5 dùng `docker compose restart` — nếu mất điện đột ngột (`SIGKILL`) tin có còn không?**
   - `docker compose restart` là tắt êm ái (`SIGTERM`). Trong thực tế, `Publisher Confirms` kết hợp `delivery_mode=2` trên durable queue chỉ trả `Basic.Ack` cho Academic sau khi broker đã flush tin xuống đĩa, nên tin vẫn được bảo toàn ngay cả khi gặp `SIGKILL`.

---

## Tài liệu tham khảo

- RabbitMQ Documentation — *Reliability Guide (Publisher Confirms, Consumer Acknowledgements & Persistence)*: https://www.rabbitmq.com/docs/reliability
- RabbitMQ Documentation — *Dead Letter Exchanges*: https://www.rabbitmq.com/docs/dlx
- Gregor Hohpe & Bobby Woolf — *Enterprise Integration Patterns* (Idempotent Receiver, Dead Letter Channel, Guaranteed Delivery).
