"""Detect a caller yielding the turn while promising work no engine performs."""
import re
from app.arena.normalization import normalize_phrase


def promises_unperformed_work(text):
    # Earlier questions do not help if the final sentence tells the player to wait.
    sentences=[s.strip() for s in re.split(r'[.!?…]+',text) if s.strip()]
    if not sentences:return False
    tail=normalize_phrase(sentences[-1])
    actor=r'(?:toi|minh|em|ben em|chung toi)'
    work=r'(?:kiem tra|tra cuu|doi chieu|xac minh|xem lai|xu ly|hoi lai|lien he lai|cap nhat)'
    return bool(re.search(
        rf'^(?:(?:da|vang|duoc|ok|roi|nhe|xin phep)\s+)*'
        rf'(?:(?:de|cho)\s+{actor}\s+(?:xin\s+|thu\s+)?|{actor}\s+(?:se|dang|xin phep)\s+(?:thu\s+)?)'
        rf'{work}\b',tail)
        or re.search(rf'^(?:anh chi|ban)\s+(?:vui long\s+)?(?:cho|doi)(?:\s+(?:mot chut|mot lat|mot ti))?\s+(?:de\s+)?{actor}\s+{work}\b',tail))
