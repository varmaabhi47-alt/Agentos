import unittest
from engine.discovery import build_report, concepts, find_connections, rank_papers, sceptic_check
class DiscoveryTests(unittest.TestCase):
 def test_concept_mapping(self):
  self.assertIn("robotics",concepts("Robot manipulation and locomotion"))
  self.assertIn("materials",concepts("New polymer composite materials"))
 def test_score_bounded(self):
  p=rank_papers([{"title":"Battery materials","abstract":"New electrolyte for energy storage","date":"2026-12-15","field":"Chemistry","topics":[]}])[0]
  self.assertGreaterEqual(p["triage_score"],0); self.assertLessEqual(p["triage_score"],100)
  self.assertEqual(p["evidence_status"],"abstract_available")
 def test_connection_is_candidate(self):
  ps=[{"title":"Robot learning","abstract":"Reinforcement learning for robot control","field":"Engineering","source":"OpenAlex","topics":[]},
      {"title":"Policy learning","abstract":"Reinforcement learning methods for control","field":"Computer Science","source":"arXiv","topics":[]}]
  links=find_connections(rank_papers(ps))
  self.assertTrue(links); self.assertEqual(links[0]["connection_type"],"cross_field_candidate")
  self.assertIn("not proof",links[0]["interpretation"])
 def test_sceptic_never_claims_novelty(self):
  x=sceptic_check([{"abstract":""}],[]); self.assertFalse(x["novelty_verified"]); self.assertFalse(x["claims_verified"])
 def test_empty_report(self):
  r=build_report([], [{"source":"arXiv","error":"timeout"}], 7)
  self.assertEqual(r["status"],"no_data"); self.assertEqual(r["paper_count"],0)
if __name__=="__main__": unittest.main()
