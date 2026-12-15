import io
import json
import unittest
import urllib.parse
from unittest import mock
import urllib.error

from engine.sources import _get, fetch_openalex_references, fetch_openalex

class SourceRetryTests(unittest.TestCase):
    def test_retries_http_429_with_bounded_backoff(self):
        throttled = urllib.error.HTTPError(
            "https://example.org/data", 429, "Too Many Requests", {}, None
        )
        with mock.patch("urllib.request.urlopen", side_effect=[throttled, io.BytesIO(b"ok")]) as opened, \
             mock.patch("engine.sources.time.sleep") as sleep:
            self.assertEqual(_get("https://example.org/data"), b"ok")
        self.assertEqual(opened.call_count, 2)
        sleep.assert_called_once_with(1)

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
        sleep.assert_called_once_with(1)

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

if __name__ == "__main__":
    unittest.main()
