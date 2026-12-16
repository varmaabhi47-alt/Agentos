"""Small labelled regression benchmark for cross-paper candidate selection.

These are controlled, human-labelled test pairs, not a representative estimate
of real-world precision or recall. Positives encode an explicit problem-to-method
transfer; negatives encode tempting but unsupported pairings.
"""
import unittest

from engine.problem_solution import find_problem_solution_candidates
from engine.opportunity import rank_candidates


BENCHMARK = [
    ("robotics_to_reinforcement_learning", True, [
        {"title":"Robot manipulation problem","url":"https://benchmark.invalid/robot-problem","field":"Robotics",
         "abstract":"Applying reinforcement learning to robot manipulation remains challenging in cluttered environments."},
        {"title":"Reinforcement learning method","url":"https://benchmark.invalid/robot-method","field":"Computer Science",
         "abstract":"We propose a reinforcement learning framework for robot manipulation in cluttered environments."},
    ]),
    ("remote_sensing_to_graph_learning", True, [
        {"title":"Remote sensing problem","url":"https://benchmark.invalid/remote-problem","field":"Earth Science",
         "abstract":"Accurate remote sensing classification remains challenging in cloudy coastal regions."},
        {"title":"Graph learning method","url":"https://benchmark.invalid/graph-method","field":"Computer Science",
         "abstract":"We propose a graph neural network for spatial feature learning and classification."},
    ]),
    ("nuclear_waste_to_simulation", True, [
        {"title":"Nuclear energy problem","url":"https://benchmark.invalid/nuclear-problem","field":"Energy",
         "abstract":"Nuclear energy systems face challenges in radioactive waste management and reactor safety."},
        {"title":"Simulation method","url":"https://benchmark.invalid/simulation-method","field":"Computer Science",
         "abstract":"A Monte Carlo simulation was conducted to estimate uncertainty across operating conditions."},
    ]),
    ("hemovigilance_to_questionnaire_methods", True, [
        {"title":"Hemovigilance education problem","url":"https://benchmark.invalid/hemo-problem","field":"Medicine",
         "abstract":"Hemovigilance training for nursing students remains limited, creating a patient-safety knowledge gap."},
        {"title":"Questionnaire evaluation method","url":"https://benchmark.invalid/questionnaire-method","field":"Education",
         "abstract":"We used a structured questionnaire to measure knowledge before and after an educational intervention."},
    ]),
    ("unrelated_topic_next_to_generic_health_gap", False, [
        {"title":"Generic health knowledge gap","url":"https://benchmark.invalid/generic-health-gap","field":"Medicine",
         "abstract":"The paper mentions transfusion safety in its background. However, a broader knowledge gap remains difficult to address."},
        {"title":"Questionnaire evaluation method","url":"https://benchmark.invalid/questionnaire-method-2","field":"Education",
         "abstract":"We used a structured questionnaire to measure knowledge before and after an educational intervention."},
    ]),
    ("null_statistical_result_is_not_problem", False, [
        {"title":"Null correlation result","url":"https://benchmark.invalid/null-result","field":"Medicine",
         "abstract":"The lack of significant correlation between baseline and final scores remains a reported result."},
        {"title":"Unrelated statistics method","url":"https://benchmark.invalid/null-method","field":"Business",
         "abstract":"We used structural equation modeling to examine employee engagement and organizational performance."},
    ]),
    ("generic_gap_unrelated_topic", False, [
        {"title":"Generic knowledge gap","url":"https://benchmark.invalid/generic-gap","field":"Health",
         "abstract":"This study discusses remote sensing classification. However, the knowledge gap remains difficult to address."},
        {"title":"Graph learning method","url":"https://benchmark.invalid/unrelated-graph","field":"Computer Science",
         "abstract":"We propose a graph neural network for spatial feature learning and classification."},
    ]),
    ("method_family_only_in_neighbouring_context", False, [
        {"title":"Remote sensing problem","url":"https://benchmark.invalid/remote-generic","field":"Earth Science",
         "abstract":"Remote sensing classification remains challenging in cloudy regions."},
        {"title":"Generic framework","url":"https://benchmark.invalid/generic-framework","field":"Computer Science",
         "abstract":"This paper discusses graph neural networks. We propose a generic framework for future study."},
    ]),
    ("same_field_pair", False, [
        {"title":"Remote sensing problem same field","url":"https://benchmark.invalid/same-a","field":"Earth Science",
         "abstract":"Accurate remote sensing classification remains challenging in cloudy regions."},
        {"title":"Graph method same field","url":"https://benchmark.invalid/same-b","field":"Earth Science",
         "abstract":"We propose a graph neural network for spatial feature learning and classification."},
    ]),
    ("subject_material_not_method", False, [
        {"title":"Nuclear energy problem","url":"https://benchmark.invalid/nuclear-material","field":"Energy",
         "abstract":"Nuclear energy systems face challenges in radioactive waste management and reactor safety."},
        {"title":"Archaeological material","url":"https://benchmark.invalid/material","field":"Arts and Humanities",
         "abstract":"The study examines archaeological materials and ceramic traditions."},
    ]),
]


class CandidateSelectionBenchmarkTests(unittest.TestCase):
    def test_labelled_pair_precision_and_recall(self):
        tp = fp = fn = tn = 0
        for name, expected_positive, papers in BENCHMARK:
            predicted_positive = bool(find_problem_solution_candidates(papers))
            if expected_positive and predicted_positive:
                tp += 1
            elif expected_positive and not predicted_positive:
                fn += 1
                self.fail(f"Missed labelled useful transfer: {name}")
            elif not expected_positive and predicted_positive:
                fp += 1
                self.fail(f"Accepted labelled false connection: {name}")
            else:
                tn += 1
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        self.assertEqual((tp, fp, fn, tn), (4, 0, 0, 6))
        self.assertEqual(precision, 1.0)
        self.assertEqual(recall, 1.0)

    def test_broad_shared_machine_learning_label_is_not_ai_review_eligible(self):
        papers = [
            {"title":"Monoclonal antibody viscosity prediction","url":"problem","field":"Life Sciences",
             "abstract":"Deep learning models for predicting monoclonal antibody viscosity remain challenging when molecular interaction data are scarce."},
            {"title":"Spatial voice conversion","url":"method","field":"Computer Science",
             "abstract":"We propose a deep learning model for spatial voice conversion using graph neural networks."},
        ]
        candidates = find_problem_solution_candidates(papers)
        self.assertTrue(candidates, "A broad shared concept may remain visible for audit")
        ranked = rank_candidates(candidates, papers)
        self.assertFalse(ranked[0]["ai_review_eligible"])
        self.assertEqual(ranked[0]["transfer_evidence_tier"], "direct_shared_concept_only")
        self.assertEqual(ranked[0]["lexical_overlap"], 0.0)
        self.assertIn("insufficient task-specific overlap", ranked[0]["ai_review_eligibility_reason"])

    def test_broad_curated_bridge_is_not_ai_review_eligible(self):
        papers = [
            {"title":"Hemovigilance education problem","url":"problem","field":"Medicine",
             "abstract":"Transfusion reaction reporting remains difficult because reporting channels are poorly understood."},
            {"title":"Generic questionnaire method","url":"method","field":"Education",
             "abstract":"A structured questionnaire was used to measure employee satisfaction and workplace engagement."},
        ]
        candidates = find_problem_solution_candidates(papers)
        self.assertTrue(candidates, "The broad bridge may remain visible as a low-priority lead")
        ranked = rank_candidates(candidates, papers)
        self.assertFalse(ranked[0]["ai_review_eligible"])
        self.assertEqual(ranked[0]["transfer_evidence_tier"], "curated_bridge_only")
        self.assertIn("insufficient task-specific overlap", ranked[0]["ai_review_eligibility_reason"])

    def test_specific_population_and_task_title_alignment_ranks_first(self):
        papers = [
            {"title":"Effect of a Brief Educational Intervention on Hemovigilance Knowledge among Nursing and Allied Health Students in India",
             "url":"problem","field":"Medicine"},
            {"title":"Hemovigilance Reporting Training for Nursing Students",
             "url":"aligned","field":"Pharmacology"},
            {"title":"Audit Duties and Stakeholder Expectations: Evidence on the Audit Expectation Gap in India",
             "url":"generic","field":"Business"},
        ]
        base = {"problem_url":"problem","problem_paper":papers[0]["title"],
                "problem_field":"Medicine","method_field":"Other",
                "mapped_bridges":["hemovigilance → survey methods"],
                "lexical_overlap":0}
        candidates = [
            {**base,"method_url":"generic","method_paper":papers[2]["title"]},
            {**base,"method_url":"aligned","method_paper":papers[1]["title"]},
        ]
        ranked = rank_candidates(candidates,papers)
        self.assertEqual(ranked[0]["method_url"],"aligned")
        self.assertGreater(ranked[0]["score_components"]["specific_problem_method_title_alignment"],
                           ranked[1]["score_components"]["specific_problem_method_title_alignment"])


    def test_systematic_review_is_not_statistical_modelling_evidence(self):
        from engine.discovery import concepts
        self.assertNotIn("statistical modelling", concepts(
            "This systematic review identifies future research challenges."
        ))

    def test_generic_title_word_mechanisms_does_not_unlock_ai_review(self):
        papers = [
            {"title":"Mechanisms for Detecting and Resolving Interactions in Computer-Interpretable Guidelines",
             "url":"problem","field":"Life Sciences"},
            {"title":"Intellectual Capital and New Product Performance: Entrepreneurial and Learning Mechanisms",
             "url":"method","field":"Business"},
        ]
        candidate = {
            "problem_url":"problem","method_url":"method",
            "problem_paper":papers[0]["title"],"method_paper":papers[1]["title"],
            "problem_field":"Life Sciences","method_field":"Business",
            "problem_statement":"This review identifies challenges in clinical guideline interaction detection.",
            "candidate_method_statement":"Partial least squares structural equation modeling is used to study organizational capability.",
            "mapped_bridges":["statistical modelling → statistical modelling"],
            "transfer_paths":[{"bridge_type":"shared_concept"}],
            "lexical_overlap":0,
        }
        ranked = rank_candidates([candidate],papers)
        self.assertFalse(ranked[0]["ai_review_eligible"])
        self.assertNotIn("mechanisms",ranked[0]["shared_title_task_terms"])

if __name__ == "__main__":
    unittest.main()
