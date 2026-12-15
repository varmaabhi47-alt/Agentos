import unittest
from engine.opportunity import rank_candidates, select_full_text_papers

class OpportunityTests(unittest.TestCase):
    def test_citation_and_topic_metadata_raise_retrieval_score(self):
        papers=[
          {"url":"a","id":"A","referenced_works":["B"],"topics":[{"id":"T1","name":"Robotics"}],"full_text_pdf_url":"https://x/a.pdf"},
          {"url":"b","id":"B","referenced_works":[],"topics":[{"id":"T1","name":"Robotics"}],"full_text_pdf_url":"https://x/b.pdf"}]
        candidate={"problem_url":"a","method_url":"b","problem_field":"Aerospace","method_field":"Computer Science",
          "mapped_bridges":["robotics"],"lexical_overlap":0.2}
        ranked=rank_candidates([candidate],papers)
        self.assertGreaterEqual(ranked[0]["opportunity_score"],70)
        self.assertEqual(ranked[0]["score_components"]["citation_neighbour_support"],12)
        self.assertEqual(ranked[0]["score_type"],"heuristic_retrieval_score_not_probability")

    def test_pdf_selection_is_bounded_and_deduplicated(self):
        papers=[{"url":x,"full_text_pdf_url":"https://x/"+x+".pdf"} for x in "abcdef"]
        candidates=[{"problem_url":"a","method_url":"b"},{"problem_url":"b","method_url":"c"},
          {"problem_url":"d","method_url":"e"}]
        selected=select_full_text_papers(candidates,papers,max_documents=3)
        self.assertEqual([p["url"] for p in selected],["a","b","c"])

    def test_no_pdf_links_means_no_download_selection(self):
        self.assertEqual(select_full_text_papers([{"problem_url":"a","method_url":"b"}],
          [{"url":"a"},{"url":"b"}],5),[])

if __name__=="__main__": unittest.main()
