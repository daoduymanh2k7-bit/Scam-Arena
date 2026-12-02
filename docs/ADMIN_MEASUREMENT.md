# Đo đối đáp bằng tài khoản admin

Mở Cuộc gọi sau khi đăng nhập admin, mở **Bộ đo trải nghiệm (admin)** bên phải. Nhập thiết bị/mạng/số người thử, bấm **Bắt đầu đo**, rồi dùng micro trò chuyện bình thường. Kết thúc đợt thử bằng **Dừng đo**, **Xuất JSON** để phân tích hoặc **Xuất CSV** để mở trong Excel. Đợt mới thay báo cáo cũ; xuất trước khi bắt đầu lại.

Bộ đo không tự nói, không tự tạo phiên chơi và không gọi thêm STT/LLM/TTS. Chỉ ghi các lượt giọng nói mà người dùng thực hiện trong tab đang mở. Lời mở đầu, lượt gõ bàn phím và tạo lại câu bằng nút retry không thuộc tập số liệu này. Tối đa 1.000 lượt/đợt, sau đó tự dừng. Tải lại trang kết thúc đợt cũ và đánh dấu lượt đang chờ là bị hủy.

## Số liệu

- `total_ms`: đến sự kiện bắt đầu phát âm thanh trả lời đầu tiên; không tính thời gian bot đọc hết câu.
- `origin=estimated_speech_end`: cộng ước tính VAD để đo từ khung tiếng nói cuối. `origin=capture_finalized`: không có thời gian VAD, chỉ đo từ mốc chốt capture. P50/P95 tách hai nhóm, không trộn.
- `stt_ms`, `reply_ms`, `tts_ms`, `play_ms`: các giai đoạn trên trình duyệt; giá trị không có là null, không giả thành 0. Các mục máy chủ là phần nằm trong giai đoạn tương ứng, không cộng lại vào tổng.
- `status=success`: bắt đầu phát được phản hồi có timing hợp lệ. Không đồng nghĩa phát hết toàn bộ câu hoặc nội dung AI đúng.
- `failed`: lỗi STT, xử lý hội thoại hoặc chưa phát được âm thanh. `cancelled`: chuyển/kết thúc cuộc gọi, dừng đo hoặc reload khi chưa có kết quả. `greeting`: lời chào đầu được xử lý đặc biệt.
- Tỷ lệ thành công = success / (success + failed); hủy, lượt chào và đang chờ báo riêng. P50/P95 chỉ tính lượt thành công; cần báo kèm số lỗi và số mẫu để tránh thiên lệch.

Dữ liệu lưu ở localStorage của origin/trình duyệt, tách theo tên tài khoản. Không gửi telemetry lên backend; không ghi âm thanh, văn bản hội thoại, password, cookie, key hoặc ID phiên. Vì vậy trợ lý không thể tự đọc số đo từ một trình duyệt riêng của bạn chỉ vì biết tên tài khoản. Xuất JSON và đính kèm vào chat để tổng hợp; nếu có phiên trình duyệt được chia sẻ thì có thể cùng quan sát giao diện. Không cần cung cấp mật khẩu.

Bộ đo này không tự đo độ chính xác AI, WER hoặc chi phí. Những phần đó vẫn cần đáp án chuẩn, người đánh giá hoặc usage của provider. Báo cáo từ một tài khoản admin trên một thiết bị không thay thế phép thử tải nhiều người hoặc phép đo nhiều thiết bị/mạng.

## Cách thử để thuyết trình

Giữ cùng thiết bị, trình duyệt và mạng; nhập điều kiện đó vào báo cáo. Thử nhiều kịch bản với khoảng 30–50 lượt nói có nội dung, ghi rõ đây là số mẫu thực tế của đợt thử, chưa phải kết luận cho mọi người dùng. Xuất báo cáo ngay sau khi dừng. Khi trình bày, báo cùng số mẫu, P50 (trung vị), P95 và số lỗi; với ít mẫu, P95 dễ thay đổi. Ghi riêng lần dùng đầu và những lần lặp lại nếu muốn so sánh ảnh hưởng cache.

## Tài liệu tham khảo

- [MDN: performance.now()](https://developer.mozilla.org/en-US/docs/Web/API/Performance/now): đồng hồ thời gian dùng đo khoảng chờ trong trình duyệt.
- [MDN: playing event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLMediaElement/playing_event): mốc trình duyệt bắt đầu phát. Đây không phải phép đo bằng micro ngoài để xác nhận âm thanh đã đến tai người nghe; âm lượng tắt hoặc độ trễ thiết bị âm thanh không được kiểm chứng.
