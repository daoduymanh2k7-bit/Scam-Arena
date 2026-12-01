"""Verify turn/cache savepoints and cold rules with a one-connection test pool."""
import os
import secrets
from unittest.mock import patch

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app import auth, database
from app.arena import call_service, line_generator, line_library


def run():
    original = database.DATABASE_URL
    name = 'arena_turn_connections_' + secrets.token_hex(5)
    with psycopg.connect(os.environ['DATABASE_URL'], autocommit=True) as admin:
        admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
        try:
            config = conninfo_to_dict(os.environ['DATABASE_URL'])
            config['dbname'] = name
            database.DATABASE_URL = make_conninfo(**config)
            database.initialize_database()
            database.close_database()
            database._pool = ConnectionPool(database.DATABASE_URL, min_size=1, max_size=1,
                timeout=.2, kwargs={'row_factory': dict_row})
            database._pool.wait()
            user = auth.register('connection-check', 'synthetic-only')[0]['user_id']
            with database._pool.connection() as c:
                c.execute("INSERT INTO auth_sessions(token_hash,user_id,expires_at) VALUES ('expired-fixture',%s,now()-interval '1 day'),('active-fixture',%s,now()+interval '1 day')", (user, user))
            auth.login('connection-check', 'synthetic-only')
            with database._pool.connection() as c:
                assert c.execute("SELECT count(*) AS n FROM auth_sessions WHERE token_hash='expired-fixture'").fetchone()['n'] == 0
                assert c.execute("SELECT count(*) AS n FROM auth_sessions WHERE token_hash='active-fixture'").fetchone()['n'] == 1
                c.execute("INSERT INTO auth_sessions(token_hash,user_id,expires_at) VALUES ('startup-expired',%s,now()-interval '1 day')", (user,))
            database.initialize_database()
            with database._pool.connection() as c:
                assert c.execute("SELECT count(*) AS n FROM auth_sessions WHERE token_hash='startup-expired'").fetchone()['n'] == 0
                assert c.execute("SELECT count(*) AS n FROM auth_sessions WHERE token_hash='active-fixture'").fetchone()['n'] == 1
            with patch.dict(os.environ, {'RASA_NLU_URL': '', 'CONVERSATION_SUMMARY_ENABLED': 'false',
                    'SEMANTIC_CACHE_ENABLED': 'false', 'LINE_LLM_ENABLED': 'false'}), \
                 patch.object(line_generator, '_config', return_value=(True, True, 'synthetic', 'v3', 5, 1)), \
                 patch.object(line_generator, '_request_line', return_value='Anh chị muốn tôi giải thích phần nào?'):
                def submit():
                    sid = call_service.start_call('bank', user, 'message').session_id
                    database.clear_intent_rule_cache()
                    reply = call_service.submit_turn(sid, 'Một câu trả lời lạ hoàn toàn.', None, user)
                    with database._pool.connection() as c:
                        saved = c.execute('SELECT turn_no,line_id FROM call_turns WHERE session_id=%s', (sid,)).fetchall()
                    assert len(saved) == 1 and saved[0]['turn_no'] == 1
                    return reply
                assert submit().line_source == 'llm'
                def archive_failure(cursor, **kwargs):
                    cursor.execute('SELECT 1/0')
                with patch.object(line_library, 'store_generated', side_effect=archive_failure):
                    reply = submit()
                    assert reply.line_source == 'llm' and reply.line_id is None
                def lookup_failure(cursor, *args, **kwargs):
                    cursor.execute('SELECT 1/0')
                with patch.object(line_generator, 'memory_context', side_effect=lookup_failure):
                    assert submit().line_source == 'fixed'
                # An outer rollback must also discard the archive/cache write.
                with database._pool.connection() as c:
                    before = c.execute("SELECT count(*) AS n FROM dialogue_lines WHERE source='llm'").fetchone()['n']
                    with c.transaction(force_rollback=True):
                        archived = line_generator._archive_generated(1, 'doubt', False,
                            'Một câu thử rollback riêng.', {}, 'v3', 'rollback', 'rollback', False,
                            'synthetic', connection=c)
                        assert archived is not None
                    assert c.execute("SELECT count(*) AS n FROM dialogue_lines WHERE source='llm'").fetchone()['n'] == before
                assert database._pool.get_stats().get('requests_errors', 0) == 0
            print('PASS: expired login/startup cleanup preserves active sessions; one-connection turns, cold rules, optional failure savepoints and outer rollback')
        finally:
            database.close_database()
            database.DATABASE_URL = original
            admin.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(name)))


if __name__ == '__main__':
    run()
