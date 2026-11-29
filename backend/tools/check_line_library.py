"""Verify read-only admin line metadata against a disposable PostgreSQL database."""
import os
import secrets
import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict,make_conninfo
from app import database
from app.arena import call_service


def run():
    admin=psycopg.connect(os.environ['DATABASE_URL'],autocommit=True)
    original=database.DATABASE_URL;name='arena_line_library_'+secrets.token_hex(5);created=False
    try:
        admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)));created=True
        config=conninfo_to_dict(os.environ['DATABASE_URL']);config['dbname']=name
        database.DATABASE_URL=make_conninfo(**config);database.initialize_database()
        with database.get_connection_pool().connection() as c:
            node=c.execute("""SELECT n.node_id,n.node_key,s.scenario_name FROM dialogue_nodes n
              JOIN scenarios s ON n.scenario_version_id=s.active_version_id
              WHERE NOT n.is_terminal AND NOT n.is_start AND s.status='published'
              ORDER BY n.node_id LIMIT 1""").fetchone()
            line=c.execute("""INSERT INTO dialogue_lines(node_id,intent,is_reprompt,line_text,source,model,prompt_version,
                player_text_norm,player_text_sample,cache_context_hash,use_count) VALUES(%s,'verify',false,%s,'llm','fixture-model',%s,%s,%s,%s,3)
                RETURNING line_id""",(node['node_id'],'Anh chị có thể kiểm tra lại giúp tôi.',os.getenv('LINE_PROMPT_VERSION','v3'),
                'private player sample','private player sample','private-context-hash')).fetchone()
        def find():
            scenario=next(s for s in call_service.list_admin_scenario_graphs() if s['key']==node['scenario_name'])
            stage=next(n for n in scenario['nodes'] if n['node_id']==node['node_id'])
            return next(l for l in stage['lines'] if l['line_id']==line['line_id'])
        value=find()
        assert value['cache_candidate'] and value['basic_check_passed'] and value['use_count']==3
        assert value['model']=='fixture-model' and value['created_at']
        assert 'player_text_sample' not in value and 'player_text_norm' not in value and 'cache_context_hash' not in value
        assert 'private player sample' not in str(value) and 'private-context-hash' not in str(value)
        with database.get_connection_pool().connection() as c:
            c.execute('UPDATE dialogue_lines SET enabled=false,preference_score=-1 WHERE line_id=%s',(line['line_id'],))
        changed=find()
        assert not changed['cache_candidate'] and 'disabled' in changed['cache_blockers'] and 'negative_preference' in changed['cache_blockers']
        print('PASS: current-version line metadata, model/use count/time, eligibility updates and no player text or context-hash exposure')
    finally:
        database.close_database();database.DATABASE_URL=original
        if created:admin.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(name)))
        admin.close()


if __name__=='__main__':run()
