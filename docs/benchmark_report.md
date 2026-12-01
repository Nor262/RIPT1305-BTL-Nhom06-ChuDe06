# Kết quả Thực nghiệm So sánh Tích hợp Đồng bộ (REST API) và Bất đồng bộ (RabbitMQ)

Tài liệu liên quan: [README](../README.md) | [Sơ đồ kiến trúc](diagrams.md) | [Dàn ý báo cáo](report_outline.md)

---

## Thông số cấu hình phiên đo

- **Thời điểm tổng hợp số liệu:** `2026-11-30 14:53:11 UTC` (1 lượt chạy từ `bash tests/run_all.sh`)
- **Độ trễ giả lập tại Finance (`FINANCE_DELAY_MS`):** `50 ms` (áp dụng cho `T1–T8`; riêng `T9` dùng `400 ms` cho `AUTO_ACK=1` và `200 ms` cho `AUTO_ACK=0` để kích hoạt crash giữa lô)
- **Số lượng tiến trình:** 1 Finance API (Uvicorn/FastAPI) cho SYNC; 1 Finance Consumer (`prefetch_count=1`, `auto_ack=False`) cho ASYNC
- **Môi trường & Dữ liệu CSV:** Python trên máy host, RabbitMQ 3.13 + MySQL 8.0 trong Docker cục bộ. File `docs/benchmark_data.csv` chỉ lưu 4 dòng đo độ trễ của `T1` và `T2` (các kịch bản `T3–T9` nằm ở Bảng 2 bên dưới).
- **Định nghĩa chỉ số:**
  - `sent_at`: thời điểm Academic chuẩn bị gửi yêu cầu (`created_at`).
  - `acked_at`: thời điểm Academic nhận xong xác nhận (`HTTP 201` ở SYNC hoặc `Publisher Confirm` ở ASYNC).
  - `processed_at`: thời điểm Finance hoàn tất giao dịch ghi `fees` + `integration_log` trước khi `conn.commit()`.
  - `academic_ack_ms`: thời gian phản hồi phía Academic (`acked_at - sent_at` đo bằng `perf_counter`).
  - `end_to_end_ms`: thời gian từ lúc gửi đến lúc DB xử lý xong (`processed_at - sent_at`).
  - `acad_wall_ms` / `e2e_wall_ms`: tổng thời gian từ `sent_at` đầu tiên đến `acked_at` cuối cùng / `processed_at` cuối cùng.

---

## 1. So sánh hiệu năng: Đơn lẻ (1 yêu cầu) và Tải dồn (100 yêu cầu)

### 1.1. Tác vụ đơn lẻ (`T1_SYNC_1` vs `T2_ASYNC_1` — không có hàng đợi tích tụ)

| Chỉ số đo đạc | Cách (i) Đồng bộ (`T1_SYNC_1`) | Cách (ii) Bất đồng bộ (`T2_ASYNC_1`) |
| :--- | :---: | :---: |
| Thời gian phản hồi Academic (`academic_ack_ms`) | 62.56 ms | 33.22 ms |
| Thời gian xử lý đầu-cuối (`end_to_end_ms`) | 54.12 ms | 60.35 ms |

### 1.2. Tải dồn 100 yêu cầu (`T1_SYNC_100` vs `T2_ASYNC_100`)

| Chỉ số đo đạc | Cách (i) Đồng bộ (`T1_SYNC_100`) | Cách (ii) Bất đồng bộ (`T2_ASYNC_100`) |
| :--- | :---: | :---: |
| Số yêu cầu gửi / Academic nhận xác nhận | 100 / 100 | 100 / 100 |
| Số bản ghi lưu trong `finance_db.fees` | 100 | 100 |
| Phản hồi Academic trung bình (`academic_ack_ms`) | 73.76 ms | 3.74 ms |
| Phản hồi Academic P50 / P95 | 74.02 / 85.83 ms | 3.13 / 7.46 ms |
| Tổng thời gian phía Academic gửi xong 100 yêu cầu (`acad_wall_ms`) | 7379.26 ms | 377.51 ms |
| Xử lý đầu-cuối trung bình (`end_to_end_ms`) | 51.92 ms | 3358.15 ms |
| Xử lý đầu-cuối P50 / P95 | 51.88 / 52.48 ms | 3405.25 / 6248.61 ms |
| Tổng thời gian đến khi DB xử lý xong bản ghi cuối (`e2e_wall_ms`) | 7356.58 ms | 6941.79 ms |

---

## 2. Tổng hợp kết quả các kịch bản kiểm thử T1–T9

| Kịch bản | Cơ chế | Đã gửi | Academic OK | Số bản ghi `fees` | Nhật ký `finance_db.integration_log` | Ghi chú |
| :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `T1_SYNC_1` | SYNC | 1 | 1 | 1 | `SUCCESS=1` | Yêu cầu đơn đồng bộ (gồm khởi tạo kết nối DB lần đầu của API). |
| `T1_SYNC_100` | SYNC | 100 | 100 | 100 | `SUCCESS=100` | 100 yêu cầu tuần tự SYNC: client bị block chờ từng request. |
| `T2_ASYNC_1` | ASYNC | 1 | 1 | 1 | `SUCCESS=1` | Tin đơn bất đồng bộ: xác nhận broker 33.22 ms, E2E 60.35 ms (gồm 50 ms giả lập + ~10 ms overhead). |
| `T2_ASYNC_100` | ASYNC | 100 | 100 | 100 | `SUCCESS=100` | 100 tin ASYNC: Academic gửi xong rất nhanh; 1 consumer xử lý gây tích tụ hàng đợi. |
| `T3_SYNC_DOWN` | SYNC | 5 | 0 | 0 | - | Finance API tắt → lỗi `CONN_REFUSED` nằm ở `academic_db.send_log`, `fees=0`. |
| `T4_ASYNC_DOWN` | ASYNC | 20 | 20 | 20 | `SUCCESS=20` | Finance Consumer tắt → 20 tin nằm queue, bật lại xử lý đủ 20. |
| `T5_BROKER_RESTART` | ASYNC | 5 | 5 | 5 | `SUCCESS=5` | Restart RabbitMQ → còn nguyên 5 tin nhờ `durable=True` + `delivery_mode=2`. |
| `T6_NO_DEDUP` | ASYNC | 1 | 1 | 2 (tại T6) → 1\* | `REDELIVERED=1`, `SUCCESS=1` | Thí nghiệm có kiểm soát (tạm gỡ `UNIQUE`): log ghi 2 lần insert (`SUCCESS=1`, `REDELIVERED=1`), tạo 2 dòng trùng trước khi khôi phục `UNIQUE`. |
| `T7_WITH_DEDUP` | ASYNC | 1 | 1 | 1 | `DUPLICATE_SKIPPED=1`, `SUCCESS=1` | Bật `UNIQUE(message_id)`: giữ đúng 1 bản ghi, bỏ qua bản giao lại (`DUPLICATE_SKIPPED=1`). |
| `T8_INVALID` | ASYNC | 4 | 4 | 1 | `INVALID_PAYLOAD=3`, `SUCCESS=1` | `Academic OK=4` vì broker chỉ xác nhận đã nhận tin; Consumer đẩy 3 tin lỗi sang DLQ `fee.create.dlq` và vẫn sống xử lý 1 tin hợp lệ. |
| `T8_INVALID_SYNC` | SYNC | 3 | 0 | 0 | `INVALID_PAYLOAD=3` | REST API phát hiện lỗi ngay, trả HTTP `422` và ghi log `INVALID_PAYLOAD`. |
| `T9_AUTO_ACK_TRUE` | ASYNC | 5 | 5 | 0 | - | Gửi 5 tin (`CRASH_DURING_PROCESS=1`, `delay=400 ms`) → lưu `0/5`, mất cả 5 tin do `auto_ack=True` không áp dụng `prefetch_count=1` và xóa tin ngay khi đẩy xuống socket. |
| `T9_AUTO_ACK_FALSE` | ASYNC | 5 | 5 | 5 | `REDELIVERED=1`, `SUCCESS=4` | Gửi 5 tin (`CRASH_DURING_PROCESS=1`, `delay=200 ms`) → crash trước ghi DB/ack → `prefetch=1` + manual ack khôi phục đủ `5/5` (`REDELIVERED=1`, `SUCCESS=4`). |

> **\* Ghi chú về `T6_NO_DEDUP`:** Tại thời điểm `run_t6.sh` kết thúc, bảng `finance_db.fees` có **2 bản ghi trùng `message_id`** (đã được snapshot và khẳng định qua assertion). Ngay sau đó `UNIQUE(message_id)` được khôi phục nên bản ghi trùng được dọn về `1` để không ảnh hưởng các kịch bản và demo tiếp theo.

**Chú giải các trạng thái trong `finance_db.integration_log`:**
- `SUCCESS`: lưu bản ghi mới thành công ở lần giao đầu tiên (`redelivered=0`).
- `REDELIVERED`: lưu bản ghi mới thành công từ thông điệp được broker giao lại (`redelivered=1`; ở T6 là bản ghi trùng do đã gỡ `UNIQUE`, ở T9 là tin #1 được cứu sau crash trước commit).
- `DUPLICATE_SKIPPED`: thông điệp trùng `message_id` bị ràng buộc `UNIQUE` chặn và bỏ qua an toàn.
- `INVALID_PAYLOAD`: dữ liệu sai định dạng/ràng buộc schema (REST trả HTTP `422`; ASYNC bị `basic_nack(requeue=False)` đẩy vào DLQ).
- `FAILED`: lỗi DB không thể phục hồi trong lúc xử lý.

---

## 3. Phân tích & Nhận xét kết quả

- **Độ trễ phía Academic (`academic_ack_ms`):** Ở cả tải đơn (`33.22 ms` vs `62.56 ms`, nhanh hơn **1.9×**) lẫn tải 100 yêu cầu (`3.74 ms` vs `73.76 ms`, nhanh hơn **19.7×**), RabbitMQ phản hồi nhanh hơn vì Academic chỉ chờ broker xác nhận đã nhận thông điệp thay vì chờ toàn bộ nghiệp vụ Finance hoàn tất (lưu ý phép đo thực hiện `n=1` trên localhost với `FINANCE_DELAY_MS=50 ms` và client SYNC tuần tự).
- **So sánh `T1_SYNC_1` vs `T1_SYNC_100` & Chi phí thực thi:** Yêu cầu đơn `T1_SYNC_1` (`62.56 ms`) thấp hơn trung bình `T1_SYNC_100` (`73.76 ms`) do dao động ngẫu nhiên giữa các lượt chạy `n=1` trên localhost (dù lần gọi đầu có chi phí warm-up kết nối DB). Ở `T1_SYNC_100`, ngoài `50 ms` giả lập, ~`24 ms` còn lại là chi phí HTTP + commit InnoDB.
- **Độ trễ đầu-cuối (`end_to_end_ms`) & Tích tụ hàng đợi:** Với 1 tin đơn lẻ (`T2_ASYNC_1` = `60.35 ms`), overhead qua broker/consumer là ~`10 ms` trên nền `50 ms` giả lập. Khi đẩy dồn 100 tin (`T2_ASYNC_100`) với tốc độ gửi ~`265 tin/s` vào **1 Consumer duy nhất** (tốc độ xử lý lý thuyết tối đa ~`20 tin/s`, thực tế ~`14–16 tin/s` tính cả commit DB), hàng đợi tích tụ tuyến tính làm `end_to_end_ms` trung bình tăng lên `3358.15 ms` (P95 `6248.61 ms`), với tổng thời gian xử lý xong toàn bộ lô (`e2e_wall_ms = 6941.79 ms`) tương đương mức xử lý tuần tự của SYNC (`7356.58 ms`). Trong thực tế, để giảm `end_to_end_ms` cần tăng số lượng Consumer chạy song song (*Competing Consumers*).
- **Quan hệ `end_to_end_ms` vs `academic_ack_ms`:** Trong các lần đo SYNC này (`T1_SYNC_1`, `T1_SYNC_100`), `processed_at` ghi nhận thời điểm Finance chuẩn bị `conn.commit()`, nên `end_to_end_ms` (`51.92 ms`) nhỏ hơn `academic_ack_ms` (`73.76 ms`) một lượng bằng thời gian InnoDB commit fsync + phản hồi HTTP về client. Ngược lại ở ASYNC, `end_to_end_ms` luôn lớn hơn `academic_ack_ms`.
- **Tính sẵn sàng & An toàn dữ liệu:** T3/T4 chứng minh ASYNC tách rời sự phụ thuộc thời gian chạy khi Finance ngừng; T5 chứng minh thông điệp bền vững qua restart broker; T6/T7 chứng minh idempotency là bắt buộc dưới mô hình *at-least-once*; T8 minh họa đánh đổi phản hồi lỗi tức thì (HTTP `422`) vs xử lý bất đồng bộ qua DLQ; T9 chứng minh `auto_ack=True` làm mất cả lô 5/5 tin khi consumer sập giữa chừng.
