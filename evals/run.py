import json
from app.core import embeddings
from app.db import search

def main():
    cases=json.load(open('evals/questions.json'))
    for mode in ('keyword','hybrid'):
        hits=0
        for case in cases:
            vectors=embeddings([case['question']]) if mode=='hybrid' else None
            if mode=='hybrid' and vectors is None:
                print('hybrid: skipped (OPENAI_API_KEY missing)'); break
            rows=search(case['question'],case['academic_year'],vector=vectors[0] if vectors else None)
            found=any(r['id'].startswith(case['expected_document']+'-p') and r['page']==case['expected_page'] for r in rows)
            hits+=found
            print(f"{mode}: {'HIT' if found else 'MISS'} {case['academic_year']} {case['question']}")
        else: print(f'{mode} recall@5: {hits}/{len(cases)} ({hits/len(cases):.0%})')
if __name__=='__main__': main()
