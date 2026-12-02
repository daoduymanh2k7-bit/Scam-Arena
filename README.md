# Scam Arena

Scam Arena là ứng dụng luyện phản xạ nhận biết và xử lý các tình huống lừa đảo giả lập bằng tiếng Việt. Người chơi trò chuyện với nhân vật gọi điện giả lập, trả lời bằng bàn phím hoặc giọng nói, rồi xem nhãn hệ thống nhận diện, điểm số và phản hồi sau từng lượt.

> Đây là công cụ đào tạo với nội dung giả lập, không phải dịch vụ ngân hàng, cơ quan công an hay tư vấn xử lý sự cố thật.

## Mục lục

- [Tính năng](#tính-năng)
- [Yêu cầu](#yêu-cầu)
- [Chạy nhanh bằng Docker Desktop](#chạy-nhanh-bằng-docker-desktop)
- [Cấu hình](#cấu-hình)
- [Sử dụng ứng dụng](#sử-dụng-ứng-dụng)
- [LLM và lời thoại](#llm-và-lời-thoại)
- [Nhận diện ý định và chấm điểm](#nhận-diện-ý-định-và-chấm-điểm)
- [Dữ liệu và sao lưu](#dữ-liệu-và-sao-lưu)
- [Sơ đồ kịch bản](#sơ-đồ-kịch-bản)
- [Chạy kiểm tra và tiền tạo cache](#chạy-kiểm-tra-và-tiền-tạo-cache)
- [Chạy không dùng Docker](#chạy-không-dùng-docker)
- [Cấu trúc dự án](#cấu-trúc-dự-án)
- [Đưa ứng dụng lên Internet](#đưa-ứng-dụng-lên-internet)
- [Giới hạn đã biết](#giới-hạn-đã-biết)
- [Tài liệu bổ sung](#tài-liệu-bổ-sung)

## Tính năng

- Năm file kịch bản nguồn: giả nhân viên ngân hàng, giả trúng thưởng, giả công an và cặp giao hàng bình thường/giả mạo. Kho luyện tập còn được seed từ `backend/app/arena/practice_catalog.py`.
- Mỗi tình huống có 12 biến thể lời mở đầu để tránh lặp câu giống hệt qua các phiên. Câu đã chọn được lưu theo phiên.
- Nhắn tin và giao diện cuộc gọi dùng chung kịch bản, tài khoản, PostgreSQL, lịch sử và kho câu thoại. Giao diện cuộc gọi hiện là mô phỏng; không thực hiện cuộc gọi điện thoại thật.
- Nhập câu trả lời bằng bàn phím hoặc ghi âm. Whisper nhận dạng tiếng Việt; Piper đọc lời thoại bằng tiếng Việt.
- Hiển thị nhãn ý định được nhận diện, phương thức nhận diện, nguồn lời thoại (luật/cố định/LLM/cache) và độ trễ.
- Người chơi có thể yêu cầu tạo lại câu trả lời hoặc thích câu hiện tại. Tạo lại giảm điểm ưu tiên câu cũ; thích câu tăng điểm ưu tiên. Kho câu dùng chung giữa người dùng.
- Đăng ký, đăng nhập và lịch sử theo tài khoản. Các tài khoản dùng chung database và nội dung cache; mỗi người chỉ truy cập phiên của chính mình.
- Bộ phân loại Rasa và các luật an toàn xác định ý định; khi kết quả là `unknown`, LLM có thể phân loại lại trước khi hệ thống chọn nhánh và chấm điểm. Các hành vi nhạy cảm như tiết lộ mã hoặc chuyển tiền vẫn do luật an toàn kiểm tra.
- API xem xét câu chưa nhận diện dành cho tài khoản admin; đề xuất của LLM không tự trở thành luật cho đến khi được duyệt.

## Yêu cầu

- Windows 10/11, macOS hoặc Linux.
- Docker Desktop đang chạy ở chế độ Linux containers, có Docker Compose v2.
- Internet trong lần build/tải model đầu tiên.
- RAM và dung lượng đĩa đủ cho image Rasa, Whisper và dữ liệu PostgreSQL. Lần build Rasa đầu tiên có thể tải image lớn và train NLU model.
- API key của ít nhất một nhà cung cấp Gemini, Groq hoặc OpenRouter nếu muốn sinh thoại LLM. Ứng dụng vẫn chạy với lời thoại cố định khi không cấu hình LLM.

## Chạy nhanh bằng Docker Desktop

Các lệnh dưới đây dùng PowerShell tại thư mục gốc repository.

### 1. Tạo file cấu hình local

```powershell
Copy-Item .env.example .env
```

Mở `.env` bằng VS Code hoặc trình soạn thảo. Không commit hoặc gửi file này cho người khác vì nó có thể chứa API key và mật khẩu database.

### 2. Build image

```powershell
docker compose build
```

Nếu lệnh báo không kết nối được Docker Engine, hãy mở Docker Desktop, chờ trạng thái Engine chạy rồi thử lại.

### 3. Tải giọng đọc Piper

```powershell
docker compose run --rm scam-arena python -m piper.download_voices vi_VN-vais1000-medium --download-dir /app/voices
```

Để có ba giọng Ngọc Lan, Minh Anh và Quang Huy trong chế độ Cuộc gọi, tải thêm hai tệp của [model Piper tiếng Việt từ Cake](https://huggingface.co/CakeByVPBank/piper-pgl-v4-vi_VN-version39_epoch39):

```powershell
$callerModel = "vi_VN-csa-voice-piper-v3-medium.onnx"
$callerModelUrl = "https://huggingface.co/CakeByVPBank/piper-pgl-v4-vi_VN-version39_epoch39/resolve/8ea50134bea762f6a1faac671e1a33c41871289c"
curl.exe -fL "$callerModelUrl/$callerModel" -o "voices/$callerModel"
curl.exe -fL "$callerModelUrl/$callerModel.json" -o "voices/$callerModel.json"
```

Chế độ Cuộc gọi chọn ngẫu nhiên và giữ một giọng từ lời chào đến hết cuộc gọi. Khi chưa cài model bổ sung, Cuộc gọi dùng Vais1000. Chế độ Nhắn tin dùng Vais1000.

### 4. Khởi động ứng dụng

```powershell
docker compose up -d
```

Compose chạy ba dịch vụ: `scam-arena` (web/API), `db` (PostgreSQL) và `rasa` (nhận diện ý định). Chờ các container chuyển sang `Healthy` hoặc `Running`.

### 5. Mở web và kiểm tra

- Ứng dụng: [http://localhost:8000](http://localhost:8000)
- Health check: [http://localhost:8000/health](http://localhost:8000/health)
- Sơ đồ kịch bản: [http://localhost:8000/scenario-map.html](http://localhost:8000/scenario-map.html)

Health check trả `{"status":"ok"}` khi API sẵn sàng. Đăng ký tài khoản ngay trên màn hình đầu tiên để bắt đầu.

### Lệnh vận hành thường dùng

```powershell
# Xem trạng thái
docker compose ps

# Xem log web/API
docker compose logs -f scam-arena

# Xem log Rasa
docker compose logs -f rasa

# Khởi động lại web sau khi sửa mã hoặc .env
docker compose up -d --build scam-arena

# Dừng các container, giữ nguyên database và model đã tải
docker compose down
```

Để áp dụng thay đổi `.env`, tạo lại container:

```powershell
docker compose up -d --force-recreate scam-arena
```

Để xóa dữ liệu database và bắt đầu lại từ đầu, thao tác này sẽ xóa vĩnh viễn lịch sử, tài khoản và cache:

```powershell
docker compose down -v
```

## Cấu hình

Compose tự đọc `.env` ở thư mục gốc. Các giá trị mặc định dưới đây phù hợp chạy local; phải thay mật khẩu mặc định trước khi triển khai cho người khác.

| Biến | Mặc định | Mục đích |
| --- | --- | --- |
| `POSTGRES_DB` | `scam_arena` | Tên database PostgreSQL. |
| `POSTGRES_USER` | `scam_arena` | Tài khoản database. |
| `POSTGRES_PASSWORD` | `scam_arena_local_dev` | Mật khẩu database; hãy đổi thành chuỗi mạnh, URL-safe. |
| `LINE_LLM_ENABLED` | `true` trong `.env.example`; `false` nếu Compose không nhận giá trị | Bật sinh lời thoại và phân loại lại `unknown` khi là `true` hoặc `1`; vẫn cần key provider. |
| `GEMINI_API_KEY` | rỗng | Key Gemini; provider ưu tiên đầu tiên. |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Model Gemini. |
| `GROQ_API_KEY` | rỗng | Key Groq; provider dự phòng sau Gemini. |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | Model Groq. |
| `XAPIKEY_BASE_URL` | `https://api.x-apikey.com/v1` | Gateway X-APIKEY. |
| `XAPIKEY_CALL_API_KEY` | rỗng | Key dự phòng trả phí cho cuộc gọi. |
| `XAPIKEY_CALL_MODEL` | `gpt-6.2-sol` trong Compose | Model X-APIKEY cho cuộc gọi. |
| `XAPIKEY_MESSAGE_API_KEY` | rỗng | Key dự phòng trả phí cho nhắn tin. |
| `XAPIKEY_MESSAGE_MODEL` | `gpt-6-luna` | Model X-APIKEY cho nhắn tin. |
| `XAPIKEY_CALL_FALLBACK_MODELS` | `gpt-6.1-sol,deepseek-v4.1-flash-1017,gpt-6-luna` | Model dự phòng theo thứ tự cho cuộc gọi. |
| `XAPIKEY_MESSAGE_FALLBACK_MODELS` | `gpt-6.1-sol,gpt-6.2-sol,deepseek-v4.1-flash-1017` | Model dự phòng nhắn tin và bot rà soát; dùng key nhắn tin. |
| `XAPIKEY_MODEL_TIMEOUT_SECONDS` | `6` | Thời gian chờ mạng cho một lần thử model. |
| `XAPIKEY_TIMEOUT_SECONDS` | `15` | Ngân sách chung cho chuỗi model X-APIKEY; tác vụ có timeout ngắn hơn sẽ dùng mức ngắn hơn. |
| `OPENROUTER_API_KEY` | rỗng | Key OpenRouter; provider dự phòng sau Groq. |
| `OPENROUTER_MODEL` | `openrouter/free` | Model OpenRouter. |
| `LINE_LLM_TIMEOUT_SECONDS` | `3` | Ngân sách dùng chung cho chuỗi provider của mỗi lần sinh thoại hoặc phân loại lại; nguồn dự phòng chỉ dùng thời gian còn lại. |
| `LINE_PROMPT_VERSION` | `v3` | Phiên bản prompt, đồng thời tách các nhóm cache theo prompt. |
| `STT_PROVIDER` | `faster_whisper` | Chọn `deepgram` cho nhận diện cloud tiếng Việt; muốn quay lại local cần đổi cấu hình sang `faster_whisper`, không tự chuyển provider. Xem `docs/DEEPGRAM_SETUP.md`. |
| `WHISPER_COMPUTE_TYPE` | `int8` | Lượng tử hóa của Faster-Whisper trên CPU. |
| `WHISPER_MODEL` | `base` | Model đa ngôn ngữ của Faster-Whisper. |
| `RASA_NLU_TIMEOUT_SECONDS` | `2` | Timeout gọi dịch vụ Rasa nội bộ. |
| `PIPER_SENTENCE_PAUSE_MS` | `350` | Khoảng nghỉ giữa câu khi Piper đọc. |
| `AUTH_COOKIE_SECURE` | `false` | Đặt `true` khi phục vụ qua HTTPS. |

Để bật Gemini và dự phòng Groq rồi OpenRouter, điền key tương ứng trong `.env` và đặt:

```dotenv
LINE_LLM_ENABLED=true
GEMINI_API_KEY=...
GROQ_API_KEY=...
OPENROUTER_API_KEY=...
```

Không cần khai báo provider mà bạn không dùng; xóa key khỏi `.env` hoặc để trống sẽ bỏ qua provider đó. Sau khi cập nhật, tạo lại container như hướng dẫn ở trên. API key không được lưu vào PostgreSQL hay gửi tới trình duyệt; chỉ backend sử dụng chúng khi gọi dịch vụ.

### Tài khoản

- Username: 3–32 ký tự, chữ Latin, số, dấu chấm, gạch dưới hoặc gạch ngang.
- Mật khẩu: tối thiểu 3 ký tự; mật khẩu được băm trước khi lưu.
- Phiên đăng nhập tồn tại tối đa 14 ngày.
- Tài khoản thường chỉ xem lịch sử và transcript của chính mình.
- Muốn cấp quyền admin, tạo tài khoản bình thường rồi đổi `role` trong PostgreSQL. Ví dụ:

  ```sql
  UPDATE app_users SET role = 'admin' WHERE username = 'ten_dang_nhap' RETURNING username, role;
  ```

  Hạ quyền lại bằng `UPDATE app_users SET role = 'user' WHERE username = 'ten_dang_nhap';`. Tải lại trang hoặc đăng nhập lại để giao diện hiện quyền mới. Không có tài khoản admin mặc định được tạo lúc khởi động.

## Sử dụng ứng dụng

1. Tạo tài khoản hoặc đăng nhập.
2. Trong Nhắn tin, bấm biểu tượng soạn tin hoặc **Tin nhắn mới** để hệ thống tự chọn tình huống; không có màn hình chọn kịch bản. Khung chat dùng toàn bộ vùng nội dung, không có danh sách hội thoại bên trái; nút soạn tin mới nằm trên đầu khung chat. Hội thoại cũ vẫn xem được trong mục Lịch sử. Trong Cuộc gọi, dùng nút Bắt đầu hoặc danh sách tình huống.
3. Trả lời trong khung nhập hoặc cấp quyền micro để ghi âm. Trình duyệt thường chỉ cho phép micro trên `localhost` hoặc website HTTPS.
4. Sau phản hồi, xem nhãn nhận diện bên dưới câu người chơi. Di chuột lên biểu tượng `i` ở cuối tin nhắn bot để xem nguồn câu và độ trễ.
5. Mở rộng câu bot để dùng nút **Trả lời lại câu này** hoặc **Thích câu này**. Các nút phản hồi cập nhật độ ưu tiên trong kho dùng chung.
6. Bấm **Kết thúc** trên đầu khung chat để xem kết quả; hội thoại vẫn được giữ trong danh sách. Giọng đọc trong Nhắn tin mặc định tắt, có thể bật bằng biểu tượng loa. Bản nháp được giữ khi đổi hội thoại trong cùng lần mở trang.

Chọn chế độ **Cuộc gọi** hoặc **Nhắn tin** trên giao diện. Hai chế độ ghi cùng loại phiên và dùng chung kịch bản, điểm, cache và PostgreSQL; chế độ cuộc gọi hiện là giao diện mô phỏng chứ chưa gọi qua mạng điện thoại.

## LLM và lời thoại

LLM chỉ viết câu phản hồi cho node đã được hệ thống chọn. Nó không tự chọn nhánh, không tự tính điểm và không kết thúc phiên. Lời mở đầu dùng các biến thể cố định trong `data/opening_line_variants.json`; node kết thúc cũng dùng lời cố định.

Khi `LINE_LLM_ENABLED=true`, backend thử lần lượt Gemini → Groq → OpenRouter → X-APIKEY theo các key được cấu hình và thời gian còn lại. Mỗi provider được thử một lần trong cùng chuỗi; gateway có thể thử các model dự phòng bên trong ngân sách đó. X-APIKEY chọn key và model tương ứng chế độ cuộc gọi hoặc nhắn tin. Câu hợp lệ được lưu vào `dialogue_lines` ở trạng thái chờ đánh giá; chỉ các câu đủ điều kiện ngữ cảnh và đánh giá mới được tái sử dụng. Xem [điều kiện cache](docs/semantic-cache-and-user-sync.md). Thích/tạo lại điều chỉnh `preference_score`, không tự cấp quyền tái sử dụng câu.

`LINE_LLM_TIMEOUT_SECONDS` áp dụng riêng cho mỗi lần sinh thoại và mỗi lần phân loại lại, không phải toàn bộ lượt chơi. Kết quả trả về sau ngân sách bị bỏ qua; hết ngân sách thì không thử thêm provider. Timeout của `urllib` áp dụng cho thao tác mạng, nên đây chưa phải bảo đảm cứng về tổng thời gian thực. Một lượt `unknown` có thể cần cả phân loại lại lẫn sinh thoại; tạo lại câu có tối đa hai lần sinh. Các thao tác này vẫn chạy khi khóa hàng phiên đang được giữ. Hai chế độ dùng chung bảng câu thoại nhưng khóa cache có phân biệt ngữ cảnh và chế độ.

Khi bộ nhận diện trả `unknown`, backend có thể hỏi các provider theo cùng thứ tự. Chỉ những nhãn an toàn có độ tin cậy đủ cao mới được dùng thay nhãn ban đầu; nhãn mới được đưa vào bước chọn transition và tính điểm. Phân loại lại không thể gán nhãn `share_sensitive` hoặc `transfer_money`; các hành vi đó phải được xác nhận bằng luật an toàn. Nếu LLM tắt, hết quota, timeout hoặc lỗi, hệ thống tiếp tục bằng kết quả luật hiện có.

Đầu vào gửi cho LLM dùng nội dung đã che số dài và email. Câu sinh ra được kiểm tra trước khi lưu. Nếu LLM không sẵn sàng hoặc hết ngân sách, hệ thống dùng câu cố định hoặc cache đủ điều kiện để luồng chơi tiếp tục.

### Tiền tạo câu thoại cache

`prewarm_lines` đã ngừng hoạt động vì câu tạo sẵn không có đầy đủ khóa ngữ cảnh/hồ sơ đánh giá của phiên chơi. Lệnh cũ báo lỗi trước khi truy cập DB/API, không tiêu quota. Có thể xem giải thích bằng:

```powershell
docker compose exec scam-arena python -m app.arena.prewarm_lines --help
```

`LINE_POOL_SIZE` không còn dùng; có thể xóa khỏi `.env` cũ. Câu LLM được tạo trong ngữ cảnh thực, lưu chờ đánh giá rồi mới đủ điều kiện tái sử dụng. Câu mở đầu và cache TTS vẫn được chuẩn bị theo cơ chế riêng. Xem [kết quả tối ưu](docs/BOTTLENECK_RESULTS.md).

## Nhận diện ý định và chấm điểm

Hệ thống hiện hỗ trợ 8 nhãn: `verify`, `refuse`, `doubt`, `comply`, `share_sensitive`, `transfer_money`, `hang_up`, `unknown`.

Luật an toàn kiểm tra hành vi nguy hiểm. Với câu đồng ý hoặc phủ định ngắn như “Được ạ”, bộ phân loại ngữ cảnh trong Rasa nhận câu trước của người gọi và chiều đồng ý/phủ định của lời đáp. Nó học từ `rasa/caller_acts.tsv`. Backend giữ luật dự phòng và chặn suy diễn hành vi rủi ro từ lời xác nhận ngắn. Rasa DIET phân loại câu có thể đọc độc lập và luật phrase trong PostgreSQL hỗ trợ dự phòng. Nếu câu vẫn chưa rõ và LLM được bật, LLM có thể xét câu vừa nói, giai đoạn và lịch sử gần đây để chọn một nhãn được phép. Nhánh và điểm cùng dùng nhãn cuối cùng.

Đồ thị nhánh và điểm được cấu hình trong các file scenario JSON lúc seed vào PostgreSQL. Dòng trong `dialogue_transitions` ánh xạ `(node hiện tại, intent)` tới node tiếp theo cùng điểm thay đổi và phản hồi. LLM viết lời thoại sau khi code chọn node đích; thay đổi prompt không làm thay đổi đồ thị.

## Dữ liệu và sao lưu

PostgreSQL là nguồn dữ liệu lúc chạy. Docker volume `postgres-data` giữ tài khoản, phiên, transcript, luật, câu thoại và điểm ưu tiên qua các lần build/restart. `whisper-cache` giữ model Faster-Whisper; thư mục `voices/` giữ model Piper.

Các bảng chính:

- `app_users`, `auth_sessions`: tài khoản và phiên đăng nhập.
- `scenarios`, `dialogue_nodes`, `dialogue_transitions`: metadata, node hội thoại, nhánh và điểm.
- `dialogue_lines`: toàn bộ nội dung câu cố định và câu LLM, lượt dùng, trạng thái bật/tắt và điểm ưu tiên.
- `call_sessions`, `call_turns`: phiên chơi, câu trả lời đã che thông tin, intent, điểm và transcript.
- `intent_phrase_rules`, `intent_defaults`: luật nhận diện bổ sung và luật mặc định.
- `data_review_items`: hàng đợi duyệt chung, gồm câu cần gán intent và đề xuất của bot.
- `intent_review_candidates`: view tương thích đọc/ghi vào hàng đợi chung, không phải bảng lưu dữ liệu riêng.

Migration và seed được chạy idempotent khi ứng dụng khởi động. Kịch bản đã phát hành có phiên bản bất biến trong `scenario_versions`; mỗi phiên chơi giữ nguyên phiên bản lúc bắt đầu. Bộ seed được theo dõi bằng `practice_bundle_versions`: sửa JSON rồi restart không bảo đảm cập nhật kịch bản đã seed. Muốn đổi nội dung đang dùng, đi qua quy trình duyệt/phát hành hiện có; cập nhật bộ seed cần revision riêng và kiểm thử. Nội dung admin hoặc bot đã phát hành được bảo vệ khỏi seed ghi đè. Phrase rules và lời mở đầu ban đầu được nạp từ các file JSON tương ứng.

Sao lưu database ra file SQL:

```powershell
docker compose exec -T db pg_dump -U scam_arena -d scam_arena > scam-arena-backup.sql
```

Khôi phục vào database local đang chạy:

```powershell
Get-Content scam-arena-backup.sql | docker compose exec -T db psql -U scam_arena -d scam_arena
```

Nếu đã đổi `POSTGRES_USER` hoặc `POSTGRES_DB`, thay tham số tương ứng. Không xóa volume `postgres-data` nếu còn cần giữ dữ liệu.

Xem thêm lệnh SQL và mô tả schema trong [`docs/POSTGRESQL.md`](docs/POSTGRESQL.md).

## Sơ đồ kịch bản

Sơ đồ HTML được tạo tự động từ các file JSON nguồn khi app khởi động; không bao gồm toàn bộ kho luyện tập/phiên bản trong DB. Dùng sơ đồ admin để xem nội dung đang phát hành. Có thể tạo lại sơ đồ nguồn thủ công bằng Python 3.11+:

```powershell
python backend/app/scenario_visualizer.py
```

Mở `frontend/static/scenario-map.html` trong trình duyệt hoặc vào `http://localhost:8000/scenario-map.html`. Trang tải Mermaid từ CDN, do đó cần Internet để hiển thị sơ đồ. Hướng dẫn cấu trúc scenario nằm tại [`docs/SCENARIO_SCHEMA.md`](docs/SCENARIO_SCHEMA.md).

## Chạy kiểm tra và tiền tạo cache

Nếu đã cài `requirements-dev.txt`, chạy test backend bằng:

```powershell
$env:PYTHONPATH = ".;backend;rasa/evaluation"
python -m pytest backend/tests rasa/evaluation/test_dataset_workflow.py -q
node --test frontend/tests/*.test.cjs
```

Các test trên dùng mock cho dịch vụ ngoài. Kiểm tra PostgreSQL dùng DB thử độc lập, xem [ma trận kiểm tra](docs/CODEBASE_REVIEW.md#kiểm-tra-và-giới-hạn). Để chỉ kiểm tra parser Python:

```powershell
python -m compileall backend/app
```

## Chạy không dùng Docker

Đây là chế độ phát triển nâng cao. Cần cài PostgreSQL, tạo database theo cấu hình, chạy Rasa NLU tại địa chỉ cấu hình `RASA_NLU_URL`, cài Python 3.12+, rồi tải model Piper vào `voices/`.

Trong PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m piper.download_voices vi_VN-vais1000-medium --download-dir voices
$env:PYTHONPATH = ".;backend"
$env:DATABASE_URL = "postgresql://scam_arena:scam_arena_local_dev@localhost:5433/scam_arena"
python -m uvicorn app.main:app --app-dir backend --reload
```

Các biến provider, Rasa và auth cần được đặt trong môi trường shell hoặc `.env` được nạp trước khi chạy. Mở `http://127.0.0.1:8000`.

## Cấu trúc dự án

```text
backend/app/
├── api/                    # HTTP routes cho arena, xác thực và voice
├── arena/                  # hội thoại, intent, chấm điểm, cache/generate lời thoại
├── voice/                  # nhận dạng Whisper và TTS Piper
├── auth.py                 # tài khoản, cookie phiên, phân quyền admin
├── database.py             # pool PostgreSQL, DDL, migration và seed
└── main.py                 # FastAPI app và lifecycle
backend/tests/               # test backend
data/scenarios/              # kịch bản JSON nguồn
data/opening_line_variants.json # 12 câu mở đầu mỗi tình huống
frontend/static/             # giao diện web
rasa/                        # cấu hình và dữ liệu huấn luyện Rasa
compose.yaml                 # các dịch vụ Docker Compose
Dockerfile                   # image web/API
docs/                        # schema, PostgreSQL và thiết kế nhận diện
```

## Đưa ứng dụng lên Internet

Compose mặc định chỉ bind web vào `127.0.0.1:8000` và database vào `127.0.0.1:5433`, không mở trực tiếp các cổng này ra mạng công cộng. Để chia sẻ an toàn cần reverse proxy/tunnel HTTPS, đặt `AUTH_COOKIE_SECURE=true`, đổi mật khẩu PostgreSQL, cấu hình admin mạnh nếu cần, và bảo vệ backup database/API keys. Không đưa `.env` lên GitHub.

Khi public, tất cả người dùng dùng chung database và kho câu thoại. Mỗi người chỉ xem phiên của tài khoản mình; các câu thoại và điểm ưu tiên là dữ liệu chung. Cần giám sát dung lượng database, quota nhà cung cấp LLM, chi phí, log và tốc độ gọi API. Không nên dùng database local mặc định cho môi trường công khai.

## Giới hạn đã biết

- Chế độ cuộc gọi là giao diện mô phỏng, chưa khởi tạo cuộc gọi điện thoại thực.
- LLM là tùy chọn; API key có thể hết quota hoặc provider lỗi. Khi lỗi, hệ thống dùng lời thoại cố định hoặc giữ nhãn luật để phiên tiếp tục.
- Provider free có thể giới hạn quota, tốc độ, model khả dụng và định dạng JSON; fallback không đảm bảo luôn sinh được câu.
- Nhận diện mặc định dùng Faster-Whisper `base` INT8 trên CPU; model được nạp nền khi app khởi động, lần đầu cần tải model. Trong lúc nạp, web vẫn hoạt động nhưng yêu cầu nhận diện có thể báo bận. Khi chọn Deepgram, ứng dụng không nạp model local và không cần thu giọng huấn luyện trước.
- Piper cần file voice trong `voices/`; nếu chưa tải voice, nhập bàn phím vẫn dùng được nhưng TTS không hoạt động.
- Rasa chạy trong container riêng; build đầu tải image lớn và train model. Các câu huấn luyện chưa phải kết quả đánh giá độ chính xác production.
- Tài khoản chưa có xác minh email hoặc tự khôi phục mật khẩu. Quên mật khẩu cần quản trị viên xử lý.
- Các biến thể lời mở đầu và câu thoại cố định thuộc phiên bản kịch bản trong PostgreSQL. Thay JSON không tự cập nhật bộ seed đã áp dụng; dùng quy trình phát hành hoặc revision bộ seed có kiểm thử.
- Đây là bản thực hành; không dùng dữ liệu cá nhân thật, OTP thật, thông tin tài khoản thật hoặc nội dung liên hệ tổ chức thật trong kịch bản.

## Tài liệu bổ sung

- [So sánh engine và lựa chọn mặc định](docs/STT_ENGINE_COMPARISON.md)
- [Đo độ trễ đối đáp và xuất báo cáo bằng tài khoản admin](docs/ADMIN_MEASUREMENT.md)
- [Tự động triển khai VPS bằng GitHub Actions](docs/GITHUB_ACTIONS_DEPLOY.md)
- [Schema PostgreSQL](docs/POSTGRESQL.md)
- [Rà soát codebase và kế hoạch tối ưu](docs/CODEBASE_REVIEW.md)
- [Schema kịch bản](docs/SCENARIO_SCHEMA.md)
- [Thiết kế và nhãn nhận diện intent](docs/INTENT_DETECTION.md)
- [JSON Schema kịch bản](docs/scenario.schema.json)

- [Thiết lập Deepgram cho nhận diện tiếng Việt](docs/DEEPGRAM_SETUP.md)
- [Tạo câu trả lời khác trong cuộc gọi và điểm ưu tiên lời thoại](docs/CALL_REPLY_RETRY.md)
- [Lộ trình cuộc gọi bình thường/giả mạo và phiên bản kịch bản](docs/MIXED_CALLS_ROADMAP.md)
- Cuộc gọi Deepgram hỗ trợ phụ đề streaming qua WebSocket, chốt câu bằng Silero; REST được giữ làm dự phòng. Đặt `DEEPGRAM_STREAMING_ENABLED=false` để so sánh cách cũ.

Cuộc gọi có hộp thư mô phỏng trong điện thoại: email xác nhận theo hồ sơ, SMS mã 6 số có thời hạn 3 phút, gửi lại tối thiểu sau 20 giây và tối đa 3 mã/phiên (mã cũ mất hiệu lực). Bấm thông báo để đọc hoặc dùng biểu tượng hộp thư rồi quay lại cuộc gọi. Dữ liệu được lưu theo phiên, chỉ chủ phiên xem được; không gửi SMS/Gmail thật và không cần quyền thông báo của trình duyệt. LLM chỉ nhận tên thông báo đã cấp, không được cung cấp mã OTP riêng.

Admin mở **Duyệt cuộc gọi → Soạn kịch bản** để tạo mới, nhân bản và chỉnh nội dung bằng form. **Lưu nháp** lưu riêng theo tài khoản trên máy chủ; **Chạy thử luồng** kiểm tra các nhánh bằng phản ứng chọn sẵn, không gọi LLM/Rasa hoặc tạo phiên chơi. **Gửi duyệt** kiểm tra schema/đường đi; chỉ **Duyệt phát hành** mới kích hoạt phiên bản mới. JSON nằm trong mục nâng cao và cần bấm **Áp dụng JSON vào form** trước khi gửi.

Admin mở **Mẫu Rasa → Bot đề xuất** để quét câu chưa phân loại, luật nhận diện, mục trùng cùng ngữ cảnh, phiên nhắn tin/cuộc gọi không có hoạt động hơn 24 giờ và lời thoại cũ lệch bước. Bot dùng chuỗi provider của phần nhắn tin (Gemini → Groq → OpenRouter → X-APIKEY với `XAPIKEY_MESSAGE_API_KEY` / `XAPIKEY_MESSAGE_MODEL`), không dùng key/model cuộc gọi hoặc cấu hình OpenAI review riêng. Mỗi đợt thủ công phân tích tối đa 5/10/20 mục bằng LLM, mỗi mục có tổng thời gian chờ `DATA_REVIEW_TIMEOUT_SECONDS` (mặc định 12 giây). Quét theo lô: tối đa 200 câu chờ, 100 luật, 200 phiên cũ và 500 lượt thoại gần nhất; đề xuất có dấu vân tay nguồn để không tạo lại nếu dữ liệu không đổi. Lỗi provider được lưu thành thông báo chung, không lưu key hoặc lỗi HTTP nguyên văn.

Khi kết thúc phiên, bot mặc định phân tích nền tối đa 2 câu chờ của phiên đó (`DATA_REVIEW_AUTO=false` để tắt); nếu một đợt khác đang chạy, câu vẫn ở hàng chờ cho đợt sau. Bot không tự duyệt hoặc tự huấn luyện. Admin chấp nhận nhãn/bản chép thì lưu vào `reviewed_utterances`, không ghi đè `call_turns`; chọn `unknown` sẽ bỏ mẫu khỏi hàng chờ. Nút **Lấy mẫu mới** của Rasa lấy các bản hiệu chỉnh đã duyệt, vẫn cần phân nhóm tài khoản train/holdout và xuất dữ liệu riêng. Duyệt sửa luật chỉ đổi nhãn luật có sẵn, không tạo luật contains rộng từ câu ngắn. Phiên được đánh dấu bỏ dở có `abandoned_at`, không được chấm thành hoàn thành; không thể tiếp tục gửi lượt mới vào phiên này. Duyệt mục trùng chỉ bỏ bản thừa khỏi hàng chờ, không xóa lịch sử. Duyệt lỗi lời thoại cũ chỉ ghi nhận đã xem, không sửa nội dung quá khứ. Mọi quyết định lưu admin, thời điểm và ghi chú; nguồn đã đổi hoặc mục đã duyệt sẽ bị từ chối bằng HTTP 409. Đợt bị gián đoạn hơn 10 phút được ghi nhận lỗi và có thể chạy lại.

Admin dùng mục **Người dùng** để tìm/lọc tài khoản, xem số phiên/lượt luyện tập và kết quả tổng hợp, khóa/mở khóa có ghi lý do và nhật ký. Khóa tài khoản thu hồi cookie đăng nhập trên máy chủ; mở khóa cần đăng nhập lại. Không cho tự khóa tài khoản hiện tại hoặc làm mất admin hoạt động cuối cùng. Bản này chưa có đổi quyền hoặc hạn mức API; không cung cấp mật khẩu, API key hay nội dung hội thoại cá nhân trong danh sách.

X-APIKEY thử model chính rồi các model dự phòng, không gọi đồng thời. Model bị vô hiệu hóa/không tồn tại được bỏ qua 10 phút; timeout, lỗi mạng, lỗi máy chủ hoặc JSON/nội dung không hợp lệ được bỏ qua 30 giây trong tiến trình hiện tại. Hết thời gian sẽ không thử thêm model. Trạng thái này tự mất khi khởi động lại; sau thời gian nghỉ sẽ thử lại model ưu tiên. Lỗi xác thực/quyền truy cập/hạn mức dùng chung (401/402/403/429, trừ mã model bị khóa) dừng ngay, không thử tất cả model bằng cùng key. Danh sách dự phòng không khắc phục được khi toàn bộ gateway ngừng hoạt động; chuỗi Gemini/Groq/OpenRouter và lời thoại có sẵn vẫn giữ nguyên. Các lần thử lỗi có thể vẫn được nhà cung cấp tính phí; không dùng model hình ảnh/embedding làm dự phòng hội thoại.

### Tinh gọn schema và khôi phục

Migration `compact_schema.install` chuyển hàng đợi intent cũ vào `data_review_items`, giữ ID ứng viên, trạng thái, đề xuất, thời gian và các ID đề xuất đã được `reviewed_utterances` tham chiếu. Các đề xuất lịch sử vẫn còn; hàng đợi đang dùng có một hàng cho mỗi lượt thoại. View `intent_review_candidates` giữ tương thích với API duyệt hiện tại; không còn bảng vật lý thứ hai để đồng bộ. Các lượt thoại gốc và các bảng tài khoản/kịch bản không bị thay đổi. Hai bảng thu giọng cá nhân đã ngừng dùng `voice_samples` và `voice_recordings` được gỡ; việc này không ảnh hưởng Deepgram.

**Trước lần khởi động đầu tiên có migration này, phải sao lưu PostgreSQL bằng `pg_dump -Fc` và kiểm tra file bằng `pg_restore --list`.** Script triển khai VPS đã sao lưu trước khi thay container vào `/opt/scam-arena-backups/`. Khi chạy thủ công/local, cần tạo backup trước khi build/chạy bản mới. Backup có dữ liệu cá nhân và thông tin xác thực đã băm: giữ ngoài Git, không chia sẻ công khai. Có thể kiểm tra migration bằng `python backend/tools/check_compact_schema.py` trên database thử độc lập.

Nếu cần quay về code cũ sau migration, dừng ứng dụng và khôi phục database từ bản dump trước migration cùng với phiên bản code tương ứng; chỉ đổi code về bản cũ là chưa đủ vì schema hàng đợi đã đổi sang view. Dữ liệu phát sinh sau thời điểm backup phải được lưu riêng trước khi khôi phục.

Bước tinh gọn tiếp theo chuyển `conversation_memories` và `practice_judgements` vào các cột `memory_*` / đánh giá của `call_sessions`. Cơ chế so sánh phiên bản/thời gian của bản tóm tắt vẫn ngăn kết quả LLM cũ ghi đè sau khi tạo lại câu trả lời. Bản nháp và hồ sơ chờ duyệt dùng chung `scenario_documents`; khóa gồm loại tài liệu và ID để giữ được cả hai tài liệu cũ có cùng ID. Bản nháp vẫn riêng theo tài khoản, có revision chống ghi đè; hồ sơ gửi duyệt là bản chụp độc lập. Các tên cũ được giữ bằng view để truy vấn thống kê/lịch sử không đổi. Schema hiện tại có 20 bảng vật lý; các view tương thích không lưu thêm bản sao dữ liệu. Chạy thêm `python backend/tools/check_consolidated_state.py` để kiểm tra dữ liệu cũ không rỗng, ID trùng, bộ nhớ và bản nháp.

Các bước PostgreSQL trong GitHub Actions cần `PYTHONPATH=.:backend` để tìm cả `app` và namespace `rasa.evaluation` tại gốc repository, giống image Docker (`/app/backend:/app`). Nếu chỉ đặt `backend`, việc quét bot có thể thất bại trước khi gọi LLM.

### Phát giọng sớm sau khi duyệt toàn bộ lời thoại

Bản tối ưu giữ nguyên thứ tự Deepgram → chọn nhánh/chấm điểm → LLM → kiểm tra đầy đủ → lưu lượt thoại. Không phát token LLM chưa duyệt và không dùng bản chép tạm để chấm điểm. Với phản hồi dài nhiều câu, trình duyệt yêu cầu `/api/voice/speak/stream/{session_id}/{turn_no}`; backend chỉ tạo âm thanh từ đúng lời thoại cuối đã lưu của chính tài khoản. Kiểm tra lại trước/sau mỗi lần tạo đoạn để ngừng khi lời thoại đổi. Mỗi phản hồi có tối đa ba đoạn nguyên câu; trình duyệt nhận đoạn tiếp theo trong lúc phát đoạn trước. Nếu mất kết nối giữa chừng không tự đọc lại cả câu. Chỉ dùng endpoint WAV dự phòng khi endpoint streaming chưa hỗ trợ/đang tắt trước lúc phát. Kết thúc hoặc chuyển cuộc gọi hủy tải, dừng phát và loại hàng đợi cũ.

`TTS_CACHE_ENABLED=true` bật cache WAV trong RAM tối đa 32 MiB, hết hạn sau 10 phút; không lưu giọng hội thoại cá nhân ra file. Khóa cache gồm nguyên văn nội dung, giọng/preset, dấu phiên bản model/config và khoảng nghỉ; không tái sử dụng theo riêng câu người chơi. Các yêu cầu giống nhau chỉ tạo giọng một lần; Piper inference được giới hạn để tránh chiếm quá nhiều CPU. `TTS_PREWARM_ENABLED=true` chuẩn bị lời chào cho các giọng đã cài khi khởi động. `TTS_STREAMING_ENABLED=false` tắt phát theo đoạn và giữ luồng WAV cũ. Trạng thái chấm điểm/đánh giá, micro và kết thúc chỉ chuyển sau khi đã phát hết lời cuối.

Đây là tối ưu phát âm thanh của câu đã được kiểm tra đầy đủ, chưa phải speech-to-speech và không phát sớm token LLM. Thời gian hiển thị đo đến đoạn âm thanh đầu; thời gian máy chủ TTS nằm trong tổng tạo/tải giọng, không cộng thêm. Cache giảm riêng phần tạo giọng, không phải cùng tỷ lệ cho toàn bộ lượt nhận diện và trả lời.

Hướng dẫn nhanh lần đầu đăng nhập gồm ba bước: chọn hình thức luyện tập, đọc bối cảnh giả định, phản hồi và kiểm tra thông tin. Trạng thái hoàn tất/bỏ qua được lưu ở `app_users.onboarding_completed_at`, không tạo bảng mới; tải lại trang hoặc đăng nhập trên máy khác không buộc xem lại. Có thể mở lại tại Hướng dẫn → Hướng dẫn nhanh. Các tài khoản chưa từng xem hướng dẫn này được giới thiệu một lần khi tính năng được triển khai.
