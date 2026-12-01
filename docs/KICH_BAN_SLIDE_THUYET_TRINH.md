# Kịch bản Slide Thuyết trình — Chủ đề 06 (RIPT1305: Nhập môn Tích hợp Hệ thống)

Tài liệu liên quan: [Báo cáo Word](BAO_CAO_CHU_DE_06.md) | [Kịch bản Demo, Cheatsheet & Q&A](KICH_BAN_DEMO_VA_QA.md) | [Số liệu Benchmark](benchmark_report.md) | [Sơ đồ gốc](diagrams.md)

---

## 1. Phân bổ thời lượng & Chia vai (Khung 18 phút / mục tiêu 15–20 phút)

- **Quy ước thành viên Nhóm 6:** **TV1** = Trần Nhật Phúc (`B24DCCC229`, Trưởng nhóm) · **TV2** = Nguyễn Chí Tâm (`B24DCCC241`) · **TV3** = Lê Duy Mạnh (`B24DCCC191`).

| Giai đoạn | Thời lượng | Mốc giờ | Phụ trách | Nội dung chính |
| :--- | :---: | :---: | :---: | :--- |
| **Phần 1: Lý thuyết & Kiến trúc** | 5,0 phút | `00:00 – 05:00` | **TV1** | Slide 1–5: Đặt vấn đề Academic → Finance, liên hệ RIPT1305, 3 điểm chứng minh, kiến trúc 2 DB độc lập, cấu hình RabbitMQ bền vững |
| **Phần 2: Demo Trực tiếp T1–T9** | 9,5 phút | `05:00 – 14:30` | **TV2** | Slide 6 + Thực thi trực tiếp: REST (`curl`/Swagger UI) → T1–T2 → T3 vs T4 (`--pause` + RabbitMQ UI) → T5 → T6 vs T7 → T8 (+ DLQ UI) → T9 → `report.py` |
| **Phần 3: Số liệu, Đánh đổi & Q&A** | 3,5 phút | `14:30 – 18:00` | **TV3** | Slide 7–10: Đối chiếu 1 vs 100 req, giải thích tích tụ hàng đợi, tổng hợp T1–T9, bảng đánh đổi kiến trúc theo 4 phong cách EIP, kết luận & mở Q&A |

> **Quy tắc trình bày nhóm 3 người:**
> - Trước khi kết thúc phần của mình, người đang nói luôn đọc câu chuyển tiếp (transition cue) để người kế tiếp không bị khựng.
> - Trong khi **TV1** nói Slide 5 (cấu hình RabbitMQ), **TV2** đứng sẵn cạnh máy đã mở 2 cửa sổ (Terminal Ghostty chữ to 13–14pt + Chrome 2 tab: `127.0.0.1:15672/#/queues` và `127.0.0.1:8000/docs`) để bấm chạy ngay khi đến Slide 6.

---

## 2. Kịch bản chi tiết từng Slide (10 Slide)

### Slide 1 — Trang bìa & Dẫn nhập (00:00 – 00:40 | TV1 · ~40 giây)

- **Tiêu đề Slide:** So sánh Tích hợp Đồng bộ (REST API) và Bất đồng bộ (RabbitMQ) trong Nghiệp vụ Tạo khoản Học phí
- **Nội dung hiển thị trên Slide:**
  - Học phần: Nhập môn Tích hợp Hệ thống (`RIPT1305`) — Chủ đề 06
  - Nghiệp vụ thực nghiệm: **Academic** (Đào tạo) → gửi yêu cầu tạo khoản học phí → **Finance** (Tài chính)
  - 3 mục tiêu chứng minh: **Sẵn sàng (Availability)** · **Không mất tin (Durability)** · **Chống xử lý lặp (Idempotency)**
  - Nhóm 6: Trần Nhật Phúc (`B24DCCC229`), Nguyễn Chí Tâm (`B24DCCC241`), Lê Duy Mạnh (`B24DCCC191`)
- **Hình ảnh / Sơ đồ đính kèm:** Logo Học viện Công nghệ Bưu chính Viễn thông (PTIT)
- **Liên hệ bài giảng RIPT1305:**
  - *Slide Tiết 1 (tr. 4, 16–17):* Mở đầu môn học bằng chính bài toán thực tế tại trường: *"Sinh viên đăng ký học phần ở Đào tạo — sau khi đăng ký thành công, chuyện gì xảy ra tiếp theo?"* → Nếu Đào tạo không tích hợp với Tài chính, sinh viên đăng ký xong không có hóa đơn đóng học phí.
- **Lời thoại mẫu (TV1):**
  > "Em xin chào thầy/cô và các bạn. Hôm nay nhóm em trình bày Chủ đề 06 của học phần Nhập môn Tích hợp Hệ thống: **So sánh tích hợp đồng bộ qua REST API và bất đồng bộ qua RabbitMQ** trên nghiệp vụ quen thuộc của chính trường mình: khi sinh viên đăng ký học phần xong ở phân hệ Đào tạo (`Academic`), hệ thống phải tạo khoản thu học phí bên Tài chính (`Finance`). Bài trình bày gồm 3 phần: em (**TV1**) trình bày bài toán và kiến trúc, bạn (**TV2**) chạy demo thực nghiệm đủ cả 9 kịch bản T1–T9 trên máy thật, và bạn (**TV3**) phân tích số liệu cùng bảng đánh đổi kiến trúc."

---

### Slide 2 — Bối cảnh Nghiệp vụ & Cơ sở Lý thuyết RIPT1305 (00:40 – 01:50 | TV1 · ~1 phút 10 giây)

- **Tiêu đề Slide:** Phá bỏ Data Silos & Chọn mô hình Tích hợp
- **Nội dung hiển thị trên Slide:**
  - **Academic DB** và **Finance DB** tách biệt độc lập (tránh *Shared Database coupling*)
  - Đối chiếu 2 cơ chế tích hợp:
    - **Cách (i) Đồng bộ (Synchronous Middleware):** `Academic` gọi `HTTP POST /api/fees` và **chờ (block)** tới khi `Finance` commit DB xong mới đi tiếp
    - **Cách (ii) Bất đồng bộ (Asynchronous Middleware / MOM):** `Academic` gửi thông điệp vào hàng đợi `fee.create` trên RabbitMQ, nhận xác nhận từ Broker rồi **giải phóng ngay**
  - Thông điệp chuẩn: `message_id` (UUID), `student_id`, `course_id`, `amount`, `created_at`
- **Hình ảnh / Sơ đồ đính kèm:** Sơ đồ khối tóm tắt 2 luồng ([docs/diagrams/01-architecture.png](diagrams/01-architecture.png) — có thể cắt/zoom nhanh hoặc đặt song song với Slide 3)
- **Liên hệ bài giảng RIPT1305:**
  - *Slide Tiết 1 (tr. 19):* `Integration ≠ Connection` — không chỉ kết nối được TCP/HTTP là xong, mà phải bảo đảm phối hợp nghiệp vụ và dữ liệu nhất quán khi có sự cố.
  - *Slide Tiết 2 (tr. 2–10, 54, 67–77):* Bài toán *Data Silos* và *Horizontal Integration* giữa Đào tạo – Tài chính; đáp ứng nguyên tắc **SHARE** & **MINIMAL CHANGE** của EAI nhưng vẫn tôn trọng *Data Ownership* (mỗi bên giữ DB riêng).
  - *Slide Tiết 4 (tr. 10–14, 24–28):* *Interface Processing* & câu hỏi kinh điển ở tr. 28: *"Nếu Finance bị lỗi trong lúc sinh viên đăng ký học phần thì phải làm gì?"*
  - *Slide Tiết 5 (tr. 13–18, 22, 32, 39–44):* Phân biệt *Synchronous Middleware* vs *Asynchronous Middleware (MOM)*; câu hỏi tr. 22 (*"Nếu hệ thống đích đang down, nguồn có thể gửi vào queue trước không?"*); so sánh phong cách #3 (`RPC/REST`) vs #4 (`Messaging`) trong 4 phong cách EIP của Gregor Hohpe & Bobby Woolf.
- **Lời thoại mẫu (TV1):**
  > "Trong bài giảng Chương 1 và Chương 2, thầy cô đã đặt câu hỏi: nếu `Academic` và `Finance` là hai silo dữ liệu tách rời, cách đơn giản nhất là chọc thẳng vào chung một database (*Shared Database*), nhưng làm vậy tạo ra *tight coupling* về schema và vi phạm quyền sở hữu dữ liệu (*Data Ownership*). Vì vậy nhóm em tách hẳn 2 database và triển khai 2 cách giao tiếp qua giao diện chuẩn như Chương 3 đã học: Cách (i) dùng **REST API đồng bộ** — giống như gọi điện thoại phải đợi đầu dây bên kia nhấc máy; và Cách (ii) dùng **Message-Oriented Middleware RabbitMQ bất đồng bộ** — giống như gửi thư qua bưu điện có giấy biên nhận, không bắt buộc người nhận phải trực tuyến ngay lúc gửi."

---

### Slide 3 — Kiến trúc Tổng thể & Thiết kế Cơ sở Dữ liệu Độc lập (01:50 – 03:05 | TV1 · ~1 phút 15 giây)

- **Tiêu đề Slide:** Kiến trúc Hệ thống & Tách biệt Hai Cơ sở Dữ liệu
- **Nội dung hiển thị trên Slide:**
  - **Academic (Python Host):** `client_sync.py` (SYNC), `publisher.py` (ASYNC) → ghi `academic_db.send_log` (`academic_user`)
  - **Docker Middleware & DB:** RabbitMQ 3.13 (`5672` / UI `15672`) + MySQL 8.0 (`3306`)
  - **Finance (Python Host):** `api.py` (FastAPI `:8000`), `consumer.py` (Pika) → ghi `finance_db` (`finance_user`)
  - **3 bảng cốt lõi:**
    1. `academic_db.send_log`: ghi vết phía nguồn (bắt được cả `CONN_REFUSED` khi Finance tắt)
    2. `finance_db.fees`: khóa `UNIQUE(message_id)` + `CHECK (amount > 0)`
    3. `finance_db.integration_log`: đủ 3 mốc `sent_at`, `received_at`, `processed_at` + trạng thái (`SUCCESS`, `REDELIVERED`, `DUPLICATE_SKIPPED`, `INVALID_PAYLOAD`, `FAILED`)
- **Hình ảnh / Sơ đồ đính kèm:** [docs/diagrams/01-architecture.png](diagrams/01-architecture.png)
- **Liên hệ bài giảng RIPT1305:**
  - *Slide Tiết 2 (tr. 61–66):* Phân tích 5 thách thức EAI — cụ thể là **Organization / Data ownership** (áp dụng quyền tối thiểu `academic_user` vs `finance_user`) và **Availability / Single Point of Failure**.
  - *Slide Tiết 4 (tr. 10–14):* Giảm *Coupling* ở tầng dữ liệu bằng cách tách DB, tăng *Cohesion* khi `api.py` và `consumer.py` dùng chung hàm giao dịch `save_fee_and_log()` trong `finance/db.py`.
- **Lời thoại mẫu (TV1):**
  > "Đây là kiến trúc tổng thể của hệ thống. Điểm đáng chú ý đầu tiên là nhóm em tách hẳn 2 schema với 2 tài khoản quyền tối thiểu (*least privilege*): `academic_user` chỉ đọc được bảng mẫu và ghi `send_log` bên `academic_db`, hoàn toàn không đụng vào `finance_db`. Mọi thời điểm đều chuẩn hóa sang UTC microsecond (`DATETIME(6)`) trên cùng một máy để tính đúng 2 đại lượng: **thời gian phản hồi phía Academic** (`acked_at - sent_at`) và **thời gian xử lý đầu–cuối** (`processed_at - sent_at`). Đồng thời bên Finance, mỗi lần lưu khoản học phí và ghi `integration_log` đều gói trong **cùng một transaction duy nhất** để không bao giờ bị lệch trạng thái."

---

### Slide 4 — Luồng Đồng bộ vs Bất đồng bộ & Bản chất At-least-once (03:05 – 04:05 | TV1 · ~1 phút)

- **Tiêu đề Slide:** So sánh Ranh giới Chờ & Hệ quả At-least-once
- **Nội dung hiển thị trên Slide:**
  - **Luồng SYNC (`02-sync-flow`):** `Academic` bị chặn toàn bộ thời gian `FINANCE_DELAY_MS` (50 ms) + `COMMIT` MySQL; nếu `Finance API` tắt → `ConnectionRefusedError` tức thì
  - **Luồng ASYNC (`03-async-flow`):** `Academic` chỉ chờ *Publisher Confirm* rồi kết thúc; `Consumer` xử lý bất đồng bộ sau
  - **Tại sao *At-least-once* tất yếu sinh lặp?**
    - Nếu `Consumer` đã `COMMIT` DB nhưng crash ngay trước `basic_ack` → RabbitMQ giao lại (`redelivered=true`)
    - Do đó, **bất đồng bộ bền vững bắt buộc phải đi kèm Idempotency** (`UNIQUE(message_id)`)
- **Hình ảnh / Sơ đồ đính kèm:** Đặt 2 sơ đồ tuần tự cạnh nhau: [docs/diagrams/02-sync-flow.png](diagrams/02-sync-flow.png) và [docs/diagrams/03-async-flow.png](diagrams/03-async-flow.png)
- **Liên hệ bài giảng RIPT1305:**
  - *Slide Tiết 5 (tr. 13–18):* Minh họa trực diện định nghĩa trong slide: *"Synchronous Middleware buộc ứng dụng phải pause processing để chờ trả lời, còn Asynchronous Middleware tách nguồn và đích để xử lý độc lập."*
- **Lời thoại mẫu (TV1):**
  > "Nhìn vào hai biểu đồ tuần tự này, ranh giới khác biệt nằm đúng ở điểm chờ của `Academic`: bên trái (SYNC), `Academic` chờ xuyên suốt tới tận khi `finance_db` commit xong; bên phải (ASYNC), `Academic` dừng chờ ngay tại bước *Publisher Confirm* từ RabbitMQ. Nhưng sự tách rời này đi kèm một đánh đổi quan trọng mà nhóm em chứng minh rất kỹ: RabbitMQ với cấu hình bền vững chạy theo mô hình **at-least-once** — không phải *exactly-once*. Nếu Consumer vừa ghi DB xong mà sập nguồn trước khi báo `basic_ack`, Broker sẽ gửi lại bản tin đó với cờ `redelivered=true`. Nếu không có khóa chống lặp ở DB, hệ thống sẽ thu trùng tiền học phí."

---

### Slide 5 — Cấu hình RabbitMQ Bắt buộc (Điểm ăn tiền kỹ thuật) (04:05 – 05:00 | TV1 · ~55 giây)

- **Tiêu đề Slide:** 6 Cấu hình Bảo đảm Độ tin cậy trên RabbitMQ
- **Nội dung hiển thị trên Slide:** (Bảng 6 dòng ngắn gọn)
  1. Queue bền vững: `durable=True` (metadata hàng đợi sống qua restart)
  2. Thông điệp bền vững: `delivery_mode=2` + `mandatory=True` (payload ghi đĩa)
  3. Xác nhận gửi: `channel.confirm_delivery()` (*Publisher Confirms*)
  4. Xác nhận xử lý thủ công: `auto_ack=False` → chỉ `basic_ack` sau `conn.commit()`
  5. Điều tiết tải: `basic_qos(prefetch_count=1)` (nhận từng tin một)
  6. Chống "thuốc độc" (*Poison Pill*): `x-dead-letter-exchange: fee.dlx` + `basic_nack(requeue=False)` → đẩy tin hỏng sang `fee.create.dlq`
- **Hình ảnh / Sơ đồ đính kèm:** Hình DLQ minh họa nhỏ hoặc sơ đồ [docs/diagrams/05-invalid-dlq-t8.png](diagrams/05-invalid-dlq-t8.png) (hoặc chỉ giữ bảng 6 cấu hình cho thoáng mắt)
- **Liên hệ bài giảng RIPT1305:**
  - *Slide Tiết 5 (tr. 32 & 42):* MOM bảo đảm độ tin cậy và tách rời không gian–thời gian tối đa chỉ khi Broker lưu trữ bền vững và bên tiêu thụ xác nhận giao dịch thành công.
- **Lời thoại mẫu (TV1) + Chuyển vai sang TV2:**
  > "Để mô hình bất đồng bộ thực sự đáng tin cậy chứ không chỉ là 'gửi đại vào RAM rồi mất', nhóm em cấu hình đủ 6 lớp bảo vệ: hàng đợi `durable=True`, tin nhắn `delivery_mode=2`, bật *Publisher Confirms* ở đầu gửi, và `auto_ack=False` kết hợp `prefetch_count=1` ở đầu nhận. Riêng với dữ liệu lỗi định dạng, nếu trả ngược lại hàng đợi chính thì Consumer sẽ lặp vô tận, nên nhóm em gắn thêm **Dead-Letter Exchange `fee.dlx`** để đẩy sang hàng đợi cách ly `fee.create.dlq`. Ngay sau đây, mời bạn (**TV2**) trực tiếp trình diễn cả 9 kịch bản kiểm thử trên máy thật để chứng minh từng luận điểm này."

---

### Slide 6 — Lộ trình Demo Trực tiếp 9 Kịch bản (T1–T9) (05:00 – 14:30 | TV2 · ~30 giây giới thiệu slide + 9 phút thao tác máy)

- **Tiêu đề Slide:** Tổng quan Ma trận Kiểm thử T1–T9 (Demo Trực tiếp)
- **Nội dung hiển thị trên Slide:** (Lộ trình 4 cụm để người xem dễ theo dõi khi TV2 Alt-Tab sang Terminal & Browser)
  - **Mở màn (REST trực quan):** `curl` / Swagger UI (`201 Created`, `200 DUPLICATE_SKIPPED`, `422`)
  - **Cụm 1 — Hiệu năng chuẩn (`T1`, `T2`):** 1 req & 100 req (`FINANCE_DELAY_MS=50ms`)
  - **Cụm 2 — Sẵn sàng & Bền vững (`T3`, `T4 --pause`, `T5`):** Tắt Finance, RabbitMQ UI `Ready=20`, `docker compose restart rabbitmq`
  - **Cụm 3 — Xử lý lặp & DLQ (`T6` vs `T7`, `T8`):** Thí nghiệm có kiểm soát `CRASH_BEFORE_ACK=1`, `Error 1062 -> DUPLICATE_SKIPPED`, DLQ UI `Ready=3`
  - **Cụm 4 — Độ tin cậy Ack (`T9` & `report.py`):** 5 tin dưới `AUTO_ACK=1` vs `AUTO_ACK=0` → xuất báo cáo tổng hợp
- **Hình ảnh / Sơ đồ đính kèm:** Hoạt họa nhẹ/icon 4 cụm (không cần ảnh chụp sẵn vì TV2 sẽ chạy trực tiếp ngay lúc này; giữ ảnh chụp trong thư mục `docs/screenshots/` làm phương án dự phòng nếu máy trục trặc).
- **Liên hệ bài giảng RIPT1305:** Bao quát từ *Application Interface Integration* (`REST`) đến *MOM Queueing*, *Availability*, và *Error Handling* trong Chuỗi Tích hợp Doanh nghiệp.
- **Lời thoại mẫu (TV2) — Mở đầu Demo & Kết thúc Demo:**
  - *Mở đầu (trước khi Alt-Tab sang Terminal):*
    > "Cảm ơn **TV1**. Để chứng minh không phải chỉ nói lý thuyết trên slide, em sẽ chạy trực tiếp toàn bộ **9 kịch bản từ T1 đến T9** trên máy thật đang chạy Docker MySQL 8.0 và RabbitMQ 3.13. Trước tiên em thử gọi tay REST API để thầy/cô thấy hành vi từng request, sau đó chạy nối tiếp T1 đến T9 qua bộ script kiểm định tự động và kết xuất trực tiếp số liệu benchmark."
  - *(TV2 thực hiện Demo theo chi tiết trong [KICH_BAN_DEMO_VA_QA.md](KICH_BAN_DEMO_VA_QA.md))*
  - *Kết thúc Demo (sau khi chạy `report.py` xong, chuyển vai sang TV3):*
    > "Như thầy/cô vừa thấy trên màn hình, cả 9 kịch bản T1–T9 đều PASS và lệnh `report.py` vừa tổng hợp số liệu thực đo mới nhất ngay trên lớp. Em xin mời bạn (**TV3**) tiếp tục phân tích định lượng các con số này và rút ra bảng đánh đổi kiến trúc."

---

### Slide 7 — Phân tích Hiệu năng Thực nghiệm: 1 Yêu cầu vs 100 Yêu cầu (14:30 – 15:40 | TV3 · ~1 phút 10 giây)

- **Tiêu đề Slide:** So sánh Độ trễ Phản hồi Academic và Xử lý Đầu–Cuối (`T1` vs `T2`)
- **Nội dung hiển thị trên Slide:**
  - Tham số đo: `FINANCE_DELAY_MS = 50 ms`, 1 Finance API (SYNC) vs 1 Finance Consumer (ASYNC)
  - **1 yêu cầu đơn lẻ (`T1_SYNC_1` vs `T2_ASYNC_1`):**
    - Phản hồi Academic (`academic_ack_ms`): **62,56 ms** (SYNC) vs **33,22 ms** (ASYNC — nhanh hơn **1,9×**)
    - Xử lý đầu–cuối (`end_to_end_ms`): **54,12 ms** (SYNC) vs **60,35 ms** (ASYNC — gồm 50 ms giả lập + ~10 ms overhead qua Broker/DB, chênh +6,23 ms so với SYNC)
  - **Tải dồn 100 yêu cầu (`T1_SYNC_100` vs `T2_ASYNC_100`):**
    - Phản hồi Academic TB (`academic_ack_ms`): **73,76 ms** (P95 `85,83 ms`) vs **3,74 ms** (P95 `7,46 ms`) → **nhanh hơn 19,7×**!
    - Tổng thời gian Academic gửi xong 100 tin (`acad_wall_ms`): **7379,26 ms** (7,4 giây) vs **377,51 ms** (0,38 giây)
    - Xử lý đầu–cuối TB (`end_to_end_ms`): **51,92 ms** (SYNC) vs **3358,15 ms** (ASYNC, P95 `6248,61 ms`)
    - Tổng thời gian DB xong hết (`e2e_wall_ms`): **7356,58 ms** (SYNC) vs **6941,79 ms** (ASYNC)
- **Hình ảnh / Sơ đồ đính kèm:** [docs/diagrams/07-benchmark-chart.png](diagrams/07-benchmark-chart.png)
- **Liên hệ bài giảng RIPT1305:**
  - *Slide Tiết 5 (tr. 13–18):* Giải thích hiện tượng *blocking* của SYNC và lợi ích tách luồng xử lý (*non-blocking producer*) của ASYNC.
- **Lời thoại mẫu (TV3):**
  > "Cảm ơn **TV2**. Nhìn vào biểu đồ cột từ thực nghiệm vừa chạy, ở tải dồn **100 yêu cầu**, phản hồi phía Academic ở cách bất đồng bộ giảm từ **73,76 ms** xuống chỉ còn **3,74 ms** — nhanh gấp **19,7 lần**, giúp phân hệ Đào tạo giải phóng xong toàn bộ 100 sinh viên trong chưa đầy **0,38 giây** thay vì treo hơn **7,3 giây**. Tuy nhiên có một chi tiết rất hay dễ bị hiểu nhầm: vì sao độ trễ đầu–cuối trung bình (`end_to_end_ms`) của ASYNC lại vọt lên **3358 ms**? Lý do là Academic đẩy vào Broker với tốc độ **~265 tin/giây**, trong khi thí nghiệm này chỉ chạy **1 Consumer duy nhất** xử lý khoảng **14–16 tin/giây**, nên các tin đến sau phải xếp hàng chờ tuyến tính; nhưng tổng thời gian hệ thống tiêu hóa sạch 100 bản ghi xuống MySQL (`6942 ms`) vẫn tương đương thậm chí nhỉnh hơn SYNC (`7357 ms`). Trong thực tế chỉ cần tăng số lượng Consumer (*Competing Consumers*) thì thời gian chờ này giảm tuyến tính."

---

### Slide 8 — Tổng hợp Kết quả Chứng minh 3 Trụ cột (T1–T9) (15:40 – 16:30 | TV3 · ~50 giây)

- **Tiêu đề Slide:** Tổng hợp Kết quả Kịch bản Kiểm thử T1–T9
- **Nội dung hiển thị trên Slide:** (Bảng rút gọn theo 3 trụ cột chứng minh)
  - **1. Tính sẵn sàng (`T3` vs `T4`):**
    - Finance ngừng ở SYNC (`T3`): Gửi 5 → `CONN_REFUSED` **5/5**, `fees = 0` (mất yêu cầu nếu không retry)
    - Finance ngừng ở ASYNC (`T4`): Gửi 20 → queue `Ready = 20`, bật lại Consumer xử lý **20/20** (`SUCCESS=20`)
  - **2. Không mất thông điệp (`T5`, `T9`):**
    - Restart RabbitMQ (`T5`): **5/5** tin sống sót nhờ `durable=True` + `delivery_mode=2`
    - Crash giữa chừng lô 5 tin (`T9`): `auto_ack=True` làm **mất trắng 5/5** (`fees=0`); `auto_ack=False` + `prefetch=1` khôi phục **5/5** (`REDELIVERED=1, SUCCESS=4`)
  - **3. Xử lý lặp & Dữ liệu lỗi (`T6`, `T7`, `T8`):**
    - `T6` (tạm gỡ `UNIQUE`): tạo **2 dòng trùng** dưới `CRASH_BEFORE_ACK=1`
    - `T7` (bật `UNIQUE`): chặn lỗi `1062` → `DUPLICATE_SKIPPED=1`, giữ đúng **1 dòng**
    - `T8` (3 tin lỗi + 1 tin đúng): REST trả ngay **HTTP 422** (`fees=0`); ASYNC đẩy 3 tin sang **`fee.create.dlq`** và Consumer vẫn sống xử lý tin #4
- **Hình ảnh / Sơ đồ đính kèm:** Thu nhỏ 2 sơ đồ đối chứng [docs/diagrams/04-idempotency-t6-t7.png](diagrams/04-idempotency-t6-t7.png) và [docs/diagrams/06-auto-ack-t9.png](diagrams/06-auto-ack-t9.png) (hoặc hiển thị bảng tóm tắt kèm con số nổi bật).
- **Liên hệ bài giảng RIPT1305:**
  - *Slide Tiết 1 (tr. 19)* & *Tiết 2 (tr. 61):* Bảo đảm quy trình nghiệp vụ xuyên hệ thống ngay cả khi một mắt xích ngừng hoặc khởi động lại đột ngột.
- **Lời thoại mẫu (TV3):**
  > "Bảng tổng hợp 9 kịch bản khẳng định trọn vẹn 3 luận điểm đề bài yêu cầu: Thứ nhất về tính sẵn sàng, T3 và T4 chứng minh RabbitMQ loại bỏ sự phụ thuộc thời gian chạy khi Finance bảo trì. Thứ hai về độ bền vững, T5 và T9 chứng minh chỉ khi kết hợp đủ `durable=True`, `delivery_mode=2` và `manual ack` mới giữ trọn dữ liệu khi broker restart hay consumer chết giữa chừng; riêng `auto_ack=True` vô hiệu hóa cả `prefetch=1` khiến mất sạch cả lô 5 tin. Thứ ba về tính đúng đắn nghiệp vụ, cặp T6–T7 chứng minh `UNIQUE(message_id)` là chốt chặn bắt buộc của mô hình *at-least-once*."

---

### Slide 9 — Bảng Đánh đổi Kiến trúc (Trade-off Matrix) (16:30 – 17:20 | TV3 · ~50 giây)

- **Tiêu đề Slide:** Đánh đổi Giữa Tích hợp Đồng bộ (REST API) và Bất đồng bộ (RabbitMQ)
- **Nội dung hiển thị trên Slide:**

| Tiêu chí | Cách (i) Đồng bộ — REST API | Cách (ii) Bất đồng bộ — RabbitMQ |
| :--- | :--- | :--- |
| **Độ trễ phía nguồn** | Cao (chịu toàn bộ thời gian xử lý Finance: `73,76 ms`) | Rất thấp (chỉ chờ Broker confirm: `3,74 ms`, nhanh **19,7×**) |
| **Tính sẵn sàng** | Thấp: Finance sập → lỗi ngay (`CONN_REFUSED`) | Cao: tách rời *temporal coupling*, xử lý bù khi phục hồi |
| **Tính nhất quán** | Mạnh tức thì (*Strong consistency*) | Cuối cùng (*Eventual consistency* theo độ dài hàng đợi) |
| **Độ phức tạp vận hành** | Thấp (chỉ API + DB) | Cao hơn (thêm Broker, DLX/DLQ, giám sát backlog) |
| **Xử lý dữ liệu lỗi** | Báo lỗi tức thì cho người dùng (`HTTP 422`) | Không trả trực tiếp về client; cách ly qua DLQ hậu kiểm |
| **Yêu cầu Idempotency** | Khuyến nghị (khi client retry) | **Bắt buộc** (do bản chất giao nhận *at-least-once*) |

- **Hình ảnh / Sơ đồ đính kèm:** Không cần hình nặng; dùng bảng 2 màu nổi bật ô thắng thế của từng bên.
- **Liên hệ bài giảng RIPT1305:**
  - *Slide Tiết 5 (tr. 43–44):* Liên hệ trực tiếp *"Câu hỏi neo kiến thức"* của thầy trên lớp: không có công nghệ "tốt tuyệt đối", mà tùy nghiệp vụ: cần kiểm tra hợp lệ/trả lời ngay cho sinh viên (ví dụ tra cứu công nợ, validate input) → chọn **REST API**; cần ghi nhận sự kiện *sau đăng ký* chịu tải cao và chống sập dây chuyền → chọn **Messaging (RabbitMQ)**.
- **Lời thoại mẫu (TV3):**
  > "Từ số liệu thực tế, nhóm em rút ra bảng đánh đổi: Không phải lúc nào RabbitMQ cũng thay thế hoàn toàn REST API. Nếu sinh viên bấm 'Thanh toán' và cần kết quả thành công hay sai định dạng ngay lập tức trên giao diện, **REST API** thắng thế nhờ *strong consistency* và phản hồi `HTTP 422` tức thì. Ngược lại, với các tác vụ hậu xử lý sau đăng ký học phần như phát sinh công nợ, đồng bộ LMS hay gửi email, **RabbitMQ** vượt trội hoàn toàn về độ trễ cảm nhận và khả năng chịu lỗi khi dịch vụ đích tạm ngừng — với điều kiện đội kỹ thuật phải chấp nhận tính nhất quán cuối cùng, vận hành thêm DLQ và cài đặt chặt cơ chế chống lặp."

---

### Slide 10 — Kết luận & Hướng Mở rộng (17:20 – 18:00 | TV3 · ~40 giây)

- **Tiêu đề Slide:** Kết luận & Hướng Phát triển Hệ thống
- **Nội dung hiển thị trên Slide:**
  - **Kết luận:** Đã hiện thực & kiểm chứng tự động trọn vẹn `T1–T9` trên kiến trúc 2 DB tách biệt, chứng minh rõ ưu/nhược điểm của REST API vs RabbitMQ.
  - **3 hướng mở rộng thực tế:**
    1. **Competing Consumers:** Tăng số worker `finance.consumer` song song để triệt tiêu hàng đợi tích tụ ở tải cao.
    2. **Transactional Outbox Pattern:** Lưu sự kiện vào bảng outbox tại `academic_db` trước khi đẩy sang Broker, phòng trường hợp chính RabbitMQ mất kết nối.
    3. **Pub/Sub đa phân hệ (Topic Exchange):** Mở rộng từ `Academic` sang đồng thời `Finance`, `LMS` và `Email` (như bài toán `Topic: student.enrolled` ở Tiết 5 slide 24).
- **Hình ảnh / Sơ đồ đính kèm:** QR/link repo & lời cảm ơn (`Trân trọng cảm ơn Thầy/Cô đã lắng nghe — Nhóm em xin sẵn sàng trả lời câu hỏi`).
- **Liên hệ bài giảng RIPT1305:**
  - *Slide Tiết 5 (tr. 24–25):* `Topic: student.enrolled` — mô hình Publish/Subscribe cho bài toán một sự kiện ở Đào tạo kích hoạt đồng thời nhiều hệ thống phía sau.
- **Lời thoại mẫu (TV3):**
  > "Tóm lại, qua 9 kịch bản thực nghiệm trên hai cơ sở dữ liệu độc lập, nhóm em đã chứng minh được tính sẵn sàng, tính bền vững thông điệp và sự cần thiết của *idempotency* khi chuyển từ tích hợp đồng bộ sang bất đồng bộ. Trong thực tế sản xuất, hệ thống có thể mở rộng thêm nhiều Consumer chạy song song để giảm độ trễ đầu–cuối, bổ sung **Transactional Outbox** để chống cả tình huống Broker gián đoạn, và dùng **Topic Exchange** phát sự kiện `student.enrolled` sang đồng thời Tài chính, LMS và Email như mô hình Chương 3 đã giới thiệu. Phần trình bày và demo của nhóm em đến đây là hết, kính mong nhận được nhận xét và câu hỏi từ Thầy/Cô ạ!"
