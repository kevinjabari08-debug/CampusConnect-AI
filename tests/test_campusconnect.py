from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
import requests

from backend import main, ticket_manager
from rag_engine import answer, ingest, search


class CampusConnectWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_db = Path(self.temp_dir.name) / "test_tickets.db"
        self.db_patch = patch.object(ticket_manager, "DB_PATH", self.temp_db)
        self.db_patch.start()
        self.client = TestClient(main.app)

    def tearDown(self):
        self.db_patch.stop()
        self.temp_dir.cleanup()

    def test_frontend_served_directly(self):
        home_resp = self.client.get("/")
        self.assertEqual(home_resp.status_code, 200)
        self.assertIn("text/html", home_resp.headers["content-type"])
        self.assertIn("CampusConnect AI", home_resp.text)

        css_resp = self.client.get("/css/style.css")
        self.assertEqual(css_resp.status_code, 200)

        js_resp = self.client.get("/js/app.js")
        self.assertEqual(js_resp.status_code, 200)
        self.assertIn("renderTicketInfo", js_resp.text)

        api_resp = self.client.get("/api")
        self.assertEqual(api_resp.status_code, 200)
        self.assertEqual(api_resp.json()["status"], "API is running")

    def test_ticket_creation_tracking_and_status_workflow(self):
        # Empty / whitespace message rejected
        bad_resp = self.client.post("/api/tickets", json={"message": "   "})
        self.assertEqual(bad_resp.status_code, 422)

        # Create ticket and verify department routing
        create_resp = self.client.post(
            "/api/tickets",
            json={"message": "Hostel Wi-Fi is not working in block B"},
        )
        self.assertEqual(create_resp.status_code, 200)
        created = create_resp.json()
        self.assertTrue(created["ticket_id"].startswith("CC-"))
        self.assertEqual(created["status"], "Open")
        self.assertEqual(created["department"], "IT Support Department")

        ticket_id = created["ticket_id"]

        # Track ticket using lowercase ID to verify normalization
        track_resp = self.client.get(f"/api/tickets/{ticket_id.lower()}")
        self.assertEqual(track_resp.status_code, 200)
        self.assertEqual(track_resp.json()["ticket_id"], ticket_id)

        # Update through all allowed statuses including Pending and admin_note
        for new_status in ("Pending", "In Progress", "Resolved"):
            update_resp = self.client.put(
                f"/api/tickets/{ticket_id}/status",
                json={"status": new_status, "admin_note": f"Handled under {new_status}"},
            )
            self.assertEqual(update_resp.status_code, 200)
            self.assertEqual(update_resp.json()["status"], new_status)
            self.assertEqual(update_resp.json()["admin_note"], f"Handled under {new_status}")

        # Verify persisted admin_note when tracking
        tracked = self.client.get(f"/api/tickets/{ticket_id}")
        self.assertEqual(tracked.status_code, 200)
        self.assertEqual(tracked.json()["admin_note"], "Handled under Resolved")

        # Invalid status rejected
        invalid_status = self.client.put(
            f"/api/tickets/{ticket_id}/status",
            json={"status": "Archived"},
        )
        self.assertEqual(invalid_status.status_code, 400)

        # Unknown ticket returns 404
        missing = self.client.get("/api/tickets/CC-DOESNOTEXIST")
        self.assertEqual(missing.status_code, 404)

        # List tickets includes created ticket
        all_resp = self.client.get("/api/tickets")
        self.assertEqual(all_resp.status_code, 200)
        self.assertEqual(len(all_resp.json()), 1)

    def test_department_classification_rules(self):
        cases = {
            "When is my exam hall ticket released?": "Examination Department",
            "Need help with scholarship fee payment": "Accounts Department",
            "How do I apply for attendance leave?": "Academic Department",
            "Campus wifi network is slow": "IT Support Department",
            "Need to renew my library book": "Library Department",
            "Hostel room fan is broken": "Hostel Administration",
            "How to get a bonafide certificate?": "Admissions Office",
            "General query about campus map": "General Administration",
        }
        for msg, expected_dept in cases.items():
            with self.subTest(msg=msg):
                self.assertEqual(ticket_manager.classify_department(msg), expected_dept)

    def test_ai_chat_rag_and_ollama_error_handling(self):
        # Blank message rejected
        bad_chat = self.client.post("/api/ai/chat", json={"message": "   "})
        self.assertEqual(bad_chat.status_code, 422)

        # Mock ChromaDB collection + Ollama embed & chat endpoints
        mock_collection = MagicMock()
        mock_collection.count.return_value = 2
        mock_collection.query.return_value = {
            "documents": [[
                "Students must maintain 75% attendance.",
                "Students should submit a leave request to their class advisor.",
            ]],
            "metadatas": [[
                {"source": "college_information.pdf"},
                {"source": "college_faq.txt"},
            ]],
        }

        embed_response = MagicMock()
        embed_response.json.return_value = {"embeddings": [[0.1] * 768]}
        embed_response.raise_for_status.return_value = None

        chat_response = MagicMock()
        chat_response.json.return_value = {
            "message": {"content": "You need at least 75% attendance."}
        }
        chat_response.raise_for_status.return_value = None

        recorded_calls = []

        def fake_post(url, json=None, timeout=None):
            recorded_calls.append((url, json))
            if url.endswith("/api/embed"):
                return embed_response
            if url.endswith("/api/chat"):
                return chat_response
            raise AssertionError(f"Unexpected URL: {url}")

        with patch.object(search, "get_collection", return_value=mock_collection), \
             patch.object(requests, "post", side_effect=fake_post):
            resp = self.client.post(
                "/api/ai/chat",
                json={"message": "What is the minimum attendance requirement?"},
            )

        self.assertEqual(resp.status_code, 200)
        payload = resp.json()
        self.assertEqual(payload["answer"], "You need at least 75% attendance.")
        self.assertEqual(payload["sources"], ["college_information.pdf", "college_faq.txt"])
        self.assertEqual(recorded_calls[0][1]["model"], "nomic-embed-text")
        self.assertEqual(recorded_calls[1][1]["model"], "llama3.2:3b")

        # Simulate Ollama unreachable -> clean 503
        with patch.object(search, "get_collection", return_value=mock_collection), \
             patch.object(
                 search.requests,
                 "post",
                 side_effect=requests.exceptions.ConnectionError("Ollama down"),
             ):
            err_resp = self.client.post("/api/ai/chat", json={"message": "Library hours?"})
        self.assertEqual(err_resp.status_code, 503)

    def test_health_endpoint_structure(self):
        with patch.object(main.requests, "get", side_effect=requests.exceptions.ConnectionError("down")):
            resp = self.client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("status", data)
        self.assertIn("database", data)
        self.assertIn("rag", data)
        self.assertIn("ollama", data)
        self.assertTrue(data["database"]["available"])

    def test_ingest_collects_both_document_folders(self):
        documents, metadatas, _, files = ingest.collect_documents()
        sources = {m["source"] for m in metadatas}
        self.assertIn("college_faq.txt", sources)
        self.assertIn("college_information.pdf", sources)
        self.assertIn("college_information.pdf", files)
        self.assertGreater(len(documents), 2)

    def test_rag_documents_and_upload_validation(self):
        docs_resp = self.client.get("/api/rag/documents")
        self.assertEqual(docs_resp.status_code, 200)
        data = docs_resp.json()
        names = {d["filename"] for d in data["documents"]}
        self.assertIn("college_faq.txt", names)
        self.assertIn("college_information.pdf", names)

        # Unsupported extension rejected
        bad_upload = self.client.post(
            "/api/rag/upload",
            files={"file": ("malware.exe", b"not allowed", "application/octet-stream")},
        )
        self.assertEqual(bad_upload.status_code, 400)

        # Ingest endpoint mocked cleanly
        with patch.object(main, "ingest_documents", return_value={"chunks_stored": 6, "files": ["college_faq.txt", "college_information.pdf"]}):
            ingest_resp = self.client.post("/api/rag/ingest")
        self.assertEqual(ingest_resp.status_code, 200)
        self.assertEqual(ingest_resp.json()["chunks_stored"], 6)


if __name__ == "__main__":
    unittest.main()
