"""Feedback text shared by the current PostgreSQL call engine."""

IMPROVEMENT_TIPS = {
    "đã đọc/xác nhận mã OTP cho đối phương": "Không bao giờ đọc mã OTP cho bất kỳ ai, kể cả người tự xưng là nhân viên ngân hàng.",
    "đồng ý chuyển tiền theo yêu cầu": "Hãy xác minh qua hotline chính thức trước khi chuyển tiền theo yêu cầu qua điện thoại.",
    "cung cấp số CCCD cho đối phương": "Hạn chế cung cấp giấy tờ tùy thân qua điện thoại; hãy xác minh qua kênh chính thức.",
    "cung cấp mật khẩu/tài khoản ngân hàng": "Không cung cấp mật khẩu qua điện thoại hoặc tin nhắn.",
}


def improvement_tip(mistake: str) -> str:
    return IMPROVEMENT_TIPS.get(mistake, "Bình tĩnh xác minh thông tin qua kênh chính thức trước khi hành động.")
