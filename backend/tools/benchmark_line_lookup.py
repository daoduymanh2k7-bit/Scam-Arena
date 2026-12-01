"""Compare cache query plans in a disposable DB containing synthetic replies."""
import argparse
import json
import os
from pathlib import Path
import secrets
import statistics
import time

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from app import database
from app.arena.line_generator import _CACHE_COLUMNS

INDEX = """CREATE INDEX dialogue_lines_context_lookup_idx
    ON dialogue_lines(node_id,intent,is_reprompt,prompt_version,cache_context_hash)
    WHERE source='llm' AND enabled AND review_status IN ('legacy','approved')"""
QUERY = f"""SELECT {_CACHE_COLUMNS} FROM dialogue_lines WHERE node_id=%s AND intent=%s
    AND is_reprompt=%s AND prompt_version=%s AND source='llm'
    AND review_status IN ('legacy','approved') AND enabled AND cache_context_hash=%s
    ORDER BY preference_score DESC,use_count,line_id LIMIT 128"""


def run():
    original = database.DATABASE_URL
    name = 'arena_lookup_' + secrets.token_hex(5)
    with psycopg.connect(os.environ['DATABASE_URL'], autocommit=True) as admin:
        admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
        try:
            config = conninfo_to_dict(os.environ['DATABASE_URL']); config['dbname'] = name
            database.DATABASE_URL = make_conninfo(**config)
            database.initialize_database()
            with database._pool.connection() as c:
                # Allow rerunning after the index becomes part of startup migration.
                c.execute('DROP INDEX IF EXISTS dialogue_lines_context_lookup_idx')
                node = c.execute('SELECT node_id FROM dialogue_nodes WHERE NOT is_terminal LIMIT 1').fetchone()['node_id']
                def insert(start, end):
                    c.execute("""INSERT INTO dialogue_lines(node_id,intent,is_reprompt,line_text,source,
                        prompt_version,player_text_norm,cache_context_hash,review_status)
                        SELECT %s,'refuse',false,'Synthetic reply '||n,'llm','v3','sample '||n,
                               'fixture-'||(n%%500),'approved' FROM generate_series(%s::integer,%s::integer) n""", (node, start, end))
                insert(1, 30000)
                c.execute('ANALYZE dialogue_lines')
                params = (node, 'refuse', False, 'v3', 'fixture-1')
                expected = c.execute(QUERY, params).fetchall()
                def measure():
                    plans = [c.execute('EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) '+QUERY, params).fetchone()['QUERY PLAN'][0] for _ in range(7)]
                    started = time.perf_counter()
                    with c.transaction(force_rollback=True):
                        insert(40001, 41000)
                    return {'median_query_ms': statistics.median(p['Execution Time'] for p in plans),
                        'root_shared_hit_blocks': plans[-1]['Plan'].get('Shared Hit Blocks', 0),
                        'insert_1000_ms': round((time.perf_counter()-started)*1000, 2), 'plan': plans[-1]}
                before = measure()
                c.execute(INDEX)
                after = measure()
                assert c.execute(QUERY, params).fetchall() == expected
                size = c.execute("SELECT pg_relation_size('dialogue_lines_context_lookup_idx') AS n").fetchone()['n']
                result = {'fixture_rows': 30000, 'matched_rows': len(expected), 'required_results_equal': True,
                    'before': before, 'after': after, 'additional_index_bytes': size}
        finally:
            database.close_database(); database.DATABASE_URL = original
            admin.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(name)))
    return {**result, 'cleanup_ok': True}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = run()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k not in {'before', 'after'}}, indent=2))
    for phase in ('before', 'after'):
        print(phase, {k: v for k, v in result[phase].items() if k != 'plan'})
