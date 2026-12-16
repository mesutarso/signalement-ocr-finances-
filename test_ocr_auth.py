import unittest
from unittest.mock import patch

from app import app


class OcrAuthenticationTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    @patch("app.REQUIRE_API_TOKEN", True)
    @patch("app.API_TOKEN", "configured-test-token")
    @patch("app.extract_mistral")
    def test_request_without_valid_token_stops_before_provider(self, extract):
        for header in ("", "Bearer incorrect", "Bearer incorrecté"):
            with self.subTest(authorization=header):
                response = self.client.post("/ocr", headers={"Authorization": header})
                self.assertEqual(response.status_code, 401)
        extract.assert_not_called()

    @patch("app.REQUIRE_API_TOKEN", True)
    @patch("app.API_TOKEN", "configured-test-token")
    @patch("app.extract_mistral", return_value={"vendeur": "Test"})
    def test_request_with_valid_token_reaches_provider(self, extract):
        response = self.client.post(
            "/ocr",
            headers={"Authorization": "Bearer configured-test-token"},
            json={"image": "/9j/"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"vendeur": "Test"})
        extract.assert_called_once()

    @patch("app.REQUIRE_API_TOKEN", True)
    @patch("app.API_TOKEN", "")
    def test_missing_required_configuration_fails_closed(self):
        self.assertEqual(self.client.post("/ocr").status_code, 503)
