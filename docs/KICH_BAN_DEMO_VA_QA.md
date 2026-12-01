# Kịch bản Demo Trực tiếp T1–T9, Bảng Cheatsheet Lệnh & Ngân hàng Q&A — Chủ đề 06

Tài liệu liên quan: [Kịch bản Slide Thuyết trình](KICH_BAN_SLIDE_THUYET_TRINH.md) | [Số liệu Benchmark](benchmark_report.md) | [README](../README.md)

---

## Phần 1: Checklist chuẩn bị trước giờ G (5 phút trước khi lên bảng)

Thực hiện trước khi trình bày để chắc chắn máy chạy mượt, không dính lỗi vặt lúc lên chiếu:

1. **Mở sẵn 2 cửa sổ trên cùng một màn hình (hoặc 2 workspace cạnh nhau để Alt-Tab nhanh):**
   - **Cửa sổ 1 — Terminal (ví dụ Ghostty):** Phóng to toàn màn hình, chỉnh cỡ chữ to (`Ctrl` + `+` lên mức ~`13–14pt`) để cuối lớp đọc rõ từng dòng. Trỏ sẵn `cd <thư_mục_dự_án>/bai06`.
   - **Cửa sổ 2 — Google Chrome:**
     - **Tab 1:** `http://127.0.0.1:15672/#/queues` — đăng nhập sẵn `guest` / `guest`, bấm cột `Refresh every 5 seconds`.
     - **Tab 2:** `http://127.0.0.1:8000/docs` (Swagger UI — dùng cho Bước 0 khi bật tạm API) hoặc mở sẵn **Postman** import file `tests/postman_collection.json`.
   - **Quy ước thành viên Nhóm 6:** **TV1** = Trần Nhật Phúc (`B24DCCC229`) · **TV2** = Nguyễn Chí Tâm (`B24DCCC241`) · **TV3** = Lê Duy Mạnh (`B24DCCC191`).
2. **Kiểm tra hạ tầng Docker, MySQL, RabbitMQ và cổng `8000` đang rảnh:**

```bash
cd <thư_mục_dự_án>/bai06
docker compose up -d && docker compose ps
.venv/bin/python tests/db_helper.py --wait-infra
.venv/bin/python tests/db_helper.py --add-unique --purge-queues --reset-all
ss -tlnp | grep 8000 || echo "Port 8000 is free"
```

- **Chú ý:** Cổng `8000` bắt buộc phải **trống** trước khi chạy `run_t1.sh`, `run_t3.sh`, `run_t8.sh` vì `assert_api_port_free()` trong `tests/_common.sh` sẽ báo lỗi ngay nếu bạn quên tắt một tiến trình `uvicorn` chạy ngầm trước đó.

---

## Phần 2: Kịch bản Demo trực tiếp từng bước (~9,5 phút | TV2)

### Bước 0 (Mở màn trực quan, ~45 giây): Demo thủ công REST API bằng Swagger UI / `curl`

1. **Lệnh thực thi & Thao tác:**
   - Gõ thủ công bật server API ở terminal (hoặc chạy nền tạm trong lúc trình diễn):
     ```bash
     FINANCE_DELAY_MS=50 .venv/bin/python -m uvicorn finance.api:app --host 127.0.0.1 --port 8000
     ```
   - Mở Tab Chrome `http://127.0.0.1:8000/docs` → mở `POST /api/fees` → *Try it out* → **Execute** lần 1 (được **`HTTP 201 Created`**, chỉ vào JSON trả về có đủ `sent_at`, `received_at`, `processed_at`).
   - Bấm **Execute** thêm lần nữa *giữ nguyên `message_id`* → nhận **`HTTP 200 OK` (`status: DUPLICATE_SKIPPED`)**.
   - Sửa `amount: -500` → bấm **Execute** → nhận **`HTTP 422 Unprocessable Entity`**.
   - Quay lại Terminal bấm **`Ctrl + C`** để tắt `uvicorn` ngay, giải phóng cổng `8000`.
   - *(Nếu muốn gõ tay bằng `curl` thay Swagger UI, dùng 3 lệnh ở Nhóm 3 mục Cheatsheet).*
2. **Bên trong code đang hoạt động thế nào:**
   - FastAPI kiểm tra schema Pydantic `FeeMessage` (`common/schemas.py`): `message_id` phải là UUID hợp lệ, `amount` kiểu `Decimal` phải `> 0`. Sai sẽ kích hoạt `@app.exception_handler(RequestValidationError)` trong `finance/api.py`, ghi log `INVALID_PAYLOAD` ngoài event loop bằng `run_in_threadpool` rồi trả `HTTP 422`.
   - Hợp lệ thì `create_fee()` ngủ `50 ms` giả lập xử lý, gọi `save_fee_and_log()` ghi `fees` + `integration_log` trong cùng 1 transaction; gặp lỗi MySQL `1062` (trùng `message_id`) thì trả về `HTTP 200` với `status="DUPLICATE_SKIPPED"`.
3. **Tại sao phải làm bước này trước khi chạy script:**
   - Giúp giảng viên nhìn thấy trực diện **request/response JSON thật** của REST API, thấy ngay độ phản hồi tức thì (`201`, `200`, `422`) mà không nghĩ toàn bộ hệ thống chỉ là script đen trắng in sẵn text.
   - Bắt buộc nhấn `Ctrl+C` tắt `uvicorn` ngay sau Bước 0 để `start_api` trong `T1` có quyền khởi động và điều khiển vòng đời tiến trình API sạch sẽ.
4. **Nếu làm khác thì sao:**
   - Nếu không validate bằng Pydantic (`gt=0`, UUID check) ở tầng API mà để lọt xuống MySQL `CHECK (amount > 0)`, server dễ văng `HTTP 500 Internal Server Error` thay vì lỗi client rõ nghĩa `HTTP 422`.
   - Nếu quên `Ctrl+C` tắt `uvicorn`, sang `T1` hàm `assert_api_port_free()` sẽ chặn lại báo `Port 127.0.0.1:8000 is already in use`.
5. **Liên hệ kiến thức RIPT1305:**
   - *Tiết 4 (tr. 24–25, 65–67):* **Application Interface Level Integration & Interface Processing** — giao tiếp qua hợp đồng API (OpenAPI/JSON Schema) giúp che giấu schema nội bộ của MySQL phía sau.
6. **Lời thoại mẫu (TV2):**
   > "Trước khi chạy bộ kiểm thử tự động, em xin phép mở nhanh dịch vụ `Finance API` để thử gọi trực tiếp một request tạo học phí. Trên Swagger UI: lần gửi đầu tiên API trả về `201 Created` kèm đủ 3 mốc thời gian; khi em cố tình gửi lại đúng `message_id` đó, khóa chống lặp trả `200 DUPLICATE_SKIPPED` chứ không tạo thêm khoản thu; còn khi em nhập `amount = -500`, Pydantic chặn ngay từ cửa ngõ với `HTTP 422`. Bây giờ em tắt tiến trình API thủ công này (`Ctrl+C`) để bước vào kịch bản T1."

---

### Kịch bản T1 — Finance chạy bình thường, Đồng bộ REST API (~50 giây)

1. **Lệnh thực thi & Thao tác:**
   ```bash
   bash tests/run_t1.sh
   ```
   *(Muốn gõ thủ công cho 1 request: bật `uvicorn` ở terminal 1, terminal 2 chạy `.venv/bin/python -m academic.client_sync --count 1 --scenario MANUAL`).*
2. **Bên trong `run_t1.sh` đang làm gì & Cơ chế hoạt động:**
   - `ensure_infra`: đảm bảo Docker MySQL + RabbitMQ đang chạy và khỏe (`db_helper.py --wait-infra`).
   - `db_helper.py --add-unique --reset-scenario T1_SYNC_1 --reset-scenario T1_SYNC_100`: đảm bảo index `uq_fees_message_id` đang bật và xóa dữ liệu cũ của 2 kịch bản T1 để đo sạch.
   - `start_api 50`: gọi helper trong `tests/_common.sh`, kiểm tra cổng `8000` trống, bật `uvicorn finance.api:app` chạy nền với `FINANCE_DELAY_MS=50` và poll `/health` tới khi trả `200`. Khi script kết thúc (kể cả lỗi), `trap cleanup EXIT` tự động `kill` tiến trình API này.
   - **T1a:** chạy `academic.client_sync --count 1` gửi 1 HTTP `POST /api/fees` tuần tự; in chi tiết dòng `academic_db.send_log` và `finance_db.integration_log` để thầy cô thấy đủ 3 mốc `sent_at`, `received_at`, `processed_at`.
   - **T1b:** chạy `academic.client_sync --count 100` gửi 100 request tuần tự dùng `requests.Session()` (tái sử dụng kết nối TCP Keep-Alive, tránh tốn chi phí bắt tay TCP lại 100 lần); khẳng định đúng `fees=100`, `logs=100`, `SUCCESS=100`.
3. **Tại sao cần phải làm như thế:**
   - Đặt `FINANCE_DELAY_MS=50` mô phỏng độ trễ nghiệp vụ + I/O thực tế bên Finance (kiểm tra công nợ, sinh hóa đơn) để bộc lộ rõ tác động của cơ chế **đợi đồng bộ (blocking)** ở lô 100 yêu cầu.
   - Phải reset sạch scenario trước khi đo để tránh lẫn bản ghi các lần chạy trước làm sai số liệu `avg/P50/P95`.
4. **Nếu làm khác thì sao:**
   - Nếu không tái sử dụng `requests.Session()` mà mở kết nối TCP mới cho mỗi request trong 100 request, số liệu SYNC sẽ cộng thêm chi phí handshake TCP cho mỗi lần gọi.
   - Nếu không đồng bộ đồng hồ (chạy khác máy mà lệch NTP), giá trị `processed_at - sent_at` thậm chí có thể ra **số âm** — đó là lý do đề bài nhấn mạnh chạy trên cùng một máy và code thống nhất dùng UTC (`datetime.now(timezone.utc)`).
5. **Liên hệ kiến thức RIPT1305:**
   - *Tiết 5 (tr. 13–14):* **Synchronous Middleware** — *"là cơ chế trong đó application phải pause processing để chờ remote application trả lời."* Khi chạy 100 request liên tiếp, client bị chặn cộng dồn ~7,38 giây (`100 × ~73,8 ms`).
6. **Lời thoại mẫu (TV2):**
   > "Ở T1, script tự động bật Finance API với độ trễ giả lập `50 ms`, gửi 1 yêu cầu đơn lẻ để in ra đối chứng 2 bảng nhật ký ở hai DB, rồi gửi tiếp 100 yêu cầu liên tiếp qua REST. Thầy/cô để ý cột `ack_avg` đạt khoảng `73 ms`/request và tổng thời gian Academic phải đứng chờ để gửi xong 100 yêu cầu là hơn `7,3 giây` (`wall_ms ≈ 7379 ms`)."

---

### Kịch bản T2 — Finance chạy bình thường, Bất đồng bộ RabbitMQ (~55 giây)

1. **Lệnh thực thi & Thao tác:**
   ```bash
   bash tests/run_t2.sh
   ```
2. **Bên trong `run_t2.sh` đang làm gì & Cơ chế hoạt động:**
   - `db_helper.py --assert-no-consumers --add-unique --purge-queues --reset-scenario ...`: chắc chắn không còn consumer rác nào từ ngoài đang bám queue, làm rỗng hàng đợi để đo chính xác.
   - `start_consumer 50 0 0 0`: chạy nền `finance.consumer` với 4 tham số theo thứ tự trong `_common.sh`: `delay_ms=50`, `auto_ack=0`, `crash_before_ack=0`, `crash_during_process=0`. Bên trong `consumer.py`, Pika khai báo topology (`declare_topology`), đặt `channel.basic_qos(prefetch_count=1)` và `auto_ack=False`.
   - **T2a & T2b:** chạy `academic.publisher` (`--count 1` rồi `--count 100`). Bên trong `publisher.py`: gọi `channel.confirm_delivery()` bật *Publisher Confirms*, tạo `BasicProperties(delivery_mode=2)` (persistent) và `basic_publish(..., mandatory=True)`.
   - Vì Publisher trả về chỉ sau vài trăm mili-giây trong khi Consumer vẫn đang âm thầm xử lý 100 tin (`~14–16 tin/s`), script gọi `db_helper.py --wait-scenario T2_ASYNC_100 --expected 100 --timeout 90` để **poll bảng `integration_log` cho tới khi Consumer lưu đủ 100 bản ghi** rồi mới assert.
3. **Tại sao cần phải làm như thế:**
   - Không có `db_helper.py --wait-scenario`, script sẽ kiểm tra DB ngay lúc `publisher.py` vừa thoát (lúc đó mới có ~5 bản ghi được ghi xong) và báo sai là thiếu dữ liệu.
   - Bắt buộc gọi `channel.confirm_delivery()` trước khi publish hàng loạt: đảm bảo con số `ack_ms` (~`3,7 ms`) của Academic không phải thời gian ghi RAM mù quáng, mà là thời gian Broker **thực sự xác nhận đã tiếp nhận an toàn**.
4. **Nếu làm khác thì sao:**
   - Nếu bỏ `confirm_delivery()`, Publisher chỉ mất < `0,2 ms` đẩy vào TCP buffer cục bộ, nhưng nếu RabbitMQ vừa sập thì Academic vẫn tưởng đã gửi thành công (*false positive*).
   - Nếu bỏ `connection.sleep()` mà dùng `time.sleep()` trong `consumer.py` khi độ trễ lớn hơn heartbeat interval (30s), Pika không bơm được AMQP heartbeat frames và sẽ bị RabbitMQ ngắt kết nối TCP giữa chừng.
5. **Liên hệ kiến thức RIPT1305:**
   - *Tiết 5 (tr. 15–18, 32):* **Asynchronous Middleware & MOM** — tách biệt hoàn toàn tốc độ của nguồn (gửi xong 100 tin chỉ mất ~`0,38 giây`, nhanh gấp ~`19,7×` so với T1!) với tốc độ tiêu thụ của đích.
6. **Lời thoại mẫu (TV2):**
   > "Sang T2 với cùng 100 yêu cầu và cùng độ trễ `50 ms` tại Finance, script bật 1 `Finance Consumer` rồi cho `publisher.py` đẩy 100 thông điệp vào RabbitMQ kèm *Publisher Confirms*. Thầy/cô thấy dòng log `[Academic-ASYNC]` trả về gần như tức thì: `ack_avg` chỉ còn khoảng `3,7 ms`, toàn bộ 100 yêu cầu gửi xong trong chưa tới `0,4 giây` (`wall_ms ≈ 378 ms`). Phía sau, Consumer mất thêm gần `7 giây` nữa để tiêu hóa dần hết hàng đợi và ghi đủ 100 bản ghi vào MySQL."

---

### Kịch bản T3 — Finance ngừng hoạt động, Đồng bộ (Thất bại tức thì) (~25 giây)

1. **Lệnh thực thi & Thao tác:**
   ```bash
   bash tests/run_t3.sh
   ```
   *(Thao tác thủ công tương đương chỉ là: chắc chắn không bật `uvicorn`, rồi chạy `.venv/bin/python -m academic.client_sync --count 5 --scenario MANUAL`).*
2. **Bên trong `run_t3.sh` đang làm gì & Cơ chế hoạt động:**
   - `stop_api` + `assert_api_port_free`: bảo đảm Finance API đang tắt hoàn toàn.
   - `academic.client_sync --count 5`: thử gửi 5 yêu cầu REST `POST http://127.0.0.1:8000/api/fees`. Hàm `session.post(...)` ném ngoại lệ `requests.exceptions.ConnectionError` (`Connection refused`).
   - `client_sync.py` bắt ngoại lệ đó, ghi `send_status='CONN_REFUSED'` vào `academic_db.send_log`, và assert chứng minh `send_ok=0, send_fail=5, fees=0, logs=0` (bên Finance không hề hay biết có 5 sinh viên vừa gửi yêu cầu).
3. **Tại sao cần phải làm như thế:**
   - Chứng minh trực tiếp điểm yếu cố hữu của tích hợp đồng bộ: khi dịch vụ nhận tắt (bảo trì, quá tải, crash), yêu cầu nghiệp vụ lập tức thất bại và **thất thoát** ở phía Finance nếu nguồn không tự lưu hàng đợi retry.
4. **Nếu làm khác thì sao:**
   - Nếu `client_sync` tự cài vòng retry vô hạn tại chỗ, tiến trình web của Academic vẫn bị treo giữ kết nối (*thread starvation*), dẫn tới sập dây chuyền (*cascading failure*) sang hệ thống Đào tạo.
5. **Liên hệ kiến thức RIPT1305:**
   - *Slide Tiết 4 (tr. 10–12, 28):* **Temporal Coupling & Cascading Failure** — câu hỏi trong slide của thầy: *"Nếu Finance bị lỗi trong lúc sinh viên đăng ký học phần thì hệ thống phải làm gì?"* T3 cho thấy nếu dùng SYNC thuần thì đăng ký bị nghẽn hoặc mất dữ liệu liên thông.
6. **Lời thoại mẫu (TV2):**
   > "Bây giờ đến luận điểm đầu tiên: **tính sẵn sàng khi Finance ngừng**. Ở T3, em cố tình tắt hoàn toàn `Finance API` rồi để Academic gửi 5 yêu cầu REST. Kết quả `5/5` yêu cầu lỗi ngay `CONN_REFUSED` nằm bên `academic_db.send_log`, còn `finance_db` nhận về con số `0` tròn trĩnh."

---

### Kịch bản T4 — Finance ngừng hoạt động, Bất đồng bộ (`--pause` + RabbitMQ UI `Ready = 20`) (~1 phút 15 giây)

1. **Lệnh thực thi & Thao tác (ĐÂY LÀ ĐIỂM NHẤN TRỰC QUAN NHẤT DEMO):**
   ```bash
   bash tests/run_t4.sh --pause
   ```
   - Khi terminal hiện dòng:
     `>>> Open RabbitMQ Management UI (http://localhost:15672) -> Queues -> fee.create (Ready = 20).`
     và tạm dừng chờ bấm `Enter`:
   - **Alt-Tab sang Chrome** (`127.0.0.1:15672/#/queues`) → chỉ cho giảng viên xem cột **`Ready = 20`**, **`Unacked = 0`**, **`Total = 20`** trên hàng đợi `fee.create` (và click vào `fee.create` -> *Get messages* nếu giảng viên muốn soi payload JSON bên trong).
   - **Alt-Tab quay lại Terminal** → nhấn **`Enter`** để `run_t4.sh` tiếp tục bật lại `Finance Consumer` và rút cạn 20 tin vào DB.
2. **Bên trong `run_t4.sh --pause` đang làm gì & Cơ chế hoạt động:**
   - Step 1: `stop_consumer` + `--assert-no-consumers` bảo đảm không có Consumer nào chạy. Cho `academic.publisher --count 20` gửi 20 thông điệp vào RabbitMQ; Assert độ sâu hàng đợi `Ready == 20`.
   - Vì có cờ `--pause`, script dừng tại lệnh `read -r -p` để nhóm trình diễn giao diện RabbitMQ Management UI trực tiếp.
   - Step 2 (sau khi nhấn `Enter`): gọi `start_consumer 50 0 0 0` bật Consumer lên; RabbitMQ đẩy lần lượt từng tin (nhờ `prefetch=1`) cho Consumer ghi MySQL; script đợi đủ 20 bản ghi rồi assert `fee.create` về `Ready == 0` và `fees=20, logs=20, SUCCESS=20`.
3. **Tại sao cần phải làm như thế:**
   - Cờ `--pause` giúp giữ nguyên trạng thái `Ready = 20` trên giao diện web cho thầy/cô mắt thấy tai nghe trước khi Consumer khởi động lại và xử lý sạch sẽ không rơi rớt một tin nào.
4. **Nếu làm khác thì sao:**
   - Nếu không có Broker làm vùng đệm trung gian (tức quay về SYNC), toàn bộ 20 sinh viên thao tác trong thời gian Finance bảo trì đều nhận lỗi như T3.
   - Nếu quên bước `Publisher Confirm` mà Broker chưa mở, `publisher` cũng sẽ không ghi nhầm `PUBLISHED_CONFIRMED`.
5. **Liên hệ kiến thức RIPT1305:**
   - *Slide Tiết 5 (tr. 15–18, 22):* Câu hỏi trực tiếp trên slide Tiết 5 tr. 22: *"Nếu hệ thống đích đang down, nguồn có thể gửi thông báo vào queue trước không?"* — **T4 chính là lời giải thực tế hoàn hảo cho câu hỏi đó nhờ Temporal & Spatial Decoupling.**
6. **Lời thoại mẫu (TV2):**
   > "Trái ngược hoàn toàn với T3, ở T4 em cho dừng hoàn toàn `Finance Consumer` nhưng hệ thống vẫn nhận 20 yêu cầu từ Academic. Thầy/cô thấy trên terminal tất cả 20 tin đều nhận xác nhận từ RabbitMQ; và em đã dừng script tại đây để mở sang trình duyệt RabbitMQ Management UI: hàng đợi `fee.create` đang giữ an toàn đúng **20 thông điệp ở cột Ready**. Giờ em quay lại terminal bấm Enter để khởi động lại Finance Consumer — lập tức toàn bộ 20 bản ghi được xử lý bù đủ `20/20`, không mất tin nào."

---

### Kịch bản T5 — Khởi động lại Broker (`docker compose restart rabbitmq`) (~45 giây)

1. **Lệnh thực thi & Thao tác:**
   ```bash
   bash tests/run_t5.sh
   ```
   *(Bước thủ công tương đương: chạy `docker compose restart rabbitmq` sau khi publish 5 tin lúc Consumer tắt).*
2. **Bên trong `run_t5.sh` đang làm gì & Cơ chế hoạt động:**
   - Step 1: Consumer đang tắt; `publisher.py` gửi 5 tin (đã cấu hình `durable=True` ở hàng đợi và `delivery_mode=2` ở tin nhắn) → Assert hàng đợi có `5` tin.
   - Step 2: Thực thi lệnh thật `docker compose restart rabbitmq` (tắt hoàn toàn tiến trình Erlang/RabbitMQ container và bật lại!), đợi healthcheck xanh (`db_helper.py --wait-infra`), rồi truy vấn HTTP Management API kiểm tra lại `--queue-depth fee.create` → vẫn còn nguyên **`5`**.
   - Step 3: Bật Consumer để xử lý đủ `5/5` bản ghi vào `finance_db.fees`.
3. **Tại sao cần phải làm như thế:**
   - Chứng minh luận điểm thứ hai của đề bài: dữ liệu không chỉ nằm trên RAM của Broker (nếu chỉ trên RAM thì restart Broker là mất trắng), mà được ghi xuống đĩa trong Docker volume `rabbitmq_data`.
4. **Nếu làm khác thì sao (rất hay bị hỏi lúc bảo vệ):**
   - **Nếu chỉ bật `durable=True` nhưng quên `delivery_mode=2` (mặc định là `1` - transient):** sau khi `docker compose restart rabbitmq`, hàng đợi `fee.create` vẫn tồn tại nhưng **trống rỗng (0 tin)** vì tin nhắn chỉ nằm trên RAM!
   - **Nếu chỉ bật `delivery_mode=2` nhưng queue là non-durable (`durable=False`):** sau khi restart, chính cái hàng đợi bị xóa mất nên tin nhắn bên trong cũng biến mất theo!
   - Cần **cả 3 yếu tố**: Queue `durable=True` + Message `delivery_mode=2` + Volume lưu trữ không bị xóa.
5. **Liên hệ kiến thức RIPT1305:**
   - *Slide Tiết 5 (tr. 32, 42):* Độ tin cậy của *Message-Oriented Middleware (MOM)* phụ thuộc trực tiếp vào khả năng lưu bền (*store-and-forward durability*) của Broker.
6. **Lời thoại mẫu (TV2):**
   > "Có người sẽ thắc mắc: trong lúc `Ready = 20` như T4 mà chính container RabbitMQ bị sập hoặc khởi động lại thì sao? Ở T5, em gửi 5 tin vào queue khi Consumer tắt, rồi chạy thẳng lệnh `docker compose restart rabbitmq`. Nhờ cấu hình kép `durable=True` cho queue và `delivery_mode=2` cho message kết hợp Docker volume, sau khi Broker khởi động lại vẫn còn nguyên `5/5` tin, và Consumer bật lên sau đó lưu đủ 5 khoản học phí."

---

### Kịch bản T6 & T7 — Thí nghiệm Có kiểm soát Xử lý lặp (`CRASH_BEFORE_ACK=1`) và Chống lặp (`UNIQUE`) (~1 phút 10 giây)

1. **Lệnh thực thi & Thao tác:**
   ```bash
   bash tests/run_t6.sh
   bash tests/run_t7.sh
   ```
   *(Thao tác thủ công tương đương: chạy consumer bằng `CRASH_BEFORE_ACK=1 FINANCE_DELAY_MS=50 .venv/bin/python -u -m finance.consumer`, publish 1 tin, đợi nó tự văng ra rồi chạy lại consumer thường).*
2. **Bên trong `run_t6.sh` và `run_t7.sh` đang làm gì & Cơ chế hoạt động:**
   - **`run_t6.sh` (Thí nghiệm có kiểm soát — minh họa hậu quả khi THIẾU Idempotency):**
     - `--drop-unique`: tạm gỡ index `uq_fees_message_id` trên `finance_db.fees` (chỉ phục vụ thí nghiệm; script cài bẫy `EXTRA_CLEANUP="t6_restore_unique"` để luôn khôi phục `UNIQUE` kể cả khi bấm Ctrl+C!).
     - Step 1–3: Bật Consumer với `CRASH_BEFORE_ACK=1`. Khi nhận 1 tin từ `publisher.py`, `consumer.py` thực hiện `save_fee_and_log()` ghi DB và `conn.commit()` thành công, nhưng ở dòng 187 (`finance/consumer.py`) nó kiểm tra `if crash_before_ack and not redelivered: os._exit(1)` — **chết ngay lập tức bằng `os._exit(1)` trước khi gửi `ch.basic_ack(...)`**!
     - Step 4: Khi kết nối TCP của Consumer đứt mà Broker chưa nhận `basic_ack`, RabbitMQ đánh dấu cờ `redelivered=True` và giao lại đúng tin đó cho Consumer mới khởi động lại (`CRASH_BEFORE_ACK=0`). Vì đang gỡ `UNIQUE`, Consumer chèn thêm **dòng thứ 2 giống hệt `message_id`** (`fees=2`, `integration_log` có 1 `SUCCESS` + 1 `REDELIVERED`).
     - Step 5: `db_helper.py --snapshot-fees` lưu bằng chứng, in 2 dòng trùng ra màn hình rồi `--add-unique` khôi phục ngay ràng buộc `UNIQUE`.
   - **`run_t7.sh` (Thiết kế chuẩn — CÓ Idempotency `UNIQUE(message_id)`):**
     - Lặp lại y hệt kịch bản crash trước ack ở trên nhưng giữ nguyên `UNIQUE(message_id)`.
     - Khi Consumer mới nhận lại tin (`redelivered=True`), hàm `save_fee_and_log()` trong `finance/db.py` thử `INSERT INTO fees`, MySQL ném `IntegrityError` mã lỗi **`1062`**. Consumer thực hiện `conn.rollback()` toàn bộ Transaction 1, mở Transaction 2 chỉ ghi dòng `DUPLICATE_SKIPPED` vào `integration_log` rồi gọi `basic_ack` để xóa tin khỏi queue. Kết quả: **`fees = 1`** duy nhất!
3. **Tại sao cần phải làm như thế:**
   - Chứng minh rõ luận điểm thứ ba: RabbitMQ không phải *exactly-once* mà là *at-least-once*. Chuyện xử lý lặp không phải lý thuyết suông mà xảy ra thật mỗi khi Consumer chết giữa ranh giới `commit DB` và `basic_ack`.
   - Tách Transaction 1 (`fees` + log) và Transaction 2 (`DUPLICATE_SKIPPED` sau `rollback()`) bảo đảm dữ liệu hai bảng không bao giờ lệch nhau.
   - Dùng `os._exit(1)` thay vì `sys.exit(1)` hoặc `raise Exception`: vì `sys.exit(1)` có thể bị khối `try...except`/`finally` hoặc handler đóng kênh cleanly dọn dẹp, còn `os._exit(1)` mô phỏng đúng cái chết đột ngột (mất điện / `SIGKILL` / OOM kill) ngắt kết nối TCP ngay lập tức!
4. **Nếu làm khác thì sao:**
   - Nếu sau lỗi `1062` mà gọi `basic_nack(requeue=True)` thay vì `basic_ack`, tin nhắn trùng lặp sẽ bị đẩy quay lại hàng đợi lặp đi lặp lại vô tận.
   - Nếu không bắt lỗi `1062` để ghi `DUPLICATE_SKIPPED` và ack, hệ thống cũng treo vòng lặp vô tận trên bản tin trùng.
5. **Liên hệ kiến thức RIPT1305:**
   - *Slide Tiết 1 (tr. 19) & Tiết 4 (tr. 26–28):* Tích hợp đúng nghĩa đòi hỏi bảo toàn **tính đúng đắn nghiệp vụ** (*Semantic Integrity / Idempotency*) chứ không dừng ở chuyện truyền đủ gói tin mạng.
6. **Lời thoại mẫu (TV2):**
   > "Hai kịch bản T6 và T7 giải quyết câu hỏi hóc búa nhất của hàng đợi bất đồng bộ: *nếu Consumer vừa ghi xong xuống MySQL mà mất điện trước khi gửi `basic_ack` cho RabbitMQ thì sao?* Ở T6, em thực hiện thí nghiệm có kiểm soát — tạm gỡ `UNIQUE(message_id)` và bật cờ `CRASH_BEFORE_ACK=1`. Consumer ghi xong bản ghi thứ nhất, lập tức chết bằng `os._exit(1)`. Broker thấy chưa có ack nên giao lại tin với `redelivered=True`, tạo ra **2 bản ghi học phí trùng nhau** trên DB trước khi script khôi phục `UNIQUE`. Sang T7 với đúng thiết kế chuẩn có `UNIQUE(message_id)`, lần giao lại bị MySQL chặn bằng lỗi `1062`, code tự `rollback`, ghi log `DUPLICATE_SKIPPED` và `basic_ack` — giữ đúng 1 khoản học phí duy nhất."

---

### Kịch bản T8 — Dữ liệu sai định dạng, DLQ (`fee.create.dlq Ready = 3`) & HTTP 422 (~1 phút)

1. **Lệnh thực thi & Thao tác:**
   ```bash
   bash tests/run_t8.sh
   ```
   - Sau khi `run_t8.sh` chạy xong, **Alt-Tab sang Chrome (`127.0.0.1:15672/#/queues`)** và chỉ vào dòng thứ hai **`fee.create.dlq` đang hiện `Ready = 3`**, trong khi hàng đợi chính `fee.create` là `0`.
2. **Bên trong `run_t8.sh` đang làm gì & Cơ chế hoạt động:**
   - Bật cả Finance API và Finance Consumer.
   - **Step 1 & 2 (Nhánh ASYNC):** `publisher.py --raw-json` cố tình bỏ qua Pydantic ở phía client để gửi thẳng 3 bản tin hỏng qua RabbitMQ: (1) `{bad json` (lỗi cú pháp JSON), (2) thiếu trường `amount`, (3) `amount = -500`; ngay sau đó gửi 1 tin hợp lệ thứ 4.
     - Trên RabbitMQ: Broker **chỉ đóng vai trò vận chuyển, không kiểm tra schema JSON**, nên trả `Publisher Confirm` cho cả 4/4 tin (`Academic OK = 4`).
     - Tại `consumer.py`: 3 tin đầu văng `json.JSONDecodeError` hoặc `ValidationError`; Consumer ghi log `INVALID_PAYLOAD` rồi gọi **`ch.basic_nack(delivery_tag=..., requeue=False)`**. Nhờ queue `fee.create` được khai báo sẵn tham số `x-dead-letter-exchange: fee.dlx`, RabbitMQ tự động định tuyến cả 3 tin hỏng sang `fee.create.dlq`. Consumer **không bị crash** mà tiếp tục xử lý tin #4 hợp lệ (`fees = 1`).
   - **Step 3 (Nhánh SYNC):** gửi 3 payload lỗi (thiếu trường, `amount=-500`, UUID không hợp lệ) qua REST API → FastAPI bắt ngay và trả `HTTP 422` cả 3 lần (`fees = 0`, `INVALID_PAYLOAD = 3`).
3. **Tại sao cần phải làm như thế:**
   - Trong thực tế, dữ liệu lỗi (*poison pill*) chắc chắn sẽ xuất hiện khi nâng cấp phiên bản giữa các phân hệ. Cần chứng minh Consumer biết cách cô lập tin lỗi ra DLQ để dây chuyền xử lý chính không bao giờ bị ách tắc, đồng thời đối chiếu sự khác biệt với REST (báo lỗi ngay `422` cho người gọi).
4. **Nếu làm khác thì sao (rất hay được hỏi):**
   - Nếu Consumer ném lỗi không bắt `try/except`: tiến trình Consumer chết sập, Broker gửi lại chính tin lỗi đó cho Consumer mới rồi chết tiếp (*Crash Loop*)!
   - Nếu bắt lỗi nhưng gọi `basic_nack(requeue=True)`: tin lỗi quay về đầu queue, Consumer lấy lại ngay, lỗi tiếp, quay về lại → **vòng lặp vô tận 100% CPU**, chặn đứng mọi tin hợp lệ phía sau (như tin #4).
5. **Liên hệ kiến thức RIPT1305:**
   - *Slide Tiết 4 (tr. 24) & Tiết 5 (tr. 37):* Xử lý sai lệch định dạng / *application semantics* tại điểm tích hợp và cơ chế kênh thông điệp không hợp lệ (*Invalid Message Channel / Dead-Letter Channel* trong EIP).
6. **Lời thoại mẫu (TV2):**
   > "Sang T8, em gửi 3 thông điệp 'thuốc độc' (JSON hỏng, thiếu `amount`, `amount` âm) xen trước 1 thông điệp hợp lệ. Nhìn trên màn hình, RabbitMQ chỉ làm Broker nên xác nhận nhận cả 4 tin (`Academic OK=4`), nhưng Consumer đã bắt `ValidationError`, ghi log `INVALID_PAYLOAD`, gọi `basic_nack(requeue=False)` đẩy 3 tin rác sang Dead-Letter Queue và **vẫn sống khỏe** để lưu tin hợp lệ thứ 4. Em chuyển nhanh sang trình duyệt RabbitMQ UI: thầy/cô thấy rõ hàng đợi `fee.create.dlq` đang giữ đúng **3 tin lỗi**, tách bạch khỏi hàng đợi chính."

---

### Kịch bản T9 — So sánh `AUTO_ACK=1` vs `AUTO_ACK=0` khi Crash giữa lô 5 tin (~55 giây)

1. **Lệnh thực thi & Thao tác:**
   ```bash
   bash tests/run_t9.sh
   ```
2. **Bên trong `run_t9.sh` đang làm gì & Cơ chế hoạt động:**
   - **Part A (`AUTO_ACK=1`):**
     - Consumer tắt, gửi sẵn **5 tin** vào `fee.create` (`queue_depth == 5`).
     - Bật Consumer với `AUTO_ACK=1`, `CRASH_DURING_PROCESS=1`, `delay_ms=400`. Theo đúng chuẩn giao thức AMQP 0-9-1, khi `auto_ack=True`, **`prefetch_count=1` bị RabbitMQ bỏ qua hoàn toàn**: Broker **đẩy ồ ạt cả 5 tin xuống TCP socket của Consumer và xóa ngay lập tức khỏi queue**!
     - Consumer mới ngủ `400 ms` ở tin #1 rồi kích hoạt `CRASH_DURING_PROCESS=1` (`os._exit(1)` trước `save_fee_and_log()`). Sau đó bật Consumer sạch kiểm tra lại: `queue_depth == 0`, **`fees = 0/5`** — **mất trắng cả lô 5/5 tin!**
   - **Part B (`AUTO_ACK=0`):**
     - Gửi lại **5 tin** khi Consumer tắt, bật Consumer với `AUTO_ACK=0`, `CRASH_DURING_PROCESS=1`, `delay_ms=200`. Vì có manual ack, `prefetch_count=1` có hiệu lực: Broker chỉ giao **duy nhất tin #1**, giữ nguyên 4 tin còn lại trên queue.
     - Consumer crash ở tin #1 trước khi commit DB → Broker giao lại tin #1 (`REDELIVERED=1`) rồi giao lần lượt 4 tin sau (`SUCCESS=4`) → cứu trọn **`5/5` bản ghi**!
3. **Tại sao cần phải làm như thế:**
   - Giải đáp dứt điểm lý do thực tế không bao giờ dùng `auto_ack=True` cho các nghiệp vụ tài chính/học phí, và chứng minh vì sao `delay=400ms` giúp tái hiện trọn vẹn hiện tượng đẩy lô trước khi tiến trình kịp thoát.
4. **Nếu làm khác thì sao:**
   - Dùng `auto_ack=True` trong hệ thống thực tế đồng nghĩa bất kỳ lúc nào server bị restart, OOM kill hoặc deploy phiên bản mới, toàn bộ tin đang nằm trong bộ đệm RAM/socket của Consumer đều bay hơi không dấu vết.
5. **Liên hệ kiến thức RIPT1305:**
   - *Tiết 5 (tr. 32 & 42):* Điểm cốt lõi phân biệt hệ thống nhắn tin *Best-effort* (gửi xong là xóa) với *Reliable Messaging* (chỉ xóa khi đích xác nhận xử lý nghiệp vụ thành công).
6. **Lời thoại mẫu (TV2):**
   > "Kịch bản cuối cùng T9 trả lời câu hỏi: *tại sao phải khổ sở cài `auto_ack=False` và `prefetch_count=1`?* Em gửi cùng lúc 5 thông điệp vào queue, rồi bật Consumer bị cài crash giữa lúc xử lý. Ở Phần A với `AUTO_ACK=1`, theo chuẩn AMQP 0-9-1 `prefetch` bị vô hiệu hóa, RabbitMQ tống cả 5 tin xuống socket rồi xóa sạch trên queue — Consumer sập ở tin đầu tiên là **mất trắng cả 5/5 tin (`fees=0`)**. Còn ở Phần B chỉ cần đổi sang `AUTO_ACK=0`, Broker giữ 4 tin sau trên hàng đợi và giao lại tin #1, phục hồi nguyên vẹn **`5/5` bản ghi**."

---

### Bước chốt Demo (~45 giây): Xuất báo cáo số liệu Benchmark tại chỗ

1. **Lệnh thực thi:**
   ```bash
   .venv/bin/python tests/report.py
   ```
2. **Bên trong `report.py` đang làm gì:**
   - Truy vấn toàn bộ số liệu mới nhất vừa đo được trong ngày từ `academic_db.send_log`, `finance_db.fees`, `finance_db.integration_log` và `.t6_snapshot.json`, tính toán trung bình / `P50` / `P95` / `wall_ms`, in ra màn hình Terminal 2 bảng tổng hợp + xuất cập nhật vào `docs/benchmark_report.md` và `docs/benchmark_data.csv`.
3. **Lời thoại chuyển vai sang TV3:**
   > "Đây là bảng kết quả thực đo vừa chạy trực tiếp xong trên máy. Em xin mời **TV3** phân tích sâu các chỉ số này và kết luận bảng đánh đổi kiến trúc."

---

## Phần 3: Bảng Cheatsheet toàn tập lệnh (Copy–Paste sẵn khi Demo & Chữa cháy)

### Nhóm 1: Hạ tầng Docker Compose & Kiểm tra sức khỏe

| Mục đích | Câu lệnh |
| :--- | :--- |
| Khởi động MySQL 8.0 + RabbitMQ 3.13 | `docker compose up -d` |
| Xem trạng thái container (`healthy`) | `docker compose ps` |
| Chờ & xác nhận DB/user/RabbitMQ sẵn sàng | `.venv/bin/python tests/db_helper.py --wait-infra` |
| Kiểm tra cổng `8000` đang rảnh chưa | `ss -tlnp \| grep 8000 \|\| echo "FREE"` |
| Xóa sạch volume để init lại SQL từ đầu | `docker compose down -v && docker compose up -d` |

### Nhóm 2: Bộ Script kiểm thử chuẩn T1–T9 & Báo cáo

| Kịch bản / Tác vụ | Câu lệnh |
| :--- | :--- |
| **T1** (SYNC 1 & 100 req) | `bash tests/run_t1.sh` |
| **T2** (ASYNC 1 & 100 msg) | `bash tests/run_t2.sh` |
| **T3** (SYNC khi Finance API tắt) | `bash tests/run_t3.sh` |
| **T4** (ASYNC khi Consumer tắt — có dừng xem UI) | `bash tests/run_t4.sh --pause` |
| **T5** (Restart RabbitMQ giữ tin bền vững) | `bash tests/run_t5.sh` |
| **T6** (Thí nghiệm tạm gỡ `UNIQUE`, `CRASH_BEFORE_ACK=1`) | `bash tests/run_t6.sh` |
| **T7** (Bật `UNIQUE(message_id)` → `DUPLICATE_SKIPPED`) | `bash tests/run_t7.sh` |
| **T8** (3 tin sai định dạng → DLQ & REST `422`) | `bash tests/run_t8.sh` |
| **T9** (Lô 5 tin: `AUTO_ACK=1` vs `AUTO_ACK=0`) | `bash tests/run_t9.sh` |
| Chạy tuần tự cả `T1` → `T9` một mạch | `bash tests/run_all.sh` |
| Sinh bảng số liệu & CSV mới nhất | `.venv/bin/python tests/report.py` |

### Nhóm 3: Lệnh gõ thủ công (Manual CLI) cho bước đơn giản / Giảng viên yêu cầu thử nóng

| Tình huống trình diễn thủ công | Câu lệnh |
| :--- | :--- |
| Bật Finance API thủ công (`50 ms`) | `FINANCE_DELAY_MS=50 .venv/bin/python -m uvicorn finance.api:app --host 127.0.0.1 --port 8000` |
| Bật Consumer chuẩn thủ công (`auto_ack=0`) | `FINANCE_DELAY_MS=50 AUTO_ACK=0 .venv/bin/python -u -m finance.consumer` |
| Bật Consumer giả lập crash trước ack | `FINANCE_DELAY_MS=50 AUTO_ACK=0 CRASH_BEFORE_ACK=1 .venv/bin/python -u -m finance.consumer` |
| Bật Consumer mất tin (`AUTO_ACK=1` + crash) | `FINANCE_DELAY_MS=400 AUTO_ACK=1 CRASH_DURING_PROCESS=1 .venv/bin/python -u -m finance.consumer` |
| Gửi `1` (hoặc `N`) yêu cầu SYNC thủ công | `.venv/bin/python -m academic.client_sync --count 1 --scenario MANUAL` |
| Gửi `1` (hoặc `N`) thông điệp ASYNC thủ công | `.venv/bin/python -m academic.publisher --count 5 --scenario MANUAL` |
| Gửi REST hợp lệ (`HTTP 201`) bằng `curl` | `curl -i -X POST http://127.0.0.1:8000/api/fees -H "Content-Type: application/json" -d '{"message_id":"11111111-1111-4111-8111-111111111111","student_id":"SV001","course_id":"IT101","amount":2500000,"created_at":"2026-12-01T01:00:00Z","scenario":"MANUAL"}'` |
| Gửi lại đúng UUID trên (`HTTP 200 DUPLICATE_SKIPPED`) | *(Chạy lại đúng câu lệnh `curl` ở trên thêm 1 lần nữa)* |
| Gửi payload âm (`HTTP 422`) bằng `curl` | `curl -i -X POST http://127.0.0.1:8000/api/fees -H "Content-Type: application/json" -d '{"message_id":"11111111-1111-4111-8111-111111111112","student_id":"SV001","course_id":"IT101","amount":-500,"created_at":"2026-12-01T01:00:00Z","scenario":"MANUAL"}'` |
| Restart RabbitMQ thủ công & xem log | `docker compose restart rabbitmq && .venv/bin/python tests/db_helper.py --wait-infra` |
| Kiểm tra độ sâu queue trực tiếp trên host | `.venv/bin/python tests/db_helper.py --queue-depth fee.create` |

### Nhóm 4: Truy vấn MySQL trực tiếp (khi Giảng viên muốn xem tận mắt bảng DB)

| Tác vụ soi DB | Câu lệnh |
| :--- | :--- |
| Xem 10 dòng mới nhất ở `finance_db.fees` | `docker exec -i bai06-mysql mysql -uroot -prootpass -D finance_db -e "SELECT fee_id, message_id, student_id, course_id, amount, processed_mode, scenario FROM fees ORDER BY fee_id DESC LIMIT 10;"` |
| Xem log 3 mốc thời gian & status | `docker exec -i bai06-mysql mysql -uroot -prootpass -D finance_db -e "SELECT log_id, message_id, scenario, mode, status, redelivered, sent_at, received_at, processed_at FROM integration_log ORDER BY log_id DESC LIMIT 10;"` |
| Xem log bên Academic (`CONN_REFUSED` ở T3) | `docker exec -i bai06-mysql mysql -uroot -prootpass -D academic_db -e "SELECT id, message_id, scenario, mode, send_status, http_status, ack_ms FROM send_log ORDER BY id DESC LIMIT 10;"` |
| Chứng minh phân quyền `academic_user` vs `finance_user` | `docker exec -i bai06-mysql mysql -uroot -prootpass -e "SHOW GRANTS FOR 'academic_user'@'%'; SHOW GRANTS FOR 'finance_user'@'%';"` |
| Chứng minh chỉ mục `UNIQUE(message_id)` đang bật | `docker exec -i bai06-mysql mysql -uroot -prootpass -D finance_db -e "SHOW INDEX FROM fees WHERE Key_name='uq_fees_message_id';"` |

### Nhóm 5: Cứu hộ sự cố tại chỗ (Troubleshooting)

| Sự cố có thể gặp trên lớp | Cách xử lý nhanh trong 5 giây |
| :--- | :--- |
| **Cổng `8000` đang bị kẹt** (do quên tắt `uvicorn` thủ công) | `fuser -k 8000/tcp` (hoặc tìm PID bằng `ss -tlnp \| grep 8000` rồi `kill <PID>`) |
| **`--assert-no-consumers` báo vẫn còn Consumer chạy ngầm** | `pkill -f "finance.consumer"` |
| **RabbitMQ báo lỗi `406 PRECONDITION_FAILED`** (do queue cũ không khớp tham số DLX) | `.venv/bin/python tests/db_helper.py --delete-queues` |
| **Bấm `Ctrl+C` ngang giữa T6 nên DB vẫn thiếu `UNIQUE`** | `.venv/bin/python tests/db_helper.py --add-unique` |
| **Muốn dọn sạch mọi dữ liệu thử nghiệm về 0 để chạy lại từ đầu** | `.venv/bin/python tests/db_helper.py --add-unique --purge-queues --reset-all` |
| **Màn hình/Mạng lag không bật nổi Docker hoặc trình duyệt** | Mở sẵn thư mục dự phòng [docs/screenshots/](screenshots/) (đủ toàn bộ ảnh chụp `01`–`15` fullscreen đã xác thực) để chiếu song song. |

---

## Phần 4: Ngân hàng 15 Câu hỏi Q&A Bảo vệ Thường gặp & Đáp án chuẩn

### Câu 1 (TV1): *Tại sao nhóm em lại tách 2 database `academic_db` và `finance_db` trong cùng một MySQL server thay vì dùng chung 1 DB? Việc dùng chung 1 server MySQL có bị coi là vi phạm tính độc lập không?*
- **Trả lời chuẩn:** Nhóm em cố tình tách thành 2 schema độc lập kèm 2 user phân quyền tối thiểu (`academic_user` chỉ chạm được `academic_db`, `finance_user` chỉ chạm được `finance_db`) để tái hiện đúng mô hình tránh **Shared Database anti-pattern** (Slide Tiết 5 tr. 40: *hai hệ thống cùng chọc 1 DB sẽ bị tight coupling về schema và vi phạm Data Ownership ở Tiết 2 tr. 66*). Trên thực tế triển khai hai database chỉ cần trỏ `ACADEMIC_DB_HOST` và `MYSQL_HOST` trong `.env` sang 2 máy chủ vật lý khác nhau mà **không phải sửa một dòng code Python nào**.

### Câu 2 (TV3): *Cách (i) REST API hoàn toàn có thể cài cơ chế Retry hoặc bảng hàng đợi tạm ở phía Academic khi Finance API tắt (giải quyết T3), vậy cần RabbitMQ làm gì?*
- **Trả lời chuẩn:** Nếu chỉ thêm `retry` ngay trong luồng HTTP của Academic khi Finance tắt hẳn vài chục phút, request của người dùng vẫn bị treo hết timeout, ngốn kết nối/thread (*thread pool exhaustion*). Còn nếu tự viết một bảng DB lưu hàng đợi rồi viết daemon đi quét định kỳ (*polling*) để gửi lại, thì **vô hình trung nhóm em đang tự chế lại một Message Broker thô sơ** ngay trên DB — mất thêm chi phí xử lý cạnh tranh khóa dòng (`SELECT ... FOR UPDATE`), backoff, DLQ và giám sát, trong khi RabbitMQ giải quyết chuẩn hóa sẵn ngay theo giao thức AMQP 0-9-1.

### Câu 3 (TV3): *Tại sao trong T2 (100 yêu cầu), phản hồi phía Academic cực nhanh (`3,74 ms`) nhưng độ trễ đầu–cuối `end_to_end_ms` lại lên tới `3358,15 ms`, cao hơn cả SYNC (`51,92 ms`)?*
- **Trả lời chuẩn:** Rất dễ hiểu theo nguyên lý xếp hàng:
  1. Academic đẩy 100 tin vào RabbitMQ hết chỉ `377,51 ms` (~`265 tin/giây`).
  2. Thí nghiệm cố định **1 Consumer duy nhất** với độ trễ `50 ms` + commit InnoDB (tốc độ xử lý ~`14–16 tin/giây`, tổng mất `6941,79 ms` cho 100 tin).
  3. Tin #1 xong sau ~`60 ms`, nhưng tin #100 phải đợi 99 tin phía trước xong hết mới đến lượt (~`6,9 giây`), kéo mức trung bình cộng (`avg`) từ tin #1 đến tin #100 lên `3358,15 ms` (xấp xỉ một nửa của `6942 ms`).
  4. Tổng thời gian để DB tiêu hóa xong cả lô 100 bản ghi ở ASYNC (`6941,79 ms`) vẫn tương đương/nhanh hơn SYNC (`7356,58 ms`), và nếu bật 5–10 Consumer chạy song song (*Competing Consumers*), `end_to_end_ms` sẽ giảm đi đúng 5–10 lần!

### Câu 4 (TV3): *Vì sao ở kết quả SYNC (`T1_SYNC_100`), `end_to_end_ms` (`51,92 ms`) lại hơi nhỏ hơn `academic_ack_ms` (`73,76 ms`)?*
- **Trả lời chuẩn:** Trong code (`finance/db.py`), `processed_at` được ghi nhận ngay trước lệnh `conn.commit()`, còn `acked_at` là thời điểm phía `client_sync.py` nhận xong phản hồi HTTP hoàn chỉnh. Do đó phần chênh lệch `~21,8 ms` chính là thời gian `InnoDB commit (fsync)` xuống đĩa + gửi gói HTTP response qua TCP loopback về lại client. Ngược lại ở ASYNC, `acked_at` là lúc Broker Confirm (~`3,7 ms`) còn `processed_at` là sau khi Consumer xử lý xong, nên `end_to_end_ms` luôn lớn hơn `academic_ack_ms`.

### Câu 5 (TV1): *Tại sao nhóm em nói RabbitMQ chạy mô hình *at-least-once* chứ không phải *exactly-once*? Vậy hệ thống của nhóm có đạt được *exactly-once* không?*
- **Trả lời chuẩn:** Trên mạng phân tán (định lý FLP / Two Generals' Problem), giao nhận **exactly-once delivery** thuần túy trên tầng vận chuyển là bất khả thi vì luôn tồn tại khe hở sau khi Consumer commit DB xong nhưng trước khi Broker nhận được khung TCP `basic_ack` (như T6 đã tái hiện). Thay vào đó, ngành tích hợp đạt hiệu quả nghiệp vụ tương đương **exactly-once processing** theo công thức:
  `At-least-once delivery (RabbitMQ durable + manual ack)` + `Idempotent Consumer (UNIQUE message_id tại DB)`.

### Câu 6 (TV2): *Trong T6 tại sao nhóm em lại xóa khóa `UNIQUE` đi rồi bật lại? Thiết kế thật ai lại xóa `UNIQUE`?*
- **Trả lời chuẩn:** Nhóm em trình bày rõ cả trong báo cáo lẫn slide: T6 là **thí nghiệm có kiểm soát (controlled experiment)** để chứng minh cho thấy nếu một lập trình viên cài RabbitMQ manual ack mà **quên** cài Idempotency (`UNIQUE`), dữ liệu thật sẽ bị nhân đôi ra sao khi Consumer sập giữa chừng. Ngay sau khi lấy xong snapshot đối chứng ở cuối T6 (và cài cả `trap` bảo vệ nếu ngắt giữa chừng), hệ thống luôn bật lại `UNIQUE(message_id)` để khôi phục đúng thiết kế chuẩn ở T7.

### Câu 7 (TV2): *Tại sao trong `finance/db.py` phải ghi `fees` và `integration_log` trong cùng 1 transaction, rồi gặp lỗi `1062` lại `rollback()` và mở transaction mới ghi `DUPLICATE_SKIPPED`?*
- **Trả lời chuẩn:** Nếu tách làm 2 transaction riêng (commit `fees` trước rồi mới commit `integration_log`), nếu Consumer sập đúng giữa 2 lệnh đó thì có bản ghi thu tiền nhưng mất sạch vết kiểm toán. Ngược lại nếu không gọi `conn.rollback()` khi `INSERT fees` văng lỗi `1062` trong cùng transaction, phiên làm việc DB đang ở trạng thái dở dang/lỗi và nếu sau này có dòng khác thất bại sẽ kéo lùi cả vết ghi `DUPLICATE_SKIPPED`. Nhờ `rollback()` Transaction 1 rồi mới ghi Transaction 2 `DUPLICATE_SKIPPED`, mọi trạng thái nhật ký luôn chính xác.

### Câu 8 (TV1): *Nếu giữ `durable=True` ở Queue mà quên `delivery_mode=2` ở Message (hoặc ngược lại) thì trong T5 có bị mất tin không?*
- **Trả lời chuẩn:** **Có, mất cả 5/5 tin!** Vì theo cơ chế RabbitMQ:
  - Thiếu `delivery_mode=2` (mặc định là `1` - transient): sau khi `docker compose restart rabbitmq`, queue `fee.create` vẫn sống nhưng bên trong có **0 tin** vì nội dung tin nằm trên RAM.
  - Thiếu `durable=True`: sau khi restart, bản thân cái queue bị xóa khỏi bộ nhớ broker, kéo theo các tin đang bám vào nó mất theo.

### Câu 9 (TV2): *Ở T8, tại sao gửi 3 tin sai định dạng qua RabbitMQ mà phía Academic vẫn báo `Academic OK = 4/4`? Nếu muốn báo lỗi ngay cho sinh viên thì làm thế nào?*
- **Trả lời chuẩn:** Vì Publisher chỉ làm việc với RabbitMQ Broker — Broker chỉ cam kết "đã nhận bytes hợp lệ vào hàng đợi bền vững" (`Publisher Confirm`), **Broker không parse và không kiểm tra logic JSON/Pydantic nghiệp vụ**. Đó chính là đánh đổi cốt lõi giữa ASYNC và SYNC: nếu cần phản hồi lỗi nhập liệu ngay lập tức (`HTTP 422`) trên form của sinh viên, phải dùng SYNC REST API để validate ở cửa ngõ; còn luồng ASYNC chỉ nên truyền đi những sự kiện đã qua bước xác thực đầu vào và dùng DLQ (`fee.create.dlq`) để hậu kiểm trường hợp lệch contract giữa các service.

### Câu 10 (TV2): *Cũng ở T8, nếu Consumer dùng `basic_nack(requeue=True)` thay vì `requeue=False` thì chuyện gì xảy ra?*
- **Trả lời chuẩn:** Sẽ xảy ra hiện tượng **"Poison Pill Loop" (vòng lặp thuốc độc)**: tin JSON hỏng bị trả lại đúng đầu hàng đợi `fee.create`, RabbitMQ lập tức giao lại cho Consumer, Pydantic lại báo lỗi, lại trả về queue — lặp vô tận hàng nghìn lần/giây, chiếm sạch CPU và chặn đứng tin hợp lệ #4 phía sau không bao giờ được xử lý. Dùng `basic_nack(requeue=False)` kết hợp `x-dead-letter-exchange` là chuẩn mực để cách ly tin lỗi sang DLQ.

### Câu 11 (TV2): *Tại sao trong T9 với `AUTO_ACK=1`, Consumer chỉ crash ở tin thứ 1 mà lại mất sạch cả 5/5 tin chứ không phải chỉ mất 1 tin?*
- **Trả lời chuẩn:** Vì theo đặc tả **AMQP 0-9-1**, tham số `basic_qos(prefetch_count=1)` chỉ có tác dụng điều tiết các thông điệp **chưa được ack** (*unacknowledged*). Khi bật `auto_ack=True`, thông điệp được Broker xem là "đã ack ngay tại khoảnh khắc đẩy xuống TCP socket", nên `prefetch_count=1` bị vô hiệu hóa hoàn toàn! Broker đẩy tuột cả 5 tin xuống bộ đệm tiến trình Consumer và xóa sạch khỏi `fee.create`; khi Consumer sập ở tin #1 (với `delay=400ms`), 4 tin nằm chờ sẵn trong bộ đệm RAM/socket của tiến trình đó cũng chết theo.

### Câu 12 (TV1): *Nếu chính RabbitMQ bị sập hoàn toàn (không chỉ restart mà down không kết nối được) thì Academic gửi ASYNC có bị lỗi như T3 không? Khắc phục thế nào?*
- **Trả lời chuẩn:** Có — lúc đó RabbitMQ trở thành **Single Point of Failure (SPOF)** (đúng thách thức #1 trong Slide Tiết 2 tr. 61–62!), nên `academic.publisher` sẽ ghi nhận `PUBLISH_FAILED` trong `send_log`. Trong thực tế sản xuất có 2 lớp khắc phục: (1) chạy RabbitMQ **Cluster + Quorum Queues** đa node để tăng HA, và (2) dùng **Transactional Outbox Pattern** tại phân hệ `Academic`: lưu sự kiện vào bảng `outbox` trong cùng giao dịch đăng ký môn học của `academic_db`, rồi một worker riêng mới đẩy dần sang RabbitMQ khi Broker lên lại.

### Câu 13 (TV3): *Theo kiến thức chương 2 & chương 3 trong bài giảng RIPT1305, hệ thống trong đồ án thuộc loại tích hợp nào?*
- **Trả lời chuẩn:** Theo phân loại của Slide Tiết 4 & Tiết 5:
  - Theo chiều tích hợp: **Horizontal Integration** (nối ngang giữa 2 phân hệ chức năng độc lập Đào tạo và Tài chính).
  - Theo cấp độ EAI (Tiết 4 tr. 61–67): Cách (i) là **Application Interface Level Integration** qua REST API, Cách (ii) là **Asynchronous Middleware / MOM** theo phong cách **Messaging** (phong cách thứ 4 trong 4 phong cách EIP của Hohpe & Woolf).
  - Theo hướng tiếp cận nghiệp vụ: **Business Process / Event-driven Integration** (tránh được *Shared Database tight coupling*).

### Câu 14 (TV2): *Trong DB có cột `DATETIME(6)`, tại sao trong code `common/schemas.py` phải viết hàm `to_mysql_dt()` chuyển sang naive UTC?*
- **Trả lời chuẩn:** Thư viện PyMySQL khi nhận đối tượng `datetime` có gắn `tzinfo` (timezone-aware) có thể định dạng kèm chuỗi `+00:00` gây lỗi cú pháp hoặc bị MySQL hiểu sai/cắt mất độ chính xác múi giờ tùy phiên bản driver. Chuẩn hóa mọi thời gian sang **UTC thuần rồi bỏ `tzinfo` (`.astimezone(timezone.utc).replace(tzinfo=None)`)** giúp tất cả các cột `sent_at`, `received_at`, `processed_at` ở cả `academic_db` và `finance_db` nằm trên **cùng một hệ quy chiếu UTC với độ chính xác tới microsecond (`DATETIME(6)`)**, trừ cho nhau không bao giờ bị lệch 7 tiếng (GMT+7 vs UTC).

### Câu 15 (TV3): *Nếu nhà trường mở rộng thêm: khi sinh viên đăng ký học phần xong, không chỉ báo cho Finance mà còn đồng thời mở khóa học bên LMS và gửi Email xác nhận, nhóm em sẽ sửa topology RabbitMQ như thế nào?*
- **Trả lời chuẩn:** Không còn `publish` mặc định (default exchange `""`) thẳng tới một queue `fee.create` duy nhất như hiện tại, mà nâng cấp thành **Publish/Subscribe qua Topic Exchange** (đúng ví dụ `Topic: student.enrolled` ở Slide Tiết 5 tr. 24!). Khi đó `Academic` chỉ gửi một sự kiện `student.enrolled` vào Exchange; `Finance`, `LMS` và `Notification/Email` mỗi bên tự gắn một **Queue riêng biệt** (`fee.create`, `lms.enroll`, `email.notify`) vào Exchange đó — thêm phân hệ mới hoàn toàn không cần sửa code bên `Academic`!
