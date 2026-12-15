import unittest
from engine.problem_solution import extract_statements,find_problem_solution_candidates,build_problem_solution_report,candidate_generation_diagnostics
from engine.discovery import ONTOLOGY_VERSION, CONCEPTS

class ProblemSolutionTests(unittest.TestCase):
    def test_extracts_problem_and_method(self):
        p={"abstract":"However, robust navigation in dense smoke remains challenging for small aerial robots. We propose a thermal-inertial fusion framework for robust navigation in smoke.","field":"Engineering"}
        got=extract_statements(p); self.assertEqual(len(got["problems"]),1); self.assertEqual(len(got["methods"]),1)
    def test_cross_field_candidate_is_hypothesis(self):
        papers=[
          {"title":"Aerial navigation challenge","url":"https://example.org/a","field":"Aerospace","abstract":"However, applying reinforcement learning to robot manipulation remains challenging in cluttered environments."},
          {"title":"Thermal inertial fusion","url":"https://example.org/b","field":"Computer Science","abstract":"We propose a reinforcement learning framework for robot manipulation in cluttered environments."}]
        got=find_problem_solution_candidates(papers); self.assertTrue(got); self.assertEqual(got[0]["evidence_scope"],"abstract")

    def test_curated_cross_field_transfer_candidate(self):
        papers=[
          {"title":"Remote sensing limitation","url":"https://example.org/remote","field":"Earth Science",
           "abstract":"However, accurate remote sensing classification remains challenging in cloudy regions."},
          {"title":"Graph learning method","url":"https://example.org/graph","field":"Computer Science",
           "abstract":"We propose a graph neural network for spatial feature learning and classification."}]
        got=find_problem_solution_candidates(papers)
        self.assertTrue(got)
        self.assertTrue(any(x["bridge_type"]=="curated_method_transfer" for x in got[0]["transfer_paths"]))
        self.assertIn("remote sensing → graph learning",got[0]["mapped_bridges"])


    def test_diagnostics_count_cross_field_transfer_opportunities(self):
        papers=[
          {"field":"Earth Science","abstract":"However, accurate remote sensing classification remains challenging in cloudy regions."},
          {"field":"Computer Science","abstract":"We propose a graph neural network for spatial feature learning and classification."}]
        diag=candidate_generation_diagnostics(papers)
        self.assertEqual(diag["problem_statements_checked"],1)
        self.assertEqual(diag["method_statements_checked"],1)
        self.assertEqual(diag["cross_field_pairs_with_phrase_grounded_bridge"],1)

    def test_domain_context_can_ground_generic_problem_cue(self):
        papers=[
          {"title":"Remote sensing limitation","url":"https://example.org/context-remote","field":"Earth Science",
           "abstract":"This study evaluates remote sensing classification for coastal land cover. However, classification accuracy remains challenging in cloudy regions."},
          {"title":"Graph learning method","url":"https://example.org/context-graph","field":"Computer Science",
           "abstract":"We propose a graph neural network for spatial feature learning and classification."}]
        got=find_problem_solution_candidates(papers)
        self.assertTrue(got)
        self.assertIn("remote sensing",got[0]["problem_concepts"])
        self.assertEqual(got[0]["concept_evidence_scope"],"same_paper_abstract_or_extracted_full_text")
        self.assertIn("classification accuracy remains challenging",got[0]["problem_statement"])

    def test_same_field_not_cross_field(self):
        papers=[{"field":"Engineering","abstract":"However, robust navigation in dense smoke remains challenging for robots."},{"field":"Engineering","abstract":"We propose a robust navigation method for robots in smoke."}]
        self.assertEqual(find_problem_solution_candidates(papers),[])
    def test_full_text_preferred(self):
        p={"abstract":"Short abstract.","full_text":"The limitation of current methods remains challenging in difficult operating conditions. We propose a new framework to address this challenge."}
        self.assertEqual(extract_statements(p)["evidence_scope"],"open_access_full_text")
    def test_report_labels_ai_optional(self):
        r=build_problem_solution_report([],[],7); self.assertFalse(r["ai_reasoning"]["enabled"])
        self.assertEqual(r["ontology_version"],ONTOLOGY_VERSION)
        self.assertEqual(r["concept_count"],len(CONCEPTS))

if __name__=="__main__": unittest.main()
