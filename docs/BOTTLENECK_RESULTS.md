# Kết quả xử lý điểm nghẽn hiện có

Cập nhật 02/12/2026. Thay đổi đi theo P1 → P2 → P3 của [bản rà soát](CODEBASE_REVIEW.md). Không thêm module ứng dụng, dịch vụ DB/cache hay model mới. Các tool mới chỉ phục vụ đo và kiểm tra, dùng dữ liệu tổng hợp và database dùng một lần.

## P1 Kết nối DB và lời thoại

`submit_turn` truyền kết nối đang dùng cho lookup/archive lời thoại và cursor cho luật nhận diện. Các bước này không lấy thêm kết nối khi pool đã đầy. Cache/archive dùng transaction lồng của Psycopg, tức savepoint trong transaction lượt: lỗi tùy chọn rollback riêng; rollback lượt cũng loại archive. Giữ khóa hàng phiên để hai tab không ghi trùng lượt. Đọc luật qua cursor không đưa dữ liệu chưa commit vào cache dùng chung.

Phép đo dùng pool đã mở đủ 10 kết nối, timeout thử 0,35 giây, LLM giả chờ 50 ms, 1/4/10 tài khoản, ba đợt mỗi mức. Barrier cố ý khiến mọi lượt giữ kết nối ngoài trước lookup để tái hiện trường hợp cạn pool. Đối chứng bỏ tham số kết nối mới để chạy lại cách lấy kết nối cũ; không sửa model hay nhánh.

| 10 tài khoản | Đối chứng | Sau sửa |
| --- | ---: | ---: |
| Lỗi lấy kết nối qua ba đợt | 30 | 0 |
| Lượt dùng câu LLM giả | 0/30 | 30/30 |
| P95 từng đợt | 440 / 386 / 388 ms | 96 / 98 / 104 ms |

Với 1 và 4 tài khoản, cả hai đường đều thành công. Đây là kiểm tra tình huống tranh chấp có chủ đích, không phải dự báo sức chứa VPS hay phép so tốc độ provider thật. LLM giả chỉ mất 50 ms; API ngoài mạng có thể chậm hơn nhiều. [Dữ liệu đối chứng](evaluation/turn-load-2026-12-02-before.json), [sau sửa](evaluation/turn-load-2026-12-02-after.json).

`check_turn_connections.py` còn kiểm tra với pool chỉ một kết nối: luật chưa cache, lookup/archive bình thường, lỗi SQL trong lookup/archive, rollback ngoài và việc lưu đúng một lượt. Cơ chế savepoint theo [tài liệu transaction Psycopg](https://www.psycopg.org/psycopg3/docs/basic/transactions.html).

Prewarm global cũ đã bị ngừng: CLI báo lỗi trước khi gọi DB/API, vì không có đủ ngữ cảnh và hồ sơ đánh giá để tạo câu tái sử dụng đúng. `LINE_POOL_SIZE` đã bỏ khỏi Compose/mẫu môi trường và không còn được đọc. Cache theo ngữ cảnh, đánh giá nền, lời mở đầu cố định và TTS prewarm vẫn hoạt động. Không thay một công cụ sai khóa bằng cơ chế sinh hàng loạt mới có chi phí.

## P1 Nhận diện và đánh giá Rasa

Phrase `contains` dùng ranh giới từ sau chuẩn hóa, tránh “ok” trúng bên trong “booking” hoặc “co” trúng “công”. Giữ kiểm tra phủ định và luật mâu thuẫn. Các test bao gồm thiếu dấu, dấu câu và “không/chưa/chẳng sẵn sàng”. Không hạ confidence để giảm `unknown` giả tạo.

Đã train lại hai model Rasa 3.6.21, cùng config 100 epoch, seed 42, giới hạn hai CPU/3 GiB. Baseline dùng `nlu.yml`; candidate thêm 66 câu contrast đã có. Tập hồi quy 80 câu được kiểm tra trùng lặp sau chuẩn hóa trước đánh giá.

| Chỉ số hồi quy Rasa | Baseline | Candidate |
| --- | ---: | ---: |
| Đúng | 54/80 | 61/80 |
| Macro F1 | 67,9% | 77,0% |
| `unknown` bị gán nhãn cụ thể | 8/10 | 3/10 |
| Câu không rủi ro bị gán nhãn rủi ro | 3/60 | 1/60 |

Candidate sửa 10 câu, làm sai thêm ba câu. **Chưa thay model phục vụ**: tập này đã được dùng trong thử nghiệm trước, chưa có bộ người nói mới gán nhãn độc lập. Báo cáo cũ còn cho thấy tập Whisper rất nhỏ có thể đổi chiều kết quả. Thay model mặc định lúc này chưa đủ cơ sở để khẳng định nhận diện giọng thật tốt hơn. [Kết quả JSON, model hash và input hash](evaluation/rasa-contrast-2026-12-02.json).

`evaluate.py --output` và pipeline `train_reviewed.sh` hiện xuất JSON gồm confusion matrix, metric, model hash, hash bộ đánh giá và so sánh từng câu đúng/sai. Regression gate chặn tăng false-risk, tăng false-certain hoặc giảm số câu rủi ro nhận đúng; không tự phát hành model. Metric được kiểm tra cả tập thiếu nhãn, dự đoán thiếu dòng và trường hợp accuracy tăng nhưng nhầm rủi ro tăng. Đây là cách áp dụng [hướng dẫn kiểm thử Rasa](https://legacy-docs-oss.rasa.com/docs/rasa/testing-your-assistant/), không phải chứng nhận chất lượng sản phẩm.

## P2 Lookup DB và embedding

Đã thêm một partial index theo `(node_id,intent,is_reprompt,prompt_version,cache_context_hash)` cho câu LLM bật, trạng thái legacy/approved. Không đưa `use_count` hay preference vào index mới để tránh cập nhật index này sau mỗi lần dùng câu.

Trên fixture 30.000 câu, query trả cùng 60 dòng, median bảy lần `EXPLAIN ANALYZE` giảm **10,118 → 0,139 ms**, shared-hit blocks ở root giảm **654 → 62**. Index bổ sung **237.568 byte**. Đổi lại, đợt chèn 1.000 câu approved tổng hợp mất **26,09 → 41,45 ms** trong phép thử rollback. Đây là chi phí ghi cần biết; không suy ra mức tăng tốc toàn API hay mọi quy mô DB. [Execution plans và phép đo](evaluation/line-lookup-2026-12-02.json). Cách chọn theo điều kiện đầu index dựa trên [PostgreSQL 17](https://www.postgresql.org/docs/17/indexes-multicolumn.html).

Semantic matcher gom câu chưa có vector thành một lần gọi Python `embed`, với batch nội bộ tối đa 32; loại câu trùng, giữ LRU 1.024 vector, khóa không chờ, ngưỡng và các điều kiện ngữ cảnh/phủ định. Batch lỗi không để lại cache dở.

Với model đa ngôn ngữ thật, một thread và 128 ứng viên tổng hợp:

| Phép đo | Trước | Sau |
| --- | ---: | ---: |
| Median tra cứu lạnh, ba đợt | 2.376 ms | 1.788 ms |
| Lần gọi Python `embed` | 129 | 1 |
| Median tra cứu ấm | 5,63 ms | 5,98 ms |
| Câu được chọn | ID 127 | ID 127 |

Giảm khoảng 25% ở lần lạnh trên fixture; một lần gọi Python vẫn có nhiều batch inference, không phải tăng tốc 129 lần. Tra cứu ấm không tốt hơn đáng kể. [Trước](evaluation/semantic-lookup-2026-12-02-before.json), [sau](evaluation/semantic-lookup-2026-12-02-after.json). Kiểm tra tích hợp với PostgreSQL 17 và model thật xác nhận tái sử dụng paraphrase, đồng thời chặn đổi phủ định, facts, memory hoặc câu đã bị đánh giá thấp.

Giữ nguyên fingerprint đầy đủ: không bỏ facts, lịch sử hay chế độ để tăng hit rate bằng cách dùng câu sai bối cảnh. Chưa có số liệu traffic thật chứng minh nên gộp thêm các context. Giữ thiết kế hiện tại là quyết định sau kiểm tra, không phải một thay đổi chưa hoàn thành.

## P2 Giọng nói và công việc nền

Whisper nhận WAV đã chuẩn hóa qua `BytesIO`, không ghi/xóa tệp tạm mỗi lần. Giữ nguyên tiếng Việt, beam 3, INT8, giới hạn âm thanh và scheduler ưu tiên bản chép cuối. Đã sửa import công cụ so sánh từng trỏ đến `compare_speech_engines.py` không còn tồn tại; phép tính edit distance nằm ngay trong tool hiện dùng.

So sánh đường file cũ và memory mới trên 12 câu tổng hợp, ba giọng Piper: **12/12 bản chép giống hệt**, cùng 16 lỗi trên 103 token; median **0,904 → 0,892 giây**. Mức thời gian này nhỏ, chưa đủ để tuyên bố tăng tốc đáng kể. Lợi ích chắc chắn là bỏ I/O tệp tạm và đóng buffer cả khi decoder lazy bị lỗi. [Dữ liệu](evaluation/speech-inputs-2026-12-02.json).

Không tự giảm beam/model hay tắt phụ đề: phần CPU giải mã vẫn là giới hạn cần phần cứng/giọng thật để quyết định. Worker đánh giá vẫn tuần tự, summary vẫn có queue giới hạn; đã thêm log thời gian theo `background_review task=...` và `background_summary` ở mức INFO, không ghi transcript/key. Dùng các log này cùng nguồn câu/độ trễ hiện có để đo trước khi đổi cờ nền. Không thêm queue server hay gọi thêm AI để giám sát.

## P3 Bảo trì và cấu hình

- Dọn token hết hạn của tài khoản khi tạo phiên đăng nhập, dùng index `(user_id,expires_at)` sẵn có; startup dọn token hết hạn còn lại. Kiểm tra bảo đảm token còn hiệu lực được giữ. Không thêm lịch định kỳ hay index mới cho việc này.
- Thống nhất default gateway trong Python với Compose: call `gpt-6.2-sol`, message `gpt-6-luna`. Key/model do môi trường chỉ định vẫn được ưu tiên. Màn hình kiểm tra dịch vụ nhận đúng provider chính, tránh báo Gemini thành fallback khi gateway cũng có key.
- Gỡ `session_service.py`, `conversation_engine.py`, scorer kiểu cũ và DB loader cũ sau khi kiểm tra router/tham chiếu trong repo. Giữ validation graph và câu hướng dẫn đang dùng. Schema tương thích không liên quan vẫn được giữ.
- Chuyển triển khai kiểm tra trùng vào `backend/tools/check_dupes.py`, giữ lệnh gốc bằng shim. Mặc định chỉ đọc; `--apply` mới ghi, có backup và không ghi đè backup cũ. Nhãn xung đột làm lệnh dừng, không tự xóa dữ liệu. Không áp dụng thao tác xóa vào corpus thật trong đợt này.

## Kiểm tra và phạm vi kết luận

Các phép đo không chạy trên VPS. Kiểm tra cuối: **473 test Python 3.12/Linux, 32 test Node, chín công cụ DB PostgreSQL 17 và kiểm tra semantic với model thật đều PASS**; không skip trên Linux. Có một deprecation warning từ Starlette TestClient/httpx, không phải lỗi test. Actionlint, shell, Compose, 289 file văn bản, graph/ví dụ JSON và diff cũng qua. DB thử dùng mạng Docker riêng, không dùng DB ứng dụng. Xem [ma trận kiểm tra](CODEBASE_REVIEW.md#kiểm-tra-và-giới-hạn).

Các thay đổi vẫn cần build/deploy theo quy trình hiện có để có hiệu lực trên máy chủ; chưa deploy trong đợt này. Chỉ nâng model Rasa sau khi có holdout mới có nhãn độc lập, không coi một lần tăng trên tập hồi quy cũ là đủ. Các phép đo nhỏ và dữ liệu tổng hợp không thay thế đánh giá nhiều giọng/người dùng thật.
