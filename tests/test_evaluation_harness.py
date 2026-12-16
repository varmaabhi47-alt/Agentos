import unittest
from eval.runner import evaluate_records

class EvaluationHarnessTests(unittest.TestCase):
    def test_metrics_include_precision_recall_tiers_and_field_pairs(self):
        records=[{"id":"p","label":"true_transfer","field_pair":"A -> B","papers":[]},
          {"id":"n","label":"hard_negative","field_pair":"C -> D","papers":[]}]
        result=evaluate_records(records)
        self.assertEqual(result["label_count"],2)
        self.assertIn("precision",result)
        self.assertIn("recall",result)
        self.assertIn("by_evidence_tier",result)
        self.assertIn("by_field_pair",result)
        self.assertIn("pass_through_rate",result)

if __name__=="__main__": unittest.main()
