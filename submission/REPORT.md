# Báo cáo công bố orders

## R1 · Chất lượng và đối soát

Nguồn số liệu: `results/quality.json` (khóa `integration`), `results/integration.json`, `results/gate.json` (`hold.order_diffs`).

Trên lô tích hợp, Q01 có 32/4054 đơn vị lỗi (HOLD), Q02 có 8/2000 (HOLD), Q03 có 9/4252 (QUARANTINE), Q04 có 27/4252 (QUARANTINE), Q05 có 162/4090 (WARN) và Q06 có 60/4252 lỗi nhưng tỷ lệ đạt 98,6% nên vẫn PASS ở ngưỡng 95%. Q05 và Q06 dùng severity `WARN` thay cho `HOLD`; nếu nâng Q05 lên HOLD thì 162 khóa trùng do replay (đã được dedup ở Silver) sẽ chặn Gold dù không làm sai số tiền, còn nếu hạ Q01 xuống WARN thì lệch tiền với ledger sẽ lọt ra Gold. Gold được so theo nhóm `(cutoff_utc, order_date_utc, region, currency)` vì tổng lô có thể che sai lệch bù trừ giữa các nhóm (dịch 1 VND từ nhóm này sang nhóm khác vẫn giữ tổng). Ở ca hold, O-1042 có 240.000 VND ở Silver nhưng 480.000 VND ở ứng viên (nhóm NORTH: 460.000 so với 700.000 VND), nên `gate.json` ghi `HOLD / GROUP_MISMATCH` và con trỏ vẫn là `gold-prev`.

## R2 · Nguồn đối chứng

Nguồn số liệu: `results/quarantine.jsonl` (dòng `rule_id` = `Q01`), `data/integration/order_events.jsonl` (đọc dòng theo `raw_ref`), `data/integration/payments_ledger.csv`.

Đơn O-00141 (`ingest_id` `orders:0:816`, `order_events.jsonl#L817`, source_seq 2) có `amount_vnd` 261.500, là số nguyên không âm, trạng thái `paid` hợp lệ nên qua Q04, nhưng ledger ghi 261.000 cho cùng khóa nên Q01 bắt với mã `ACCURACY_MISMATCH`. Validity chỉ kiểm giá trị có đúng kiểu và miền hay không, không biết giá trị đó có đúng sự thật hay không. Hệ thật cần nguồn độc lập với pipeline, ví dụ sổ cái thanh toán hoặc cổng thanh toán, và đối chiếu theo khóa `(order_id, source_seq)` như Q01.

## R3 · Hợp đồng và RACI

Nguồn số liệu: `results/ci/results.xml`, `results/ci/summary.json`, `contracts/ownership.yaml`.

JUnit có 3 ca: `minor_rename` bị `BREAKING_REQUIRES_MAJOR` (đổi `status` thành `order_status` là một REMOVE và một ADD nhưng version chỉ tăng minor), `major_unapproved` bị `MISSING_CONSUMER_APPROVAL` (đã lên major nhưng thiếu phê duyệt khớp digest candidate của các consumer bắt buộc) và `major_approved` đạt `MIGRATION_VERIFIED` với fixture PASS. Đề xuất: lên 2.0.0, giữ song song `status` và `order_status` một khoảng thời gian do owner và các consumer thống nhất (đề xuất tham khảo 30 ngày, cần xác nhận với `revenue_dashboard`, `cancel_training_set`, `orders_agent`), người duyệt là `orders_owner` cùng ba consumer bắt buộc. Một dòng RACI từ ownership: `orders_owner: A`, và chỉ có một A trong `change_raci` (`orders_steward: R`, `platform_custodian: R`, `privacy_officer: C`). Tôi không làm S2 nên không có đối chiếu datacontract-cli.

## R4 · Lineage và độ phủ

Nguồn số liệu: `results/lineage/deck/events.jsonl`, `results/lineage/deck/impact.json`, `results/lineage/full/impact.json`.

Run ID `normalize_orders` ở ca deck là `7924f02e-8cad-5692-bb04-7b3993fccb16`, input Bronze mang version `delta:14`. Đường tới view là `source.orders/status` → `bronze.order_events/after.status` → `silver.orders/status` → `serving.orders_agent/order_status`. Coverage 2/3 nghĩa là còn thiếu cạnh nguồn → Bronze, nên từ `source.orders/status` tác động chỉ là `POSSIBLE_IMPACT`, trong khi từ `bronze.order_events/after.status` hai cạnh sau đã quan sát nên là `CONFIRMED_IMPACT`. Để xác nhận đường từ nguồn cần thêm sự kiện ingest ghi cạnh nguồn → Bronze (ca full đạt 3/3).

## R5 · Quyền đọc và lưu giữ

Nguồn số liệu: `results/audit.jsonl`, `results/access.json`, `results/pii.json` (`errors`), `docs/LEGAL_NOTES.md`.

`req-01` (agent_north, vùng NORTH) được `ALLOW / ALLOW_REGION`, trả 1 hàng O-1042 với email che `n***@orders.invalid` và ghi chú `Gọi [PHONE] trước khi giao.`; `req-03` (agent_north xin SOUTH) bị `DENY / REGION_DENIED`, `row_count` 0 và 0 lượt SQL. Trên tập công khai detector đạt precision 1,0 và recall 1,0 (78 đúng, 0 báo nhầm, 0 bỏ sót, `errors` rỗng), nên tôi không quan sát ca lỗi; tập này nhỏ nên không bảo đảm với dữ liệu thật. Khi detector bỏ sót, nhãn `restricted` trên hợp đồng `customers` và projection cố định của view vẫn giữ `full_name`, `email`, `phone`, `national_id` khỏi agent, cùng lọc theo vùng. Theo Nghị định 356/2025/NĐ-CP Điều 3 khoản 1, 7, 11, họ tên, số điện thoại, số định danh (và thông tin nối được với cá nhân như `customer_id`) cần bảo vệ; view chỉ thu hẹp cột và vùng, còn email che và mã đơn vẫn có thể liên kết với dữ liệu khác. Đề xuất giữ quarantine 30 ngày cho đối soát và phát lại rồi xóa theo Luật 91/2025/QH15 Điều 3 khoản 4 (lưu trong thời gian phù hợp), ngoại lệ lưu giữ cần lý do và người có thẩm quyền; căn cứ pháp lý chính xác cần Legal xác nhận.
