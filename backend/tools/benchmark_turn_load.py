"""Exercise foreground turns in a disposable DB with a slow, synthetic LLM.

DATABASE_URL must point at a test server where CREATE DATABASE is permitted.
No real accounts, speech models or external AI requests are used.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import secrets
import statistics
import threading
import time
from unittest.mock import patch

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app import auth, database
from app.arena import call_service, line_generator
from app.arena.intent_detector import Intent, IntentResult


def run(delay=.05, rounds=3, legacy_borrowing=False):
    original = database.DATABASE_URL
    name = 'arena_turn_load_' + secrets.token_hex(5)
    results = []
    with psycopg.connect(os.environ['DATABASE_URL'], autocommit=True) as admin:
        admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
        try:
            config = conninfo_to_dict(os.environ['DATABASE_URL'])
            config['dbname'] = name
            database.DATABASE_URL = make_conninfo(**config)
            database.initialize_database()
            database.close_database()
            # A short wait exposes nested borrowing without a 30-second test stall.
            database._pool = ConnectionPool(database.DATABASE_URL, min_size=10, max_size=10,
                timeout=.35, kwargs={'row_factory': dict_row})
            database._pool.wait()
            users = [auth.register(f'load-{i}', 'synthetic-only')[0]['user_id'] for i in range(10)]
            for count in (1, 4, 10):
                for repeat in range(rounds):
                    sessions = [call_service.start_call('bank', user, 'message').session_id for user in users[:count]]
                    barrier = threading.Barrier(count)
                    def detect(*args, **kwargs):
                        # All accounts hold their outer connection before continuing.
                        barrier.wait(timeout=5)
                        return IntentResult(Intent.DOUBT, 'synthetic-load')
                    def generate(*args, **kwargs):
                        time.sleep(delay)
                        return 'Anh chị muốn tôi giải thích phần nào?'
                    resolve = line_generator.resolve_bot_line
                    def lookup(**kwargs):
                        if legacy_borrowing:
                            kwargs.pop('connection', None)
                        return resolve(**kwargs)
                    def turn(pair):
                        sid, user = pair
                        started = time.perf_counter()
                        try:
                            reply = call_service.submit_turn(sid, 'Tôi vẫn muốn hỏi cho rõ.', None, user)
                            return (time.perf_counter()-started)*1000, reply.line_source
                        except Exception as exc:
                            return (time.perf_counter()-started)*1000, type(exc).__name__
                    before = database._pool.get_stats()
                    with patch.dict(os.environ, {'CONVERSATION_SUMMARY_ENABLED': 'false', 'SEMANTIC_CACHE_ENABLED': 'false'}), \
                         patch.object(call_service, 'detect_intent', side_effect=detect), \
                         patch.object(call_service, 'resolve_bot_line', side_effect=lookup), \
                         patch.object(line_generator, '_config', return_value=(True, True, 'synthetic', 'v3', 5, 1)), \
                         patch.object(line_generator, '_request_line', side_effect=generate), \
                         ThreadPoolExecutor(max_workers=count) as executor:
                        rows = list(executor.map(turn, zip(sessions, users[:count])))
                    after = database._pool.get_stats()
                    latencies = sorted(row[0] for row in rows)
                    results.append({'accounts': count, 'round': repeat+1,
                        'p50_ms': round(statistics.median(latencies), 2),
                        'p95_ms': round(latencies[max(0, int(.95*len(latencies)+.999)-1)], 2),
                        'sources': dict(Counter(row[1] for row in rows)),
                        'pool_wait_ms': after.get('requests_wait_ms', 0)-before.get('requests_wait_ms', 0),
                        'pool_errors': after.get('requests_errors', 0)-before.get('requests_errors', 0)})
        finally:
            database.close_database()
            database.DATABASE_URL = original
            admin.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(name)))
    return {'synthetic_llm_delay_ms': delay*1000, 'pool_max': 10,
        'pool_warmed_before_measurement': True, 'legacy_borrowing': legacy_borrowing,
        'pool_timeout_seconds': .35, 'synchronized_outer_connections': True,
        'measurements': results, 'cleanup_ok': True}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--legacy-borrowing', action='store_true', help='Control: reproduce the previous nested lookup borrowing.')
    args = parser.parse_args()
    value = json.dumps(run(legacy_borrowing=args.legacy_borrowing), ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(value+'\n', encoding='utf-8')
    print(value)
