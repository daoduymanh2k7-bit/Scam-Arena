from app.arena import semantic_cache as sc
from app.arena.normalization import normalize_phrase
import pytest


class Model:
    def embed(self,texts,**kwargs):
        for text in texts:
            yield [1.,0.] if 'xa' not in text else [0.,1.]


@pytest.fixture(autouse=True)
def model(monkeypatch):
    monkeypatch.setenv('SEMANTIC_CACHE_ENABLED','true')
    monkeypatch.setattr(sc,'_model',Model())
    monkeypatch.setattr(sc,'_vectors',sc.OrderedDict())


def row(text,**kwargs):
    return dict(line_id=1,player_text_norm=normalize_phrase(text),player_text_sample=text,preference_score=0,**kwargs)


def test_paraphrase_reuses_stored_line_without_literal_match():
    original='Tôi không muốn tiếp tục cuộc gọi'
    paraphrase='Tôi không muốn nói chuyện tiếp'
    r=row(original)
    assert sc.match(paraphrase,[r],'refuse') is r


@pytest.mark.parametrize('text,intent',[
    ('Tôi muốn tiếp tục cuộc gọi','refuse'),
    ('Tôi không muốn tiếp tục cuộc gọi','unknown'),
    ('Tôi không muốn tiếp tục cuộc gọi','verify'),
    ('Tôi chuyển 500 nghìn cho bạn','comply'),
    ('Nếu tôi đồng ý thì sao','comply'),
    ('Tôi sẽ đọc mã này','comply'),
    ('Được rồi','comply'),
    ('Tôi gặp sự cố gì vậy','doubt'),
])
def test_unsafe_similarity_never_reuses(text,intent):
    assert sc.match(text,[row('Tôi không muốn tiếp tục cuộc gọi')],intent) is None


def test_rejected_low_similarity_and_downvoted_rows():
    assert sc.match('Tôi đang ở rất xa',[row('Tôi đồng ý tiếp tục cuộc gọi')],'comply') is None
    r=row('Tôi không muốn tiếp tục cuộc gọi');r['preference_score']=-1
    assert sc.match('Tôi không muốn nói chuyện tiếp',[r],'refuse') is None


def test_model_not_ready_disabled_and_busy_fail_open(monkeypatch):
    text='Tôi không muốn tiếp tục cuộc gọi';r=row(text)
    monkeypatch.setattr(sc,'_model',None)
    assert sc.match(text,[r],'refuse') is None
    monkeypatch.setattr(sc,'_model',Model())
    sc._lock.acquire()
    try:assert sc.match(text,[r],'refuse') is None
    finally:sc._lock.release()
    monkeypatch.setenv('SEMANTIC_CACHE_ENABLED','false')
    assert sc.match(text,[r],'refuse') is None


def test_colloquial_and_double_negation_are_not_treated_as_positive():
    assert sc.signature('Tôi ko muốn tiếp tục cuộc gọi')!=sc.signature('Tôi muốn tiếp tục cuộc gọi')
    assert sc.signature('Tôi không thể không tiếp tục cuộc gọi') is None


def test_matching_embeds_only_unique_missing_texts_in_one_batch(monkeypatch):
    calls = []
    class Counted(Model):
        def embed(self, texts, **kwargs):
            calls.append((list(texts), kwargs))
            return super().embed(texts, **kwargs)
    monkeypatch.setattr(sc, '_model', Counted())
    query = 'Tôi không muốn nói chuyện tiếp'
    rows = [row('Tôi không muốn tiếp tục cuộc gọi')]*128
    assert sc.match(query, rows, 'refuse') is rows[-1]
    assert len(calls) == 1 and len(calls[0][0]) == 2
    assert calls[0][1]['batch_size'] == 32
    assert sc.match(query, rows, 'refuse') is rows[-1]
    assert len(calls) == 1


@pytest.mark.parametrize('vectors', [[], [[0., 0.], [1., 0.]], [[float('nan'), 1.], [1., 0.]]])
def test_incomplete_or_invalid_batch_is_fail_open_and_does_not_poison_cache(monkeypatch, vectors):
    class Invalid:
        def embed(self, *args, **kwargs):
            return iter(vectors)
    monkeypatch.setattr(sc, '_model', Invalid())
    assert sc.match('Tôi không muốn nói chuyện tiếp', [row('Tôi không muốn tiếp tục cuộc gọi')], 'refuse') is None
    assert not sc._vectors
    assert not sc._lock.locked()


def test_vector_cache_remains_bounded_and_promotes_recent_entries():
    sc._vectors.update((f'old-{n}', (1., 0.)) for n in range(1024))
    sc._vectors_for(['old-0', 'new-entry'])
    assert len(sc._vectors) == 1024 and 'old-0' in sc._vectors
    assert 'old-1' not in sc._vectors
