"""Index validated, local text PDFs. Run: python -m ingestion.run"""
import hashlib
import json
import re
from datetime import date
from pathlib import Path
import pdfplumber
from app.core import embeddings

ROOT = Path('data').resolve()

def split_page(text, max_chars=1100):
    # Preserve page boundaries; split long paragraphs without silently dropping text.
    chunks = []
    for paragraph in re.split(r'\n\s*\n', text.strip()):
        paragraph = re.sub(r'\s+', ' ', paragraph).strip()
        while len(paragraph) > max_chars:
            cut = paragraph.rfind(' ', 0, max_chars)
            cut = cut if cut > 0 else max_chars
            chunks.append(paragraph[:cut]); paragraph = paragraph[cut:].strip()
        if paragraph: chunks.append(paragraph)
    return chunks

def validate(doc):
    for key in ('id','title','source_url','academic_year','effective_from','effective_to','filename'):
        if not isinstance(doc.get(key), str) or not doc[key].strip(): raise ValueError(f'Missing {key}')
    if not re.fullmatch(r'[a-zA-Z0-9_-]+', doc['id']): raise ValueError('Invalid document ID')
    if not re.fullmatch(r'\d{4}-\d{4}', doc['academic_year']): raise ValueError('Invalid academic year')
    if date.fromisoformat(doc['effective_from']) > date.fromisoformat(doc['effective_to']): raise ValueError('Invalid date range')
    path = (ROOT / doc['filename']).resolve()
    if path.parent != ROOT or path.suffix.lower() != '.pdf' or not path.is_file(): raise ValueError('Invalid PDF path')
    if not (doc['source_url'].startswith('https://') or doc['source_url'].startswith('/pdfs/')): raise ValueError('Invalid source URL')
    return path

def main():
    from app import db
    docs = json.loads((ROOT/'documents.json').read_text())
    if len({d['id'] for d in docs}) != len(docs): raise ValueError('Duplicate document IDs')
    db.init()
    for doc in docs:
        path = validate(doc)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        passages = []
        with pdfplumber.open(path) as pdf:
            for page_no, page in enumerate(pdf.pages, 1):
                text = page.extract_text() or ''
                lines = text.splitlines()
                heading = lines[0][:200] if lines else 'Untitled'
                for i, chunk in enumerate(split_page(text)):
                    passages.append((f"{doc['id']}-p{page_no}-{i}", page_no, heading, chunk))
        if not passages: raise ValueError(f"No extractable text in {doc['id']}")
        vectors = embeddings([x[3] for x in passages])
        with db.connect() as c:
            c.execute('''INSERT INTO documents(id,title,source_url,programme,academic_year,effective_from,effective_to,file_hash,filename)
             VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(id) DO UPDATE SET title=excluded.title,source_url=excluded.source_url,programme=excluded.programme,academic_year=excluded.academic_year,effective_from=excluded.effective_from,effective_to=excluded.effective_to,file_hash=excluded.file_hash,filename=excluded.filename''',
             (doc['id'],doc['title'],doc['source_url'],doc.get('programme'),doc['academic_year'],doc['effective_from'],doc['effective_to'],digest,doc['filename']))
            c.execute('DELETE FROM passages WHERE document_id=%s', (doc['id'],))
            for idx, (pid, page, heading, content) in enumerate(passages):
                vector = '['+','.join(map(str,vectors[idx]))+']' if vectors else None
                c.execute('INSERT INTO passages(id,document_id,page,heading,content,embedding) VALUES (%s,%s,%s,%s,%s,%s::vector)', (pid,doc['id'],page,heading,content,vector))
        print(f"Indexed {doc['id']}: {len(passages)} passages")
if __name__ == '__main__': main()
