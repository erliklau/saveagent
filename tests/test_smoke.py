import contextlib
import io
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import smoke


class SmokeTests(unittest.TestCase):
    @patch("smoke.get_json", return_value={"data": {"id": "123", "username": "private-name"}})
    def test_identity_only(self, get):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            smoke.check("test-token")
        get.assert_called_once_with("test-token", "/users/me")
        self.assertNotIn("private-name", out.getvalue())
        self.assertNotIn("123", out.getvalue())

    @patch("smoke.get_json", side_effect=[{"data": {"id": "123"}}, {"data": [{"text": "private text"}]}])
    def test_bounded_mentions(self, get):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            smoke.check("test-token", True)
        self.assertEqual(get.call_count, 2)
        get.assert_called_with("test-token", "/users/123/mentions", {"max_results": 5})
        self.assertNotIn("private text", out.getvalue())
        self.assertIn("1 posts", out.getvalue())

    @patch("smoke.get_json", side_effect=[{"data": {"id": "123"}}, {"meta": {"result_count": 0}}])
    def test_empty_mentions(self, get):
        with contextlib.redirect_stdout(io.StringIO()):
            smoke.check("test-token", True)
        self.assertEqual(get.call_count, 2)

    @patch("smoke.get_json", return_value={"data": {"id": "not-id"}})
    def test_invalid_identity_stops(self, get):
        with self.assertRaises(smoke.SmokeError):
            smoke.check("test-token", True)
        self.assertEqual(get.call_count, 1)

    def test_missing_token(self):
        with self.assertRaises(smoke.SmokeError):
            smoke.get_json(None, "/users/me")

    @patch("smoke.build_opener")
    def test_auth_failure_does_not_expose_body_or_retry(self, opener):
        opener.return_value.open.side_effect = HTTPError(
            "https://api.x.com/2/users/me", 401, "private message", {}, None
        )
        with self.assertRaisesRegex(smoke.SmokeError, "HTTP 401") as err:
            smoke.get_json("test-token", "/users/me")
        self.assertNotIn("test-token", str(err.exception))
        self.assertNotIn("private message", str(err.exception))
        opener.return_value.open.assert_called_once()

    @patch("smoke.get_json", side_effect=[{"data": {"id": "123"}}, {"data": [{}] * 6}])
    def test_unexpected_page_size_stops(self, get):
        with contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(smoke.SmokeError):
                smoke.check("test-token", True)


if __name__ == "__main__":
    unittest.main()
