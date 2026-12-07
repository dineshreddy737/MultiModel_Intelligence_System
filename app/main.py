import logging
import os
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Literal
import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from app import db
from app.core import answer, embeddings, pdf_url

logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s')
app = FastAPI(title='PolicyTrace', description='Version-aware policy evidence assistant')
app.mount('/static', StaticFiles(directory='app/static'), name='static')
app.mount('/pdfs', StaticFiles(directory='data'), name='pdfs')
# Per-process limiter; use a shared gateway for a multi-worker deployment.
requests_by_client = defaultdict(deque)

class Question(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    academic_year: str = Field(pattern=r'^\d{4}-\d{4}$')
    programme: str | None = Field(default=None, max_length=100)
    retrieval: Literal['keyword', 'hybrid'] = 'hybrid'

@app.get('/')
def index():
    return FileResponse('app/static/index.html')

@app.get('/health')
def health():
    try:
        with db.connect() as c: c.execute('SELECT 1')
    except Exception:
        raise HTTPException(503, 'Database unavailable')
    return {'status':'ok'}

@app.get('/documents')
def documents():
    try:
        with db.connect() as c:
            return c.execute('SELECT id,title,source_url,programme,academic_year,effective_from,effective_to,file_hash,filename FROM documents ORDER BY academic_year DESC,title').fetchall()
    except Exception:
        raise HTTPException(503, 'Database unavailable')

@app.post('/ask')
def ask(q: Question, request: Request):
    now = time.monotonic()
    client = request.client.host if request.client else 'unknown'
    bucket = requests_by_client[client]
    while bucket and bucket[0] < now - 60: bucket.popleft()
    if len(bucket) >= 20: raise HTTPException(429, 'Too many requests; try again later')
    bucket.append(now)
    try:
        vectors = embeddings([q.question]) if q.retrieval == 'hybrid' else None
        evidence = db.search(q.question, q.academic_year, q.programme.strip() if q.programme else None, vectors[0] if vectors else None)
        # No programme selected: if programme-specific passages exist, ask first.
        programmes = {p['programme'] for p in evidence if p['programme']}
        if not q.programme and programmes:
            result = {'status':'needs_clarification','answer':'Which programme are you enrolled in?', 'citation_ids':[]}
        else:
            result = answer(q.question, evidence)
        result['evidence'] = [{**{k:p[k] for k in ('id','content','page','heading','title','academic_year','programme')}, 'url':pdf_url(p['filename'], p['page'])} for p in evidence]
        return result
    except (httpx.HTTPError, ValueError, KeyError):
        logging.warning('Request failed due to service or configuration error')
        raise HTTPException(503, 'Search or answer service unavailable')
    except Exception:
        logging.warning('Request failed due to database or application error')
        raise HTTPException(503, 'Search or answer service unavailable')
