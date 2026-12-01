from unittest.mock import patch

import pytest

from app.arena.intent_detector import Intent, detect_intent
from app.arena.normalization import normalize_phrase


@pytest.mark.parametrize('text,phrase,expected', [
    ('booking', 'ok', Intent.UNKNOWN),
    ('công việc', 'co', Intent.UNKNOWN),
    ('khôngok', 'ok', Intent.UNKNOWN),
    ('ok nhé', 'ok', Intent.COMPLY),
    ('Vâng, ok!', 'ok', Intent.COMPLY),
    ('toi san sang', 'sẵn sàng', Intent.COMPLY),
    ('Tôi không sẵn sàng', 'sẵn sàng', Intent.UNKNOWN),
    ('Tôi chưa sẵn sàng', 'sẵn sàng', Intent.UNKNOWN),
    ('Tôi chẳng sẵn sàng', 'sẵn sàng', Intent.UNKNOWN),
])
def test_contains_requires_whole_phrase_and_preserves_negation(text, phrase, expected):
    rule = {'id': 1, 'intent': 'comply', 'phrase': phrase, 'phrase_norm': normalize_phrase(phrase),
            'match_type': 'contains', 'priority': 10}
    with patch('app.arena.rasa_client.classify_with_rasa', return_value=(None, 0)), \
         patch('app.database.get_active_intent_rules', return_value=(rule,)):
        assert detect_intent(text).intent == expected


def test_cold_rules_use_the_turn_cursor():
    cursor = object()
    with patch('app.arena.rasa_client.classify_with_rasa', return_value=(None, 0)), \
         patch('app.database.get_active_intent_rules', return_value=()) as rules:
        assert detect_intent('booking', scenario_id=3, rules_cursor=cursor).intent == Intent.UNKNOWN
    rules.assert_called_once_with(3, cursor=cursor)
