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
└─ docs/                     # diagrams.md, report_outline.md, benchmark_report.md/.csv, screenshots/
```

---

## 2. Yêu cầu môi trường & Cài đặt

### 2.1. Yêu cầu môi trường (Prerequisites)

- **Docker Engine** & **Docker Compose v2** (`docker compose version`)
- **Python 3.10 – 3.12** (khuyến nghị; có sẵn `venv` và `pip`)
- **Bash** (Linux/macOS mặc định; trên Windows dùng Git Bash)
- **Các cổng mạng cần trống:** `3306` (MySQL), `5672` (RabbitMQ AMQP), `15672` (RabbitMQ Management UI), `8000` (Finance REST API)

### 2.2. Khởi tạo hạ tầng & Môi trường Python

Di chuyển vào thư mục dự án (`cd bai06` nếu đang ở thư mục gốc repo):

1. **Khởi động Docker (RabbitMQ + MySQL):**
   ```bash
   [ -f .env ] || cp .env.example .env
   docker compose up -d
   docker compose ps
   ```
   Đợi cả `bai06-rabbitmq` và `bai06-mysql` đạt trạng thái `healthy`. Khi volume `mysql_data` khởi tạo lần đầu, MySQL tự động nạp `sql/schema.sql` (tạo `academic_db`, `finance_db`, và hai user phân quyền `academic_user` / `finance_user`) và `sql/seed.sql` (20 sinh viên, 5 học phần mẫu).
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
