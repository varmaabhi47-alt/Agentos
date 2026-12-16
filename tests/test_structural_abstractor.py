import unittest
from engine.structural_abstractor import abstract_problem, select_diverse_structural_abstractions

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


    def test_explicit_missing_labels_and_resolution_are_detected(self):
        labels=abstract_problem("Image classification","Computer Science",
          "The lack of labels and insufficient annotations make reliable classification difficult.")
        resolution=abstract_problem("Environmental mapping","Earth Science",
          "Coarse-resolution observations limit accurate spatial prediction across regions.")
        self.assertIn("missing_or_weak_labels",{x["bottleneck"] for x in labels["structural_bottlenecks"]})
        self.assertIn("coarse_or_limited_resolution",{x["bottleneck"] for x in resolution["structural_bottlenecks"]})

    def test_single_modality_and_black_box_are_explicit_structural_cues(self):
        result=abstract_problem("Multimodal analysis","Computer Science",
          "Existing systems remain limited to single-modality inputs and rely on black-box models.")
        names={x["bottleneck"] for x in result["structural_bottlenecks"]}
        self.assertIn("single_modality_information",names)
        self.assertIn("model_opacity_interpretability",names)

    def test_selection_prefers_bottleneck_diversity_and_is_bounded(self):
        def item(title, sentence, kinds):
            return {"is_abstractable":True,"structural_bottlenecks":[{"bottleneck":x} for x in kinds],
              "source_evidence":{"title":title,"problem_sentence":sentence}}
        candidates=[
          item("A","Repeated noise bottleneck sentence",["sparse_noisy_observations"]),
          item("B","Labels and resolution bottleneck sentence",["missing_or_weak_labels","coarse_or_limited_resolution"]),
          item("C","Another noise bottleneck sentence",["sparse_noisy_observations"]),
          item("D","Single modality bottleneck sentence",["single_modality_information"])]
        chosen=select_diverse_structural_abstractions(candidates,3)
        kinds={x["bottleneck"] for item in chosen for x in item["structural_bottlenecks"]}
        self.assertEqual(len(chosen),3)
        self.assertIn("missing_or_weak_labels",kinds)
        self.assertIn("single_modality_information",kinds)

    def test_common_research_limitations_are_abstracted_explicitly(self):
        sentence=("The study is limited by its cross-sectional design, reliance on "
          "self-reported measures and focus on a single regional context.")
        result=abstract_problem("Student anxiety survey","Education",sentence)
        names={x["bottleneck"] for x in result["structural_bottlenecks"]}
        self.assertIn("cross_sectional_design_constraint",names)
        self.assertIn("self_report_measurement_bias",names)
        self.assertIn("limited_external_validity",names)
        self.assertIn("transportability analysis",result["semantic_query"])
        self.assertIn('"measurement invariance"',result["boolean_query"])

    def test_short_sentence_rejected(self):
        self.assertEqual(abstract_problem("x","x","Too short")["reject_reason"],
          "problem_sentence_too_short")

if __name__=="__main__": unittest.main()
