"""Preview or transactionally publish the reviewed bundle; never alter historical graphs."""
import argparse
import json
import os
from pathlib import Path
import psycopg
from psycopg.rows import dict_row
from app.arena.practice_catalog import documents, opening_variants
from app.arena.scenario_versions import publish_document, validated_document

BUNDLE='scenario-bundle-v7-character-openings'

def run():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[2]/'data/scenarios'
    reviewed=[json.loads(p.read_text(encoding='utf-8')) for p in sorted(root.glob('*.json'))]
    reviewed.extend(documents(next(d for d in reviewed if d['id']=='bank')))
    for doc in reviewed:validated_document(doc)
    result=[]
    with psycopg.connect(os.environ['DATABASE_URL'],row_factory=dict_row) as c:
        c.execute("SET LOCAL lock_timeout='5s'")
        c.execute('SELECT pg_advisory_xact_lock(736219041)')
        for doc in reviewed:
            row=c.execute("""SELECT s.active_version_id,EXISTS(SELECT 1 FROM practice_reviews r
                WHERE r.published_version_id=s.active_version_id AND r.status='approved') AS edited
                FROM scenarios s WHERE scenario_name=%s FOR UPDATE""",(doc['id'],)).fetchone()
            before=row['active_version_id'] if row else None
            if row and row['edited']:
                result.append({'scenario':doc['id'],'action':'preserved_admin_edit','before':before});continue
            marker=c.execute('SELECT version_id FROM practice_bundle_versions WHERE scenario_name=%s AND bundle_revision=%s',(doc['id'],BUNDLE)).fetchone()
            if marker:
                result.append({'scenario':doc['id'],'action':'already_installed','before':before});continue
            after=publish_document(c.cursor(),doc,opening_variants(doc)) if args.apply else None
            if args.apply:c.execute('INSERT INTO practice_bundle_versions VALUES(%s,%s,%s)',(doc['id'],BUNDLE,after))
            result.append({'scenario':doc['id'],'action':'published' if args.apply else 'would_publish','before':before,'after':after})
        if not args.apply:c.rollback()
    print(json.dumps(result,ensure_ascii=True))

if __name__=='__main__':run()
