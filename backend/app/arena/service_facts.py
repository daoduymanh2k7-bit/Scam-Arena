"""Reject fluent service dialogue that contradicts the actual case records."""
import re
from app.arena.normalization import normalize_phrase


def clock_times(text):
    text=re.sub(r'(\d{1,2}):(\d{2})',r'\1h\2',text)
    normalized=normalize_phrase(text)
    return {(int(h),int(m or 0)) for h,m in re.findall(r'\b(\d{1,2})\s*(?:gio|h)(?:\s*(\d{1,2}))?',normalized)}


def unsupported_case_claim(text, context):
    screens=context.get('case_screens')
    if not screens:return False
    line=normalize_phrase(text)
    # A named destination must contain the relevant case record, not merely exist.
    lookup=bool(re.search(r'\b(?:mo|vao|chon|xem|tim|kiem tra|doi chieu|doc)\b',line))
    if lookup:
        family=context.get('scenario_family')
        if family!='recruitment' and re.search(r'\b(?:xem|tim|doc|kiem tra)\b.*\b(?:phong van|ung tuyen)\b',line):return True
        allowed={record['section'] for record in screens}
        names={'don hang':'orders','lich hen':'appointments','thong bao':'notifications','ho tro':'support'}
        if any(name in line and section not in allowed for name,section in names.items()):return True
    # The caller should state known facts and ask for availability/preferences instead.
    readback=re.search(r'\b(?:cho (?:toi|minh) biet|doc (?:lai|giup)|noi (?:lai|giup)|bao (?:lai|giup))\b',line)
    availability=re.search(r'\b(?:thuan tien|ranh|tham gia duoc|co the tham gia|muon doi|gio khac)\b',line)
    if readback and not availability and re.search(r'\b(?:thoi gian|gio phong van|ma (?:ho so|phieu|don)|dia diem|gio hen)\b',line):return True
    if re.search(r'\b(?:thoi gian|gio phong van|gio hen)\b.*\b(?:la gi|la may gio|khi nao)\b',line):return True
    known=context.get('caller_known_facts',{})
    source=' '.join(str(v) for v in known.values())+' '+str(context.get('player_text',''))
    source+=' '+' '.join(record.get('detail','') for record in screens)
    if clock_times(text)-clock_times(source):return True
    if context.get('scenario_family')=='recruitment':
        if re.search(r'\b(?:(?:lich (?:hen |phong van )?|thoi gian |gio phong van )(?:da|da duoc) (?:dat|chot|xac nhan)|da (?:dat|chot) lich)\b',line):return True
    return False
