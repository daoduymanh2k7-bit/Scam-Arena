import pytest
from pydantic import ValidationError
from app.schemas import RegisterRequest,StartCallRequest


@pytest.mark.parametrize('name',['daoduymanh','duy_manh','User-1.test'])
def test_original_registration_names_are_accepted(name):
    assert RegisterRequest(username=name,password='abc').username==name


@pytest.mark.parametrize('name',['Đào Duy Mạnh','Đào','duy manh','ab','a'*33])
def test_accents_spaces_and_invalid_lengths_are_rejected(name):
    with pytest.raises(ValidationError):RegisterRequest(username=name,password='abc')


def test_reverting_account_policy_keeps_first_call_option():
    assert StartCallRequest(scenario_key='mixed-any',interaction_mode='call',first_call_fraud=True).first_call_fraud
