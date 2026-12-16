import unittest
from unittest.mock import patch
from engine.problem_solution import extract_statements,find_problem_solution_candidates,build_problem_solution_report,candidate_generation_diagnostics,_grounded_problem_concepts
from engine.discovery import ONTOLOGY_VERSION, CONCEPTS, concepts as concepts_for_test

class ProblemSolutionTests(unittest.TestCase):
    def test_extracts_problem_and_method(self):
        p={"abstract":"However, robust navigation in dense smoke remains challenging for small aerial robots. We propose a thermal-inertial fusion framework for robust navigation in smoke.","field":"Engineering"}
        got=extract_statements(p); self.assertEqual(len(got["problems"]),1); self.assertEqual(len(got["methods"]),1)

    def test_generic_however_sentence_is_not_a_problem_statement(self):
        p={"abstract":"The samples were collected on the island, however, several reports are available in the literature."}
        self.assertEqual(extract_statements(p)["problems"],[])

    def test_short_pdf_fragment_is_not_accepted_as_problem_or_method(self):
        p={"abstract":"vidual have not been documented for E. Using thematic analysis in psychology."}
        got=extract_statements(p)
        self.assertEqual(got["problems"],[])
        self.assertEqual(got["methods"],[])
    def test_cross_field_candidate_is_hypothesis(self):
        papers=[
          {"title":"Aerial navigation challenge","url":"https://example.org/a","field":"Aerospace","abstract":"However, applying reinforcement learning to robot manipulation remains challenging in cluttered environments."},
          {"title":"Thermal inertial fusion","url":"https://example.org/b","field":"Computer Science","abstract":"We propose a reinforcement learning framework for robot manipulation in cluttered environments."}]
        got=find_problem_solution_candidates(papers); self.assertTrue(got); self.assertEqual(got[0]["evidence_scope"],"abstract")

    def test_curated_cross_field_transfer_candidate(self):
        papers=[
          {"title":"Remote sensing limitation","url":"https://example.org/remote","field":"Earth Science",
           "abstract":"However, accurate remote sensing classification remains challenging in cloudy regions."},
          {"title":"Graph learning method","url":"https://example.org/graph","field":"Computer Science",
           "abstract":"We propose a graph neural network for spatial feature learning and classification."}]
        got=find_problem_solution_candidates(papers)
        self.assertTrue(got)
        self.assertTrue(any(x["bridge_type"]=="curated_method_transfer" for x in got[0]["transfer_paths"]))
        self.assertIn("remote sensing → graph learning",got[0]["mapped_bridges"])


    def test_explicit_limitations_connect_to_explicit_solution_method_families(self):
        papers=[
          {"title":"Cross-sectional student survey limitations","url":"https://example.org/limitations",
           "field":"Arts and Humanities",
           "abstract":"The study is limited by its cross-sectional design, reliance on self-reported measures and focus on a single regional context, which restrict causal inference and generalizability."},
          {"title":"Transportability and measurement validation methods","url":"https://example.org/solution",
           "field":"Statistics",
           "abstract":"We propose a transportability analysis and measurement invariance framework for validating models across populations and survey instruments."}]
        got=find_problem_solution_candidates(papers)
        self.assertTrue(got)
        paths=got[0]["transfer_paths"]
        self.assertTrue(any(x["problem_concept"]=="cross_sectional_design_constraint" for x in paths))
        self.assertTrue(any(x["problem_concept"]=="self_report_measurement_bias" for x in paths))
        self.assertTrue(any(x["problem_concept"]=="limited_external_validity" for x in paths))
        self.assertTrue(got[0]["ai_review_eligible"])

    def test_diagnostics_count_cross_field_transfer_opportunities(self):
        papers=[
          {"field":"Earth Science","abstract":"However, accurate remote sensing classification remains challenging in cloudy regions."},
          {"field":"Computer Science","abstract":"We propose a graph neural network for spatial feature learning and classification."}]
        diag=candidate_generation_diagnostics(papers)
        self.assertEqual(diag["problem_statements_checked"],1)
        self.assertEqual(diag["method_statements_checked"],1)
        self.assertEqual(diag["cross_field_pairs_with_phrase_grounded_bridge"],1)

    def test_domain_context_can_ground_generic_problem_cue(self):
        papers=[
          {"title":"Remote sensing limitation","url":"https://example.org/context-remote","field":"Earth Science",
           "abstract":"This study evaluates remote sensing classification for coastal land cover. However, classification accuracy remains challenging in cloudy regions."},
          {"title":"Graph learning method","url":"https://example.org/context-graph","field":"Computer Science",
           "abstract":"We propose a graph neural network for spatial feature learning and classification."}]
        got=find_problem_solution_candidates(papers)
        self.assertTrue(got)
        self.assertIn("remote sensing",got[0]["problem_concepts"])
        self.assertEqual(got[0]["concept_evidence_scope"],"same_paper_abstract_or_extracted_full_text")
        self.assertIn("classification accuracy remains challenging",got[0]["problem_statement"])

    def test_only_one_candidate_per_distinct_paper_pair(self):
        papers=[
          {"title":"Remote sensing limitation","url":"https://example.org/remote-pair","field":"Earth Science",
           "abstract":"This study examines remote sensing classification. However, accurate remote sensing classification remains challenging in cloudy regions. A limitation is that remote sensing classification fails under haze."},
          {"title":"Graph learning method","url":"https://example.org/graph-pair","field":"Computer Science",
           "abstract":"We propose a graph neural network for spatial feature learning. We introduce a graph learning algorithm for classification."}]
        got=find_problem_solution_candidates(papers)
        self.assertEqual(len(got),1)
        self.assertEqual(got[0]["problem_url"],"https://example.org/remote-pair")
        self.assertEqual(got[0]["method_url"],"https://example.org/graph-pair")

    def test_anaphoric_problem_can_use_immediately_adjacent_technical_context(self):
        papers=[
          {"title":"Remote sensing limitation","url":"https://example.org/anaphoric-remote","field":"Earth Science",
           "abstract":"Accurate remote sensing classification is required for cloudy coastal regions. However, these limitations remain difficult to overcome."},
          {"title":"Graph learning method","url":"https://example.org/anaphoric-graph","field":"Computer Science",
           "abstract":"We propose a graph neural network for spatial feature learning and classification."}]
        extracted_problem=extract_statements(papers[0])
        extracted_method=extract_statements(papers[1])
        self.assertEqual(extracted_problem["problems"],
                         ["However, these limitations remain difficult to overcome."])
        self.assertEqual(len(extracted_method["methods"]),1)
        grounded=_grounded_problem_concepts(extracted_problem["context_text"],
                                            extracted_problem["problems"][0])
        self.assertIn("remote sensing",grounded)
        got=find_problem_solution_candidates(papers)
        self.assertTrue(got)
        self.assertIn("remote sensing",got[0]["problem_concepts"])

    def test_non_anaphoric_problem_does_not_import_neighbouring_topic(self):
        papers=[
          {"title":"Unrelated topic beside generic cue","url":"https://example.org/non-anaphoric","field":"Earth Science",
           "abstract":"This paper briefly discusses remote sensing classification. However, the limitation remains unclear."},
          {"title":"Graph learning method","url":"https://example.org/non-anaphoric-method","field":"Computer Science",
           "abstract":"We propose a graph neural network for spatial feature learning and classification."}]
        self.assertEqual(find_problem_solution_candidates(papers),[])

    def test_unrelated_abstract_topic_does_not_leak_into_generic_problem_cue(self):
        papers=[
          {"title":"Generic training knowledge gap","url":"https://example.org/training-gap","field":"Health",
           "abstract":"This study evaluates an educational training module for nursing students. Educational interventions have been identified as an effective tool for bridging this knowledge gap. The programme also discusses medicinal plants."},
          {"title":"Graph learning method","url":"https://example.org/gnn-method","field":"Computer Science",
           "abstract":"We propose a graph neural network for spatial feature learning and classification."}]
        self.assertEqual(find_problem_solution_candidates(papers),[])

    def test_method_concept_must_appear_in_method_cue_sentence(self):
        papers=[
          {"title":"Remote sensing limitation","url":"https://example.org/remote-strict","field":"Earth Science",
           "abstract":"This study examines remote sensing classification. However, accurate remote sensing classification remains challenging in cloudy regions."},
          {"title":"Generic framework with unrelated context","url":"https://example.org/generic-method","field":"Computer Science",
           "abstract":"This paper discusses psychometric validation and factor analysis. We propose a generic framework for further study."}]
        self.assertEqual(find_problem_solution_candidates(papers),[])

    def test_subject_material_is_not_mistaken_for_a_method(self):
        papers=[
          {"title":"Nuclear energy limitation","url":"https://example.org/nuclear","field":"Energy",
           "abstract":"Nuclear energy systems face challenges in radioactive waste management and reactor safety."},
          {"title":"Archaeological pottery study","url":"https://example.org/pottery","field":"Arts and Humanities",
           "abstract":"Drawing on archaeological materials, the study identifies early experimental approaches to clay recycling and ceramic traditions."}]
        self.assertEqual(find_problem_solution_candidates(papers),[])

    def test_simulation_method_evidence_is_recognized_and_bridged(self):
        papers=[
          {"title":"Nuclear energy problem","url":"https://example.org/nuclear-sim","field":"Energy",
           "abstract":"Nuclear energy systems face challenges in radioactive waste management and reactor safety."},
          {"title":"Simulation method","url":"https://example.org/simulation","field":"Computer Science",
           "abstract":"A Monte Carlo simulation was conducted to estimate uncertainty across a large set of operating conditions."}]
        extracted=extract_statements(papers[1])
        self.assertEqual(len(extracted["methods"]),1)
        self.assertIn("simulation methods",concepts_for_test(extracted["methods"][0]))
        candidates=find_problem_solution_candidates(papers)
        self.assertTrue(candidates)
        self.assertIn("nuclear energy systems → simulation methods",candidates[0]["mapped_bridges"])

    def test_method_cue_diagnostics_explain_rejected_generic_sentences(self):
        papers=[{"field":"Computer Science","abstract":"We propose a generic framework for future work in several broad application areas."}]
        diag=candidate_generation_diagnostics(papers)
        self.assertGreaterEqual(diag["method_cue_sentences_seen"],1)
        self.assertGreaterEqual(diag["method_cues_rejected_without_mapped_method_family"],1)

    def test_corrupted_pdf_cue_is_rejected(self):
        p={"abstract":"§ñî2 b4 .>66B/4 Metodologia bada psychologicznych and a garbled method statement."}
        self.assertEqual(extract_statements(p)["methods"],[])

    def test_same_field_not_cross_field(self):
        papers=[{"field":"Engineering","abstract":"However, robust navigation in dense smoke remains challenging for robots."},{"field":"Engineering","abstract":"We propose a robust navigation method for robots in smoke."}]
        self.assertEqual(find_problem_solution_candidates(papers),[])
    def test_full_text_preferred(self):
        p={"abstract":"Short abstract.","full_text":"The limitation of current methods remains challenging in difficult operating conditions. We propose a new framework to address this challenge."}
        self.assertEqual(extract_statements(p)["evidence_scope"],"open_access_full_text")

    def test_structured_abstract_limitations_keep_provenance_and_strong_score(self):
        paper={"field":"Business",
          "abstract":"Research limitations/implications Limitations include reliance on self-reported measures and a single-source design, which may introduce common method bias."}
        got=extract_statements(paper)
        statement=got["problems"][0]
        self.assertEqual(got["problem_evidence_sources"][statement],"structured_abstract_limitations")
        self.assertGreaterEqual(got["problem_evidence_scores"][statement],7)

    def test_structural_bridge_alone_cannot_spend_ai_review_budget(self):
        from engine.opportunity import score_candidate
        candidate={"problem_url":"p","method_url":"m","problem_paper":"Cross-sectional survey",
          "method_paper":"Climate causal inference methods","problem_statement":"The study is limited by its cross-sectional design and self-reported measures.",
          "candidate_method_statement":"Causal inference methods may help analyze climate time series.",
          "problem_evidence_score":3,"method_evidence_score":3,
          "problem_evidence_source":"full_text_or_abstract_cue","method_evidence_source":"method_cue",
          "mapped_bridges":["cross_sectional_design_constraint → causal inference"],
          "transfer_paths":[{"problem_concept":"cross_sectional_design_constraint",
            "method_concept":"causal inference","bridge_type":"curated_method_transfer"}]}
        got=score_candidate(candidate,{"p":{"title":"Cross-sectional survey"},"m":{"title":"Climate causal inference methods"}})
        self.assertFalse(got["ai_review_eligible"])
        self.assertFalse(got["ai_review_gate_checks"]["evidence_gate_passed"])

    def test_review_or_survey_method_paper_is_not_ai_review_eligible(self):
        from engine.opportunity import score_candidate
        candidate={"problem_url":"p","method_url":"m","problem_paper":"Remote sensing limitation",
          "method_paper":"A Survey on Feature Selection","problem_statement":"Remote sensing classification is limited by missing observations in cloudy scenes.",
          "candidate_method_statement":"We propose a feature selection algorithm for high-dimensional data.",
          "problem_evidence_score":7,"method_evidence_score":7,
          "problem_evidence_source":"dedicated_limitations","method_evidence_source":"method_cue",
          "mapped_bridges":["missing_or_incomplete_observations → machine learning"],
          "transfer_paths":[{"problem_concept":"missing_or_incomplete_observations",
            "method_concept":"machine learning","bridge_type":"curated_method_transfer"}]}
        got=score_candidate(candidate,{"p":{"title":"Remote sensing limitation"},"m":{"title":"A Survey on Feature Selection"}})
        self.assertFalse(got["ai_review_eligible"])
        self.assertTrue(got["ai_review_gate_checks"]["method_paper_is_review_or_survey"])

    @patch("engine.problem_solution.analyse")
    def test_report_does_not_apply_a_two_pair_total_ai_review_cap(self, mocked_analyse):
        mocked_analyse.return_value=([],{"enabled":False,"status":"not_configured"})
        build_problem_solution_report([],[],7)
        self.assertIsNone(mocked_analyse.call_args.kwargs["max_pairs"])

    def test_report_labels_ai_optional(self):
        r=build_problem_solution_report([],[],7); self.assertFalse(r["ai_reasoning"]["enabled"])
        self.assertEqual(r["ontology_version"],ONTOLOGY_VERSION)
        self.assertEqual(r["concept_count"],len(CONCEPTS))

    def test_dedicated_limitations_section_is_prioritized_over_abstract(self):
        paper={"abstract":"The study examines aircraft monitoring. However, image classification remains challenging in haze.",
          "full_text":"Introduction\nThis paper studies aircraft image classification.\n\nLimitations\nAccurate aircraft image classification remains challenging under severe haze because observations are degraded.\n\nReferences\nA limitation of this citation format is its length.",
          "field":"Aerospace"}
        got=extract_statements(paper)
        self.assertTrue(got["dedicated_limitations_sections_found"])
        self.assertTrue(got["problems"])
        self.assertIn("severe haze",got["problems"][0])
        self.assertEqual(got["problem_evidence_sources"][got["problems"][0]],"dedicated_limitations")

    def test_future_work_heading_variants_and_inline_heading_are_extracted(self):
        from engine.problem_solution import extract_named_research_sections
        sections=extract_named_research_sections(
          "5.1 Limitations and Future Research: Further validation is needed across independent populations.\n"
          "Discussion\nThe results are promising.\nReferences\nA limitation of this reference list is its length.")
        self.assertIn("Further validation",sections["limitations"])
        self.assertIn("Further validation",sections["future_work"])
        self.assertNotIn("reference list",sections.get("future_work",""))

    def test_future_work_section_extracts_actionable_gap_not_generic_mentions(self):
        paper={"field":"Biology","abstract":"Background on cellular processes and current methods.",
          "full_text":"Future Research\nFuture research should test whether the proposed mechanism generalizes across independent populations.\n"
          "The study used a standard protocol for sample preparation.\nReferences\nFuture research is cited in this bibliography."}
        got=extract_statements(paper)
        self.assertTrue(any("generalizes across independent populations" in x for x in got["problems"]))
        self.assertTrue(all("bibliography" not in x for x in got["problems"]))
        self.assertTrue(got["dedicated_future_work_sections_found"])
        self.assertEqual(got["problem_evidence_sources"][got["problems"][0]],"dedicated_future_work")

    def test_candidate_set_caps_repeated_problem_paper(self):
        papers=[{"title":"One problem source","url":"p","field":"Biology",
          "abstract":"However, missing observations in cellular imaging remain challenging for reliable detection."}]
        for i,field in enumerate(("Physics","Chemistry","Computer Science","Engineering")):
            papers.append({"title":"Method "+str(i),"url":"m"+str(i),"field":field,
              "abstract":"We propose a graph neural network for spatial feature learning and classification."})
        papers[0]["abstract"]="However, accurate remote sensing classification remains challenging in cloudy regions."
        papers[0]["title"]="Remote sensing classification limitation"
        got=find_problem_solution_candidates(papers,limit=30)
        self.assertTrue(got)
        self.assertLessEqual(sum(x["problem_url"]=="p" for x in got),2)

    def test_named_section_parser_stops_at_next_heading(self):
        from engine.problem_solution import extract_named_research_sections
        sections=extract_named_research_sections(
          "Limitations\nMissing observations reduce accuracy in remote sensing scenes.\n\nFuture Work\nWe will evaluate additional datasets.\n\nReferences\nA limitation of this bibliography is its format.")
        self.assertIn("Missing observations",sections["limitations"])
        self.assertIn("additional datasets",sections["future_work"])
        self.assertNotIn("bibliography",sections["future_work"])

if __name__=="__main__": unittest.main()
