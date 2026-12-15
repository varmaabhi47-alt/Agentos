import unittest
from engine.problem_solution import extract_statements, find_problem_solution_candidates, build_problem_solution_report

class ProblemSolutionTests(unittest.TestCase):
    def test_extracts_explicit_problem_and_method_sentences(self):
        p = {"abstract": "However, robust navigation in dense smoke remains challenging for small aerial robots. We propose a thermal-inertial fusion framework for robust navigation in smoke.", "field":"Engineering"}
        got = extract_statements(p)
        self.assertEqual(len(got["problems"]), 1)
        self.assertEqual(len(got["methods"]), 1)

    def test_cross_field_problem_method_pair_is_hypothesis(self):
        papers = [
            {"title":"Aerial navigation challenge","url":"https://example.org/a","field":"Aerospace",
             "abstract":"However, robust navigation in dense smoke remains challenging for small aerial robots."},
            {"title":"Thermal inertial fusion","url":"https://example.org/b","field":"Computer Science",
             "abstract":"We propose a thermal-inertial fusion framework for robust navigation in smoke."},
        ]
        results = find_problem_solution_candidates(papers)
        self.assertTrue(results)
        self.assertEqual(results[0]["evidence_scope"], "abstract")
        self.assertIn("hypothesis", results[0]["interpretation"].lower())
        self.assertTrue(results[0]["validation_needed"])

    def test_same_field_not_cross_field(self):
        papers = [
            {"field":"Engineering","abstract":"However, robust navigation in dense smoke remains challenging for robots."},
            {"field":"Engineering","abstract":"We propose a robust navigation method for robots in smoke."},
        ]
        self.assertEqual(find_problem_solution_candidates(papers), [])

    def test_full_text_preferred_when_available(self):\n        p={"abstract":"Short abstract.","full_text":"The limitation of current methods remains challenging in difficult operating conditions. We propose a new framework to address this challenge."}\n        got=extract_statements(p)\n        self.assertEqual(got["evidence_scope"], "open_access_full_text")\n        self.assertTrue(got["problems"])\n\n    def test_report_labels_abstract_limit(self):
        report = build_problem_solution_report([], [], 7)
        self.assertEqual(report["candidate_count"], 0)
        self.assertIn("abstracts only", " ".join(report["limitations"]))

if __name__ == "__main__":
    unittest.main()
