import unittest
from app.core import validate_result, pdf_url
from ingestion.run import split_page, validate

class CoreTests(unittest.TestCase):
    def test_citations_must_belong_to_evidence(self):
        with self.assertRaises(ValueError): validate_result({'status':'answered','answer':'yes','citation_ids':['fake']}, [{'id':'real'}])
    def test_answer_requires_citation(self):
        with self.assertRaises(ValueError): validate_result({'status':'answered','answer':'yes','citation_ids':[]}, [])
    def test_conflict_requires_two_sources(self):
        with self.assertRaises(ValueError): validate_result({'status':'conflicting_sources','answer':'conflict','citation_ids':['a']}, [{'id':'a'}])
    def test_supported_result(self):
        self.assertEqual(validate_result({'status':'answered','answer':'10 days','citation_ids':['a']}, [{'id':'a'}])['citation_ids'], ['a'])
    def test_page_link_and_unsafe_path(self):
        self.assertEqual(pdf_url('handbook-2024.pdf',2),'/pdfs/handbook-2024.pdf#page=2')
        with self.assertRaises(ValueError): pdf_url('../private.pdf',2)
    def test_split_retains_all_words(self):
        words='word '*400
        self.assertEqual(' '.join(split_page(words,100)).split(),words.split())
    def test_rejects_path_traversal(self):
        d=dict(id='x',title='X',source_url='/pdfs/x.pdf',academic_year='2024-2025',effective_from='2024-01-01',effective_to='2025-01-01',filename='../x.pdf')
        with self.assertRaises(ValueError): validate(d)
if __name__=='__main__': unittest.main()
