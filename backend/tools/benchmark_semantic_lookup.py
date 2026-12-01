"""Time cold/warm semantic matching with the real local model; no DB/API calls."""
import argparse
import json
from pathlib import Path
import statistics
import time

from app.arena import semantic_cache as semantic
from app.arena.normalization import normalize_phrase


class CountedModel:
    def __init__(self, model):
        self.model = model
        self.calls = 0

    def embed(self, texts, **kwargs):
        self.calls += 1
        return self.model.embed(texts, **kwargs)


def run():
    semantic.warmup()
    if semantic._model is None:
        raise RuntimeError('The real FastEmbed model must be available for this benchmark.')
    semantic._model = model = CountedModel(semantic._model)
    query = 'Tôi muốn ngừng trao đổi trong cuộc gọi để nghỉ ngơi'
    rows = []
    for n in range(128):
        text = query+' '+' '.join('nhanh' if n & (1 << bit) else 'chậm' for bit in range(7))
        rows.append({'line_id': n+1, 'player_text_norm': normalize_phrase(text),
                     'player_text_sample': text, 'preference_score': 0})
    assert all(semantic.signature(r['player_text_sample']) == semantic.signature(query) for r in rows)
    rounds = []
    for _ in range(3):
        semantic._vectors.clear()
        before = model.calls
        start = time.perf_counter()
        cold = semantic.match(query, rows, 'hang_up')
        cold_ms = (time.perf_counter()-start)*1000
        cold_calls = model.calls-before
        before = model.calls
        start = time.perf_counter()
        warm = semantic.match(query, rows, 'hang_up')
        warm_ms = (time.perf_counter()-start)*1000
        assert (cold or {}).get('line_id') == (warm or {}).get('line_id')
        rounds.append({'cold_ms': round(cold_ms, 2), 'cold_embed_calls': cold_calls,
            'warm_ms': round(warm_ms, 2), 'warm_embed_calls': model.calls-before,
            'selected_line_id': (cold or {}).get('line_id')})
    return {'model': semantic.MODEL, 'fixture_candidates': 128, 'threads': 1, 'rounds': rounds,
        'median_cold_ms': statistics.median(r['cold_ms'] for r in rounds),
        'median_warm_ms': statistics.median(r['warm_ms'] for r in rounds)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = run()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result, indent=2))
