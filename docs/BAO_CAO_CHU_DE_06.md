# PHÂN CÔNG CÔNG VIỆC TRONG NHÓM

| STT | Họ và tên | MSV | Vai trò | Nội dung công việc đảm nhận |
| --- | --- | --- | --- | --- |
| 1 | Trần Nhật Phúc | B24DCCC229 | Trưởng nhóm | Thiết kế kiến trúc tổng thể; cấu hình Docker Compose (RabbitMQ 3.13, MySQL 8.0), thiết kế CSDL tách biệt `academic_db`/`finance_db` theo phân quyền tối thiểu (*least privilege*), chuẩn hóa naive UTC `DATETIME(6)` và ràng buộc `CHECK`/`UNIQUE`; cấu hình RabbitMQ bền vững (`durable`, `delivery_mode=2`, Publisher Confirms, Manual Ack, `prefetch_count=1`, DLX/DLQ); xây dựng toàn bộ phân hệ Finance (`api.py`, `consumer.py`, `db.py`) với giao dịch nguyên tử 1 commit và xử lý mã lỗi `1062`; xây dựng khung kiểm thử (`_common.sh`, `db_helper.py`, `run_all.sh`) cùng các kịch bản trọng tâm T6, T7, T9; lập trình tổng hợp số liệu (`report.py`), biểu đồ benchmark, kiểm duyệt tích hợp và biên soạn báo cáo, kịch bản demo/Q&A. |
| 2 | Nguyễn Chí Tâm | B24DCCC241 | Thành viên | Cài đặt nhánh tích hợp đồng bộ REST phía Academic (`client_sync.py`, ghi nhật ký `send_log` cho chế độ SYNC); xây dựng kịch bản kiểm thử đồng bộ T1, T3; thiết lập bộ sưu tập kiểm thử REST API (`postman_collection.json`); chụp ảnh minh chứng REST API (`curl`/Swagger, T1, T3) và hoàn thiện tài liệu hướng dẫn cài đặt (`README.md`, `report_outline.md`). |
| 3 | Lê Duy Mạnh | B24DCCC191 | Thành viên | Xây dựng dữ liệu khởi tạo (`sql/seed.sql`); cài đặt nhánh bất đồng bộ phía Academic (`publisher.py`, hỗ trợ batch `send_log`); xây dựng kịch bản kiểm thử bất đồng bộ T2, T4, T5, T8; vẽ và xuất 6 sơ đồ luồng Mermaid (`diagrams.md`, `01`–`06`); chụp ảnh minh chứng giao diện RabbitMQ Management UI (`Ready=20`, `DLQ=3`) và terminal thực nghiệm T2, T4, T5, T8. |

---


# CHƯƠNG 1. TỔNG QUAN BÀI TOÁN VÀ CƠ SỞ LÝ THUYẾT

## 1.1. Bối cảnh nghiệp vụ và mục tiêu chứng minh
Trong kiến trúc hệ thống thông tin đại học, phân hệ Đào tạo (`Academic`) chịu trách nhiệm quản lý đăng ký tín chỉ, còn phân hệ Tài chính (`Finance`) chịu trách nhiệm ghi nhận và quản lý công nợ học phí. Khi sinh viên xác nhận đăng ký môn học, `Academic` cần gửi yêu cầu tạo khoản học phí sang `Finance` với bộ thông tin định danh gồm `message_id` (UUID), `student_id`, `course_id`, `amount` và `created_at`.
Trong bài tập lớn này, nhóm em hiện thực cùng một nghiệp vụ tạo khoản học phí theo hai mô hình tích hợp: **Cách (i) Đồng bộ** sử dụng REST API (`HTTP POST /api/fees` trên FastAPI) và **Cách (ii) Bất đồng bộ** sử dụng Message Broker (`RabbitMQ`, hàng đợi `fee.create` theo chuẩn AMQP 0-9-1 — *Advanced Message Queuing Protocol*). Cả hai phương án cùng chia sẻ một cơ sở dữ liệu đích `finance_db` (MySQL 8.0) và cùng ghi nhận các mốc thời gian gửi, tiếp nhận, xử lý để đối chiếu định lượng.
Hệ thống thực nghiệm được thiết kế nhằm chứng minh ba luận điểm cốt lõi trong tích hợp hệ thống:
- **Tính sẵn sàng (Availability) khi dịch vụ đích gián đoạn:** Cách đồng bộ lỗi ngay lập tức khi `Finance API` tắt, trong khi cách bất đồng bộ vẫn tiếp nhận yêu cầu vào hàng đợi bền vững và tự động xử lý bù khi `Finance Consumer` hoạt động trở lại.
- **Độ bền vững thông điệp (Durability):** Nhờ kết hợp `durable=True`, `delivery_mode=2` (*persistent*), Publisher Confirms và Manual Ack (`auto_ack=False`), thông điệp không bị thất thoát ngay cả khi Broker khởi động lại hoặc Consumer gặp sự cố.
- **Hệ quả xử lý lặp và cơ chế chống lặp (Idempotency):** Mô hình phân phối *at-least-once* có thể giao lại thông điệp đã xử lý khi Consumer sập trước bước `basic_ack`, do đó khóa `UNIQUE(message_id)` tại tầng dữ liệu là bắt buộc để tránh ghi trùng khoản học phí.

## 1.2. Cơ sở lý thuyết về tích hợp đồng bộ và bất đồng bộ
Tích hợp **đồng bộ (Synchronous Integration)** qua giao thức HTTP/REST tạo ra sự ghép nối chặt theo thời gian (*temporal coupling*): bên gửi (`Academic`) phải mở kết nối trực tiếp tới bên nhận (`Finance`) và bị chặn (*block*) cho đến khi bên nhận hoàn tất xử lý nghiệp vụ, ghi xuống đĩa và trả về mã trạng thái HTTP. Mô hình này đơn giản về mặt triển khai và cung cấp phản hồi lỗi tức thì (ví dụ HTTP `422` khi dữ liệu không hợp lệ), nhưng phụ thuộc hoàn toàn vào trạng thái hoạt động trực tuyến của bên nhận.
Ngược lại, tích hợp **bất đồng bộ (Asynchronous Integration)** thông qua Middleware hàng đợi thông điệp (`RabbitMQ`) tách rời tiến trình gửi và tiến trình xử lý. `Academic` chỉ cần đẩy thông điệp tới Broker và nhận xác nhận đã lưu hàng đợi (Publisher Confirms), nhờ đó độ trễ phản hồi phía người gọi rất thấp và ổn định. Tuy nhiên, hệ thống phải chấp nhận tính nhất quán cuối cùng (*eventual consistency*), chi phí vận hành thêm thành phần Broker và nhu cầu xử lý các thông điệp lỗi gián tiếp thông qua DLQ (*Dead-Letter Queue*).

## 1.3. Mô hình giao nhận At-least-once và tính bất biến Idempotency
Trong các hệ thống hàng đợi phân tán như RabbitMQ, việc bảo đảm giao nhận chính xác một lần (*exactly-once delivery*) trên toàn tuyến mạng là bất khả thi khi xét tới lỗi tiến trình sau ghi đĩa nhưng trước xác nhận mạng. Thay vào đó, cấu hình bền vững tiêu chuẩn áp dụng mô hình **at-least-once delivery**: mỗi thông điệp được bảo đảm giao *ít nhất một lần*. Nếu `Finance Consumer` đã commit bản ghi vào MySQL nhưng bị ngắt trước khi gửi khung `basic_ack` về RabbitMQ, Broker sẽ đánh dấu cờ `redelivered=True` và giao lại thông điệp đó cho Consumer mới.
Để chuyển hóa *at-least-once delivery* thành hiệu ứng nghiệp vụ tương đương *exactly-once processing*, thao tác ghi dữ liệu phải bảo đảm tính **Idempotency** (thực thi nhiều lần cho cùng một `message_id` chỉ tạo ra đúng một trạng thái cuối cùng). Nhóm em hiện thực cơ chế này bằng chỉ mục duy nhất `uq_fees_message_id` trên cột `message_id` của bảng `finance_db.fees`, kết hợp bắt mã lỗi MySQL `1062` (Duplicate entry) và ghi nhận trạng thái `DUPLICATE_SKIPPED` trong một giao dịch riêng sau khi `rollback()`. Lưu ý rằng `UNIQUE(message_id)` bảo đảm tính idempotency ở tầng truyền tải cho các lần giao lại từ Broker; trong môi trường sản xuất, để chống trùng lặp ở mức nghiệp vụ khi người dùng gửi lại với `message_id` mới, cần bổ sung thêm ràng buộc duy nhất tự nhiên như `(student_id, course_id, semester)`.

# CHƯƠNG 2. KIẾN TRÚC HỆ THỐNG VÀ THIẾT KẾ CÀI ĐẶT

## 2.1. Kiến trúc tổng thể hai phương án
Kiến trúc tổng thể của hai phương án tích hợp được thể hiện trên Hình 2.1. Hệ thống được tổ chức theo cấu trúc mô-đun rõ ràng gồm: `academic/client_sync.py` (gửi REST tuần tự), `academic/publisher.py` (đẩy thông điệp RabbitMQ với Publisher Confirms), `finance/api.py` (dịch vụ FastAPI tiếp nhận `POST /api/fees`), `finance/consumer.py` (tiến trình lắng nghe hàng đợi `fee.create`), `finance/db.py` (lớp truy cập dữ liệu PyMySQL) và `common/schemas.py` (lược đồ Pydantic `FeeMessage` dùng chung). Hạ tầng RabbitMQ 3.13 (`5672`, Management UI `15672`) và MySQL 8.0 (`3306`) chạy trong Docker Compose; các thông số mặc định (`guest/guest`, API không xác thực và truyền tải không mã hóa) chỉ phục vụ môi trường thực nghiệm cục bộ và cần bổ sung TLS, quản lý bí mật và xác thực khi triển khai thực tế.

![Hình 2.1: Kiến trúc tổng thể hai phương án tích hợp Đồng bộ (REST API) và Bất đồng bộ (RabbitMQ)](diagrams/01-architecture.png)
*Hình 2.1: Kiến trúc tổng thể hai phương án tích hợp Đồng bộ (REST API) và Bất đồng bộ (RabbitMQ)*


## 2.2. Thiết kế cơ sở dữ liệu và giao dịch nguyên tử
Cơ sở dữ liệu MySQL 8.0 được phân tách thành hai schema nhằm phản ánh đúng ranh giới sở hữu dữ liệu và áp dụng nguyên tắc phân quyền tối thiểu (*least privilege*): `academic_user` chỉ có quyền trên `academic_db`, còn `finance_user` chỉ có quyền trên `finance_db`. Mọi mốc thời gian sử dụng kiểu `DATETIME(6)` chuẩn hóa sang *naive UTC* (thời gian UTC đã lược bỏ thông tin múi giờ `tzinfo` qua `.replace(tzinfo=None)`) để tránh lệch múi giờ khi truy vấn qua PyMySQL. Chi tiết các bảng được trình bày trong Bảng 2.1.

**Bảng 2.1: Thiết kế các bảng dữ liệu trong academic_db và finance_db**

| Bảng (Schema) | Các cột chính | Vai trò nghiệp vụ & Ràng buộc |
| --- | --- | --- |
| `academic_db`
`.send_log` | `id`, `message_id`, `scenario`, `mode`, `send_status`, `http_status`, `sent_at`, `acked_at`, `academic_ack_ms`, `note` | Lưu vết phía Academic, kể cả khi Finance tắt (`CONN_REFUSED` ở T3) hoặc trả HTTP `422` (ở T8). |
| `finance_db`
`.fees` | `fee_id` (PK), `message_id` (`UNIQUE`), `scenario`, `student_id`, `course_id`, `amount` (`DECIMAL(12,2)`), `created_at` | Lưu khoản học phí chính thức. Ràng buộc `CHECK (amount > 0)` và `UNIQUE(message_id)` chống ghi lặp. |
| `finance_db`
`.integration_log` | `log_id`, `message_id`, `scenario`, `mode`, `status`, `redelivered`, `sent_at`, `received_at`, `processed_at`, `note` | Lưu 3 mốc thời gian và trạng thái: `SUCCESS`, `REDELIVERED`, `DUPLICATE_SKIPPED`, `INVALID_PAYLOAD`, `FAILED`. |

Trong Bảng 2.1, năm trạng thái của `integration_log` gồm: `SUCCESS` (ghi mới thành công lần đầu), `REDELIVERED` (ghi mới thành công từ thông điệp được giao lại), `DUPLICATE_SKIPPED` (bỏ qua an toàn khi trùng `message_id`), `INVALID_PAYLOAD` (dữ liệu sai định dạng/schema) và `FAILED` (lỗi cơ sở dữ liệu không thể phục hồi trong lúc xử lý).
Một điểm kỹ thuật quan trọng trong `finance/db.py` (`save_fee_and_log`) là thao tác `INSERT INTO fees` và `INSERT INTO integration_log` được thực hiện trong **cùng một giao dịch (`conn.commit()` duy nhất)**. Nếu xảy ra lỗi trùng khóa `1062`, tiến trình gọi `conn.rollback()` để hủy giao dịch đang dở, sau đó mới mở giao dịch riêng ghi dòng `DUPLICATE_SKIPPED`. Thiết kế này loại bỏ hoàn toàn tình trạng tồn tại bản ghi log `SUCCESS` nhưng thiếu bản ghi `fees` (hoặc ngược lại) khi Consumer sập giữa chừng.

## 2.3. Cấu hình RabbitMQ bắt buộc và Dead-Letter Queue
Nhằm bảo đảm không mất thông điệp và kiểm soát luồng tiêu thụ từng thông điệp một, nhóm em thiết lập đầy đủ bộ cấu hình RabbitMQ với bộ định tuyến thư chết DLX (*Dead-Letter Exchange*) như tổng hợp trong Bảng 2.2.

**Bảng 2.2: Các tham số cấu hình RabbitMQ và ý nghĩa đảm bảo độ tin cậy**

| Tham số / Cơ chế | Giá trị thiết lập | Tác dụng trong hệ thống |
| --- | --- | --- |
| Queue durability | `durable=True` | Siêu dữ liệu hàng đợi `fee.create` và `fee.create.dlq` được lưu trên đĩa qua lần khởi động lại Broker. |
| Message persistence | `delivery_mode=2` | Nội dung thông điệp được ghi xuống đĩa RabbitMQ (kết hợp cùng `durable=True` ở T5). |
| Publisher Confirms | `channel.confirm_delivery()` | Academic chỉ đánh dấu `PUBLISHED_CONFIRMED` sau khi Broker xác nhận đã tiếp nhận thông điệp. |
| Manual Ack | `auto_ack=False` | Consumer chỉ gửi `basic_ack` sau khi `conn.commit()` thành công; nếu sập trước đó, Broker giao lại. |
| Prefetch / QoS | `basic_qos(prefetch_count=1)` | Giới hạn mỗi Consumer chỉ giữ tối đa 1 thông điệp chưa xác nhận (`ack`) tại một thời điểm. |
| Dead-Letter Exchange | `x-dead-letter-exchange: fee.dlx` | Thông điệp sai định dạng bị `basic_nack(requeue=False)` sẽ tự động định tuyến sang `fee.create.dlq`. |


## 2.4. Luồng xử lý chi tiết và công thức đo độ trễ
Hình 2.2 và Hình 2.3 minh họa sự khác biệt về ranh giới chờ (*blocking boundary*) giữa hai kiến trúc. Ở Cách (i), thời gian phản hồi phía Academic bao trùm toàn bộ độ trễ xử lý của Finance và commit MySQL. Ở Cách (ii), Academic kết thúc ngay sau bước Publisher Confirms, tách rời khỏi thời gian xử lý đầu–cuối của Consumer.

![Hình 2.2: Biểu đồ tuần tự luồng tích hợp Đồng bộ qua REST API (T1 và T3)](diagrams/02-sync-flow.png)
*Hình 2.2: Biểu đồ tuần tự luồng tích hợp Đồng bộ qua REST API (T1 và T3)*


![Hình 2.3: Biểu đồ tuần tự luồng tích hợp Bất đồng bộ qua RabbitMQ (T2, T4 và T5)](diagrams/03-async-flow.png)
*Hình 2.3: Biểu đồ tuần tự luồng tích hợp Bất đồng bộ qua RabbitMQ (T2, T4 và T5)*

Hai chỉ số độ trễ cốt lõi được tính theo công thức (2.1) và (2.2):

`academic_ack_ms = t_acked − t_sent  (2.1)`

`end_to_end_ms = t_processed − t_sent  (2.2)`
Trong đó: `t_sent` là thời điểm Academic bắt đầu gửi yêu cầu (`sent_at`), `t_acked` là thời điểm Academic nhận xong xác nhận (`HTTP 201` ở SYNC hoặc Publisher Confirms ở ASYNC, `acked_at`), và `t_processed` là thời điểm Finance chuẩn bị hoàn tất giao dịch `save_fee_and_log` ngay trước lệnh `conn.commit()` (`processed_at`).

# CHƯƠNG 3. KỊCH BẢN KIỂM THỬ VÀ BẰNG CHỨNG THỰC NGHIỆM

## 3.1. Danh mục 9 kịch bản kiểm thử và khởi tạo hạ tầng
Toàn bộ 9 kịch bản (`T1`–`T9`) được tự động hóa thông qua các tập lệnh `tests/run_t1.sh` đến `tests/run_t9.sh` với độ trễ giả lập `FINANCE_DELAY_MS = 50 ms` (riêng `T9` dùng `400 ms` và `200 ms` để kích hoạt crash giữa lô). Hình 3.1 ghi nhận trạng thái Docker Compose (`bai06-mysql` và `bai06-rabbitmq` ở trạng thái `healthy`) trước khi thực thi.

![Hình 3.1: Trạng thái hạ tầng Docker Compose (MySQL 8.0 và RabbitMQ 3.13 Management) sẵn sàng kiểm thử](screenshots/01_docker_infra.png)
*Hình 3.1: Trạng thái hạ tầng Docker Compose (MySQL 8.0 và RabbitMQ 3.13 Management) sẵn sàng kiểm thử*


## 3.2. Kiểm thử trạng thái bình thường (T1, T2) và minh chứng REST API
Trước khi chạy tải hàng loạt, nhóm em kiểm chứng trực tiếp API đồng bộ `POST /api/fees` bằng `curl` và giao diện Swagger UI cho cả 3 tình huống phản hồi: tạo mới hợp lệ (`HTTP 201 Created`), gửi lặp `message_id` (`HTTP 200 DUPLICATE_SKIPPED`) và dữ liệu âm không hợp lệ (`HTTP 422 Unprocessable Entity`), được thể hiện ở Hình 3.2 và Hình 3.3.

![Hình 3.2: Kiểm chứng trực tiếp REST API POST /api/fees với các mã HTTP 201, 200 DUPLICATE_SKIPPED và 422](screenshots/14_rest_curl_demo.png)
*Hình 3.2: Kiểm chứng trực tiếp REST API POST /api/fees với các mã HTTP 201, 200 DUPLICATE_SKIPPED và 422*


![Hình 3.3: Thực thi thử nghiệm POST /api/fees trên FastAPI Swagger UI trả về HTTP 201 Created](screenshots/15_swagger_ui_201.png)
*Hình 3.3: Thực thi thử nghiệm POST /api/fees trên FastAPI Swagger UI trả về HTTP 201 Created*

*(Ghi chú: Để minh chứng trực tiếp từ dòng lệnh và giao diện OpenAPI sẵn có, nhóm em thực hiện kiểm chứng qua `curl -i` và FastAPI Swagger UI, đồng thời cung cấp bộ sưu tập `tests/postman_collection.json` để tái lập trên Postman.)*
Ở kịch bản `T1` (Đồng bộ) và `T2` (Bất đồng bộ), nhóm em gửi lần lượt 1 yêu cầu đơn lẻ và 100 yêu cầu liên tiếp. Kết quả thực nghiệm ở Hình 3.4 và Hình 3.5 cho thấy cả hai cách đều lưu đủ `100/100` bản ghi vào `finance_db.fees`, nhưng thời gian phản hồi phía Academic ở `T2_ASYNC_100` chỉ đạt trung bình `3,74 ms` so với `73,76 ms` của `T1_SYNC_100`.

![Hình 3.4: Kết quả chạy kịch bản T1 (Đồng bộ REST API với 1 và 100 yêu cầu)](screenshots/02_t1_sync.png)
*Hình 3.4: Kết quả chạy kịch bản T1 (Đồng bộ REST API với 1 và 100 yêu cầu)*


![Hình 3.5: Kết quả chạy kịch bản T2 (Bất đồng bộ RabbitMQ với 1 và 100 thông điệp)](screenshots/03_t2_async.png)
*Hình 3.5: Kết quả chạy kịch bản T2 (Bất đồng bộ RabbitMQ với 1 và 100 thông điệp)*


## 3.3. Kiểm thử tính sẵn sàng khi Finance ngừng hoạt động (T3, T4)
Ở `T3` (Hình 3.6), nhóm em tắt `Finance API` rồi cho `Academic` gửi 5 yêu cầu REST: toàn bộ `5/5` yêu cầu thất bại ngay lập tức với lỗi `CONN_REFUSED` (ghi nhận tại `academic_db.send_log`, `finance_db.fees = 0`). Ngược lại ở `T4` (Hình 3.7), khi tắt `Finance Consumer` và gửi 20 thông điệp qua RabbitMQ, cả 20 thông điệp được xác nhận `PUBLISHED_CONFIRMED` và nằm an toàn trong hàng đợi `fee.create` (`Ready = 20` trên RabbitMQ Management UI ở Hình 3.8). Sau khi bật lại Consumer, toàn bộ 20 bản ghi được xử lý đủ (`fees = 20`, `Ready = 0`).

![Hình 3.6: Kịch bản T3 — Lỗi CONN_REFUSED tức thì khi Finance API ngừng hoạt động](screenshots/04_t3_sync_down.png)
*Hình 3.6: Kịch bản T3 — Lỗi CONN_REFUSED tức thì khi Finance API ngừng hoạt động*


![Hình 3.7: Kịch bản T4 — 20 thông điệp được đệm trong RabbitMQ và xử lý đủ khi Consumer chạy lại](screenshots/05_t4_async_down.png)
*Hình 3.7: Kịch bản T4 — 20 thông điệp được đệm trong RabbitMQ và xử lý đủ khi Consumer chạy lại*


![Hình 3.8: Giao diện RabbitMQ Management UI hiển thị Ready = 20 tại hàng đợi fee.create trong T4](screenshots/06_rabbitmq_ui_t4_ready20.png)
*Hình 3.8: Giao diện RabbitMQ Management UI hiển thị Ready = 20 tại hàng đợi fee.create trong T4*


## 3.4. Kiểm thử độ bền vững qua khởi động lại Broker (T5)
Trong `T5`, nhóm em tắt `Finance Consumer`, gửi 5 thông điệp vào `fee.create`, sau đó thực hiện `docker compose restart rabbitmq` để mô phỏng sự cố khởi động lại Broker. Nhờ kết hợp đồng thời `durable=True` và `delivery_mode=2`, sau khi RabbitMQ khởi động lại, cả 5 thông điệp vẫn nguyên vẹn trên đĩa và được Consumer xử lý đủ `5/5` (Hình 3.9).

![Hình 3.9: Kịch bản T5 — Bảo toàn nguyên vẹn 5 thông điệp sau khi khởi động lại RabbitMQ](screenshots/07_t5_broker_restart.png)
*Hình 3.9: Kịch bản T5 — Bảo toàn nguyên vẹn 5 thông điệp sau khi khởi động lại RabbitMQ*


## 3.5. Thí nghiệm có kiểm soát về xử lý lặp và chống lặp (T6, T7)
Để chứng minh bản chất *at-least-once* của RabbitMQ, nhóm em thiết kế cặp thí nghiệm đối chứng `T6` và `T7` (Hình 3.10). Trong `T6`, nhóm em thực hiện thí nghiệm có kiểm soát bằng cách tạm gỡ ràng buộc `UNIQUE(message_id)` để quan sát hậu quả. Consumer được cấu hình với biến `CRASH_BEFORE_ACK=1`, khiến tiến trình sập ngay sau khi `conn.commit()` thành công nhưng trước khi gửi `basic_ack`. Khi khởi động lại Consumer sạch, RabbitMQ giao lại thông điệp với cờ `redelivered=True`, dẫn đến bảng `fees` bị ghi **2 bản ghi trùng `message_id`** (cùng log `SUCCESS` và `REDELIVERED`, Hình 3.11). Ngay sau bước snapshot kiểm chứng, `run_t6.sh` khôi phục lại `UNIQUE(message_id)`.
Ở `T7`, với khóa `UNIQUE(message_id)` được bật đúng thiết kế chuẩn, khi kịch bản crash trước ack lặp lại, Consumer mới bắt mã lỗi MySQL `1062`, thực hiện `rollback()` giao dịch lỗi, ghi nhận `DUPLICATE_SKIPPED` ở giao dịch riêng và gửi `basic_ack` để giải phóng thông điệp. Kết quả giữ đúng **1 bản ghi** duy nhất trong `finance_db.fees` (Hình 3.12).

![Hình 3.10: So sánh cơ chế giao lại thông điệp khi thiếu chống lặp (T6) và có UNIQUE(message_id) (T7)](diagrams/04-idempotency-t6-t7.png)
*Hình 3.10: So sánh cơ chế giao lại thông điệp khi thiếu chống lặp (T6) và có UNIQUE(message_id) (T7)*


![Hình 3.11: Kịch bản T6 — Tạo 2 bản ghi trùng message_id khi tạm gỡ khóa UNIQUE (thí nghiệm có kiểm soát)](screenshots/08_t6_no_dedup.png)
*Hình 3.11: Kịch bản T6 — Tạo 2 bản ghi trùng message_id khi tạm gỡ khóa UNIQUE (thí nghiệm có kiểm soát)*


![Hình 3.12: Kịch bản T7 — Chống lặp bằng UNIQUE(message_id), bỏ qua an toàn với DUPLICATE_SKIPPED](screenshots/09_t7_with_dedup.png)
*Hình 3.12: Kịch bản T7 — Chống lặp bằng UNIQUE(message_id), bỏ qua an toàn với DUPLICATE_SKIPPED*


## 3.6. Xử lý thông điệp sai định dạng và Dead-Letter Queue (T8)
Để ngăn thông điệp độc (*poison pill*) làm treo hoặc lặp vô hạn Consumer, nhóm em thiết kế luồng `basic_nack(requeue=False)` đẩy thông điệp lỗi sang Dead-Letter Exchange `fee.dlx` và hàng đợi `fee.create.dlq` (Hình 3.13). Trong `T8`, nhóm em gửi 3 thông điệp lỗi (JSON hỏng, thiếu trường `amount`, `amount = -500`) kèm 1 thông điệp hợp lệ ngay sau đó. Consumer ghi log `INVALID_PAYLOAD = 3`, đẩy cả 3 thông điệp lỗi sang `fee.create.dlq` (`Ready = 3` trên RabbitMQ UI, Hình 3.15) và vẫn hoạt động để xử lý thành công thông điệp hợp lệ thứ 4 (Hình 3.14). Lưu ý rằng các thông điệp trong `fee.create.dlq` cần được vận hành hậu kiểm hoặc phát lại thủ công, còn với lỗi kết nối DB tạm thời Consumer hiện dùng `requeue=True` (chưa giới hạn số lần thử lại). Cùng lúc đó ở nhánh SYNC, FastAPI từ chối ngay với `HTTP 422 Unprocessable Entity`.

![Hình 3.13: Luồng xử lý thông điệp sai định dạng qua Dead-Letter Queue (T8)](diagrams/05-invalid-dlq-t8.png)
*Hình 3.13: Luồng xử lý thông điệp sai định dạng qua Dead-Letter Queue (T8)*


![Hình 3.14: Kịch bản T8 — Consumer đẩy 3 thông điệp lỗi sang DLQ và tiếp tục xử lý thông điệp hợp lệ](screenshots/10_t8_invalid_dlq.png)
*Hình 3.14: Kịch bản T8 — Consumer đẩy 3 thông điệp lỗi sang DLQ và tiếp tục xử lý thông điệp hợp lệ*


![Hình 3.15: Giao diện RabbitMQ Management UI hiển thị 3 thông điệp lỗi tại hàng đợi fee.create.dlq](screenshots/11_rabbitmq_ui_t8_dlq3.png)
*Hình 3.15: Giao diện RabbitMQ Management UI hiển thị 3 thông điệp lỗi tại hàng đợi fee.create.dlq*


## 3.7. So sánh auto_ack=True và auto_ack=False khi crash giữa chừng (T9)
Kịch bản mở rộng `T9` chứng minh sự khác biệt mang tính quyết định về khả năng bảo toàn dữ liệu giữa hai chế độ xác nhận khi Consumer sập giữa quá trình xử lý một lô **5 thông điệp** (đặt `CRASH_DURING_PROCESS=1`). Với `auto_ack=True`, RabbitMQ bỏ qua `prefetch_count=1`, đẩy cả 5 thông điệp xuống bộ đệm socket của Consumer và xóa ngay khỏi hàng đợi; khi Consumer crash ở thông điệp đầu tiên, **toàn bộ 5/5 thông điệp bị mất vĩnh viễn** (`fees = 0`). Ngược lại với `auto_ack=False` và `prefetch_count=1`, Consumer chỉ nhận từng thông điệp một; khi sập ở thông điệp #1 trước `conn.commit()`, 4 thông điệp còn lại vẫn nằm trong hàng đợi và thông điệp #1 được giao lại (`REDELIVERED=1`), khôi phục trọn vẹn `5/5` bản ghi (Hình 3.16 và Hình 3.17).

![Hình 3.16: So sánh auto_ack=True (mất lô 5/5 thông điệp) và auto_ack=False + prefetch=1 (khôi phục 5/5 thông điệp) trong T9](diagrams/06-auto-ack-t9.png)
*Hình 3.16: So sánh auto_ack=True (mất lô 5/5 thông điệp) và auto_ack=False + prefetch=1 (khôi phục 5/5 thông điệp) trong T9*


![Hình 3.17: Kịch bản T9 — Bằng chứng thực nghiệm mất 5/5 thông điệp với auto_ack=True và khôi phục 5/5 với Manual Ack](screenshots/12_t9_auto_ack.png)
*Hình 3.17: Kịch bản T9 — Bằng chứng thực nghiệm mất 5/5 thông điệp với auto_ack=True và khôi phục 5/5 với Manual Ack*


# CHƯƠNG 4. PHÂN TÍCH SỐ LIỆU, ĐÁNH ĐỔI KIẾN TRÚC VÀ KẾT LUẬN

## 4.1. Phân tích số liệu hiệu năng (1 yêu cầu và 100 yêu cầu)
Từ tệp nhật ký đo đạc tự động `docs/benchmark_data.csv` và báo cáo tổng hợp `tests/report.py` (Hình 4.2), nhóm em tổng hợp số liệu đối chiếu giữa Cách (i) Đồng bộ và Cách (ii) Bất đồng bộ tại Bảng 4.1 và biểu đồ Hình 4.1 (với `P50` là trung vị và `P95` là phân vị thứ 95 của độ trễ; phép thử thực hiện `n=1` lượt trên localhost với `FINANCE_DELAY_MS = 50 ms`).

**Bảng 4.1: Đối chiếu hiệu năng giữa Cách (i) Đồng bộ và Cách (ii) Bất đồng bộ (FINANCE_DELAY_MS = 50 ms)**

| Chỉ số đo đạc | T1 (1 yêu cầu SYNC) | T2 (1 yêu cầu ASYNC) | T1 (100 yêu cầu SYNC) | T2 (100 yêu cầu ASYNC) |
| --- | --- | --- | --- | --- |
| Số yêu cầu gửi / Academic OK | 1 / 1 | 1 / 1 | 100 / 100 | 100 / 100 |
| Số bản ghi lưu `finance_db.fees` | 1 | 1 | 100 | 100 |
| Phản hồi Academic TB (`academic_ack_ms`) | 62,56 ms | 33,22 ms | 73,76 ms | 3,74 ms |
| Phản hồi Academic P50 / P95 | 62,56 / 62,56 ms | 33,22 / 33,22 ms | 74,02 / 85,83 ms | 3,13 / 7,46 ms |
| Tổng thời gian Academic gửi xong (`acad_wall_ms`) | 62,59 ms | 33,26 ms | 7.379,26 ms | 377,51 ms |
| Xử lý đầu–cuối TB (`end_to_end_ms`) | 54,12 ms | 60,35 ms | 51,92 ms | 3.358,15 ms |
| Xử lý đầu–cuối P50 / P95 | 54,12 / 54,12 ms | 60,35 / 60,35 ms | 51,88 / 52,48 ms | 3.405,25 / 6.248,61 ms |
| Tổng thời gian DB xử lý xong (`e2e_wall_ms`) | 54,12 ms | 60,35 ms | 7.356,58 ms | 6.941,79 ms |


![Hình 4.1: Biểu đồ so sánh độ trễ phản hồi Academic và đầu–cuối giữa REST API và RabbitMQ](diagrams/07-benchmark-chart.png)
*Hình 4.1: Biểu đồ so sánh độ trễ phản hồi Academic và đầu–cuối giữa REST API và RabbitMQ*


![Hình 4.2: Bản xuất báo cáo tổng hợp trực tiếp từ tập lệnh kiểm thử tests/report.py](screenshots/13_benchmark_report.png)
*Hình 4.2: Bản xuất báo cáo tổng hợp trực tiếp từ tập lệnh kiểm thử tests/report.py*


`Hệ số tăng tốc phản hồi Academic (100 yêu cầu) = 73,76 / 3,74 ≈ 19,7×  (4.1)`
Kết quả ở Bảng 4.1 cho thấy ở tải 100 yêu cầu, độ trễ phản hồi trung bình phía Academic của RabbitMQ (`3,74 ms`) nhanh hơn **19,7×** so với REST API (`73,76 ms`), giúp giải phóng tiến trình Academic trong `377,51 ms` thay vì `7.379,26 ms`. Cần lưu ý rằng tỷ lệ `19,7×` này gắn với cấu hình thực nghiệm `n=1` trên localhost, độ trễ giả lập `FINANCE_DELAY_MS = 50 ms` và client SYNC gửi tuần tự. Ngoài ra, ở `T2_ASYNC_1`, `academic_ack_ms` đạt `33,22 ms` cao hơn mức `3,74 ms` của `T2_ASYNC_100` do chi phí thiết lập kết nối, kênh AMQP và khai báo topology lần đầu được phân bổ đều trên cả 100 thông điệp.
Tuy nhiên, hệ thống chỉ bố trí **1 Consumer** xử lý tuần tự (`100 / 6,942 s ≈ 14,4` thông điệp/s trên nền độ trễ giả lập `50 ms` và ghi InnoDB), trong khi tốc độ đẩy vào đạt `100 / 0,378 s ≈ 265` thông điệp/s. Do đó, hàng đợi tích tụ tuyến tính khiến `end_to_end_ms` trung bình của `T2_ASYNC_100` tăng lên `3.358,15 ms`, còn tổng thời gian hoàn tất toàn lô (`6.941,79 ms`) tương đương SYNC (`7.356,58 ms`). Trong các lần đo SYNC (`T1_SYNC_1`, `T1_SYNC_100`), `end_to_end_ms` (`51,92 ms`) nhỏ hơn `academic_ack_ms` (`73,76 ms`) vì `processed_at` được ghi nhận ngay trước `conn.commit()`, còn `acked_at` được ghi nhận sau khi `InnoDB fsync` và phản hồi HTTP hoàn tất.

## 4.2. Tổng hợp kết quả các kịch bản kiểm thử T1–T9
Bảng 4.2 tổng hợp toàn bộ kết quả thực nghiệm qua 9 kịch bản kiểm thử tự động `T1`–`T9`, xác nhận cả ba mục tiêu về tính sẵn sàng, độ bền vững thông điệp và khả năng chống xử lý lặp.

**Bảng 4.2: Tổng hợp kết quả thực nghiệm toàn bộ 9 kịch bản kiểm thử T1–T9**

| Kịch bản | Cơ chế | Gửi / OK | Bảng `fees` | Trạng thái `integration_log` | Kết quả chứng minh |
| --- | --- | --- | --- | --- | --- |
| `T1_SYNC_1` / `T1_SYNC_100` | SYNC | 1/1, 100/100 | 1, 100 | `SUCCESS=1`, `SUCCESS=100` | Client bị *block* chờ tuần tự từng yêu cầu. |
| `T2_ASYNC_1` / `T2_ASYNC_100` | ASYNC | 1/1, 100/100 | 1, 100 | `SUCCESS=1`, `SUCCESS=100` | Academic trả về tức thì; 1 Consumer gây tích tụ hàng đợi. |
| `T3_SYNC_DOWN` | SYNC | 5 / 0 | 0 | (Không có log phía Finance) | Finance API tắt -> lỗi `CONN_REFUSED`, yêu cầu mất nếu không retry. |
| `T4_ASYNC_DOWN` | ASYNC | 20 / 20 | 20 | `SUCCESS=20` | 20 thông điệp nằm trong hàng đợi (`Ready=20`), bật lại Consumer xử lý đủ 20. |
| `T5_BROKER_RESTART` | ASYNC | 5 / 5 | 5 | `SUCCESS=5` | Khởi động lại RabbitMQ vẫn giữ nguyên 5 thông điệp (`durable=True`, `delivery_mode=2`). |
| `T6_NO_DEDUP` | ASYNC | 1 / 1 | 2 (tại T6) | `SUCCESS=1`, `REDELIVERED=1` | Thí nghiệm gỡ `UNIQUE` -> chứng minh at-least-once tạo 2 dòng trùng. |
| `T7_WITH_DEDUP` | ASYNC | 1 / 1 | 1 | `SUCCESS=1`, `DUPLICATE_SKIPPED=1` | Bật `UNIQUE(message_id)` chặn trùng lặp an toàn. |
| `T8_INVALID_ASYNC` | ASYNC | 4 / 4 | 1 | `INVALID_PAYLOAD=3`, `SUCCESS=1` | 3 thông điệp lỗi vào `fee.create.dlq`; Consumer vẫn sống xử lý thông điệp #4. |
| `T8_INVALID_SYNC` | SYNC | 3 / 0 | 0 | `INVALID_PAYLOAD=3` | REST API phát hiện lỗi ngay, trả HTTP `422`. |
| `T9_AUTO_ACK_TRUE` | ASYNC | 5 / 5 | 0 | (Mất toàn bộ) | Crash giữa lô -> mất 5/5 thông điệp vì `auto_ack=True` bỏ qua `prefetch=1`. |
| `T9_AUTO_ACK_FALSE` | ASYNC | 5 / 5 | 5 | `REDELIVERED=1`, `SUCCESS=4` | Crash giữa lô -> `prefetch=1` + Manual Ack khôi phục đủ 5/5 thông điệp. |


## 4.3. Bảng đánh đổi kiến trúc và phạm vi áp dụng
Từ các số liệu thực nghiệm và đặc tính vận hành thu được, Bảng 4.3 trình bày phân tích đánh đổi giữa hai phương án tích hợp nhằm làm cơ sở lựa chọn kiến trúc phù hợp theo yêu cầu nghiệp vụ.

**Bảng 4.3: Bảng phân tích đánh đổi giữa tích hợp Đồng bộ (REST API) và Bất đồng bộ (RabbitMQ)**

| Tiêu chí đánh giá | Cách (i) Đồng bộ — REST API | Cách (ii) Bất đồng bộ — RabbitMQ |
| --- | --- | --- |
| Độ trễ phản hồi Academic | Cao (bị *block* bởi xử lý Finance: 73,76 ms). | Rất thấp (chỉ chờ Publisher Confirms: 3,74 ms; nhanh hơn 19,7× trong cấu hình đo 100 yêu cầu, `FINANCE_DELAY_MS=50 ms`). |
| Tính sẵn sàng (Availability) | Thấp: Finance ngừng -> Academic lỗi ngay (`CONN_REFUSED`). | Cao khi Finance ngừng; tuy nhiên khi chưa có *Transactional Outbox*, Academic vẫn lỗi nếu chính Broker ngừng hoạt động. |
| Tính nhất quán (Consistency) | Mạnh tức thì (*Strong consistency* ngay khi HTTP trả về). | Cuối cùng (*Eventual consistency* phụ thuộc độ dài hàng đợi). |
| Độ phức tạp vận hành | Thấp: chỉ cần Web API + CSDL. | Cao hơn: cần vận hành Broker, DLQ/DLX, theo dõi backlog. |
| Xử lý lỗi dữ liệu | Phản hồi lỗi đồng bộ tức thì cho người gọi (HTTP `422`). | Không trả lỗi trực tiếp về client; phải điều hướng sang DLQ để hậu kiểm. |
| Yêu cầu Idempotency | Khuyến nghị (tránh client retry tạo trùng). | Bắt buộc ở tầng truyền tải (do bản chất giao nhận *at-least-once* dưới Manual Ack). |


## 4.4. Kết luận và hướng mở rộng
Qua 9 kịch bản kiểm thử tự động và đo đạc thực nghiệm, nhóm em khẳng định rằng việc chuyển đổi sang tích hợp bất đồng bộ thông qua RabbitMQ giúp cải thiện tính sẵn sàng và giảm 19,7× độ trễ phản hồi trung bình phía hệ thống gửi (`Academic`) ở tải 100 yêu cầu. Đồng thời, hệ thống bảo đảm toàn vẹn dữ liệu khi kết hợp đầy đủ cấu hình bền vững (`durable=True`, `delivery_mode=2`, Publisher Confirms, Manual Ack, `prefetch_count=1`) cùng ràng buộc `UNIQUE(message_id)` để đạt tính *idempotency*.
Trong thực tế triển khai quy mô lớn, hệ thống có thể mở rộng theo ba hướng:
- **Competing Consumers:** Chạy song song nhiều `Finance Consumer` cùng lắng nghe `fee.create` (với `prefetch_count=1`) để giảm tuyến tính độ trễ `end_to_end_ms` khi lưu lượng tăng đột biến.
- **Transactional Outbox Pattern:** Lưu sự kiện vào bảng *outbox* trong cùng giao dịch nghiệp vụ tại `Academic` rồi mới đẩy sang RabbitMQ nhằm chống mất sự kiện ngay cả khi Broker mất kết nối.
- **Retry Queue với Exponential Backoff:** Bổ sung hàng đợi chờ theo *TTL* (*Time-To-Live*) và giới hạn số lần thử lại trước khi đưa thông điệp vào `fee.create.dlq` để tự động phục hồi các lỗi tạm thời (như *deadlock* hoặc nghẽn kết nối DB ngắn hạn).

# TÀI LIỆU THAM KHẢO
[1] G. Hohpe and B. Woolf, *Enterprise Integration Patterns: Designing, Building, and Deploying Messaging Solutions*. Boston, MA, USA: Addison-Wesley, 2003.

[2] RabbitMQ Documentation, *Reliability Guide: Publisher Confirms and Consumer Acknowledgements*, VMware / Broadcom, 2024. [Online]. Available: https://www.rabbitmq.com/docs/reliability

[3] RabbitMQ Documentation, *Dead Letter Exchanges & Consumer Prefetch*, VMware / Broadcom, 2024. [Online]. Available: https://www.rabbitmq.com/docs/dlx

[4] M. Kleppmann, *Designing Data-Intensive Applications: The Big Ideas Behind Reliable, Scalable, and Maintainable Systems*. Sebastopol, CA, USA: O'Reilly Media, 2017.

[5] FastAPI Documentation, *FastAPI — Request Validation and OpenAPI*, Sebastián Ramírez, 2024. [Online]. Available: https://fastapi.tiangolo.com/

[6] MySQL 8.0 Reference Manual, *InnoDB Locking and Transaction Model*, Oracle Corporation, 2024. [Online]. Available: https://dev.mysql.com/doc/refman/8.0/en/

