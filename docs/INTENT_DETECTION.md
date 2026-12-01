# Nhận diện ý định trong Scam Arena

Luồng đang phục vụ nằm trong `backend/app/arena/call_service.py` và `intent_detector.py`. Nhãn cuối cùng dùng cho cả chọn nhánh và tính điểm. Nhận dạng giọng nói tạo văn bản trước; nhận diện ý định xử lý văn bản đó.

## Tám nhãn hiện có

| Nhãn | Ý nghĩa |
| --- | --- |
| `verify` | Tự xác minh qua kênh chính thức. |
| `refuse` | Từ chối yêu cầu của người gọi. |
| `doubt` | Nghi ngờ hoặc chất vấn, chưa thể hiện một hành động rõ hơn. |
| `comply` | Đồng ý hoặc làm theo, chưa đủ bằng chứng chia sẻ thông tin nhạy cảm/chuyển tiền. |
| `share_sensitive` | Câu nói thể hiện rõ việc cung cấp thông tin nhạy cảm. |
| `transfer_money` | Câu nói thể hiện rõ việc chuyển tiền. |
| `hang_up` | Muốn kết thúc cuộc gọi hoặc chặn số. |
| `unknown` | Chưa đủ bằng chứng để gán một trong các nhãn trên. |

## Thứ tự xử lý thực tế

1. Chuẩn hóa Unicode, chữ thường và khoảng trắng. Câu phủ định ngắn rõ nghĩa có xử lý riêng.
2. Luật Python kiểm tra chia sẻ thông tin nhạy cảm, chuyển tiền và kết thúc cuộc gọi. Luật hành vi rủi ro xét phủ định; chỉ nhắc từ “OTP” hoặc “chuyển tiền” chưa đủ.
3. Nếu có câu người gọi trước đó, lời đáp ngắn được xét theo câu hỏi cuối và bộ phân loại ngữ cảnh của Rasa. Câu xác nhận trung tính hoặc xác nhận yêu cầu rủi ro không tự biến thành hành vi đã thực hiện.
4. Với câu độc lập, Rasa DIET là bộ phân loại chính. Backend nhận nhãn đủ ngưỡng 0,65, nhưng không cho dự đoán thống kê tự gán `share_sensitive`/`transfer_money`. Cấu hình Rasa còn có `ambiguity_threshold=0.1` cho các nhãn gần nhau.
5. Khi Rasa không có kết quả phù hợp, xét luật Python cho xác minh, từ chối, hợp tác và nghi ngờ; sau đó xét phrase rules trong PostgreSQL. Luật `contains` dùng văn bản bỏ dấu; `regex` dùng văn bản NFC có dấu. Các luật trúng nhãn mâu thuẫn hoặc bị phủ định trả `unknown`; priority không được dùng để bỏ qua mâu thuẫn.
6. Trong `submit_turn`, nếu vẫn `unknown`, không có dấu hiệu luật yêu cầu giữ nguyên và không có phản hồi giao diện điện thoại riêng, `intent_reclassifier.py` có thể hỏi LLM. LLM chỉ được đề xuất `verify`, `refuse`, `doubt`, `comply`, `hang_up` hoặc `unknown`; ngưỡng tự đánh giá là 0,75. Lỗi/hết thời gian giữ nguyên `unknown`.
7. Các kiểm tra hoàn tất dịch vụ và thao tác điện thoại mô phỏng có thể xác nhận phản ứng theo tình huống. Server chọn nhánh và điểm trước khi yêu cầu LLM viết lời thoại.

Ngưỡng confidence là quy tắc quyết định hiện tại, chưa phải xác suất đã được hiệu chuẩn. Luật và kiểm thử cũng chưa chứng minh mọi câu phủ định, trích dẫn hoặc giả định tiếng Việt đều được hiểu đúng.

## Lời đáp ngắn và tương thích cũ

| Câu người gọi | Người chơi | Kết quả trong luồng có ngữ cảnh |
| --- | --- | --- |
| “Anh còn nghe máy chứ?” | “Dạ được ạ.” | `unknown`: xác nhận đang nghe. |
| “Anh vui lòng đọc mã OTP.” | “Vâng.” | `unknown`: chưa xác nhận hành vi chia sẻ. |
| “Anh vui lòng đọc mã OTP.” | “Không ạ.” | `refuse`. |
| “Anh muốn tự gọi tổng đài để kiểm tra không?” | “Được ạ.” | `verify`. |
| “Anh vui lòng đọc mã OTP.” | “Tôi không đọc mã OTP.” | `refuse`. |

`detect_intent` vẫn giữ nhánh tương thích khi gọi trực tiếp mà không truyền `caller_line`: trong nhánh này “Vâng” có thể kế thừa hành động rủi ro của stage. API chơi hiện tại truyền câu người gọi; không dùng ví dụ của nhánh tương thích để mô tả hành vi API. Hai luồng hội thoại cũ không còn được router sử dụng đã được gỡ; luồng PostgreSQL là nơi chọn nhánh/chấm điểm hiện tại.

## LLM và dữ liệu duyệt

Khi bật `LINE_LLM_ENABLED`, chuỗi phân loại lại là Gemini → Groq → OpenRouter → X-APIKEY, chỉ xét provider có key. Mỗi lần phân loại lại dùng chung ngân sách `LINE_LLM_TIMEOUT_SECONDS` cho cả chuỗi; hết thời gian không gọi thêm nguồn. Sinh thoại có ngân sách riêng. Đây chưa phải giới hạn cứng cho thời gian thực của toàn lượt vì timeout mạng và các bước DB/Rasa nằm riêng.

Câu chưa rõ được ghi vào hàng đợi chung `data_review_items`; view `intent_review_candidates` phục vụ API tương thích. Bot đề xuất sau phiên dùng cấu hình provider của nhắn tin, không dùng `OPENAI_API_KEY` riêng. Bot đề xuất không tự bật luật. Quy trình Rasa CheckEval tự gán nhãn là bước riêng; chỉ dữ liệu đủ điều kiện mới được xuất, không tự thay model đang chạy.

## Đánh giá và cải thiện

- Xem [quy trình đánh giá Rasa](../rasa/evaluation/README.md). Báo cáo `rasa/results/intent_report.json` là kết quả cũ, có trùng với dữ liệu huấn luyện hiện tại; không dùng làm độ chính xác cho câu mới.
- Phrase `contains` hiện so khớp các từ hoàn chỉnh sau chuẩn hóa, tránh nhận “ok” bên trong “booking”. Các kiểm tra phủ định/xung đột vẫn giữ nguyên. Luồng lượt chơi dùng cursor hiện có để đọc luật, không lấy thêm kết nối ở cache miss.
- `rasa/Dockerfile` hiện train bằng `rasa/data/nlu.yml`. Việc thêm câu vào `nlu_extra.yml` hoặc `evaluation/training/` không tự thay model phục vụ.
- Đánh giá riêng NLU và toàn luồng: cùng văn bản có thể qua luật, Rasa và LLM trước khi chọn nhánh. Tách người nói/tài khoản giữa train và holdout, giữ nguyên câu phủ định, thêm câu thiếu dấu và bản chép giọng nói đã được đồng ý sử dụng.
- So sánh accuracy, macro F1, nhầm lẫn từng nhãn, câu mơ hồ bị gán nhãn cụ thể và độ trễ. Chỉ phát hành model thử khi kết quả trên tập tách riêng tốt hơn và kiểm thử hành vi hiện có vẫn qua.

[Tài liệu kiểm thử Rasa](https://legacy-docs-oss.rasa.com/docs/rasa/testing-your-assistant/) hướng dẫn tách train/test và kiểm tra nhầm lẫn. [FallbackClassifier](https://legacy-docs-oss.rasa.com/docs/rasa/components/#fallbackclassifier) giải thích ngưỡng tin cậy và khoảng cách giữa hai nhãn. Các nguồn này hỗ trợ cách đánh giá; không xác nhận độ chính xác riêng của Scam Arena.
