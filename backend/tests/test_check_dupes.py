from pathlib import Path
import pytest
import yaml
from tools.check_dupes import main


def write(path, label, examples):
    path.write_text(yaml.safe_dump({'version': '3.1', 'nlu': [{'intent': label,
        'examples': '\n'.join('- '+text for text in examples)+'\n'}]}, allow_unicode=True), encoding='utf-8')


def test_default_is_read_only_and_apply_preserves_original_backup(tmp_path):
    base, extra = tmp_path/'base.yml', tmp_path/'extra.yml'
    write(base, 'refuse', ['Không tham gia'])
    write(extra, 'refuse', ['khong tham gia', 'Tôi xin từ chối', 'TÔI XIN TỪ CHỐI'])
    original = extra.read_bytes()
    main([str(base), str(extra)])
    assert extra.read_bytes() == original and not Path(str(extra)+'.bak').exists()
    main([str(base), str(extra), '--apply'])
    assert Path(str(extra)+'.bak').read_bytes() == original
    assert len(yaml.safe_load(extra.read_text(encoding='utf-8'))['nlu']) == 1


def test_conflicting_labels_never_remove_training_examples(tmp_path):
    base, extra = tmp_path/'base.yml', tmp_path/'extra.yml'
    write(base, 'refuse', ['Không tham gia'])
    write(extra, 'comply', ['khong tham gia'])
    original = extra.read_bytes()
    with pytest.raises(SystemExit):
        main([str(base), str(extra), '--apply'])
    assert extra.read_bytes() == original
