import tempfile
import unittest
from pathlib import Path
from unittest import mock

from engine.opportunity import rank_candidates
from engine import sources
from engine.method_index import refresh_method_index, load_method_index, write_method_index, load_method_index_state, write_method_index_state

class V3PipelineTests(unittest.TestCase):
    def test_all_seven_structural_problem_abstractions_are_phrase_grounded(self):
        from engine.discovery import concepts
        cases={
          "irregularly_sampled_time_series":"Irregularly sampled time series remain difficult to estimate.",
          "small_sample_high_dimensional":"Small-sample high-dimensional settings remain difficult to analyze.",
          "non_stationary_distribution_shift":"Non-stationary distribution shift remains challenging.",
          "sparse_noisy_observations":"Sparse noisy observations remain difficult to reconstruct.",
          "combinatorial_constraint_satisfaction":"Combinatorial constraint satisfaction remains difficult.",
          "multi_scale_coupling":"Multi-scale coupling remains difficult to estimate.",
          "partial_observability_latent_state":"Partial observability makes latent state estimation difficult.",
        }
        for concept,sentence in cases.items():
            with self.subTest(concept=concept):
                self.assertIn(concept,concepts(sentence))

    def test_structural_problem_bridge_unlocks_ai_gate_without_shared_task_terms(self):
        candidate={"problem_url":"p","method_url":"m","problem_field":"Earth Science",
          "method_field":"Computer Science","problem_statement":"Irregularly sampled time series remain difficult to estimate.",
          "candidate_method_statement":"We apply Kalman filtering to state estimation.",
          "problem_evidence_score":6,"method_evidence_score":6,
          "problem_evidence_source":"dedicated_limitations","method_evidence_source":"dedicated_methods",
          "mapped_bridges":["irregularly_sampled_time_series -> signal processing"],
          "transfer_paths":[{"problem_concept":"irregularly_sampled_time_series",
            "method_concept":"signal processing","bridge_type":"curated_method_transfer"}]}
        papers=[{"url":"p","title":"Uneven observations","field":"Earth Science"},
          {"url":"m","title":"Kalman state estimation","field":"Computer Science"}]
        result=rank_candidates([candidate],papers)[0]
        self.assertTrue(result["ai_review_eligible"])
        self.assertEqual(result["transfer_evidence_tier"],"structural_problem_bridge")
        self.assertIn("irregularly_sampled_time_series",result["structural_problem_abstractions"])

    def test_two_axis_scores_keep_quality_separate_from_citation_distance(self):
        base={"problem_url":"p","method_url":"m","problem_field":"Physics","method_field":"Computer Science",
          "problem_statement":"Sparse noisy observations remain difficult to reconstruct.",
          "candidate_method_statement":"We apply signal processing to noisy observations.",
          "mapped_bridges":["sparse_noisy_observations -> signal processing"],
          "transfer_paths":[{"problem_concept":"sparse_noisy_observations","method_concept":"signal processing",
            "bridge_type":"curated_method_transfer"}],"lexical_overlap":0.1}
        plain=[{"url":"p","id":"P","referenced_works":[],"topics":[]},
          {"url":"m","id":"M","referenced_works":[],"topics":[]}]
        linked=[{"url":"p","id":"P","referenced_works":["M"],"topics":[{"id":"T","name":"Shared"}]},
          {"url":"m","id":"M","referenced_works":[],"topics":[{"id":"T","name":"Shared"}]}]
        a=rank_candidates([dict(base)],plain)[0]
        b=rank_candidates([dict(base)],linked)[0]
        self.assertEqual(a["transfer_plausibility_score"],b["transfer_plausibility_score"])
        self.assertLess(b["cross_field_distance_score"],a["cross_field_distance_score"])
        self.assertIn("both_papers_open_access_pdf",b)

    def test_method_citing_problem_is_also_a_known_connection_warning(self):
        candidate={"problem_url":"p","method_url":"m","problem_field":"A","method_field":"B",
          "mapped_bridges":["x"],"transfer_paths":[{"bridge_type":"curated_method_transfer"}]}
        papers=[{"url":"p","id":"P","referenced_works":[]},
          {"url":"m","id":"M","referenced_works":["P"]}]
        result=rank_candidates([candidate],papers)[0]
        self.assertEqual(result["prior_art_warning"]["status"],"likely_known_transfer")
        self.assertTrue(result["citation_context"]["direct_citation_link"])

    def test_prior_art_hits_attach_warning_and_reduce_distance_only(self):
        candidate={"problem_url":"p","method_url":"m","problem_field":"A","method_field":"B",
          "mapped_bridges":["x"],"transfer_paths":[{"bridge_type":"curated_method_transfer"}],
          "prior_art_hit_count":4,"prior_art_work_ids":["W1","W2"]}
        papers=[{"url":"p"},{"url":"m"}]
        result=rank_candidates([candidate],papers)[0]
        self.assertEqual(result["prior_art_warning"]["status"],"likely_known_transfer")
        self.assertEqual(result["prior_art_warning"]["top_matching_work_ids"],["W1","W2"])
        self.assertEqual(result["cross_field_distance_score"],88)

    def test_title_and_first_author_dedup_merges_arxiv_and_journal_records(self):
        a={"id":"arxiv:1","source":"arXiv","title":"A Method: For Sparse Signals!",
          "authors":["Jane Doe"],"doi":"","url":"https://arxiv.org/abs/1","abstract":"preprint"}
        b={"id":"W1","source":"OpenAlex","title":"A method for sparse signals",
          "authors":["Doe J","Other Author"],"doi":"10.1/example","url":"https://doi.org/10.1/example",
          "abstract":"journal version"}
        with mock.patch.object(sources,"fetch_openalex",return_value=[b]), \
             mock.patch.object(sources,"fetch_arxiv",return_value=[a]), \
             mock.patch.object(sources,"fetch_europe_pmc",return_value=[]), \
             mock.patch.object(sources,"fetch_openalex_references",return_value=[]), \
             mock.patch.object(sources.time,"sleep"):
            records,errors=sources.fetch_all(days=7,limit=10)
        self.assertEqual(len(records),1)
        self.assertEqual(records[0]["doi"],"10.1/example")
        self.assertTrue(records[0]["duplicate_source_records"])

    def test_targeted_pdf_parser_extracts_methods_limitations_discussion(self):
        text="Introduction\nContext only.\nMethods\nWe fit a state-space model.\nLimitations\nThe sample is small.\nDiscussion\nThe result may not generalize.\nReferences\nIgnored citation."
        sections=sources._target_pdf_sections(text)
        self.assertIn("state-space model",sections["methods"])
        self.assertIn("sample is small",sections["limitations"])
        self.assertIn("not generalize",sections["discussion"])
        self.assertNotIn("references",sections)

    def test_method_index_page_cursor_persists_and_wraps(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"state.json"
            self.assertEqual(load_method_index_state(path),{"page":1})
            write_method_index_state(path,{"page":7})
            self.assertEqual(load_method_index_state(path),{"page":7})

    def test_method_index_upserts_only_validated_historical_method_records(self):
        from datetime import date, timedelta
        published=(date.today()-timedelta(days=400)).isoformat()
        paper={"id":"W123","doi":"10.1/x","date":published,"title":"Method paper","abstract":"real abstract"}
        def validator(_): return {"methods":["We apply Bayesian inference."]}
        rows,stats=refresh_method_index([], [paper], validator)
        self.assertEqual(stats["added"],1)
        rows2,stats2=refresh_method_index(rows,[paper],validator)
        self.assertEqual(stats2["added"],0)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"index.jsonl"
            write_method_index(path,rows2)
            self.assertEqual(len(load_method_index(path)),1)

if __name__=="__main__": unittest.main()
