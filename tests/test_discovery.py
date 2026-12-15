import unittest
from engine.discovery import build_report, concepts, find_connections

class DiscoveryTests(unittest.TestCase):
    def test_specific_concept_mapping(self):
        found = concepts("We study robotic manipulation using reinforcement learning.")
        self.assertIn("robotics", found)
        self.assertIn("reinforcement learning", found)
        self.assertNotIn("materials engineering", found)

    def test_generic_word_does_not_create_materials_match(self):
        self.assertNotIn("materials engineering", concepts("The material was discussed in the report."))

    def test_cross_field_connection_requires_abstract_evidence(self):
        papers = [
            {"title":"Robotic grasping","abstract":"We apply reinforcement learning to robot manipulation.",
             "field":"Engineering","source":"OpenAlex","url":"https://example.org/a"},
            {"title":"Learning policies","abstract":"A reinforcement learning method for robot manipulation.",
             "field":"Computer Science","source":"arXiv","url":"https://example.org/b"},
        ]
        links = find_connections(papers)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0]["connection_type"], "cross_field_candidate")
        self.assertIn("reinforcement learning", links[0]["shared_concepts"])
        self.assertIn("concept_evidence", links[0])

    def test_no_abstract_no_connection(self):
        papers = [
            {"title":"Battery research","abstract":"","field":"Chemistry"},
            {"title":"Battery research","abstract":"Battery performance is measured.",
             "field":"Engineering"},
        ]
        self.assertEqual(find_connections(papers), [])

    def test_same_field_is_not_cross_field(self):
        papers = [
            {"abstract":"Reinforcement learning for robotics.","field":"Engineering"},
            {"abstract":"Robotics with reinforcement learning.","field":"Engineering"},
        ]
        self.assertEqual(find_connections(papers), [])

    def test_report_is_only_connection_focused(self):
        report = build_report([], [{"source":"arXiv","error":"timeout"}], 7)
        self.assertEqual(report["candidate_connection_count"], 0)
        self.assertEqual(report["status"], "no_data")
        self.assertIn("candidate_connections", report)
        self.assertNotIn("verification", report)

if __name__ == "__main__":
    unittest.main()
