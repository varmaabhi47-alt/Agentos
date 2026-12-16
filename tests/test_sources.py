import io
import json
import unittest
import urllib.parse
from unittest import mock
import urllib.error

from engine import sources
from engine.sources import _get, fetch_openalex_references, fetch_openalex, fetch_europe_pmc

class SourceRetryTests(unittest.TestCase):
    def test_structural_retrieval_uses_separate_semantic_and_boolean_requests(self):
        payload={"results":[{
          "id":"https://openalex.org/W900","doi":"https://doi.org/10.9999/structural",
          "title":"Robust state estimation under incomplete observations",
          "publication_date":"2024-01-01","authorships":[],
          "primary_topic":{"field":{"display_name":"Mathematics"}},
          "topics":[],"abstract_inverted_index":{"State":[0],"estimation":[1],
          "methods":[2],"handle":[3],"missing":[4],"observations":[5]},
          "ids":{},"open_access":{"is_oa":False},"best_oa_location":{},
          "cited_by_count":3}]}
        abstraction={"is_abstractable":True,
          "semantic_query":"robust inference incomplete temporal observations",
          "boolean_query":'"incomplete temporal" OR "robust inference"'}
        with mock.patch("engine.sources._get",return_value=json.dumps(payload).encode()) as get:
            from engine.sources import fetch_openalex_structural_methods
            records,stats=fetch_openalex_structural_methods([abstraction],per_query=8,max_problem_queries=3)
        self.assertEqual(get.call_count,2)
        urls=[call.args[0] for call in get.call_args_list]
        parsed=[urllib.parse.parse_qs(urllib.parse.urlparse(url).query) for url in urls]
        self.assertTrue(any("search.semantic" in item for item in parsed))
        self.assertTrue(any("search" in item and "search.semantic" not in item for item in parsed))
        self.assertEqual(len(records),1)
        self.assertEqual(stats["queries_attempted"],2)
        self.assertEqual(records[0]["source"],"OpenAlex structural semantic retrieval")

    def test_structural_retrieval_caps_queries_and_records(self):
        abstractions=[{"is_abstractable":True,"semantic_query":f"query words {i}",
          "boolean_query":f'"query words" OR "test phrase {i}"'} for i in range(5)]
        with mock.patch("engine.sources._get",return_value=json.dumps({"results":[]}).encode()) as get:
            from engine.sources import fetch_openalex_structural_methods
            records,stats=fetch_openalex_structural_methods(abstractions,per_query=100,max_problem_queries=2)
        self.assertEqual(get.call_count,4)
        self.assertEqual(stats["queries_attempted"],4)
        for call in get.call_args_list:
            params=urllib.parse.parse_qs(urllib.parse.urlparse(call.args[0]).query)
            self.assertEqual(params["per-page"],["10"])


    def test_retries_http_429_with_bounded_backoff(self):
        throttled = urllib.error.HTTPError(
            "https://example.org/data", 429, "Too Many Requests", {}, None
        )
        with mock.patch("urllib.request.urlopen", side_effect=[throttled, io.BytesIO(b"ok")]) as opened, \
             mock.patch("engine.sources.time.sleep") as sleep:
            self.assertEqual(_get("https://example.org/data"), b"ok")
        self.assertEqual(opened.call_count, 2)
        sleep.assert_called_once_with(3)

    def test_retries_arxiv_http_500_with_patient_backoff(self):
        failed = urllib.error.HTTPError(
            "https://export.arxiv.org/api/query", 500, "Internal Server Error", {}, None
        )
        with mock.patch("urllib.request.urlopen", side_effect=[failed, io.BytesIO(b"ok")]) as opened:
            with mock.patch("engine.sources.time.sleep") as sleep:
                self.assertEqual(_get("https://export.arxiv.org/api/query"), b"ok")
        self.assertEqual(opened.call_count, 2)
        sleep.assert_called_once_with(3)

    def test_arxiv_query_is_limited_to_requested_submission_window(self):
        from datetime import date, timedelta
        today=date.today()
        cutoff=today-timedelta(days=2)
        atom=f'''<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <entry>
            <id>https://arxiv.org/abs/2601.01234v1</id>
            <published>{today.isoformat()}T00:00:00Z</published>
            <title>Test paper</title><summary>Test abstract</summary>
            <author><name>Example Author</name></author>
            <category term="cs.AI"/>
          </entry>
        </feed>'''.encode()
        with mock.patch("engine.sources._get", return_value=atom) as get:
            from engine.sources import fetch_arxiv
            papers=fetch_arxiv(days=2,limit=100)
        self.assertEqual(len(papers),1)
        query=urllib.parse.parse_qs(urllib.parse.urlparse(get.call_args.args[0]).query)
        expected=f"submittedDate:[{cutoff.strftime('%Y%m%d')}0000 TO {today.strftime('%Y%m%d')}2359]"
        self.assertEqual(query["search_query"],[expected])
        self.assertEqual(query["max_results"],["100"])

    def test_does_not_retry_non_transient_http_error(self):
        denied = urllib.error.HTTPError(
            "https://example.org/data", 403, "Forbidden", {}, None
        )
        with mock.patch("urllib.request.urlopen", side_effect=denied) as opened, \
             mock.patch("engine.sources.time.sleep") as sleep:
            with self.assertRaises(urllib.error.HTTPError):
                _get("https://example.org/data")
        opened.assert_called_once()
        sleep.assert_not_called()

    def test_retries_timeout_with_bounded_backoff(self):
        with mock.patch("urllib.request.urlopen", side_effect=[TimeoutError("timed out"), io.BytesIO(b"ok")]) as opened, \
             mock.patch("engine.sources.time.sleep") as sleep:
            self.assertEqual(_get("https://example.org/data"), b"ok")
        self.assertEqual(opened.call_count, 2)
        sleep.assert_called_once_with(3)

    def test_citation_expansion_batches_only_bounded_references_from_problem_papers(self):
        payload={"results":[{
          "id":"https://openalex.org/W123","doi":"https://doi.org/10.1234/example",
          "title":"A cited method paper","publication_date":"2019-01-01",
          "authorships":[],"primary_topic":{"field":{"display_name":"Computer Science"}},
          "topics":[],"abstract_inverted_index":{"Monte":[0],"Carlo":[1],"simulation":[2],"method":[3]},
          "ids":{},"open_access":{"is_oa":True},"best_oa_location":{},
          "primary_location":{},"locations":[],"referenced_works":[],"related_works":[],
          "cited_by_count":12}]}
        papers=[{"source":"OpenAlex","title":"Recent problem paper","url":"https://example.org/problem",
          "abstract":"A limitation remains challenging in current nuclear energy systems.",
          "referenced_works":["https://openalex.org/W123"]}]
        with mock.patch("engine.sources._get",return_value=json.dumps(payload).encode()) as get:
            got=fetch_openalex_references(papers,max_references=5)
        self.assertEqual(len(got),1)
        self.assertEqual(got[0]["source"],"OpenAlex citation expansion")
        self.assertEqual(got[0]["citation_parent_papers"][0]["title"],"Recent problem paper")
        self.assertIn("filter=openalex%3AW123",get.call_args.args[0])

    def test_citation_expansion_skips_papers_without_problem_evidence(self):
        with mock.patch("engine.sources._get") as get:
            got=fetch_openalex_references([{"source":"OpenAlex","abstract":"A general paper.",
              "referenced_works":["https://openalex.org/W123"]}])
        self.assertEqual(got,[])
        get.assert_not_called()


    def test_europe_pmc_normalizes_abstract_and_only_exposes_open_access_pdf(self):
        from datetime import date
        payload={"resultList":{"result":[{
          "id":"12345","source":"MED","pmid":"98765","pmcid":"PMC12345",
          "doi":"10.1234/example","title":"  Example   paper ",
          "firstPublicationDate":date.today().isoformat(),
          "authorString":"A Author, B Author","abstractText":"<p>Problem &lt;signal&gt; remains.</p>",
          "isOpenAccess":"Y","citedByCount":"4",
          "fullTextUrlList":{"fullTextUrl":[
            {"availability":"Subscription","documentStyle":"pdf","url":"https://example.org/paywalled.pdf"},
            {"availability":"Open access","documentStyle":"pdf","url":"https://example.org/open.pdf"}]}}]}}
        with mock.patch("engine.sources._get",return_value=json.dumps(payload).encode()) as get:
            got=fetch_europe_pmc(days=7,limit=10)
        self.assertEqual(len(got),1)
        self.assertEqual(got[0]["source"],"Europe PMC")
        self.assertEqual(got[0]["pmid"],"98765")
        self.assertEqual(got[0]["url"],"https://doi.org/10.1234/example")
        self.assertEqual(got[0]["abstract"],"Problem <signal> remains.")
        self.assertEqual(got[0]["full_text_pdf_url"],"https://example.org/open.pdf")
        self.assertTrue(got[0]["open_access"])
        query=urllib.parse.parse_qs(urllib.parse.urlparse(get.call_args.args[0]).query)
        self.assertEqual(query["resultType"],["core"])
        self.assertIn("FIRST_PDATE",query["query"][0])
        self.assertEqual(query["sort"],["P_PDATE_D desc"])

    def test_europe_pmc_rejects_incomplete_success_payload(self):
        with mock.patch("engine.sources._get",return_value=b'{"version":"6.9"}'):
            with self.assertRaisesRegex(RuntimeError,"incomplete search response"):
                fetch_europe_pmc(days=7,limit=10)

    def test_europe_pmc_does_not_expose_subscription_pdf(self):
        payload={"resultList":{"result":[{
          "id":"1","source":"MED","title":"Paywalled paper",
          "firstPublicationDate":"2026-01-01","isOpenAccess":"N",
          "fullTextUrlList":{"fullTextUrl":[
            {"availability":"Subscription","documentStyle":"pdf","url":"https://example.org/paywalled.pdf"}]}}]}}
        with mock.patch("engine.sources._get",return_value=json.dumps(payload).encode()):
            got=fetch_europe_pmc(days=365,limit=10)
        self.assertEqual(got[0]["full_text_pdf_url"],"")
        self.assertFalse(got[0]["open_access"])

    def test_historical_method_backfill_uses_rotating_page_and_age_window(self):
        with mock.patch.object(sources,"_get",return_value=b'{"results":[]}') as get:
            self.assertEqual(sources.fetch_openalex_method_backfill(limit=10,page=3),[])
        query=urllib.parse.parse_qs(urllib.parse.urlparse(get.call_args.args[0]).query)
        self.assertEqual(query["page"],["3"])
        self.assertIn("from_publication_date",query["filter"][0])
        self.assertEqual(query["sort"],["publication_date:desc"])

    def test_openalex_pdf_url_requires_explicit_open_access(self):
        self.assertEqual(sources._pdf_url({"open_access":{"is_oa":False},
          "locations":[{"is_oa":False,"pdf_url":"https://example.org/paywall.pdf"}]}),"")
        self.assertEqual(sources._pdf_url({"open_access":{"is_oa":True},
          "best_oa_location":{"pdf_url":"https://example.org/open.pdf"}}),"https://example.org/open.pdf")

    def test_openalex_excludes_future_dated_records(self):
        def item(ident,title,published):
            return {"id":"https://openalex.org/"+ident,"doi":"","title":title,
              "publication_date":published,"authorships":[],"primary_topic":{},"topics":[],
              "abstract_inverted_index":{},"ids":{},"open_access":{},"best_oa_location":{},
              "primary_location":{},"locations":[],"referenced_works":[],"related_works":[],
              "cited_by_count":0}
        payload={"results":[item("W1","Future paper","2999-01-01"),
          item("W2","Past paper","2020-01-01")]}
        with mock.patch("engine.sources._get",return_value=json.dumps(payload).encode()) as get:
            got=fetch_openalex(days=7,limit=10)
        self.assertEqual([p["title"] for p in got],["Past paper"])
        query=urllib.parse.parse_qs(urllib.parse.urlparse(get.call_args.args[0]).query)
        self.assertIn("to_publication_date",query["filter"][0])


    def test_limitations_first_pdf_selection_prioritizes_explicit_cues(self):
        from engine.sources import select_limitations_full_text_papers
        papers=[
          {"source":"OpenAlex","title":"Generic paper","abstract":"A general study of modelling.","full_text_pdf_url":"https://x/generic.pdf","open_access":True,"date":"2026-12-16"},
          {"source":"OpenAlex","title":"Study with limitations","abstract":"The study is limited by cross-sectional design and self-reported measures.","full_text_pdf_url":"https://x/limited.pdf","open_access":True,"date":"2026-12-15"},
          {"title":"No PDF","abstract":"Several limitations remain.","full_text_pdf_url":"","open_access":True}]
        selected=select_limitations_full_text_papers(papers,max_documents=2)
        self.assertEqual(selected[0]["title"],"Study with limitations")
        self.assertEqual(len(selected),2)

    def test_pdf_section_extractor_recognizes_journal_heading_variants(self):
        text=("Introduction\nBackground.\nResearch limitations/implications\n"
          "The cross-sectional design limits causal inference.\nFuture directions\n"
          "A larger multi-site study is needed.\nConcluding remarks\n"
          "The method is useful.\nReferences\nA citation.")
        sections=sources._target_pdf_sections(text)
        self.assertIn("causal inference",sections["limitations"])
        self.assertIn("multi-site",sections["future_work"])
        self.assertIn("useful",sections["conclusion"])
        self.assertNotIn("citation",str(sections))


    def test_xml_section_extractor_reads_europe_pmc_limitations(self):
        xml=b"""<article><body><sec><title>Introduction</title><p>Background text.</p></sec>
        <sec><title>Study limitations</title><p>The single-site sample limits generalizability.</p></sec>
        <sec><title>Future research</title><p>Longitudinal validation is needed.</p></sec></body></article>"""
        sections=sources._target_xml_sections(xml)
        self.assertIn("generalizability",sections["limitations"])
        self.assertIn("Longitudinal validation",sections["future_work"])

    def test_pdf_selector_accepts_open_europe_pmc_xml_without_pdf(self):
        from engine.sources import select_limitations_full_text_papers
        papers=[{"source":"Europe PMC","title":"OA article","abstract":"Study limitations.","full_text_pdf_url":"",
          "full_text_xml_url":"https://www.ebi.ac.uk/europepmc/webservices/rest/PMC123/fullTextXML",
          "open_access":True}]
        self.assertEqual(len(select_limitations_full_text_papers(papers)),1)

    def test_pdf_selection_excludes_historical_method_index_records(self):
        from engine.sources import select_limitations_full_text_papers
        papers=[
          {"source":"OpenAlex method backfill","title":"Old limitations paper","abstract":"Limitations remain.","full_text_pdf_url":"https://x/old.pdf","open_access":True},
          {"source":"OpenAlex","title":"Recent limitation paper","abstract":"The study has limitations.","full_text_pdf_url":"https://x/recent.pdf","open_access":True}]
        selected=select_limitations_full_text_papers(papers,max_documents=5)
        self.assertEqual([x["title"] for x in selected],["Recent limitation paper"])

if __name__ == "__main__":
    unittest.main()
