import unittest
from engine.discovery import ONTOLOGY_VERSION, CONCEPTS, build_report, concepts, find_connections, transfer_bridges

class DiscoveryTests(unittest.TestCase):
    def test_specific_concept_mapping(self):
        found = concepts("We study robotic manipulation using reinforcement learning.")
        self.assertIn("robotics", found)
        self.assertIn("reinforcement learning", found)
        self.assertNotIn("materials engineering", found)

    def test_new_cross_field_method_concepts_and_synonyms(self):
        found = concepts(
            "We use a graph neural network with persistent homology and "
            "differential privacy for remote sensing."
        )
        self.assertIn("graph learning", found)
        self.assertIn("topological data analysis", found)
        self.assertIn("privacy-preserving computation", found)
        self.assertIn("remote sensing", found)
        self.assertIn("graph neural network", found["graph learning"])

    def test_synonym_variants_map_to_same_concept(self):
        first = concepts("We use model predictive control for trajectory optimization.")
        second = concepts("A model predictive control system improves trajectory optimisation.")
        self.assertIn("optimal control", first)
        self.assertIn("optimal control", second)

    def test_analytical_chemistry_and_nonparametric_statistics_methods(self):
        analytical=concepts("GC-MS and UPLC-MS/MS were used to profile plant compounds.")
        statistical=concepts("Mann-Whitney U tests and Wilcoxon signed-rank tests were applied.")
        self.assertIn("analytical chemistry",analytical)
        self.assertIn("statistical modelling",statistical)
        problem=concepts("Phytochemistry of plant bioactive compounds remains underexplored.")
        bridges=transfer_bridges(problem,analytical)
        self.assertTrue(any(x["method_concept"]=="analytical chemistry" for x in bridges))


    def test_directional_transfer_requires_phrases_on_both_sides(self):
        problem = concepts("Remote sensing imagery has persistent classification errors.")
        method = concepts("We propose a graph neural network for spatial feature learning.")
        bridges = transfer_bridges(problem, method)
        self.assertTrue(any(x["bridge_type"] == "curated_method_transfer"
                            and x["problem_concept"] == "remote sensing"
                            and x["method_concept"] == "graph learning" for x in bridges))
        self.assertEqual(transfer_bridges(problem, {}), [])

    def test_observed_domain_gaps_map_to_grounded_transfer_paths(self):
        nuclear_problem = concepts(
            "Nuclear energy systems face radioactive waste management and safety challenges."
        )
        assessment_method = concepts(
            "We apply life cycle assessment and techno-economic analysis."
        )
        paths = transfer_bridges(nuclear_problem, assessment_method)
        self.assertTrue(any(
            x["problem_concept"] == "nuclear energy systems"
            and x["method_concept"] == "sustainability assessment"
            for x in paths
        ))

        service_problem = concepts(
            "Customer satisfaction and service quality remain below expectations."
        )
        decision_method = concepts(
            "We use multi-criteria decision analysis to prioritize service improvements."
        )
        service_paths = transfer_bridges(service_problem, decision_method)
        self.assertTrue(any(
            x["problem_concept"] == "service quality"
            and x["method_concept"] == "decision analysis"
            for x in service_paths
        ))

    def test_generic_words_do_not_create_concepts(self):
        found = concepts("The material, model, control, network, and data were discussed.")
        for concept in ("materials engineering", "control theory", "network science",
                        "machine learning", "graph learning"):
            self.assertNotIn(concept, found)

    def test_phrase_boundaries_avoid_substring_matches(self):
        self.assertNotIn("remote sensing", concepts("The remote sensingly approach is unclear."))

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
        self.assertEqual(links[0]["ontology_version"], ONTOLOGY_VERSION)

    def test_no_abstract_no_connection(self):
        papers = [
            {"title":"Battery research","abstract":"","field":"Chemistry"},
            {"title":"Battery research","abstract":"Battery performance is measured.","field":"Engineering"},
        ]
        self.assertEqual(find_connections(papers), [])

    def test_same_field_is_not_cross_field(self):
        papers = [
            {"abstract":"Reinforcement learning for robotics.","field":"Engineering"},
            {"abstract":"Robotics with reinforcement learning.","field":"Engineering"},
        ]
        self.assertEqual(find_connections(papers), [])

    def test_report_exposes_ontology_version_and_size(self):
        report = build_report([], [{"source":"arXiv","error":"timeout"}], 7)
        self.assertEqual(report["candidate_connection_count"], 0)
        self.assertEqual(report["status"], "no_data")
        self.assertEqual(report["ontology_version"], ONTOLOGY_VERSION)
        self.assertEqual(report["concept_count"], len(CONCEPTS))
        self.assertIn("candidate_connections", report)
        self.assertNotIn("verification", report)

if __name__ == "__main__":
    unittest.main()
