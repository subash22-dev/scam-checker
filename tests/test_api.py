"""Tests for the web API. Needs: pip install -r requirements-dev.txt"""
import unittest

try:
    from fastapi.testclient import TestClient
    from app.main import app
    CLIENT_OK = True
except (ImportError, RuntimeError):  # packages not installed
    CLIENT_OK = False

from app.checker import MAX_MESSAGE_LENGTH


@unittest.skipUnless(CLIENT_OK, "FastAPI test tools are missing. Run: pip install -r requirements-dev.txt")
class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def check(self, message):
        return self.client.post("/api/check", json={"message": message})

    def test_phishing_example_is_detected(self):
        response = self.check("Your account will be blocked today. Reply with the 6-digit code right now.")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["category"], "likely_phishing")
        self.assertTrue(data["signals"] and data["next_steps"])

    def test_normal_message_has_no_strong_warning(self):
        data = self.check("Lunch at 1pm tomorrow?").json()
        self.assertEqual(data["category"], "no_strong_warning_signs")

    def test_empty_message_returns_400(self):
        response = self.check("   ")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "empty_message")

    def test_overlong_message_returns_413(self):
        response = self.check("a" * (MAX_MESSAGE_LENGTH + 1))
        self.assertEqual(response.status_code, 413)

    def test_malformed_requests_return_400(self):
        for kwargs in [{"content": b"not json"}, {"json": {"message": 7}}, {"json": {"other": "x"}}, {"json": ["x"]}]:
            with self.subTest(kwargs=str(kwargs)[:30]):
                response = self.client.post("/api/check", **kwargs)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["error"]["code"], "invalid_request")

    def test_error_responses_do_not_echo_the_message(self):
        response = self.client.post("/api/check", json={"message": 5, "note": "UNIQUE-MARKER"})
        self.assertNotIn("UNIQUE-MARKER", response.text)

    def test_api_responses_are_not_cached_and_have_security_headers(self):
        response = self.check("hello")
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertIn("default-src 'self'", response.headers["content-security-policy"])
        self.assertEqual(response.headers["x-content-type-options"], "nosniff")

    def test_no_cors_headers_are_sent(self):
        response = self.client.post("/api/check", json={"message": "hi"}, headers={"Origin": "http://evil.example"})
        self.assertNotIn("access-control-allow-origin", response.headers)

    def test_content_endpoints(self):
        self.assertEqual(len(self.client.get("/api/lessons").json()["lessons"]), 7)
        self.assertTrue(self.client.get("/api/quiz").json()["questions"])
        data = self.client.get("/api/examples").json()
        self.assertEqual(data["max_length"], MAX_MESSAGE_LENGTH)
        self.assertNotIn("expected_category", data["examples"][0])

    def test_dev_tools_run_builtin_examples_only(self):
        data = self.client.get("/api/dev/run-examples").json()
        self.assertTrue(all(run["matches_expected"] for run in data["runs"]))
        self.assertEqual(self.client.post("/api/dev/run-examples", json={"message": "x"}).status_code, 405)

    def test_dev_tools_refuse_other_computers(self):
        response = TestClient(app, client=("192.168.1.50", 5000)).get("/api/dev/run-examples")
        self.assertEqual(response.status_code, 403)

    def test_home_page_and_missing_page(self):
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertIn("Check a Message", home.text)
        self.assertEqual(self.client.get("/no-such-page.html").status_code, 404)

    def test_every_page_loads(self):
        for page in ["/", "/check.html", "/learn.html", "/lesson.html", "/quiz.html", "/safety.html",
                     "/about.html", "/dev-tools.html", "/css/styles.css", "/js/common.js"]:
            with self.subTest(page=page):
                self.assertEqual(self.client.get(page).status_code, 200)


if __name__ == "__main__":
    unittest.main()
