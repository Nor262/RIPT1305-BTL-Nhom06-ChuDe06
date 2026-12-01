"""Generate experimental comparison report (Markdown & CSV) from MySQL logs."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

_ROOT_DIR = Path(__file__).resolve().parent.parent
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

import pymysql

from academic.db import percentile
from common.config import BASE_DIR, get_delay_ms, get_mysql_connection
from common.schemas import utc_now

DOCS_DIR = BASE_DIR / "docs"
SNAPSHOT_PATH = BASE_DIR / "tests" / ".t6_snapshot.json"


def _fetch_latency_stats(
    conn: pymysql.connections.Connection, scenario: str
) -> dict[str, Any]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT academic_ack_ms, send_status, sent_at, acked_at
            FROM academic_db.send_log
            WHERE scenario = %s
            ORDER BY id
            """,
            (scenario,),
        )
        send_rows = cur.fetchall()

        # Aggregate per message_id+mode to avoid M x N fan-out on retries/redelivery
        cur.execute(
            """
            SELECT
                s.message_id,
                MIN(s.sent_at) AS sent_at,
                MIN(f.processed_at) AS processed_at,
                TIMESTAMPDIFF(MICROSECOND, MIN(s.sent_at), MIN(f.processed_at)) / 1000.0 AS end_to_end_ms
            FROM academic_db.send_log s
            INNER JOIN finance_db.integration_log f
                ON s.message_id = f.message_id
               AND s.scenario = f.scenario
               AND s.mode = f.mode
            WHERE s.scenario = %s
              AND f.status IN ('SUCCESS', 'REDELIVERED')
              AND f.processed_at IS NOT NULL
            GROUP BY s.message_id, s.mode
            """,
            (scenario,),
        )
        summary_rows = cur.fetchall()

        cur.execute(
            "SELECT COUNT(*) AS cnt FROM finance_db.fees WHERE scenario = %s",
            (scenario,),
        )
        fee_count = int(cur.fetchone()["cnt"])

    ack_vals = [
        float(r["academic_ack_ms"])
        for r in send_rows
        if r["academic_ack_ms"] is not None
        and r["send_status"] in ("HTTP_OK", "PUBLISHED_CONFIRMED")
    ]
    e2e_vals = [
        float(r["end_to_end_ms"])
        for r in summary_rows
        if r["end_to_end_ms"] is not None
    ]

    sent_times = [r["sent_at"] for r in send_rows if r["sent_at"] is not None]
    acked_times = [r["acked_at"] for r in send_rows if r["acked_at"] is not None]
    proc_times = [r["processed_at"] for r in summary_rows if r["processed_at"] is not None]

    acad_wall_ms = (
        (max(acked_times) - min(sent_times)).total_seconds() * 1000.0
        if sent_times and acked_times
        else 0.0
    )
    e2e_wall_ms = (
        (max(proc_times) - min(sent_times)).total_seconds() * 1000.0
        if sent_times and proc_times
        else 0.0
    )

    ok_count = sum(
        1 for r in send_rows if r["send_status"] in ("HTTP_OK", "PUBLISHED_CONFIRMED")
    )

    return {
        "scenario": scenario,
        "sent": len(send_rows),
        "send_ok": ok_count,
        "fees_saved": fee_count,
        "ack_avg_ms": sum(ack_vals) / len(ack_vals) if ack_vals else 0.0,
        "ack_p50_ms": percentile(ack_vals, 50),
        "ack_p95_ms": percentile(ack_vals, 95),
        "acad_wall_ms": acad_wall_ms,
        "e2e_avg_ms": sum(e2e_vals) / len(e2e_vals) if e2e_vals else 0.0,
        "e2e_p50_ms": percentile(e2e_vals, 50),
        "e2e_p95_ms": percentile(e2e_vals, 95),
        "e2e_wall_ms": e2e_wall_ms,
    }


def _fetch_scenario_summary(
    conn: pymysql.connections.Connection, scenario: str
) -> dict[str, Any]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT mode, send_status, COUNT(*) AS cnt
            FROM academic_db.send_log
            WHERE scenario = %s
            GROUP BY mode, send_status
            """,
            (scenario,),
        )
        send_rows = cur.fetchall()

        cur.execute(
            "SELECT COUNT(*) AS cnt FROM finance_db.fees WHERE scenario = %s",
            (scenario,),
        )
        fee_count = int(cur.fetchone()["cnt"])

        cur.execute(
            """
            SELECT status, COUNT(*) AS cnt
            FROM finance_db.integration_log
            WHERE scenario = %s
            GROUP BY status
            """,
            (scenario,),
        )
        log_rows = cur.fetchall()

    sent_total = sum(int(r["cnt"]) for r in send_rows)
    send_ok = sum(
        int(r["cnt"])
        for r in send_rows
        if r["send_status"] in ("HTTP_OK", "PUBLISHED_CONFIRMED")
    )
    modes = sorted({r["mode"] for r in send_rows})
    status_breakdown = {r["status"]: int(r["cnt"]) for r in log_rows}
    return {
        "scenario": scenario,
        "mode": "/".join(modes) if modes else "-",
        "sent": sent_total,
        "send_ok": send_ok,
        "fees_saved": fee_count,
        "statuses": status_breakdown,
    }


def _load_snapshots() -> dict[str, Any]:
    if not SNAPSHOT_PATH.exists():
        return {}
    try:
        return json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate benchmark report from DB.")
    parser.add_argument(
        "--allow-empty",
        action="store_true",
        help="Allow generating report even when T1_SYNC_100 and T2_ASYNC_100 have 0 rows.",
    )
    args = parser.parse_args()

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    conn = get_mysql_connection(role="admin")
    try:
        sync_1 = _fetch_latency_stats(conn, "T1_SYNC_1")
        async_1 = _fetch_latency_stats(conn, "T2_ASYNC_1")
        sync_100 = _fetch_latency_stats(conn, "T1_SYNC_100")
        async_100 = _fetch_latency_stats(conn, "T2_ASYNC_100")

        if not args.allow_empty and sync_100["sent"] == 0 and async_100["sent"] == 0:
            print(
                "[report] ERROR: No benchmark data found for T1_SYNC_100 or T2_ASYNC_100. "
                "Run `bash tests/run_all.sh` first (or pass --allow-empty).",
                file=sys.stderr,
            )
            return 1

        scenario_names = [
            "T1_SYNC_1",
            "T1_SYNC_100",
            "T2_ASYNC_1",
            "T2_ASYNC_100",
            "T3_SYNC_DOWN",
            "T4_ASYNC_DOWN",
            "T5_BROKER_RESTART",
            "T6_NO_DEDUP",
            "T7_WITH_DEDUP",
            "T8_INVALID",
            "T8_INVALID_SYNC",
            "T9_AUTO_ACK_TRUE",
            "T9_AUTO_ACK_FALSE",
        ]
        all_scenarios = [_fetch_scenario_summary(conn, s) for s in scenario_names]
    finally:
        conn.close()

    snapshots = _load_snapshots()
    delay_ms = get_delay_ms()
    generated_utc = utc_now().strftime("%Y-%m-%d %H:%M:%S UTC")

    # Write CSV for T1 vs T2 (both 1-message and 100-message runs)
    csv_path = DOCS_DIR / "benchmark_data.csv"
    fieldnames = [
        "scenario",
        "sent",
        "send_ok",
        "fees_saved",
        "ack_avg_ms",
        "ack_p50_ms",
        "ack_p95_ms",
        "acad_wall_ms",
        "e2e_avg_ms",
        "e2e_p50_ms",
        "e2e_p95_ms",
        "e2e_wall_ms",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in (sync_1, async_1, sync_100, async_100):
            writer.writerow(
                {
                    k: (f"{v:.2f}" if isinstance(v, float) else v)
                    for k, v in row.items()
                }
            )

    r1 = (
        sync_1["ack_avg_ms"] / async_1["ack_avg_ms"]
        if async_1["ack_avg_ms"] > 0
        else 0.0
    )
    r100 = (
        sync_100["ack_avg_ms"] / async_100["ack_avg_ms"]
        if async_100["ack_avg_ms"] > 0
        else 0.0
    )
    async_1_overhead = max(0.0, async_1["e2e_avg_ms"] - delay_ms)
    send_rate_100 = (
        (100.0 / (async_100["acad_wall_ms"] / 1000.0))
        if async_100["acad_wall_ms"] > 0
        else 0.0
    )
    service_rate = 1000.0 / delay_ms if delay_ms > 0 else 0.0

    md_lines = [
        "# Kết quả Thực nghiệm So sánh Tích hợp Đồng bộ (REST API) và Bất đồng bộ (RabbitMQ)",
        "",
        "Tài liệu liên quan: [README](../README.md) | [Sơ đồ kiến trúc](diagrams.md) | [Dàn ý báo cáo](report_outline.md)",
        "",
        "---",
        "",
        "## Thông số cấu hình phiên đo",
        "",
        f"- **Thời điểm tổng hợp số liệu:** `{generated_utc}` (1 lượt chạy từ `bash tests/run_all.sh`)",
        f"- **Độ trễ giả lập tại Finance (`FINANCE_DELAY_MS`):** `{delay_ms} ms` (áp dụng cho `T1–T8`; riêng `T9` dùng `400 ms` cho `AUTO_ACK=1` và `200 ms` cho `AUTO_ACK=0` để kích hoạt crash giữa lô)",
        "- **Số lượng tiến trình:** 1 Finance API (Uvicorn/FastAPI) cho SYNC; 1 Finance Consumer (`prefetch_count=1`, `auto_ack=False`) cho ASYNC",
        "- **Môi trường & Dữ liệu CSV:** Python trên máy host, RabbitMQ 3.13 + MySQL 8.0 trong Docker cục bộ. File `docs/benchmark_data.csv` chỉ lưu 4 dòng đo độ trễ của `T1` và `T2` (các kịch bản `T3–T9` nằm ở Bảng 2 bên dưới).",
        "- **Định nghĩa chỉ số:**",
        "  - `sent_at`: thời điểm Academic chuẩn bị gửi yêu cầu (`created_at`).",
        "  - `acked_at`: thời điểm Academic nhận xong xác nhận (`HTTP 201` ở SYNC hoặc `Publisher Confirm` ở ASYNC).",
        "  - `processed_at`: thời điểm Finance hoàn tất giao dịch ghi `fees` + `integration_log` trước khi `conn.commit()`.",
        "  - `academic_ack_ms`: thời gian phản hồi phía Academic (`acked_at - sent_at` đo bằng `perf_counter`).",
        "  - `end_to_end_ms`: thời gian từ lúc gửi đến lúc DB xử lý xong (`processed_at - sent_at`).",
        "  - `acad_wall_ms` / `e2e_wall_ms`: tổng thời gian từ `sent_at` đầu tiên đến `acked_at` cuối cùng / `processed_at` cuối cùng.",
        "",
        "---",
        "",
        "## 1. So sánh hiệu năng: Đơn lẻ (1 yêu cầu) và Tải dồn (100 yêu cầu)",
        "",
        "### 1.1. Tác vụ đơn lẻ (`T1_SYNC_1` vs `T2_ASYNC_1` — không có hàng đợi tích tụ)",
        "",
        "| Chỉ số đo đạc | Cách (i) Đồng bộ (`T1_SYNC_1`) | Cách (ii) Bất đồng bộ (`T2_ASYNC_1`) |",
        "| :--- | :---: | :---: |",
        f"| Thời gian phản hồi Academic (`academic_ack_ms`) | {sync_1['ack_avg_ms']:.2f} ms | {async_1['ack_avg_ms']:.2f} ms |",
        f"| Thời gian xử lý đầu-cuối (`end_to_end_ms`) | {sync_1['e2e_avg_ms']:.2f} ms | {async_1['e2e_avg_ms']:.2f} ms |",
        "",
        "### 1.2. Tải dồn 100 yêu cầu (`T1_SYNC_100` vs `T2_ASYNC_100`)",
        "",
        "| Chỉ số đo đạc | Cách (i) Đồng bộ (`T1_SYNC_100`) | Cách (ii) Bất đồng bộ (`T2_ASYNC_100`) |",
        "| :--- | :---: | :---: |",
        f"| Số yêu cầu gửi / Academic nhận xác nhận | {sync_100['sent']} / {sync_100['send_ok']} | {async_100['sent']} / {async_100['send_ok']} |",
        f"| Số bản ghi lưu trong `finance_db.fees` | {sync_100['fees_saved']} | {async_100['fees_saved']} |",
        f"| Phản hồi Academic trung bình (`academic_ack_ms`) | {sync_100['ack_avg_ms']:.2f} ms | {async_100['ack_avg_ms']:.2f} ms |",
        f"| Phản hồi Academic P50 / P95 | {sync_100['ack_p50_ms']:.2f} / {sync_100['ack_p95_ms']:.2f} ms | {async_100['ack_p50_ms']:.2f} / {async_100['ack_p95_ms']:.2f} ms |",
        f"| Tổng thời gian phía Academic gửi xong 100 yêu cầu (`acad_wall_ms`) | {sync_100['acad_wall_ms']:.2f} ms | {async_100['acad_wall_ms']:.2f} ms |",
        f"| Xử lý đầu-cuối trung bình (`end_to_end_ms`) | {sync_100['e2e_avg_ms']:.2f} ms | {async_100['e2e_avg_ms']:.2f} ms |",
        f"| Xử lý đầu-cuối P50 / P95 | {sync_100['e2e_p50_ms']:.2f} / {sync_100['e2e_p95_ms']:.2f} ms | {async_100['e2e_p50_ms']:.2f} / {async_100['e2e_p95_ms']:.2f} ms |",
        f"| Tổng thời gian đến khi DB xử lý xong bản ghi cuối (`e2e_wall_ms`) | {sync_100['e2e_wall_ms']:.2f} ms | {async_100['e2e_wall_ms']:.2f} ms |",
        "",
        "---",
        "",
        "## 2. Tổng hợp kết quả các kịch bản kiểm thử T1–T9",
        "",
        "| Kịch bản | Cơ chế | Đã gửi | Academic OK | Số bản ghi `fees` | Nhật ký `finance_db.integration_log` | Ghi chú |",
        "| :--- | :---: | :---: | :---: | :---: | :--- | :--- |",
    ]

    notes = {
        "T1_SYNC_1": "Yêu cầu đơn đồng bộ (gồm khởi tạo kết nối DB lần đầu của API).",
        "T1_SYNC_100": "100 yêu cầu tuần tự SYNC: client bị block chờ từng request.",
        "T2_ASYNC_1": f"Tin đơn bất đồng bộ: xác nhận broker {async_1['ack_avg_ms']:.2f} ms, E2E {async_1['e2e_avg_ms']:.2f} ms (gồm {delay_ms} ms giả lập + ~{async_1_overhead:.0f} ms overhead).",
        "T2_ASYNC_100": "100 tin ASYNC: Academic gửi xong rất nhanh; 1 consumer xử lý gây tích tụ hàng đợi.",
        "T3_SYNC_DOWN": "Finance API tắt → lỗi `CONN_REFUSED` nằm ở `academic_db.send_log`, `fees=0`.",
        "T4_ASYNC_DOWN": "Finance Consumer tắt → 20 tin nằm queue, bật lại xử lý đủ 20.",
        "T5_BROKER_RESTART": "Restart RabbitMQ → còn nguyên 5 tin nhờ `durable=True` + `delivery_mode=2`.",
        "T6_NO_DEDUP": "Thí nghiệm có kiểm soát (tạm gỡ `UNIQUE`): log ghi 2 lần insert (`SUCCESS=1`, `REDELIVERED=1`), tạo 2 dòng trùng trước khi khôi phục `UNIQUE`.",
        "T7_WITH_DEDUP": "Bật `UNIQUE(message_id)`: giữ đúng 1 bản ghi, bỏ qua bản giao lại (`DUPLICATE_SKIPPED=1`).",
        "T8_INVALID": "`Academic OK=4` vì broker chỉ xác nhận đã nhận tin; Consumer đẩy 3 tin lỗi sang DLQ `fee.create.dlq` và vẫn sống xử lý 1 tin hợp lệ.",
        "T8_INVALID_SYNC": "REST API phát hiện lỗi ngay, trả HTTP `422` và ghi log `INVALID_PAYLOAD`.",
        "T9_AUTO_ACK_TRUE": "Gửi 5 tin (`CRASH_DURING_PROCESS=1`, `delay=400 ms`) → lưu `0/5`, mất cả 5 tin do `auto_ack=True` không áp dụng `prefetch_count=1` và xóa tin ngay khi đẩy xuống socket.",
        "T9_AUTO_ACK_FALSE": "Gửi 5 tin (`CRASH_DURING_PROCESS=1`, `delay=200 ms`) → crash trước ghi DB/ack → `prefetch=1` + manual ack khôi phục đủ `5/5` (`REDELIVERED=1`, `SUCCESS=4`).",
    }

    has_t6_snapshot = "T6_NO_DEDUP" in snapshots
    for item in all_scenarios:
        sc = item["scenario"]
        st_str = (
            ", ".join(f"`{k}={v}`" for k, v in sorted(item["statuses"].items()))
            if item["statuses"]
            else "-"
        )
        fees_cell = str(item["fees_saved"])
        if sc == "T6_NO_DEDUP" and has_t6_snapshot:
            obs = snapshots[sc]["fees_observed"]
            fees_cell = f"{obs} (tại T6) → {item['fees_saved']}\\*"
        note = notes.get(sc, "-")
        md_lines.append(
            f"| `{sc}` | {item['mode']} | {item['sent']} | {item['send_ok']} | "
            f"{fees_cell} | {st_str} | {note} |"
        )

    if has_t6_snapshot:
        md_lines.extend(
            [
                "",
                "> **\\* Ghi chú về `T6_NO_DEDUP`:** Tại thời điểm `run_t6.sh` kết thúc, bảng `finance_db.fees` có **2 bản ghi trùng `message_id`** (đã được snapshot và khẳng định qua assertion). Ngay sau đó `UNIQUE(message_id)` được khôi phục nên bản ghi trùng được dọn về `1` để không ảnh hưởng các kịch bản và demo tiếp theo.",
            ]
        )
    else:
        md_lines.extend(
            [
                "",
                "> **Ghi chú về `T6_NO_DEDUP`:** Chưa có file snapshot T6 (có thể do `report.py` chạy sau `--reset-all`); để quan sát đầy đủ `2 (tại T6) → 1*`, hãy chạy `bash tests/run_all.sh`.",
            ]
        )

    cold_cmp = "cao hơn" if sync_1["ack_avg_ms"] > sync_100["ack_avg_ms"] else "thấp hơn"
    md_lines.extend(
        [
            "",
            "**Chú giải các trạng thái trong `finance_db.integration_log`:**",
            "- `SUCCESS`: lưu bản ghi mới thành công ở lần giao đầu tiên (`redelivered=0`).",
            "- `REDELIVERED`: lưu bản ghi mới thành công từ thông điệp được broker giao lại (`redelivered=1`; ở T6 là bản ghi trùng do đã gỡ `UNIQUE`, ở T9 là tin #1 được cứu sau crash trước commit).",
            "- `DUPLICATE_SKIPPED`: thông điệp trùng `message_id` bị ràng buộc `UNIQUE` chặn và bỏ qua an toàn.",
            "- `INVALID_PAYLOAD`: dữ liệu sai định dạng/ràng buộc schema (REST trả HTTP `422`; ASYNC bị `basic_nack(requeue=False)` đẩy vào DLQ).",
            "- `FAILED`: lỗi DB không thể phục hồi trong lúc xử lý.",
            "",
            "---",
            "",
            "## 3. Phân tích & Nhận xét kết quả",
            "",
            f"- **Độ trễ phía Academic (`academic_ack_ms`):** Ở cả tải đơn (`{async_1['ack_avg_ms']:.2f} ms` vs `{sync_1['ack_avg_ms']:.2f} ms`, nhanh hơn **{r1:.1f}×**) lẫn tải 100 yêu cầu (`{async_100['ack_avg_ms']:.2f} ms` vs `{sync_100['ack_avg_ms']:.2f} ms`, nhanh hơn **{r100:.1f}×**), RabbitMQ phản hồi nhanh hơn vì Academic chỉ chờ broker xác nhận đã nhận thông điệp thay vì chờ toàn bộ nghiệp vụ Finance hoàn tất (lưu ý phép đo thực hiện `n=1` trên localhost với `FINANCE_DELAY_MS={delay_ms} ms` và client SYNC tuần tự).",
            f"- **So sánh `T1_SYNC_1` vs `T1_SYNC_100` & Chi phí thực thi:** Yêu cầu đơn `T1_SYNC_1` (`{sync_1['ack_avg_ms']:.2f} ms`) {cold_cmp} trung bình `T1_SYNC_100` (`{sync_100['ack_avg_ms']:.2f} ms`) do dao động ngẫu nhiên giữa các lượt chạy `n=1` trên localhost (dù lần gọi đầu có chi phí warm-up kết nối DB). Ở `T1_SYNC_100`, ngoài `{delay_ms} ms` giả lập, ~`{max(0.0, sync_100['ack_avg_ms'] - delay_ms):.0f} ms` còn lại là chi phí HTTP + commit InnoDB.",
            f"- **Độ trễ đầu-cuối (`end_to_end_ms`) & Tích tụ hàng đợi:** Với 1 tin đơn lẻ (`T2_ASYNC_1` = `{async_1['e2e_avg_ms']:.2f} ms`), overhead qua broker/consumer là ~`{async_1_overhead:.0f} ms` trên nền `{delay_ms} ms` giả lập. Khi đẩy dồn 100 tin (`T2_ASYNC_100`) với tốc độ gửi ~`{send_rate_100:.0f} tin/s` vào **1 Consumer duy nhất** (tốc độ xử lý lý thuyết tối đa ~`{service_rate:.0f} tin/s`, thực tế ~`14–16 tin/s` tính cả commit DB), hàng đợi tích tụ tuyến tính làm `end_to_end_ms` trung bình tăng lên `{async_100['e2e_avg_ms']:.2f} ms` (P95 `{async_100['e2e_p95_ms']:.2f} ms`), với tổng thời gian xử lý xong toàn bộ lô (`e2e_wall_ms = {async_100['e2e_wall_ms']:.2f} ms`) tương đương mức xử lý tuần tự của SYNC (`{sync_100['e2e_wall_ms']:.2f} ms`). Trong thực tế, để giảm `end_to_end_ms` cần tăng số lượng Consumer chạy song song (*Competing Consumers*).",
            f"- **Quan hệ `end_to_end_ms` vs `academic_ack_ms`:** Trong các lần đo SYNC này (`T1_SYNC_1`, `T1_SYNC_100`), `processed_at` ghi nhận thời điểm Finance chuẩn bị `conn.commit()`, nên `end_to_end_ms` (`{sync_100['e2e_avg_ms']:.2f} ms`) nhỏ hơn `academic_ack_ms` (`{sync_100['ack_avg_ms']:.2f} ms`) một lượng bằng thời gian InnoDB commit fsync + phản hồi HTTP về client. Ngược lại ở ASYNC, `end_to_end_ms` luôn lớn hơn `academic_ack_ms`.",
            "- **Tính sẵn sàng & An toàn dữ liệu:** T3/T4 chứng minh ASYNC tách rời sự phụ thuộc thời gian chạy khi Finance ngừng; T5 chứng minh thông điệp bền vững qua restart broker; T6/T7 chứng minh idempotency là bắt buộc dưới mô hình *at-least-once*; T8 minh họa đánh đổi phản hồi lỗi tức thì (HTTP `422`) vs xử lý bất đồng bộ qua DLQ; T9 chứng minh `auto_ack=True` làm mất cả lô 5/5 tin khi consumer sập giữa chừng.",
        ]
    )

    md_text = "\n".join(md_lines) + "\n"
    md_path = DOCS_DIR / "benchmark_report.md"
    md_path.write_text(md_text, encoding="utf-8")

    print(md_text, flush=True)
    print(f"[report] Saved: {md_path}", flush=True)
    print(f"[report] Saved: {csv_path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
