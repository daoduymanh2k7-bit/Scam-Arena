"""Phone-only presentation and explicit clarification cues; never assign intent."""
import re
from app.arena.normalization import normalize_phrase


def phone_opening(text):
    """Preserve the authored opening now that no generic courtesy precedes it."""
    return text.strip()


def listening_acknowledgement(text):
    text = normalize_phrase(text)
    return bool(re.search(r"\b(?:dang|van|con) nghe\b", text)) and not re.search(r"\b(?:khong|chua|chang)\b", text)


def clarification_fallback(player_text, caller_line, default, category):
    text = normalize_phrase(player_text)
    asks_transaction = bool(re.search(r"\bgiao dich (?:gi|nao)\b", text))
    if asks_transaction and category == "bank_impersonation":
        return "Tôi đang nói về giao dịch mà hệ thống báo cần kiểm tra trên tài khoản ngân hàng của anh/chị."
    if listening_acknowledgement(player_text):
        topics = {
            "bank_impersonation": "Tôi gọi để trao đổi về giao dịch cần kiểm tra trên tài khoản ngân hàng của anh/chị.",
            "fake_prize": "Tôi gọi để trao đổi về thông báo trúng thưởng và cách xác nhận giải.",
            "law_enforcement_impersonation": "Tôi cần trao đổi về hồ sơ tài chính vừa nhắc tới.",
        }
        return topics.get(category, default)
    return default
