# PostgreSQL trong Scam Arena

PostgreSQL là nguồn dữ liệu lúc chạy. Compose dùng PostgreSQL 17 và volume `postgres-data`. `backend/app/database.py` mở pool tối đa 10 kết nối, chạy migration/seed trong transaction có advisory lock. Khởi động lại không xóa tài khoản hay lịch sử.

## Bảng và view đang dùng

| Nhóm | Nơi lưu | Vai trò |
| --- | --- | --- |
| Tài khoản | `app_users`, `auth_sessions`, `admin_user_events` | Tài khoản, hash mật khẩu/token, khóa và nhật ký quản trị. |
| Kịch bản | `scenarios`, `scenario_versions`, `dialogue_nodes`, `dialogue_transitions` | Danh mục, phiên bản bất biến, node, nhánh và điểm. |
| Lời thoại | `dialogue_lines` | Câu cố định, câu LLM, khóa cache, ưu tiên, hồ sơ đánh giá. |
| Phiên chơi | `call_sessions`, `call_turns` | Chủ phiên, phiên bản kịch bản, trạng thái, điểm, transcript và các lần tạo lại câu. |
| Luật | `intent_phrase_rules`, `intent_defaults` | Phrase rules bổ sung và luật kết thúc/dự phòng. |
| Duyệt dữ liệu | `data_review_items`, `data_review_runs`, `reviewed_utterances` | Hàng đợi chung, đợt quét và bản hiệu chỉnh đã duyệt. |
| Soạn/phát hành | `scenario_documents`, `practice_bundle_versions`, `conversation_reviews` | Bản nháp/hồ sơ duyệt, revision bộ seed và đánh giá/sửa lời thoại sau phiên. |
| Bằng chứng mô phỏng | `practice_events`, `practice_messages` | Thao tác trong ứng dụng và hộp thư theo phiên. |

Sau migration hiện tại có 20 bảng vật lý. `intent_review_candidates`, `conversation_memories`, `practice_judgements`, `practice_admin_drafts`, `practice_reviews` là các view tương thích; không phải bản sao dữ liệu cần đồng bộ. Bộ nhớ và đánh giá người chơi nằm trong `call_sessions`; bản nháp/hồ sơ duyệt nằm trong `scenario_documents`.

## Phiên bản kịch bản và seed

Các file `data/scenarios/*.json` và `practice_catalog.py` cung cấp nội dung ban đầu. Khi phát hành, graph và câu cố định thuộc một `scenario_versions` bất biến; `scenarios.active_version_id` chọn phiên bản cho phiên mới. Mỗi `call_sessions.scenario_version_id` giữ nguyên phiên bản cũ để tiếp tục và xem lại đúng lịch sử.

`practice_bundle_versions` ghi bộ seed đã xử lý. Sửa JSON rồi restart không tự bảo đảm đổi nội dung đang phục vụ. Cập nhật nội dung qua quy trình duyệt/phát hành; đổi bộ seed cần revision mới và kiểm tra version isolation. Seed giữ các nội dung admin/bot đã phát hành. Không sửa trực tiếp node/câu cố định của phiên bản published.

## Luồng xử lý và cache

Server kiểm tra chủ phiên, khóa hàng phiên, nhận diện intent, chọn nhánh/tính điểm, chọn hoặc sinh thoại và lưu lượt trong transaction. Các nguồn LLM dùng thời gian còn lại của ngân sách hiện tại. `submit_turn` vẫn giữ khóa/kết nối khi gọi dịch vụ ngoài để tuần tự hóa một phiên, nhưng các bước đọc luật, lookup và archive đã dùng lại kết nối đó. Cache/archive chạy trong savepoint: lỗi tùy chọn không làm hỏng transaction lượt chơi và rollback ngoài cũng rollback archive. Đã kiểm tra với pool chỉ có một kết nối.

Cache yêu cầu cùng node, intent, reprompt, prompt version và dấu vân tay ngữ cảnh. Dấu vân tay bao gồm chế độ, thông tin tình huống và lịch sử. Cùng bảng không có nghĩa mọi câu được dùng chéo ngữ cảnh. Câu LLM mới lưu `pending`; thích câu không tự duyệt. Xem [điều kiện đánh giá và tái sử dụng](semantic-cache-and-user-sync.md).

Các truy vấn cache trên đường sinh thoại chỉ tải các cột cần chọn/kiểm tra câu, tránh tải `review_context` và checklist JSON của tối đa 128 ứng viên. `call_turns.bot_reply_text` vẫn là ảnh chụp câu đã gửi; `line_id` liên kết kho câu khi có.

Công cụ `prewarm_lines` cũ đã bị chặn trước khi gọi DB/API; `LINE_POOL_SIZE` không còn dùng. Index `dialogue_lines_context_lookup_idx` phục vụ lookup theo node/intent/reprompt/prompt/context, chỉ chứa câu LLM bật và có trạng thái legacy/approved. Xem [phép đo và chi phí index](BOTTLENECK_RESULTS.md).

## Luật và quyền truy cập

Luồng chơi dùng luật Python, Rasa và LLM phân loại lại tùy cấu hình; không chỉ so khớp phrase trong DB. Câu `unknown` được đưa vào hàng đợi ngay khi lưu lượt; bot sau phiên đề xuất bằng provider nhắn tin. Admin duyệt mới thay đổi luật/dữ liệu được cho phép, không dùng key OpenAI review riêng.

`contains` so khớp trên văn bản bỏ dấu; `regex` chạy trên văn bản NFC/chữ thường. Khi sửa phrase bằng SQL, cập nhật cả `phrase_norm` và làm mới cache bằng restart. API duyệt hiện có tự xóa cache luật. Giữ kiểm thử phủ định và các nhãn xung đột trước khi bật một luật mới.

API phiên chơi yêu cầu đăng nhập và kiểm tra chủ sở hữu. API duyệt/quản trị yêu cầu admin. Mật khẩu và token được băm; cookie HttpOnly/SameSite=Lax có hạn 14 ngày. Cấu hình `AUTH_COOKIE_SECURE=true` khi chạy HTTPS. Không có tài khoản admin mặc định.

```sql
UPDATE app_users SET role = 'admin' WHERE username = 'ten_dang_nhap' RETURNING username, role;
```

## Truy vấn chẩn đoán

Ví dụ chạy `docker compose exec db psql -U scam_arena -d scam_arena`, rồi dùng SQL dưới đây. Thay tên user/database nếu đã đổi cấu hình.

```sql
SELECT s.scenario_name, s.active_version_id, v.revision
FROM scenarios s JOIN scenario_versions v ON v.version_id=s.active_version_id
ORDER BY s.scenario_name;

SELECT line_source, count(*) AS turns,
       round(avg(line_latency_ms)::numeric, 1) AS avg_line_latency_ms,
       round(percentile_cont(0.95) WITHIN GROUP (ORDER BY line_latency_ms)::numeric, 1) AS p95_line_latency_ms
FROM call_turns WHERE line_source IS NOT NULL GROUP BY line_source;

SELECT relname, pg_size_pretty(pg_total_relation_size(relid)) AS total_size
FROM pg_catalog.pg_statio_user_tables ORDER BY pg_total_relation_size(relid) DESC;

SELECT relname FROM pg_class
WHERE relnamespace='public'::regnamespace AND relkind='v' ORDER BY relname;
```

`line_latency_ms` đo phần chọn/sinh câu, chưa gồm toàn bộ Rasa, nhận dạng giọng nói, tạo giọng hoặc phát âm thanh. Cần đo riêng cache hit và P50/P95 khi so sánh phiên bản. Dùng [`EXPLAIN (ANALYZE, BUFFERS)`](https://www.postgresql.org/docs/17/using-explain.html) trên truy vấn SELECT của DB thử trước khi thêm index. Không thêm index chỉ vì bảng có nhiều cột; index cũng có chi phí ghi và lưu trữ.

## Sao lưu và kiểm tra migration

Trước migration gộp/xóa bảng, tạo dump bằng `pg_dump -Fc` và kiểm tra bằng `pg_restore --list`; giữ backup ngoài Git. Xem quy trình triển khai trong [README](../README.md#tinh-gọn-schema-và-khôi-phục). Khi quay lại schema cũ, cần code và backup tương ứng; chỉ rollback code chưa đủ.

Các công cụ `backend/tools/check_*.py` tạo/xóa database thử riêng. Chạy với tài khoản DB thử có quyền tạo database, không trỏ tới môi trường sản xuất. Danh sách kiểm tra và giới hạn môi trường nằm trong [bản rà soát](CODEBASE_REVIEW.md#kiểm-tra-và-giới-hạn).

Đổi mật khẩu trong `.env` không tự thay mật khẩu của volume PostgreSQL đã khởi tạo. Không xóa volume để xử lý vấn đề này nếu còn cần dữ liệu.
