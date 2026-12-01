"""Check Rasa examples without writing; --apply removes same-label duplicates only."""
import argparse
from collections import Counter
from pathlib import Path
import shutil

import yaml
from app.arena.normalization import normalize_phrase


def read_examples(path):
    document = yaml.safe_load(path.read_text(encoding='utf-8-sig'))
    if not isinstance(document, dict) or not isinstance(document.get('nlu'), list):
        raise ValueError('Expected a Rasa NLU document.')
    rows = []
    for item in document['nlu']:
        if (not isinstance(item, dict) or set(item) != {'intent', 'examples'}
                or not isinstance(item['intent'], str) or not isinstance(item['examples'], str)):
            raise ValueError('Only plain intent/example blocks are supported; refusing to rewrite other NLU data.')
        for line in item['examples'].splitlines():
            if not line.strip():
                continue
            if not line.strip().startswith('- '):
                raise ValueError('Expected one plain example per line.')
            text = line.strip()[2:]
            if not normalize_phrase(text):
                raise ValueError('Empty normalized example.')
            rows.append((item['intent'], text))
    return rows


def deduplicate(base, extra):
    labels = {}
    for intent, text in base:
        key = normalize_phrase(text)
        if key in labels and labels[key] != intent:
            raise ValueError('Conflicting normalized labels in the base data.')
        labels[key] = intent
    kept, removed = [], Counter()
    for intent, text in extra:
        key = normalize_phrase(text)
        if key in labels:
            if labels[key] != intent:
                raise ValueError('Conflicting normalized labels; no files were changed.')
            removed[intent] += 1
        else:
            labels[key] = intent
            kept.append((intent, text))
    return kept, removed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base', type=Path)
    parser.add_argument('extra', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true', help='Read-only check (default).')
    mode.add_argument('--apply', action='store_true', help='Write deduplicated extra data, with a new .bak file.')
    args = parser.parse_args(argv)
    try:
        if args.base.resolve() == args.extra.resolve():
            raise ValueError('Base and extra must be different files.')
        kept, removed = deduplicate(read_examples(args.base), read_examples(args.extra))
        if args.apply and removed:
            backup = args.extra.with_name(args.extra.name+'.bak')
            if backup.exists():
                raise ValueError('Backup already exists; refusing to overwrite it.')
            original = yaml.safe_load(args.extra.read_text(encoding='utf-8-sig'))
            groups = {}
            for intent, text in kept:
                groups.setdefault(intent, []).append(text)
            original['nlu'] = [{'intent': intent, 'examples': '\n'.join('- '+text for text in texts)+'\n'}
                               for intent, texts in groups.items()]
            output = yaml.safe_dump(original, allow_unicode=True, sort_keys=False)
            shutil.copyfile(args.extra, backup)
            args.extra.write_text(output, encoding='utf-8')
    except (OSError, ValueError, yaml.YAMLError) as exc:
        parser.error(str(exc))
    print('Duplicate counts:', dict(removed), '| kept:', len(kept), '| mode:', 'apply' if args.apply else 'check')


if __name__ == '__main__':
    main()
