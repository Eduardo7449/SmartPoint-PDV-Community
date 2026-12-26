import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "client_desktop"))


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fake = {
            "SMTP_SERVER": "localhost", "SMTP_USER": "dev@example.test",
            "SMTP_PASS": "dummy", "VERIFICATION_CODE_SECRET": "dummy",
            "PAGBANK_CLIENT_SECRET": "dummy-secret",
            "MERCADOPAGO_CLIENT_SECRET": "dummy-secret",
            "PAGBANK_ACCESS_TOKEN": "dummy-token",
        }
        env = patch.dict(os.environ, fake)
        env.start()
        cls.addClassCleanup(env.stop)
        with patch("dotenv.load_dotenv", return_value=False):
            import app
        cls.api = app
        cls.client = app.app.test_client()

    def test_products_require_authentication(self):
        self.assertEqual(self.client.get("/products").status_code, 401)

    def test_no_credentials_route(self):
        response = self.client.get("/secure/get-firestore-credentials")
        self.assertEqual(response.status_code, 404)

    def test_config_excludes_secrets(self):
        with patch.object(self.api, "ensure_firebase"), patch.object(
            self.api.auth, "verify_id_token", return_value={"uid": "test-user"}
        ):
            for provider in ("pagbank", "mercado-pago"):
                response = self.client.get(
                    f"/integrations/{provider}/config",
                    headers={"Authorization": "Bearer dummy"},
                )
                self.assertEqual(response.status_code, 200)
                self.assertNotIn("client_secret", response.json)
                self.assertNotIn("static_access_token", response.json)
                self.assertNotIn(b"dummy-secret", response.data)
                self.assertNotIn(b"dummy-token", response.data)
