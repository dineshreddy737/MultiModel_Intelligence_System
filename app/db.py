import os
from pathlib import Path
import psycopg
from psycopg.rows import dict_row

def connect():
    return psycopg.connect(os.environ['DATABASE_URL'], row_factory=dict_row, connect_timeout=5)

def init():
    with connect() as c:
        c.execute(Path('app/schema.sql').read_text())

def search(question, year, programme=None, vector=None, limit=5):
    # Programme-agnostic policies apply alongside the selected programme.
    filters = 'd.academic_year = %s AND (d.programme IS NULL OR lower(d.programme) = lower(%s))' if programme else 'd.academic_year = %s'
    args = [year, programme] if programme else [year]
    columns = 'p.id,p.content,p.page,p.heading,d.title,d.programme,d.academic_year,d.filename'
    with connect() as c:
        keyword = c.execute(f'''SELECT {columns}, ts_rank_cd(p.search_vector, websearch_to_tsquery('english', %s)) AS score
          FROM passages p JOIN documents d ON d.id=p.document_id WHERE {filters}
          AND p.search_vector @@ websearch_to_tsquery('english', %s) ORDER BY score DESC LIMIT 30''', [question, *args, question]).fetchall()
        semantic = []
        if vector is not None:
            v = '[' + ','.join(str(float(x)) for x in vector) + ']'
            semantic = c.execute(f'''SELECT {columns} FROM passages p JOIN documents d ON d.id=p.document_id
              WHERE {filters} AND p.embedding IS NOT NULL ORDER BY p.embedding <=> %s::vector LIMIT 30''', [*args, v]).fetchall()
    # Reciprocal rank fusion avoids mixing incomparable score scales.
    scores, rows = {}, {}
    for ranked in (keyword, semantic):
        for rank, row in enumerate(ranked, 1):
            scores[row['id']] = scores.get(row['id'], 0) + 1/(60+rank)
            rows[row['id']] = row
    return [rows[k] for k in sorted(scores, key=scores.get, reverse=True)[:limit]]
