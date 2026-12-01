"""Conservative paraphrase matching; models warm off the conversation request path."""
import logging
import math
import os
import re
import threading
from collections import OrderedDict
from app.arena.normalization import normalize_phrase

log=logging.getLogger(__name__)
_model=None
_lock=threading.Lock()
_vectors=OrderedDict()
MODEL='sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'


def enabled():
    return os.getenv('SEMANTIC_CACHE_ENABLED','true').lower() in {'1','true'}


def warmup():
    global _model
    if not enabled():return
    try:
        from fastembed import TextEmbedding
        model=TextEmbedding(model_name=MODEL,threads=1,
            cache_dir=os.path.join(os.getenv('HF_HOME','/models/huggingface'),'semantic'))
        list(model.embed(['Xin chào'],batch_size=1))
        with _lock:_model=model
    except Exception:
        log.warning('Semantic model unavailable; exact matching and contextual generation remain available')


def signature(text):
    norm=normalize_phrase(text)
    # Short acknowledgements, questions, conditions, numbers and deictic references need context.
    if len(norm.split())<4 or len(norm)>200 or re.search(r'\d|\[|\*',text):return None
    tokens=set(norm.split())
    if tokens & {'neu','hay','chua','nay','do','kia','sao','gi','dau','ai','nao','bao','ma','otp'}:return None
    negative={'khong','ko','k','hong','chang','dung'}
    if sum(word in negative for word in norm.split())>1:return None
    return (bool(tokens & negative),frozenset(tokens & {'tien','ngan','hang','cong','an'}))


def _vectors_for(texts):
    """Embed only missing unique texts, in bounded batches under the matcher lock."""
    missing = list(dict.fromkeys(text for text in texts if text not in _vectors))
    if missing:
        raw_vectors = list(_model.embed(missing, batch_size=32))
        if len(raw_vectors) != len(missing):
            raise ValueError('incomplete embeddings')
        prepared = {}
        for text, raw in zip(missing, raw_vectors):
            values = tuple(float(value) for value in raw)
            length = math.sqrt(sum(value*value for value in values))
            if not length or not math.isfinite(length):
                raise ValueError('invalid embedding')
            prepared[text] = tuple(value/length for value in values)
        # A failed batch must not leave half-populated cache entries.
        _vectors.update(prepared)
    result = []
    for text in texts:
        _vectors.move_to_end(text)
        result.append(_vectors[text])
    while len(_vectors) > 1024:
        _vectors.popitem(last=False)
    return result


def _vector(text):
    return _vectors_for([text])[0]


def match(text,rows,intent):
    # This matcher never changes the player's intent or scenario transition.
    if not enabled() or _model is None or intent not in {'refuse','comply','doubt','hang_up'}:return None
    guard=signature(text)
    if guard is None:return None
    candidates=[r for r in rows[:128] if r.get('preference_score',0)>=0 and r.get('player_text_norm')
                and signature(r.get('player_text_sample') or r['player_text_norm'])==guard]
    if not candidates or not _lock.acquire(blocking=False):return None
    try:
        texts = [text] + [row.get('player_text_sample') or row['player_text_norm'] for row in candidates]
        vectors = _vectors_for(texts)
        query = vectors[0]
        threshold=max(.90,min(.99,float(os.getenv('SEMANTIC_CACHE_THRESHOLD','.93'))))
        best=None;score=threshold
        for row, candidate in zip(candidates, vectors[1:]):
            cosine=sum(a*b for a,b in zip(query,candidate))
            if cosine>=score:best=row;score=cosine
        return best
    except Exception:
        log.warning('Semantic lookup skipped; generating a context-aware response')
        return None
    finally:_lock.release()
