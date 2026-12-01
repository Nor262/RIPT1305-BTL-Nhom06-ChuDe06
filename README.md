# Chủ đề 06: So sánh Tích hợp Đồng bộ (REST API) và Bất đồng bộ (RabbitMQ)

Dự án mẫu minh họa và thực nghiệm định lượng hai phương thức tích hợp cho cùng một nghiệp vụ **Academic gửi yêu cầu tạo khoản học phí sang Finance**:

- **Cách (i) Đồng bộ (SYNC):** Academic gọi trực tiếp `HTTP POST /api/fees` tới Finance API (FastAPI).
- **Cách (ii) Bất đồng bộ (ASYNC):** Academic gửi thông điệp bền vững qua RabbitMQ (`fee.create`, Publisher Confirms), Finance Consumer tiêu thụ với `prefetch_count=1`, `manual ack`, lưu nguyên tử vào MySQL (`finance_db`), chống lặp bằng `UNIQUE(message_id)`, và đẩy thông điệp lỗi sang Dead-Letter Queue (`fee.create.dlq`).

Tài liệu chi tiết: [Sơ đồ kiến trúc & luồng dữ liệu](docs/diagrams.md) · [Dàn ý báo cáo & vấn đáp](docs/report_outline.md) · [Số liệu thực nghiệm](docs/benchmark_report.md)

---

## 1. Cấu trúc thư mục

```text
bai06/
├─ docker-compose.yml        # RabbitMQ 3.13-management (5672/15672) + MySQL 8.0 (3306)
├─ .env.example              # Biến môi trường mẫu
├─ requirements.txt          # Thư viện Python
├─ common/                   # Config, Pydantic schema, chuẩn hóa UTC, RabbitMQ topology + DLX
├─ sql/                      # schema.sql (academic_db + finance_db + users) & seed.sql (20 SV, 5 môn)
├─ academic/                 # client_sync.py (REST), publisher.py (RabbitMQ), db.py
├─ finance/                  # api.py (FastAPI), consumer.py (Pika), db.py
├─ tests/                    # db_helper.py, report.py, run_t1..t9.sh, run_all.sh, postman_collection.json
└─ docs/                     # diagrams.md, report_outline.md, benchmark_report.md, benchmark_data.csv, BAO_CAO_CHU_DE_06.md, screenshots/
```

---

## 2. Yêu cầu môi trường & Cài đặt

### 2.1. Yêu cầu môi trường (Prerequisites)

- **Docker Engine** & **Docker Compose v2** (`docker compose version`)
- **Python 3.10 – 3.12** (khuyến nghị; có sẵn `venv` và `pip`)
- **Bash** (Linux/macOS mặc định; trên Windows dùng Git Bash)
- **`curl`** (hoặc trình duyệt / Postman để gọi thử API ở Mục 3 & 5)
- **Các cổng mạng cần trống:** `3306` (MySQL), `5672` (RabbitMQ AMQP), `15672` (RabbitMQ Management UI), `8000` (Finance REST API)

### 2.2. Khởi tạo hạ tầng & Môi trường Python

Tại thư mục gốc dự án (nơi chứa `docker-compose.yml`):

1. **Khởi động Docker (RabbitMQ + MySQL):**
   ```bash
   [ -f .env ] || cp .env.example .env
   docker compose up -d
   docker compose ps
   ```
   Đợi cả `bai06-rabbitmq` và `bai06-mysql` đạt trạng thái `healthy` (có thể chạy `.venv/bin/python tests/db_helper.py --wait-infra` sau Bước 2; trên Windows Git Bash dùng `.venv/Scripts/python`). Khi volume `mysql_data` khởi tạo lần đầu, MySQL tự động nạp `sql/schema.sql` (tạo `academic_db`, `finance_db`, và hai user phân quyền `academic_user` / `finance_user`) và `sql/seed.sql` (20 sinh viên, 5 học phần mẫu).
   - RabbitMQ Management UI: `http://localhost:15672` (`guest` / `guest`).

2. **Tạo môi trường ảo Python và cài đặt thư viện:**
   - **Linux / macOS:**
     ```bash
     python3 -m venv .venv
     .venv/bin/pip install -r requirements.txt
     ```
   - **Windows (Git Bash):**
     ```bash
     python -m venv .venv
     .venv/Scripts/pip install -r requirements.txt
     ```

### 2.3. Biến môi trường chính (`.env`)

| Biến | Mặc định | Ý nghĩa |
| :--- | :--- | :--- |
| `MYSQL_HOST`, `MYSQL_PORT` | `127.0.0.1`, `3306` | Địa chỉ và cổng MySQL |
| `ACADEMIC_DB_USER` / `PASS` | `academic_user` / `academic_pass` | Tài khoản chỉ có quyền trên `academic_db` |
| `FINANCE_DB_USER` / `PASS` | `finance_user` / `finance_pass` | Tài khoản chỉ có quyền trên `finance_db` |
| `RABBITMQ_HOST`, `RABBITMQ_PORT` | `127.0.0.1`, `5672` | Địa chỉ và cổng AMQP RabbitMQ |
| `FINANCE_API_URL` | `http://127.0.0.1:8000` | URL của Finance REST API |
| `FINANCE_DELAY_MS` | `50` | Độ trễ giả lập xử lý nghiệp vụ ở Finance (ms) |
| `AUTO_ACK` | `0` | *(Chỉ dùng cho test T9)* `1` để bật auto-ack |
| `CRASH_BEFORE_ACK` | `0` | *(Chỉ dùng cho test T6/T7)* `1` để consumer crash (`os._exit(1)`) sau commit DB, trước `basic_ack` |
| `CRASH_DURING_PROCESS` | `0` | *(Chỉ dùng cho test T9)* `1` để consumer crash trước khi commit DB |

### 2.4. Khắc phục sự cố thường gặp

- **Lỗi `406 PRECONDITION_FAILED` trên RabbitMQ:** Xảy ra nếu queue `fee.create` từng tồn tại trước đó với cấu hình khác (thiếu `x-dead-letter-exchange`). Xóa queue cũ hoặc reset volume Docker (sau khi đã tạo `.venv`; trên Windows Git Bash thay `.venv/bin/python` bằng `.venv/Scripts/python`):
  ```bash
  .venv/bin/python tests/db_helper.py --delete-queues
  # Hoặc reset toàn bộ dữ liệu Docker:
  docker compose down -v && docker compose up -d
  ```
- **Xung đột cổng (`3306`, `5672`, `15672`, `8000`):** Nếu máy đã có dịch vụ chiếm cổng, sửa các biến tương ứng trong `.env` (ví dụ `MYSQL_PORT=3307`, `FINANCE_API_URL=http://127.0.0.1:8001`) trước khi chạy `docker compose up -d` và bộ test.

---

## 3. Chạy thử thủ công từng thành phần

Mở các terminal tại `bai06/` (đã kích hoạt `source .venv/bin/activate`, hoặc `source .venv/Scripts/activate` trên Windows):

- **Terminal 1 — Finance REST API (Cách i):**
  ```bash
  FINANCE_DELAY_MS=50 uvicorn finance.api:app --host 127.0.0.1 --port 8000
  ```
- **Terminal 2 — Finance Consumer (Cách ii):**
  ```bash
  FINANCE_DELAY_MS=50 python -m finance.consumer
  ```
- **Terminal 3 — Gửi yêu cầu từ Academic & kiểm tra kết quả:**
  ```bash
  # Gửi đồng bộ qua REST API
  python -m academic.client_sync --count 10 --scenario DEMO_SYNC

  # Gửi bất đồng bộ qua RabbitMQ
  python -m academic.publisher --count 10 --scenario DEMO_ASYNC

  # Kiểm tra dữ liệu và nhật ký đã ghi trong finance_db
  curl "http://127.0.0.1:8000/api/fees?limit=10"
  curl "http://127.0.0.1:8000/api/logs?limit=10"
  ```

---

## 4. Chạy bộ kiểm thử tự động T1–T9 & Xuất báo cáo số liệu

> **Lưu ý quan trọng trước khi chạy test tự động:**
> 1. **Dừng toàn bộ tiến trình thủ công** ở Mục 3 (`uvicorn finance.api` và `finance.consumer`) để tránh xung đột cổng và tránh consumer chạy nền tiêu thụ nhầm thông điệp của T4–T9.
> 2. `bash tests/run_all.sh` sẽ tự động làm sạch các bảng log/`fees`, chạy tuần tự `T1–T9` và ghi đè [docs/benchmark_report.md](docs/benchmark_report.md) cùng [docs/benchmark_data.csv](docs/benchmark_data.csv).

```bash
bash tests/run_all.sh
```

Script tự động sinh:

- Báo cáo tổng hợp T1–T9 và bảng phân tích: [docs/benchmark_report.md](docs/benchmark_report.md)
- Dữ liệu thô cho `T1_SYNC_1`, `T2_ASYNC_1`, `T1_SYNC_100`, `T2_ASYNC_100`: [docs/benchmark_data.csv](docs/benchmark_data.csv)

Hoặc chạy riêng từng kịch bản:

- `bash tests/run_t1.sh` — 1 và 100 yêu cầu SYNC (đo phản hồi Academic và độ trễ đầu-cuối).
- `bash tests/run_t2.sh` — 1 và 100 thông điệp ASYNC (so sánh với T1).
- `bash tests/run_t3.sh` — Tắt Finance API, gửi 5 yêu cầu SYNC (`CONN_REFUSED`).
- `bash tests/run_t4.sh --pause` — Tắt Consumer, gửi 20 thông điệp, tạm dừng để chụp ảnh `Ready = 20` trên Management UI (`http://localhost:15672`), sau đó bật Consumer xử lý đủ 20/20.
- `bash tests/run_t5.sh` — Tắt Consumer, gửi 5 thông điệp, `docker compose restart rabbitmq`, chứng minh còn nguyên 5 thông điệp và xử lý đủ khi Consumer chạy lại.
- `bash tests/run_t6.sh` — **Thí nghiệm có kiểm soát:** Tạm gỡ `UNIQUE(message_id)` + `CRASH_BEFORE_ACK=1` để chứng minh hậu quả thiếu idempotency (sinh 2 bản ghi trùng, `REDELIVERED`), sau đó tự động khôi phục `UNIQUE(message_id)`.
- `bash tests/run_t7.sh` — Bật `UNIQUE(message_id)` + `CRASH_BEFORE_ACK=1` để chứng minh chống lặp (`DUPLICATE_SKIPPED`, chỉ còn 1 bản ghi).
- `bash tests/run_t8.sh` — Gửi 3 thông điệp lỗi ASYNC (JSON hỏng, thiếu `amount`, `amount=-500`) + 1 thông điệp hợp lệ (`basic_nack(requeue=False)` đẩy 3 thông điệp vào `fee.create.dlq`), đồng thời kiểm chứng REST API trả HTTP `422` cho 3 payload lỗi (thiếu trường, `amount=-500`, UUID sai).
- `bash tests/run_t9.sh` — So sánh lô **5 thông điệp** khi Consumer crash giữa lúc xử lý (`CRASH_DURING_PROCESS=1`): `AUTO_ACK=1` (`400 ms`) mất cả 5/5 thông điệp (do bỏ qua `prefetch_count=1`) vs `AUTO_ACK=0` (`200 ms`) bảo toàn đủ 5/5 thông điệp.

---

## 5. Demo bằng Postman

Import file [tests/postman_collection.json](tests/postman_collection.json) vào Postman khi `finance.api` đang chạy. Request #2 có Pre-request Script tự sinh `sampleMessageId` và `sampleCreatedAt` mới ở mỗi lần gửi nên có thể demo lặp lại nhiều lần không bị trùng lặp dữ liệu:

1. `1. Kiểm tra trạng thái Finance API (GET /health)` → `200 OK`
2. `2. Tạo khoản học phí hợp lệ (201 Created)` → `201 Created` (`SUCCESS`)
3. `3. Gửi lại cùng message_id — Idempotency (200 DUPLICATE_SKIPPED)` *(chạy ngay sau #2)* → `200 OK` (`DUPLICATE_SKIPPED`)
4. `4. Dữ liệu không hợp lệ amount=-500 (422 Unprocessable Entity)` → `422` (`INVALID_PAYLOAD`)
5. `5. Xem danh sách khoản học phí (GET /api/fees)` → `200 OK`
6. `6. Xem nhật ký tích hợp (GET /api/logs)` → `200 OK`

---

## 6. Dọn dẹp & Chạy lại từ đầu

```bash
# Xóa dữ liệu test trong DB & purge queue (giữ container; trên Windows dùng .venv/Scripts/python)
.venv/bin/python tests/db_helper.py --reset-all

# Hoặc dừng và xóa sạch toàn bộ container + volume dữ liệu
docker compose down -v
```
