import json
import unittest
from unittest.mock import patch

from engine.sources import fetch_openalex_underlying_methods


class SurveyMethodExpansionTests(unittest.TestCase):
    @patch("engine.sources._get")
    def test_extracts_named_methods_and_returns_primary_studies(self, mocked_get):
        survey = {
            "title": "Interpretable machine learning: a methods-centric overview",
            "url": "https://doi.org/10.1000/survey",
            "abstract": "Methods such as graph neural networks, causal forests and Bayesian optimization are reviewed."
        }
        work = {
            "id": "https://openalex.org/W1",
            "title": "Graph neural networks for scientific discovery",
            "publication_date": "2024-01-01",
            "ids": {"doi": "https://doi.org/10.1000/primary"},
            "abstract_inverted_index": {
                "Graph": [0], "neural": [1], "networks": [2], "are": [3],
                "used": [4], "for": [5], "scientific": [6], "discovery": [7]
            },
            "authorships": [],
            "primary_topic": {},
            "topics": [],
            "open_access": {"is_oa": False},
            "best_oa_location": None,
            "locations": [],
            "cited_by_count": 2
        }
        mocked_get.return_value = json.dumps({"results": [work]}).encode()
        records, diagnostics = fetch_openalex_underlying_methods(survey, max_methods=1, per_method=2)
        self.assertEqual(diagnostics["method_phrases_extracted"], ["graph neural networks"])
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["retrieval_mode"], "named_method_primary_study")
        self.assertEqual(records[0]["survey_source_url"], survey["url"])

    @patch("engine.sources._get")
    def test_does_not_return_another_review_as_primary_evidence(self, mocked_get):
        survey = {"title": "A survey of methods", "url": "survey",
                  "abstract": "Methods such as graph neural networks are discussed."}
        review = {"id": "W2", "title": "A review of graph neural networks",
                  "abstract_inverted_index": {"Graph": [0], "neural": [1], "networks": [2]},
                  "authorships": [], "primary_topic": {}, "topics": [],
                  "open_access": {"is_oa": False}, "locations": []}
        mocked_get.return_value = json.dumps({"results": [review]}).encode()
        records, diagnostics = fetch_openalex_underlying_methods(survey, max_methods=1)
        self.assertEqual(records, [])
        self.assertEqual(diagnostics["primary_method_records_returned"], 0)


if __name__ == "__main__":
    unittest.main()
