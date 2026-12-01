# Rà soát codebase và kế hoạch tối ưu Scam Arena

Rà soát ban đầu 01/12/2026; cập nhật kết quả 02/12/2026. Xem [phép đo và kết quả xử lý](BOTTLENECK_RESULTS.md). Phạm vi: cải thiện chức năng đang có, cách tổ chức repo, tài liệu, tốc độ và chất lượng AI. Chưa cần thêm module, dịch vụ cache, vector database hoặc mô hình mới. Ưu tiên hiện tại là làm luồng gọi AI nhất quán, giảm công việc thừa và có phép đo đáng tin trước khi thay cấu hình.

## Kết luận về cấu trúc và độ dễ đọc

Repo chia `api/`, `arena/`, `voice/`, `frontend/`, `data/`, `deployment/`, `docs/` hợp lý cho bài làm sinh viên. Một FastAPI app, một PostgreSQL và một Rasa sidecar là đủ. Các phần cache TTS, ưu tiên bản chép cuối, phiên bản kịch bản bất biến và kiểm tra chủ phiên đã có kiểm thử; nên giữ và cải thiện từng phần.

Rà soát tự động ban đầu trên 272 file văn bản thuộc các định dạng code/tài liệu/dữ liệu được kiểm tra không phát hiện lỗi giải mã UTF-8, ký tự thay thế, JSON/Python không parse được, liên kết Markdown/tài nguyên HTML nội bộ bị thiếu hoặc ID HTML trùng. Không thấy hàm Python dài hơn bốn dòng có AST giống hệt nhau. Điều này không chứng minh mọi câu tiếng Việt đều đúng chính tả hay mọi hàm đều cần thiết. Lỗi nổi bật là mô tả cũ và cách đặt trách nhiệm, chưa phải lỗi chính tả hàng loạt.

Những điểm cụ thể:

| Vị trí | Vấn đề và hướng xử lý |
| --- | --- |
| `README.md`, `docs/INTENT_DETECTION.md`, `docs/POSTGRESQL.md` | Đã sửa các mô tả lệch: thứ tự provider, LLM phân loại lại, quyền admin, view tương thích, version seed, prewarm, prompt/model mặc định và cách chạy test. DB thử hiện tạo 20 bảng vật lý và 41 kịch bản, không chỉ ba kịch bản mẫu. |
| `call_service.py::submit_turn` | Khoảng 309 dòng trước đợt sửa; làm nhiều việc trong một transaction. Sau khi có test tải, tách những đoạn có tên rõ như chuẩn bị ngữ cảnh và ghi kết quả, vẫn giữ một nơi quyết định thứ tự nhánh/điểm. Không chia file chỉ để giảm số dòng. |
| `database.py` | Gộp tạo schema, di chuyển dữ liệu cũ và seed; đọc khó nhưng có kiểm tra migration thực. Giữ nguyên trong đợt này; khi sửa tiếp, gom theo các helper đang có và giải thích thứ tự migration. Chưa cần đưa thêm framework migration. |
| `line_generator.py` | Đã gom điều phối provider vào một vòng lặp; không để Gemini/gateway tự gọi vòng dự phòng lồng nhau. Vẫn còn nhiều dòng SQL/Python dài, nên format dần khi sửa đúng khu vực, tránh tạo diff toàn repo. |
| `frontend/static/js/app-mode.js` | Khoảng 44 KB, chứa nhiều điều phối cuộc gọi. Chỉ tách helper có vòng đời độc lập khi cần sửa tiếp; giữ các test micro, stream và hủy yêu cầu. Không cần đổi sang React hay thêm bundler để giải quyết vấn đề hiện tại. |
| Luồng hội thoại cũ | Đã gỡ `session_service.py`, `conversation_engine.py`, scorer/loader cũ sau khi xác minh router và tham chiếu. Giữ `improvement_tip` và graph validation đang dùng. |
| `check_dupes.py` | Đã chuyển triển khai vào `backend/tools/`, giữ lệnh gốc qua shim; mặc định read-only, `--apply` mới ghi và có bảo vệ backup/nhãn xung đột. Kiểm tra corpus cho thấy 12 trùng sau chuẩn hóa cùng nhãn; chưa tự xóa vì biến thể dấu có thể là augmentation có chủ đích. |
| `build.log`, file tạm | Đã bỏ log build cũ 53.360 byte khỏi source; bổ sung ignore cho log, backup, Python bytecode, Ruff cache và `/tmp/`. Các báo cáo đánh giá có chủ đích trong `docs/evaluation/` và `rasa/results/` được giữ. |
| `requirements-dev.txt` | Đã thêm `httpx`, vì TestClient cần thư viện này nhưng hướng dẫn cài dev trước đó chưa khai báo trực tiếp. |
| `backend/tools/check_data_review.py` | Đã chỉ định UTF-8 khi đọc JSON; mặc định Windows cp1252 khiến kiểm tra tích hợp lỗi với dữ liệu tiếng Việt. |
| `.github/workflows/deploy.yml` | Đã tách hai lệnh `bash -n` để kiểm tra cả deploy và prepare. Hai tên file sau cùng một lệnh chỉ khiến Bash đọc file đầu, tên thứ hai trở thành đối số. |

Không thấy thiếu thư mục hay file khởi tạo làm hỏng bộ test hiện tại. `rasa.evaluation` dùng namespace package, không nên tự thêm `__init__.py` chỉ vì thấy thiếu. File VAD trong `frontend/static/vendor/vad` được tải ở bước build Docker; đây không phải tài nguyên nguồn thất lạc. `scenario-map.html` là file sinh từ JSON nguồn, không đại diện đầy đủ cho mọi phiên bản/kịch bản đã phát hành trong DB; sơ đồ admin đọc DB phù hợp hơn khi kiểm tra dữ liệu đang chạy.

Giữ nguyên phần sửa giới tính có sẵn trong `auth_routes.py`, `auth.py`, `database.py`, `schemas.py`, `index.html`; các bổ sung cleanup/index/kết nối ở file liên quan không ghi đè phần đó. Riêng phần giới tính đang làm dở: HTML/schema đã có trường nhưng `frontend/static/js/auth.js` vẫn gửi `{username, password}`; chưa có đường truyền trường này vào ngữ cảnh xưng hô LLM. Cần hoàn tất và kiểm thử riêng trước khi mô tả là tính năng đã hoạt động.

## Những cải thiện đã thực hiện

### Thứ tự và thời gian gọi LLM

Trước đây `_request_line` thử X-APIKEY ngay đầu, rồi có thể thử lại nó trong chuỗi fallback. Điều này trái với `.env.example`/README và có thể tạo thêm lượt gọi trả phí. `_request_xapikey` nhận `timeout` nhưng chưa truyền xuống `request_json`, nên có thể dùng ngân sách gateway mặc định 15 giây dù bên gọi cấp ít hơn.

Hiện tại thứ tự thống nhất là Gemini → Groq → OpenRouter → X-APIKEY, bỏ qua nguồn thiếu key. Mỗi provider chỉ được điều phối một lần trong chuỗi; gateway giữ cơ chế thử model bên trong. Cả sinh thoại và phân loại lại tính thời gian còn lại bằng `time.monotonic()`, không cấp lại trọn ngân sách cho mỗi provider. Câu Gemini không hợp lệ cũng được thử nguồn tiếp theo nếu còn thời gian. Gateway nhận đúng timeout bên gọi.

Đây là thay đổi ý nghĩa của `LINE_LLM_TIMEOUT_SECONDS`: từ thời gian riêng từng nguồn thành ngân sách chung của một lần sinh/phân loại. Mặc định vẫn 3 giây. Một nguồn dùng hết ngân sách có thể khiến không còn lượt thử nguồn sau; đổi lại luồng không tiếp tục cộng dồn thời gian. Cần đo tỷ lệ dùng câu cố định khi chạy provider thật trước khi quyết định tăng ngân sách. Một lượt `unknown` có thể có hai ngân sách riêng: phân loại lại rồi sinh thoại; tạo lại câu có tối đa hai lần sinh.

Giới hạn kỹ thuật: [`urllib` timeout](https://docs.python.org/3.12/library/urllib.request.html#urllib.request.urlopen) áp dụng cho thao tác mạng, không phải một deadline cứng bao trùm DNS, mọi lần đọc và toàn API. Code ngừng thử nguồn mới và loại kết quả muộn sau khi lời gọi trả về; chưa tự hủy được lời gọi đồng bộ đang bị chặn. Các test đồng hồ giả xác nhận quy tắc này, không chứng minh P95 ngoài Internet.

### Giảm dữ liệu tải từ kho câu

Bốn truy vấn cache trong `resolve_bot_line` trước đó dùng `SELECT *`. Chúng có thể kéo theo `review_context`, checklist và metadata đánh giá của tối đa 128 dòng, dù chọn câu chỉ cần 11 cột. Đã chuyển sang danh sách cột cần thiết; giữ nguyên điều kiện lọc, thứ tự, kiểm tra ngữ cảnh và điều kiện đánh giá.

Kiểm tra trên PostgreSQL thật với 128 câu tổng hợp, mỗi câu có hồ sơ bốn lượt: các cột cần dùng trả về giống hệt; từ 29 cột xuống 11. Kích thước JSON biểu diễn tập kết quả từ 498.452 xuống 37.524 byte, giảm khoảng 92,5% trên fixture này. Đây là phép so sánh payload tổng hợp, không phải phép đo băng thông PostgreSQL thực tế hay mức tăng tốc của một cuộc gọi. Dữ liệu thực nhỏ hơn hoặc lớn hơn sẽ cho mức giảm khác.

Đợt 01/12 không đổi index/rules/model. Đợt 02/12 thêm partial index đã đo, sửa ranh giới phrase và batching embedding; giữ model phục vụ, prompt, nhánh và điểm.

## Trạng thái xử lý các điểm nghẽn

| Ưu tiên | Điểm đã rà soát | Trạng thái 02/12 |
| --- | --- | --- |
| P1 | Kết nối lồng nhau khi giữ khóa phiên | Đã dùng lại kết nối/cursor, savepoint cho cache/archive. Test 10 tài khoản: 30 lỗi pool ở đối chứng → 0; có kiểm tra pool một kết nối và rollback. |
| P1 | Prewarm thiếu khóa ngữ cảnh | Đã ngừng CLI trước DB/API và bỏ `LINE_POOL_SIZE`, giữ cache/context review hiện có. |
| P1 | Rasa train/evaluation chưa rõ phiên bản | Đã train baseline/candidate cùng seed, xuất hash/JSON/gate. Kết quả 54/80 → 61/80 trên hồi quy cũ; giữ model phục vụ chờ holdout người nói mới. |
| P1 | Phrase contains va chạm chuỗi con | Đã thêm ranh giới từ, kiểm tra phủ định/thiếu dấu/dấu câu; không hạ confidence. |
| P2 | Fingerprint quá chặt làm giảm hit | Giữ nguyên để không dùng câu sai facts/lịch sử; tích hợp model thật xác nhận cách ly. Chưa có traffic thật chứng minh nên gộp context. |
| P2 | Lookup theo context thiếu index phù hợp | Đã đo 30.000 dòng và thêm một partial index; query 10,118 → 0,139 ms, có ghi nhận chi phí chèn tăng. |
| P2 | Embedding lạnh từng câu | Đã batch 32 và deduplicate vector thiếu; real-model cold lookup 2,38 → 1,79 giây trên fixture 128 ứng viên. |
| P2 | Whisper CPU và I/O tệp tạm | Đã dùng buffer RAM; 12/12 bản chép tổng hợp giống đường cũ. Giữ beam/model/preview vì chưa có bằng chứng đổi chúng tốt hơn trên giọng thật. |
| P2 | Công việc nền có thể tranh quota/CPU | Giữ worker tuần tự/queue giới hạn; thêm log thời gian task và summary, không thêm lượt AI để giám sát. |
| P3 | Token hết hạn, defaults và code cũ | Đã thêm cleanup lúc login/startup, kiểm tra giữ phiên còn hạn, thống nhất gateway defaults, dọn code không dùng và làm CLI dedupe an toàn hơn. |

Số liệu đầy đủ, điều kiện phép đo và đường dẫn kết quả nằm trong [BOTTLENECK_RESULTS.md](BOTTLENECK_RESULTS.md). Tái hiện cạn pool là phép thử có barrier/LLM giả; số liệu index, embedding và speech là phép đo thành phần, không phải mức tăng tốc toàn hệ thống hay dự báo sức chứa VPS.

## Thứ tự đã thực hiện và bước cần dữ liệu thật

1. P1: tái hiện pool starvation, sửa dùng lại kết nối/savepoint, kiểm tra lỗi tùy chọn và rollback.
2. P1: dừng prewarm không thể reuse đúng; sửa phrase boundary; train/evaluate Rasa riêng và thêm kết quả JSON có hash/gate.
3. P2: đo rồi thêm index; đo rồi batch embedding; bỏ WAV tạm và kiểm tra transcript thật từ model local trên audio tổng hợp.
4. P2/P3: giữ các giới hạn ngữ cảnh/queue/beam đang có; bổ sung thời gian task, cleanup token và dọn code/CLI.
5. Bước tiếp theo cần dữ liệu mới: holdout người nói có nhãn độc lập trước khi đổi Rasa, và phép đo traffic/giọng thật trước khi đổi model/beam/fingerprint hoặc tách transaction quanh LLM. Không coi các điều chỉnh đó là điều kiện bắt buộc để phát hành các sửa nhỏ đã kiểm thử.

Các tham chiếu chính: [Psycopg transactions](https://www.psycopg.org/psycopg3/docs/basic/transactions.html), [PostgreSQL indexes](https://www.postgresql.org/docs/17/indexes-multicolumn.html), [Rasa testing](https://legacy-docs-oss.rasa.com/docs/rasa/testing-your-assistant/) và [FastEmbed supported models](https://qdrant.github.io/fastembed/examples/Supported_Models/). Nguồn hỗ trợ phương pháp; chất lượng riêng của dự án phải dựa vào phép đo/tập đánh giá nêu rõ.

## Kiểm tra và giới hạn

| Nhóm kiểm tra | Kết quả đợt này |
| --- | --- |
| Python trước sửa | 433 passed, 1 skipped. |
| Python cuối 02/12 | 473 passed trên Python 3.12/Linux, không skip; một deprecation warning từ Starlette TestClient/httpx. |
| Frontend | 32/32 Node tests passed; mọi file JS trong `frontend/static/js` qua `node --check`. |
| PostgreSQL 17 | Chín công cụ DB đều PASS: tám công cụ cũ và `check_turn_connections.py`. Test semantic riêng dùng embedding thật cũng PASS. |
| Query cache | 128 dòng trên PostgreSQL thật; các cột cần dùng giống nhau, payload JSON fixture giảm như bảng mô tả trên. |
| Cú pháp và repo | 289 file văn bản qua parser/kiểm tra liên kết và ID HTML; graph/ví dụ JSON hợp lệ; `compileall`, `git diff --check`, actionlint, `bash -n` cả deploy/prepare/training và Compose config đều PASS. |

Môi trường chỉnh sửa là Windows; kiểm tra cuối dùng container Python 3.12/Linux và PostgreSQL 17 trong mạng thử riêng, không dùng DB ứng dụng. Các phép đo pool/index ban đầu chạy PostgreSQL 18 local dùng một lần; integration cuối kiểm tra lại trên 17. Embedding và Whisper/Piper chạy model local thật, không dùng key LLM. Model Rasa thử được train riêng trong `tmp/rasa-bottlenecks`, không thay model phục vụ.

Chưa đo tải trên VPS, giọng người dùng thật hay trình duyệt end-to-end. Không tuyên bố độ chính xác production hoặc tăng tốc toàn cuộc gọi từ fixture nhỏ. CI được cập nhật thêm kiểm tra một kết nối và shell training; chưa push/deploy trong phiên này.

Chạy lại bộ test chính từ gốc repo:

```powershell
$env:PYTHONPATH = ".;backend;rasa/evaluation"
python -m pytest backend/tests rasa/evaluation/test_dataset_workflow.py -q
node --test frontend/tests/*.test.cjs
```

Chạy chín công cụ DB trên **PostgreSQL thử** có quyền tạo database; thay URL bằng cấu hình thử của bạn. Dừng ngay khi có lỗi:

```powershell
$env:DATABASE_URL = "postgresql://test_user:test_password@127.0.0.1:5433/test_admin_db"
$checks = @('scenario_versions','user_management','data_review','compact_schema',
            'consolidated_state','phone_apps','line_library','conversation_review','turn_connections')
foreach ($check in $checks) {
    python "backend/tools/check_$check.py"
    if ($LASTEXITCODE -ne 0) { throw "Kiểm tra thất bại: $check" }
}
```

Giữ backup trước migration trên dữ liệu thật. Mỗi nhóm thay đổi nên có diff nhỏ và một cách quay lại code/cấu hình trước đó; không gộp nâng model, đổi dữ liệu huấn luyện và đổi ngưỡng trong cùng một lần so sánh.
