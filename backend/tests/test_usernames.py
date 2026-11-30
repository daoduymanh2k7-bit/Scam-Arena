import unicodedata
import pytest
from pydantic import ValidationError
from app.usernames import normalize_username
from app.schemas import RegisterRequest,LoginRequest


def test_names_share_canonical_form_for_register_and_login():
    for raw in ['  Đào   Duy Mạnh  ',unicodedata.normalize('NFD','Đào Duy Mạnh')]:
        assert normalize_username(raw)=='đào duy mạnh'
        for schema in [RegisterRequest,LoginRequest]:
            assert schema(username=raw,password='abc').username=='đào duy mạnh'
    assert normalize_username('Admin_1.test-user')=='admin_1.test-user'
    assert normalize_username('___')=='___'  # Preserve names allowed by the previous policy.
    assert normalize_username('Dao Duy Manh')!=normalize_username('Đào Duy Mạnh')


@pytest.mark.parametrize('name',['   ','a','a\nb','a\tb','abc\u200b','abc\u202e','<abc>','a/b','a@b','a'*33,'\u0301abc'])
def test_invalid_or_invisible_names_are_rejected(name):
    with pytest.raises(ValueError):normalize_username(name)
    with pytest.raises(ValidationError):RegisterRequest(username=name,password='abc')
