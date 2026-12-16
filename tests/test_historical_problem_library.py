import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from engine.historical_problem_library import (
    curate_problem_paper, fetch_historical_problem_slice, load_state,
    next_historical_slice, refresh_problem_library, write_state,
)


class HistoricalProblemLibraryTests(unittest.TestCase):
    def test_specific_structural_limitation_is_curated_with_provenance(self):
        paper = {
            "id": "https://openalex.org/W123",
            "doi": "https://doi.org/10.1234/problem",
            "url": "https://doi.org/10.1234/problem",
            "title": "Rare event detection in clinical datasets",
            "date": "2008-05-01",
            "field": "Medicine",
            "source": "OpenAlex historical problem library",
            "cited_by_count": 42,
            "abstract": (
                "The model cannot distinguish rare events because the training "
                "dataset contains very few positive examples, reducing sensitivity "
                "for the minority class."
            ),
        }
        curated = curate_problem_paper(paper)
        self.assertIsNotNone(curated)
        self.assertTrue(curated["curated_problem_statements"])
        evidence = curated["curated_problem_statements"][0]
        self.assertTrue(evidence["evidence_source"])
        self.assertTrue(evidence["structural_bottlenecks"])
        self.assertEqual(curated["problem_library_key"], paper["doi"])

    def test_generic_future_work_boilerplate_is_not_curated(self):
        paper = {
            "id": "W124", "url": "https://example.org/generic",
            "title": "A general overview", "date": "1998-01-01",
            "field": "Other",
            "abstract": "Future research is needed to explore this topic in more detail.",
        }
        self.assertIsNone(curate_problem_paper(paper))

    def test_library_deduplicates_and_keeps_only_curated_records(self):
        paper = {
            "id": "W125", "doi": "10.1234/duplicate",
            "url": "https://doi.org/10.1234/duplicate",
            "title": "Rare event detection",
            "date": "2011-01-01", "field": "Computer Science",
            "abstract": (
                "The model cannot detect rare events because positive examples "
                "are extremely scarce in the training data."
            ),
        }
        rows, stats = refresh_problem_library([], [paper, paper, {
            "id": "W126", "title": "Generic", "abstract": "More research is needed."
        }])
        self.assertEqual(len(rows), 1)
        self.assertEqual(stats["added"], 1)
        self.assertEqual(stats["rejected_without_strong_evidence"], 1)

    @patch("engine.historical_problem_library._get")
    def test_historical_query_is_bounded_to_requested_year_slice(self, mocked_get):
        mocked_get.return_value = json.dumps({"results": []}).encode()
        self.assertEqual(fetch_historical_problem_slice(1990, 1999, "limitations"), [])
        requested_url = mocked_get.call_args.args[0]
        self.assertIn("from_publication_date%3A1990-01-01", requested_url)
        self.assertIn("to_publication_date%3A1999-12-31", requested_url)

    def test_rotating_cursor_walks_back_in_time_without_touching_method_index(self):
        state = {"next_start_year": 2026, "next_end_year": 2026, "search_slot": 0}
        start, end, term, next_state = next_historical_slice(state)
        self.assertEqual((start, end), (2026, 2026))
        self.assertEqual(term, "limitations")
        self.assertEqual(next_state["search_slot"], 1)
        start2, end2, term2, next_state2 = next_historical_slice(next_state)
        self.assertEqual((start2, end2), (2026, 2026))
        self.assertEqual(term2, '"future work"')
        self.assertEqual(next_state2["next_start_year"], 2016)
        self.assertEqual(next_state2["next_end_year"], 2025)

    def test_state_round_trip(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "problem_state.json"
            state = {"next_start_year": 2000, "next_end_year": 2009, "search_slot": 1}
            write_state(path, state)
            self.assertEqual(load_state(path), {**state, "exhausted": False})


    def test_matching_pool_is_capped_and_bottleneck_diverse(self):
        from engine.historical_problem_library import select_problem_papers_for_matching
        rows = [
            {"problem_library_key": "a", "problem_library_score": 5,
             "cited_by_count": 100, "curated_problem_statements": [
                 {"structural_bottlenecks": [{"bottleneck": "rare_events"}]}]},
            {"problem_library_key": "b", "problem_library_score": 5,
             "cited_by_count": 90, "curated_problem_statements": [
                 {"structural_bottlenecks": [{"bottleneck": "rare_events"}]}]},
            {"problem_library_key": "c", "problem_library_score": 4,
             "cited_by_count": 20, "curated_problem_statements": [
                 {"structural_bottlenecks": [{"bottleneck": "missing_data"}]}]},
        ]
        selected = select_problem_papers_for_matching(rows, max_papers=2)
        self.assertEqual(len(selected), 2)
        self.assertEqual({row["problem_library_key"] for row in selected}, {"a", "c"})


if __name__ == "__main__":
    unittest.main()
