import json
import os
import unittest
from unittest.mock import patch, MagicMock
from engine import free_ai

class GroqProviderTests(unittest.TestCase):
    @patch.dict(os.environ, {"GROQ_MODEL": "openai/gpt-oss-120b"})
    @patch("engine.free_ai.urllib.request.urlopen")
    def test_groq_uses_free_plan_model_and_auth(self, mocked):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({
            "choices": [{"message": {"content": "{\"analyses\": []}"}}]
        }).encode()
        mocked.return_value = response
        raw, model = free_ai._groq("test prompt", "test-secret")
        request = mocked.call_args.args[0]
        payload = json.loads(request.data.decode())
        self.assertEqual(request.full_url, "https://api.groq.com/openai/v1/chat/completions")
        self.assertEqual(model, "openai/gpt-oss-120b")
        self.assertEqual(payload["model"], "openai/gpt-oss-120b")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-secret")
        self.assertIn("analyses", raw)

    @patch.dict(os.environ, {"GROQ_MODEL": "some-paid-model"})
    @patch("engine.free_ai.urllib.request.urlopen")
    def test_unknown_model_is_forced_to_free_allowlist(self, mocked):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({
            "choices": [{"message": {"content": "{}"}}]
        }).encode()
        mocked.return_value = response
        _, model = free_ai._groq("test", "key")
        self.assertEqual(model, free_ai.GROQ_FREE_MODELS[0])

    @patch.dict(os.environ, {"GEMINI_API_KEY": "test-key", "GROQ_API_KEY": "", "OPENROUTER_API_KEY": ""})
    @patch("engine.free_ai._gemini")
    def test_ai_budget_uses_distinct_method_papers(self, mocked):
        mocked.return_value=json.dumps({"analyses":[
          {"id":0,"verdict":"investigate","confidence":"low"},
          {"id":1,"verdict":"reject","confidence":"low"}]})
        candidates=[
          {"problem_paper":"Problem A","problem_url":"a","method_paper":"Same method","method_url":"m1"},
          {"problem_paper":"Problem B","problem_url":"b","method_paper":"Same method","method_url":"m1"},
          {"problem_paper":"Problem C","problem_url":"c","method_paper":"Other method","method_url":"m2"},
          {"problem_paper":"Problem C","problem_url":"c","method_paper":"Third method","method_url":"m3"}]
        papers=[{"url":u,"abstract":"Paper evidence text"} for u in ("a","b","c","m1","m2","m3")]
        got,status=free_ai.analyse(candidates,papers,max_pairs=2)
        prompt=mocked.call_args.args[0]
        sent=json.loads(prompt.rsplit("\n",1)[-1])
        self.assertEqual([x["method_paper"] for x in sent],["Same method","Other method"])
        self.assertEqual(status["skipped_reused_method_paper_pairs"],1)
        self.assertEqual(status["skipped_reused_problem_paper_pairs"],1)
        self.assertEqual(status["analysed_pairs"],2)

    @patch.dict(os.environ, {"GEMINI_API_KEY": "test-key", "GROQ_API_KEY": "", "OPENROUTER_API_KEY": ""})
    @patch("engine.free_ai._gemini")
    def test_ai_review_keeps_adversarial_counterargument_and_kill_condition(self, mocked):
        mocked.return_value=json.dumps({"analyses":[{
          "id":0,"verdict":"reject","verdict_reason":"The method does not target the measured outcome.",
          "mechanism":"Possible mechanism","compatibility_checks":["Check assumptions"],
          "strongest_counterargument":"The target data may violate model assumptions.",
          "hidden_assumptions":["Sufficient data quality"],"risks":["Distribution shift"],
          "experiment":"Compare with baseline","kill_condition":"Reject if baseline remains better.",
          "confidence":"low"}]})
        candidates=[{"problem_url":"a","method_url":"b"}]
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
