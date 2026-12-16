import unittest
from engine.opportunity import rank_candidates, select_full_text_papers, opportunity_stats

class OpportunityTests(unittest.TestCase):
    def test_citation_and_topic_metadata_reduce_distance_score(self):
        papers=[
          {"url":"a","id":"A","referenced_works":["B"],"topics":[{"id":"T1","name":"Robotics"}],"full_text_pdf_url":"https://x/a.pdf"},
          {"url":"b","id":"B","referenced_works":[],"topics":[{"id":"T1","name":"Robotics"}],"full_text_pdf_url":"https://x/b.pdf"}]
        candidate={"problem_url":"a","method_url":"b","problem_field":"Aerospace","method_field":"Computer Science",
          "mapped_bridges":["robotics"],"transfer_paths":[{"bridge_type":"shared_concept"}],"lexical_overlap":0.2}
        ranked=rank_candidates([candidate],papers)
        self.assertGreaterEqual(ranked[0]["transfer_plausibility_score"],0)
        self.assertEqual(ranked[0]["cross_field_distance_score"],50)
        self.assertEqual(ranked[0]["score_components"]["distance_penalty_direct_citation"],35)
        self.assertEqual(ranked[0]["score_components"]["distance_penalty_shared_topics"],15)
        self.assertEqual(ranked[0]["score_type"],"two_axis_heuristic_not_probability")
        self.assertTrue(ranked[0]["citation_context"]["problem_paper_cites_method_paper"])
        self.assertTrue(ranked[0]["citation_context"]["support_is_context_not_proof"])
        self.assertEqual(ranked[0]["novelty_audit"]["status"],"possible_prior_art_or_known_connection")


    def test_absence_of_direct_citation_is_not_labeled_novel(self):
        papers=[{"url":"a","id":"A","referenced_works":[]},
          {"url":"b","id":"B","referenced_works":[]}]
        ranked=rank_candidates([{"problem_url":"a","method_url":"b",
          "problem_paper":"Problem","problem_field":"Energy","method_field":"Computer Science",
          "mapped_bridges":["nuclear energy systems → simulation methods"],
          "lexical_overlap":0.1}],papers)
        self.assertEqual(ranked[0]["novelty_audit"]["status"],
          "no_direct_link_detected_in_bounded_graph")
        self.assertIn("does not establish novelty",ranked[0]["novelty_audit"]["caveat"])

    def test_shared_references_are_exposed_as_context_not_proof(self):
        papers=[
          {"url":"a","id":"A","referenced_works":["R1","R2"]},
          {"url":"b","id":"B","referenced_works":["R1","R2","R3"]}]
        ranked=rank_candidates([{"problem_url":"a","method_url":"b",
          "problem_field":"Energy","method_field":"Computer Science",
          "mapped_bridges":["nuclear energy systems → simulation methods"],
          "lexical_overlap":0.1}],papers)
        self.assertEqual(ranked[0]["citation_context"]["shared_reference_count"],2)
        self.assertEqual(ranked[0]["score_components"]["distance_penalty_shared_references"],10)

    def test_generic_causal_limitation_words_do_not_count_as_task_alignment(self):
        papers=[
          {"url":"a","title":"Problem paper","referenced_works":[]},
          {"url":"b","title":"Method paper","referenced_works":[]}]
        candidate={"problem_url":"a","method_url":"b","problem_paper":"Problem paper",
          "method_paper":"Method paper","problem_field":"Social Science","method_field":"Mathematics",
          "problem_statement":"Causal inference limitations remain challenging in research design.",
          "candidate_method_statement":"Causal inference is used to examine limitations in research design.",
          "mapped_bridges":["causal inference -> causal inference"],
          "transfer_paths":[{"problem_concept":"causal inference","method_concept":"causal inference",
            "bridge_type":"shared_concept"}],"lexical_overlap":0.8}
        ranked=rank_candidates([candidate],papers)
        self.assertFalse(ranked[0]["ai_review_eligible"])
        self.assertEqual(ranked[0]["shared_problem_method_task_terms"],[])

    def test_reported_ai_gate_documents_evidence_and_primary_method_requirements(self):
        report=opportunity_stats([],[],[])
        gate=report["ai_review_gate"]
        self.assertIn("problem evidence score >=4",gate)
        self.assertIn("method evidence score >=4",gate)
        self.assertIn("cannot bypass evidence checks",gate)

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
