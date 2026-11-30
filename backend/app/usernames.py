"""Canonical account names shared by registration and login."""
import unicodedata


def normalize_username(value: str) -> str:
    if not isinstance(value,str):raise ValueError('Tên đăng nhập phải là văn bản.')
    # Only ordinary spaces are accepted; reject invisible/control characters.
    if any(not (c.isalpha() or c.isdecimal() or c in ' ._-' or unicodedata.category(c).startswith('M')) for c in value):
        raise ValueError('Tên đăng nhập chỉ gồm chữ cái, số, dấu cách, dấu chấm, gạch dưới hoặc gạch ngang.')
    name=unicodedata.normalize('NFC',unicodedata.normalize('NFC',value).lower())
    name=' '.join(part for part in name.split(' ') if part)
    if not 3<=len(name)<=32:
        raise ValueError('Tên đăng nhập cần 3–32 ký tự.')
    if any(not(c.isalpha() or c.isdecimal() or c in ' ._-') for c in name):
        raise ValueError('Dấu thanh cần đi cùng chữ cái hợp lệ.')
    return name
