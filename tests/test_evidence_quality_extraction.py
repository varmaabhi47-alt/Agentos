import unittest

from engine.problem_solution import extract_statements
from engine.structural_abstractor import abstract_problem


class EvidenceQualityExtractionTests(unittest.TestCase):
    def test_methods_section_is_used_to_find_solution_statements(self):
        paper = {
            "title": "Graph learning for sensor fusion",
            "url": "https://example.org/method-paper",
            "field": "Computer Science",
            "abstract": "We propose a graph neural network for multimodal sensor fusion.",
            "full_text": (
                "Introduction\nThis work studies sensor fusion across multiple devices.\n"
                "Methods\nWe trained a graph neural network to integrate asynchronous sensor streams and estimate a shared latent representation.\n"
                "Results\nThe model improved the fusion score on the held-out benchmark.\n"
                "References\nA cited graph neural network paper."
            )
        }
        result = extract_statements(paper)
        self.assertTrue(result["dedicated_methods_section_found"])
        self.assertTrue(result["methods"])
        self.assertTrue(any("graph neural network" in s.casefold() for s in result["methods"]))
        self.assertTrue(any(v == "dedicated_methods" for v in result["method_evidence_sources"].values()))

    def test_specific_limitation_and_future_work_are_retained_with_scores(self):
        paper = {
            "title": "Rare event classification",
            "url": "https://example.org/problem-paper",
            "field": "Medicine",
            "abstract": "Rare event detection remains challenging in imbalanced clinical datasets.",
            "full_text": (
                "Introduction\nRare event detection is important in clinical monitoring.\n"
                "Limitations\nThe approach cannot distinguish rare events because the training sample contains very few examples, reducing sensitivity in the minority class.\n"
                "Future Work\nFuture studies should test whether cost-sensitive learning improves sensitivity under severe class imbalance.\n"
                "References\nFuture studies are cited here."
            )
        }
        result = extract_statements(paper)
        self.assertTrue(any("cannot distinguish rare events" in s for s in result["problems"]))
        self.assertTrue(any("future studies should test" in s.casefold() for s in result["problems"]))
        self.assertTrue(all(s in result["problem_evidence_scores"] for s in result["problems"]))
        self.assertTrue(any(v >= 10 for v in result["problem_evidence_scores"].values()))

    def test_structural_abstraction_covers_causal_imbalance_and_scalability_limits(self):
        cases = [
            ("Residual confounding prevents causal identification in observational data.",
             "causal_identification_confounding"),
            ("Severe class imbalance and rare events reduce minority-class detection.",
             "class_imbalance_rare_events"),
            ("The method is computationally expensive and does not scale to large datasets.",
             "computational_scalability_constraint"),
        ]
        for sentence, expected in cases:
            result = abstract_problem("Research limitation", "Test field", sentence)
            self.assertTrue(result["is_abstractable"])
            self.assertIn(expected, {x["bottleneck"] for x in result["structural_bottlenecks"]})


if __name__ == "__main__":
    unittest.main()
