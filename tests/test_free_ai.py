import json
import os
import io
import urllib.error
import unittest
from unittest.mock import patch, MagicMock
from engine import free_ai

class ProviderTransportTests(unittest.TestCase):
    @patch("engine.free_ai.time.sleep")
    @patch("engine.free_ai.urllib.request.urlopen")
    def test_transient_503_is_retried_and_succeeds(self, mocked, sleep):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b'{"ok": true}'
        failure = urllib.error.HTTPError("https://provider.test", 503, "busy", {}, io.BytesIO(b'{"error":{"message":"busy"}}'))
        mocked.side_effect = [failure, response]
        request = __import__("urllib.request").request.Request("https://provider.test")
        self.assertEqual(free_ai._post_json(request), {"ok": True})
        self.assertEqual(mocked.call_count, 2)
        sleep.assert_called_once_with(1)

    @patch("engine.free_ai.time.sleep")
    @patch("engine.free_ai.urllib.request.urlopen")
    def test_cloudflare_1010_is_not_retried(self, mocked, sleep):
        failure = urllib.error.HTTPError("https://provider.test", 403, "blocked", {}, io.BytesIO(b"error code: 1010"))
        mocked.side_effect = failure
        request = __import__("urllib.request").request.Request("https://provider.test")
        with self.assertRaisesRegex(RuntimeError, "Cloudflare error 1010"):
            free_ai._post_json(request)
        self.assertEqual(mocked.call_count, 1)
        sleep.assert_not_called()


class GroqProviderTests(unittest.TestCase):
    @patch.dict(os.environ, {"GROQ_MODEL": "openai/gpt-oss-120b"})
    @patch("engine.free_ai.urllib.request.urlopen")
    def test_groq_uses_free_plan_model_and_auth(self, mocked):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({
            "choices": [{"message": {"content": '{"analyses": []}'}}]
        }).encode()
        mocked.return_value = response
        raw, model = free_ai._groq("test prompt", "test-secret")
        request = mocked.call_args.args[0]
        payload = json.loads(request.data.decode())
        self.assertEqual(request.full_url, "https://api.groq.com/openai/v1/chat/completions")
        self.assertEqual(model, "openai/gpt-oss-120b")
        self.assertEqual(payload["model"], "openai/gpt-oss-120b")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-secret")
        self.assertIn("AgentOS", request.get_header("User-agent"))
        self.assertIn("analyses", raw)

    @patch.dict(os.environ, {"GROQ_MODEL": "some-paid-model"})
    @patch("engine.free_ai.urllib.request.urlopen")
    def test_unknown_model_is_forced_to_free_allowlist(self, mocked):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({
            "choices": [{"message": {"content": '{"analyses": []}'}}]
        }).encode()
        mocked.return_value = response
        _, model = free_ai._groq("test", "key")
        self.assertEqual(model, free_ai.GROQ_FREE_MODELS[0])

    @patch("engine.free_ai.urllib.request.urlopen")
    def test_gemini_request_uses_structured_review_schema(self, mocked):
        response=MagicMock()
        response.__enter__.return_value.read.return_value=json.dumps({
          "candidates":[{"content":{"parts":[{"text":'{"analyses": []}'}]}}]
        }).encode()
        mocked.return_value=response
        raw=free_ai._gemini("review prompt","test-secret")
        request=mocked.call_args.args[0]
        payload=json.loads(request.data.decode())
        self.assertIn("analyses",payload["generationConfig"]["responseSchema"]["properties"])
        self.assertEqual(payload["generationConfig"]["responseMimeType"],"application/json")
        self.assertIn("abstract_only_verdict",
          payload["generationConfig"]["responseSchema"]["properties"]["analyses"]["items"]["properties"])
        self.assertIn("analyses",raw)

    def test_parser_accepts_gemini_verdict_alias_and_markdown_fence(self):
        raw='\u0060\u0060\u0060json\n{"analyses":[{"id":0,"verdict":"investigate","reason":"Mechanism is plausible.","full_text_verdict":"none"}]}\n\u0060\u0060\u0060'
        parsed=free_ai._parse_review(raw)
        self.assertEqual(parsed[0]["abstract_only_verdict"],"investigate")
        self.assertEqual(parsed[0]["verdict_reason"],"Mechanism is plausible.")
        self.assertIsNone(parsed[0]["full_text_verdict"])

    @patch.dict(os.environ, {"GEMINI_API_KEY": "gem-key", "GROQ_API_KEY": "groq-key"})
    @patch("engine.free_ai._groq")
    @patch("engine.free_ai._gemini")
    def test_gemini_gets_two_strongest_and_groq_gets_remaining(self, gemini, groq):
        gemini.return_value=json.dumps({"analyses":[{"id":0,"verdict":"investigate"}]})
        groq.return_value=(json.dumps({"analyses":[{"id":0,"verdict":"reject"}]}),free_ai.GROQ_FREE_MODELS[0])
        candidates=[
          {"problem_paper":"Lower","problem_url":"a","method_paper":"Method one","method_url":"m1","ai_review_eligible":True,"transfer_plausibility_score":70},
          {"problem_paper":"Strongest","problem_url":"b","method_paper":"Method two","method_url":"m2","ai_review_eligible":True,"transfer_plausibility_score":95},
          {"problem_paper":"Second","problem_url":"c","method_paper":"Method three","method_url":"m3","ai_review_eligible":True,"transfer_plausibility_score":90},
          {"problem_paper":"Fourth","problem_url":"d","method_paper":"Method four","method_url":"m4","ai_review_eligible":True,"transfer_plausibility_score":80}]
        papers=[{"url":u,"abstract":"Paper evidence text"} for u in ("a","b","c","d","m1","m2","m3","m4")]
        got,status=free_ai.analyse(candidates,papers,max_pairs=4)
        self.assertEqual(gemini.call_count,2)
        self.assertEqual(groq.call_count,2)
        self.assertIn("Strongest",gemini.call_args_list[0].args[0])
        self.assertIn("Second",gemini.call_args_list[1].args[0])
        self.assertEqual(status["providers_used"],["Gemini","Groq"])
        self.assertEqual(status["analysed_pairs"],4)
        self.assertEqual(got[1]["ai_analysis"]["provider"],"Gemini")
        self.assertEqual(got[2]["ai_analysis"]["provider"],"Gemini")
        self.assertEqual(got[0]["ai_analysis"]["provider"],"Groq")
        self.assertEqual(got[3]["ai_analysis"]["provider"],"Groq")
        self.assertTrue(status["gemini_attempted"])
        self.assertTrue(status["gemini_reviewed"])
        self.assertFalse(status["gemini_failed"])

    @patch.dict(os.environ, {"GEMINI_API_KEY": "gem-key", "GROQ_API_KEY": "groq-key"})
    @patch("engine.free_ai._groq")
    @patch("engine.free_ai._gemini")
    def test_ai_review_requires_distinct_problem_and_method_papers(self, gemini, groq):
        gemini.return_value=json.dumps({"analyses":[{"id":0,"verdict":"investigate"}]})
        groq.return_value=(json.dumps({"analyses":[{"id":0,"verdict":"investigate"}]}),free_ai.GROQ_FREE_MODELS[0])
        candidates=[
          {"problem_url":"p1","method_url":"m1","ai_review_eligible":True,"transfer_plausibility_score":95},
          {"problem_url":"p1","method_url":"m2","ai_review_eligible":True,"transfer_plausibility_score":90},
          {"problem_url":"p2","method_url":"m3","ai_review_eligible":True,"transfer_plausibility_score":85}]
        papers=[{"url":u,"abstract":"Paper evidence text"} for u in ("p1","p2","m1","m2","m3")]
        got,status=free_ai.analyse(candidates,papers,max_pairs=2)
        self.assertEqual(status["analysed_pairs"],2)
        self.assertEqual(status["skipped_reused_problem_paper_pairs"],1)
        self.assertEqual(got[0]["ai_analysis"]["provider"],"Gemini")
        self.assertEqual(got[2]["ai_analysis"]["provider"],"Gemini")

    @patch.dict(os.environ, {"GEMINI_API_KEY": "", "GROQ_API_KEY": "test-key"})
    @patch("engine.free_ai._groq")
    def test_groq_reviews_all_selected_pairs_when_gemini_not_configured(self, mocked):
        mocked.side_effect=[
          (json.dumps({"analyses":[{"id":0,"verdict":"investigate"}]}),free_ai.GROQ_FREE_MODELS[0]),
          (json.dumps({"analyses":[{"id":0,"verdict":"reject"}]}),free_ai.GROQ_FREE_MODELS[0])]
        candidates=[
          {"problem_url":"a","method_url":"m1","ai_review_eligible":True,"transfer_plausibility_score":90},
          {"problem_url":"b","method_url":"m2","ai_review_eligible":True,"transfer_plausibility_score":80}]
        papers=[{"url":u,"abstract":"Paper evidence text"} for u in ("a","b","m1","m2")]
        got,status=free_ai.analyse(candidates,papers,max_pairs=2)
        self.assertEqual(status["analysed_pairs"],2)
        self.assertEqual(status["providers_used"],["Groq"])

    @patch.dict(os.environ, {"GEMINI_API_KEY": "gem-key", "GROQ_API_KEY": "groq-key"})
    @patch("engine.free_ai._groq")
    @patch("engine.free_ai._gemini", side_effect=RuntimeError("Gemini quota"))
    def test_groq_fallback_is_used_if_gemini_fails(self, gemini, groq):
        groq.return_value=(json.dumps({"analyses":[{"id":0,"verdict":"investigate"}]}),free_ai.GROQ_FREE_MODELS[0])
        candidates=[{"problem_url":"a","method_url":"b","ai_review_eligible":True,"transfer_plausibility_score":90}]
        papers=[{"url":"a","abstract":"Problem"},{"url":"b","abstract":"Method"}]
        got,status=free_ai.analyse(candidates,papers,max_pairs=1)
        self.assertEqual(got[0]["ai_analysis"]["provider"],"Groq")
        self.assertTrue(status["partial_provider_failures"])
        self.assertTrue(status["gemini_attempted"])
        self.assertTrue(status["gemini_failed"])
        self.assertTrue(status["gemini_fallback_used"])
        self.assertEqual(status["analysed_pairs"],1)

    @patch.dict(os.environ, {"GEMINI_API_KEY": "", "GROQ_API_KEY": "test-key"})
    @patch("engine.free_ai._groq")
    def test_low_evidence_pairs_do_not_consume_ai_budget(self, mocked):
        candidates=[
          {"problem_url":"a","method_url":"weak","ai_review_eligible":False},
          {"problem_url":"a","method_url":"strong","ai_review_eligible":True}]
        papers=[{"url":u,"abstract":"Paper evidence text"} for u in ("a","weak","strong")]
        mocked.return_value=(json.dumps({"analyses":[{"id":0,"verdict":"investigate"}]}),free_ai.GROQ_FREE_MODELS[0])
        got,status=free_ai.analyse(candidates,papers,max_pairs=1)
        self.assertEqual(status["ai_review_eligible_pairs"],1)
        self.assertEqual(status["skipped_insufficient_task_specific_evidence"],1)
        self.assertEqual(status["analysed_pairs"],1)
        self.assertNotIn("ai_analysis",got[0])
        self.assertEqual(got[1]["ai_analysis"]["verdict"],"investigate")

    @patch.dict(os.environ, {"GEMINI_API_KEY": "", "GROQ_API_KEY": "test-key"})
    @patch("engine.free_ai._groq")
    def test_full_text_verdict_flip_is_logged_separately(self, mocked):
        mocked.return_value=(json.dumps({"analyses":[{
          "id":0,"abstract_only_verdict":"investigate","full_text_verdict":"reject",
          "verdict_reason":"Methods section reveals incompatible input requirements.","confidence":"low"}]}),free_ai.GROQ_FREE_MODELS[0])
        candidates=[{"problem_url":"a","method_url":"b","ai_review_eligible":True}]
        papers=[{"url":"a","abstract":"Problem abstract","full_text":"## Methods\nMethod detail"},
          {"url":"b","abstract":"Method abstract"}]
        got,status=free_ai.analyse(candidates,papers,max_pairs=1)
        analysis=got[0]["ai_analysis"]
        self.assertEqual(analysis["abstract_only_verdict"],"investigate")
        self.assertEqual(analysis["full_text_verdict"],"reject")
        self.assertEqual(analysis["verdict"],"reject")
        self.assertTrue(analysis["verdict_flipped_by_full_text"])
        self.assertIn("Methods, Limitations and Discussion",mocked.call_args.args[0])

    @patch.dict(os.environ, {"GEMINI_API_KEY": "", "GROQ_API_KEY": "test-key"})
    @patch("engine.free_ai._groq")
    def test_ai_review_keeps_adversarial_counterargument_and_kill_condition(self, mocked):
        mocked.return_value=(json.dumps({"analyses":[{
          "id":0,"verdict":"reject","verdict_reason":"The method does not target the measured outcome.",
          "mechanism":"Possible mechanism","compatibility_checks":["Check assumptions"],
          "strongest_counterargument":"The target data may violate model assumptions.",
          "hidden_assumptions":["Sufficient data quality"],"risks":["Distribution shift"],
          "experiment":"Compare with baseline","kill_condition":"Reject if baseline remains better.",
          "confidence":"low"}]}),free_ai.GROQ_FREE_MODELS[0])
        candidates=[{"problem_url":"a","method_url":"b","ai_review_eligible":True}]
        papers=[{"url":"a","abstract":"Problem paper text"},{"url":"b","abstract":"Method paper text"}]
        got,status=free_ai.analyse(candidates,papers)
        self.assertEqual(status["status"],"success")
        self.assertEqual(got[0]["ai_analysis"]["verdict"],"reject")
        self.assertIn("does not target",got[0]["ai_analysis"]["verdict_reason"])
        self.assertEqual(got[0]["ai_analysis"]["strongest_counterargument"],
          "The target data may violate model assumptions.")
        self.assertIn("Reject if baseline",got[0]["ai_analysis"]["kill_condition"])

if __name__ == "__main__":
    unittest.main()
