from unittest.mock import patch
import pytest
from app.arena import prewarm_lines, line_generator


def test_old_prewarm_fails_before_using_database_or_paid_provider(capsys):
    with patch('app.database.get_connection_pool', side_effect=AssertionError), \
         patch.object(line_generator, '_request_line', side_effect=AssertionError):
        with pytest.raises(SystemExit) as stopped:
            prewarm_lines.main(['--scenario', 'bank', '--per-pool', '5'])
    assert stopped.value.code == 2
    assert 'No database or provider was contacted' in capsys.readouterr().err


def test_obsolete_pool_variable_cannot_break_live_generation(monkeypatch):
    monkeypatch.setenv('LINE_POOL_SIZE', 'not-a-number')
    assert line_generator._config()[-1] > 0
