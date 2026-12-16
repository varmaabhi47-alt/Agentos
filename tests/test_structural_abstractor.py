import unittest
from engine.structural_abstractor import abstract_problem

class StructuralAbstractorTests(unittest.TestCase):
    def test_wearable_ecg_extracts_only_explicit_noise_and_dropouts(self):
        result=abstract_problem("Wearable ECG arrhythmia detection","Biomedical Engineering",
          "Motion artifacts and frequent Bluetooth packet dropouts make reliable arrhythmia detection difficult.")
        self.assertTrue(result["is_abstractable"])
        names={x["bottleneck"] for x in result["structural_bottlenecks"]}
        self.assertIn("sparse_noisy_observations",names)
        self.assertIn("missing_or_incomplete_observations",names)
        self.assertIn("ecg",result["stripped_domain_terms"])
        self.assertLessEqual(len(result["semantic_query"]),300)
        self.assertGreaterEqual(len(result["semantic_query"].split()),15)
        self.assertLessEqual(len(result["semantic_query"].split()),35)
        self.assertLessEqual(result["query_constraints"]["boolean_operator_count"],3)
        self.assertRegex(result["boolean_query"],r'"[^"]+?"')

    def test_small_sample_does_not_infer_high_dimensionality(self):
        result=abstract_problem("Antibody viscosity prediction","Biophysics",
          "Viscosity prediction is difficult because measurements are expensive and only a few dozen sequence variants are available.")
        self.assertTrue(result["is_abstractable"])
        names={x["bottleneck"] for x in result["structural_bottlenecks"]}
        self.assertIn("small_sample_regime",names)
        self.assertNotIn("high_dimensional_predictors",names)
        self.assertIn("viscosity",result["stripped_domain_terms"])
        self.assertGreaterEqual(len(result["semantic_query"].split()),15)
        self.assertLessEqual(len(result["semantic_query"].split()),35)
        self.assertIn('"small sample"',result["boolean_query"])

    def test_high_dimensionality_requires_explicit_evidence(self):
        result=abstract_problem("Property prediction","Materials Science",
          "Prediction remains difficult with a small sample and a high-dimensional predictor space.")
        names={x["bottleneck"] for x in result["structural_bottlenecks"]}
        self.assertIn("small_sample_regime",names)
        self.assertIn("high_dimensional_predictors",names)

    def test_no_structural_phrase_is_rejected(self):
        result=abstract_problem("General clinical study","Medicine",
          "The intervention remains difficult to evaluate across several clinical settings.")
        self.assertFalse(result["is_abstractable"])
        self.assertEqual(result["reject_reason"],"no_supported_structural_bottleneck")

    def test_short_sentence_rejected(self):
        self.assertEqual(abstract_problem("x","x","Too short")["reject_reason"],
          "problem_sentence_too_short")

if __name__=="__main__": unittest.main()
