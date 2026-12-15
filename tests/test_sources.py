import io
import unittest
from unittest import mock
import urllib.error

from engine.sources import _get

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

if __name__ == "__main__":
    unittest.main()
