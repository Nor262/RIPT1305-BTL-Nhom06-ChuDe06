# Sơ đồ Kiến trúc & Luồng dữ liệu — Chủ đề 06

Tài liệu liên quan: [README](../README.md) | [Dàn ý báo cáo](report_outline.md) | [Kết quả thực nghiệm](benchmark_report.md)

---

## 1. Kiến trúc tổng thể (2 phương án song song, 2 database độc lập)

```mermaid
flowchart LR
    subgraph Academic["Academic (Python trên Host)"]
        CS["client_sync.py\n(Cách i - SYNC)"]
        PUB["publisher.py\n(Cách ii - ASYNC)"]
    end

    subgraph ADB["MySQL: academic_db (academic_user)"]
        SL[("send_log\n(sent_at, acked_at,\nacademic_ack_ms, send_status)")]
        REF[("students / courses\n(dữ liệu giả lập)")]
    end

    subgraph MQ["Docker: RabbitMQ (5672 / UI 15672)"]
        Q["Queue: fee.create\n(durable=True, DLX=fee.dlx)"]
        DLX["Exchange: fee.dlx (direct)"]
        DLQ["Queue: fee.create.dlq\n(durable=True)"]
        Q -- "basic_nack(requeue=False)" --> DLX
        DLX -- "routing_key: fee.create.dlq" --> DLQ
    end

    subgraph Finance["Finance (Python trên Host)"]
        API["api.py (FastAPI :8000)\nPOST /api/fees"]
        CON["consumer.py (Pika)\nprefetch=1, manual ack"]
    end

    subgraph FDB["MySQL: finance_db (finance_user)"]
        FEES[("fees\nUNIQUE(message_id)")]
        ILOG[("integration_log (append-only)\nsent_at, received_at,\nprocessed_at, redelivered, status")]
    end

    REF -. "đọc dữ liệu mẫu" .-> CS
    REF -. "đọc dữ liệu mẫu" .-> PUB
    CS -- "HTTP POST /api/fees" --> API
    CS --> SL
    PUB -- "publish (delivery_mode=2,\nPublisher Confirms)" --> Q
    PUB --> SL
    Q -- "consume" --> CON
    API --> FEES
    API --> ILOG
    CON --> FEES
    CON --> ILOG
```

---

## 2. Luồng Đồng bộ (REST API — Bình thường & Finance ngừng)

```mermaid
sequenceDiagram
    participant A as Academic (client_sync.py)
    participant ADB as academic_db (send_log)
    participant API as Finance API (:8000)
    participant DB as finance_db (fees & integration_log)

    Note over A,DB: Trường hợp T1: Finance API hoạt động bình thường
    A->>API: HTTP POST /api/fees (message_id, ...)
    API->>API: Giả lập xử lý (FINANCE_DELAY_MS=50ms)
    API->>DB: Transaction: INSERT fees + INSERT integration_log (SUCCESS) → COMMIT → ghi processed_at
    DB-->>API: COMMIT OK
    API-->>A: HTTP 201 Created (hoặc 200 DUPLICATE_SKIPPED)
    A->>ADB: INSERT send_log (send_status=HTTP_OK)

    Note over A,DB: Trường hợp T3: Finance API ngừng hoạt động
    A->>API: HTTP POST /api/fees
    API--xA: ConnectionRefusedError (thất bại ngay, mất nếu không retry)
    A->>ADB: INSERT send_log (send_status=CONN_REFUSED)
```

---

## 3. Luồng Bất đồng bộ (RabbitMQ — Finance ngừng & Broker khởi động lại)

```mermaid
sequenceDiagram
    participant A as Academic (publisher.py)
    participant ADB as academic_db (send_log)
    participant MQ as RabbitMQ (fee.create)
    participant C as Finance Consumer
    participant DB as finance_db (fees & integration_log)

    Note over A,DB: Trường hợp T4 & T5: Consumer tắt (và RabbitMQ restart)
    A->>MQ: publish(delivery_mode=2, mandatory=True)
    MQ-->>A: Publisher Confirm (sau khi nhận & ghi đĩa)
    A->>ADB: INSERT send_log (send_status=PUBLISHED_CONFIRMED)
    Note over MQ: Tin nhắn lưu bền vững trên đĩa (durable=True + delivery_mode=2 + volume)
    Note over MQ: Sống sót sau docker compose restart rabbitmq
    Note over C: Consumer khởi động lại
    MQ->>C: deliver (prefetch_count=1)
    C->>DB: Transaction: INSERT fees + INSERT integration_log (SUCCESS) → COMMIT → ghi processed_at
    DB-->>C: COMMIT OK
    C->>MQ: basic_ack(delivery_tag)
```

---

## 4. Thí nghiệm T6 (Thiếu Idempotency) vs T7 (Có Idempotency `UNIQUE(message_id)`)

> **Lưu ý:** Kịch bản T6 là **thí nghiệm có kiểm soát**, tạm gỡ ràng buộc `UNIQUE(message_id)` để chứng minh hậu quả thực tế của mô hình *at-least-once* khi thiếu cơ chế chống lặp — sau khi hoàn tất, `UNIQUE(message_id)` luôn được khôi phục lại.

```mermaid
sequenceDiagram
    participant A as Academic (publisher.py)
    participant MQ as RabbitMQ (fee.create)
    participant C as Finance Consumer
    participant DB as finance_db (fees & integration_log)

    A->>MQ: publish(M1, delivery_mode=2)
    MQ-->>A: Publisher Confirm
    MQ->>C: deliver(M1, redelivered=false)
    C->>DB: Transaction: INSERT fees(M1) + INSERT log(SUCCESS) → COMMIT
    Note over C: CRASH_BEFORE_ACK=1 → os._exit(1) trước basic_ack
    MQ-->>MQ: Mất kết nối TCP → Requeue M1 (redelivered=true)
    Note over C: Consumer khởi động lại (CRASH_BEFORE_ACK=0)
    MQ->>C: deliver(M1, redelivered=true)

    alt T6 (Thí nghiệm kiểm soát: tạm gỡ UNIQUE)
        C->>DB: Transaction: INSERT fees(M1) → Thành công (2 bản ghi trùng!) + INSERT log(REDELIVERED, redelivered=1)
        C->>MQ: basic_ack
    else T7 (Thiết kế chuẩn: bật UNIQUE(message_id))
        C->>DB: INSERT fees(M1) → IntegrityError 1062 → ROLLBACK Transaction 1
        C->>DB: Transaction 2: INSERT log(DUPLICATE_SKIPPED, redelivered=1) → COMMIT
        C->>MQ: basic_ack (tránh lặp vô hạn)
    end
```

---

## 5. Xử lý dữ liệu lỗi (T8 — DLQ & REST HTTP 422)

```mermaid
sequenceDiagram
    participant A as Academic
    participant API as Finance API (:8000)
    participant MQ as RabbitMQ (fee.create)
    participant DLQ as Dead-Letter Queue (fee.create.dlq)
    participant C as Finance Consumer
    participant DB as finance_db (fees & integration_log)

    Note over A,DB: Nhánh ASYNC (T8_INVALID): RabbitMQ -> Consumer -> DLQ
    A->>MQ: publish(payload lỗi)
    MQ-->>A: Publisher Confirm (broker không kiểm tra schema nghiệp vụ)
    MQ->>C: deliver
    C->>C: JSONDecodeError / Pydantic ValidationError
    C->>DB: INSERT integration_log (INVALID_PAYLOAD)
    C->>MQ: basic_nack(requeue=False)
    MQ->>DLQ: Chuyển sang DLX/DLQ (Consumer vẫn sống nhận tin tiếp theo)

    Note over A,DB: Nhánh SYNC (T8_INVALID_SYNC): REST API trả lỗi tức thì
    A->>API: HTTP POST /api/fees (payload lỗi)
    API->>DB: INSERT integration_log (INVALID_PAYLOAD)
    API-->>A: HTTP 422 Unprocessable Content
```

---

## 6. So sánh chế độ `auto_ack=True` và `auto_ack=False` (T9 — Lô 5 tin)

```mermaid
sequenceDiagram
    participant A as Academic (publisher.py)
    participant MQ as RabbitMQ (fee.create)
    participant C as Finance Consumer
    participant DB as finance_db (fees & integration_log)

    Note over A,DB: Gửi sẵn 5 tin vào fee.create khi Consumer tắt
    A->>MQ: publish 5 messages (M1..M5)
    MQ-->>A: Publisher Confirm (5/5)

    alt AUTO_ACK=1 (prefetch_count=1 bị bỏ qua theo AMQP 0-9-1)
        MQ->>C: Đẩy cả 5 tin & tự động xóa khỏi queue ngay khi gửi
        Note over C: CRASH_DURING_PROCESS=1 → os._exit(1) trước khi ghi DB
        Note over DB: Kết quả: 0/5 bản ghi được lưu (mất cả 5 tin vĩnh viễn)
    else AUTO_ACK=0 (prefetch_count=1 + manual ack)
        MQ->>C: Chỉ giao tin M1 (M2..M5 nằm chờ trên queue)
        Note over C: CRASH_DURING_PROCESS=1 → os._exit(1) trước khi ghi DB & basic_ack
        MQ-->>MQ: Requeue M1 (redelivered=true)
        Note over C: Consumer chạy lại (CRASH_DURING_PROCESS=0)
        MQ->>C: Giao M1 (redelivered=true) rồi lần lượt M2..M5
        C->>DB: Lưu M1 (REDELIVERED=1) và M2..M5 (SUCCESS=4) → tổng 5/5 bản ghi
    end
```
