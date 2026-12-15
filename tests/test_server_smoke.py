import http.client
import io
import json
import os
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import audio_db
import sync_server as srv
import manage_user
from safe_xml import SafeXMLError, safe_xml_fromstring


class SelfLearnerSyncServerSmokeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.user_dir = self.base / "user"
        self.decks_dir = self.base / "decks"
        self.tokens_path = self.base / "config" / "tokens.json"
        self.user_dir.mkdir(parents=True, exist_ok=True)
        self.decks_dir.mkdir(parents=True, exist_ok=True)

        self._orig_env = dict(os.environ)
        os.environ["SELFLEARNER_ALLOW_PRIVATE_HOSTS"] = "1"
        os.environ["SELFLEARNER_AUTH_REQUIRED"] = "1"
        os.environ["SELFLEARNER_ADMIN_USERS"] = "admin"

        self._orig_data_dir = srv.DATA_DIR
        self._orig_user_dir = srv.USER_DIR
        self._orig_decks_dir = srv.DECKS_DIR
        self._orig_media_dir = srv.APKG_MEDIA_DIR
        self._orig_media_dir_path = srv.APKG_MEDIA_DIR_PATH
        self._orig_tokens_path = srv.TOKENS_PATH
        self._orig_manage_data_dir = manage_user.DATA_DIR
        self._orig_manage_user_dir = manage_user.USER_DIR
        self._orig_manage_tokens_path = manage_user.TOKENS_PATH
        self._orig_adb_data_dir = audio_db.DATA_DIR
        self._orig_adb_db_path = audio_db.DB_PATH

        srv.DATA_DIR = self.base
        srv.USER_DIR = self.user_dir
        srv.DECKS_DIR = self.decks_dir
        srv.APKG_MEDIA_DIR = str(self.base / "audio" / "apkg_media")
        srv.APKG_MEDIA_DIR_PATH = self.base / "audio" / "apkg_media"
        srv.TOKENS_PATH = self.tokens_path
        manage_user.DATA_DIR = self.base
        manage_user.USER_DIR = self.user_dir
        manage_user.TOKENS_PATH = self.tokens_path
        audio_db.DATA_DIR = self.base
        audio_db.DB_PATH = self.base / "audio_reuse.sqlite"

        manage_user.add_user("alice", exist_ok=True)
        manage_user.add_user("bob", exist_ok=True)
        manage_user.set_user_password("alice", "correct-horse-battery", tokens_path=self.tokens_path)
        manage_user.set_user_password("bob", "another-secret-pw", tokens_path=self.tokens_path)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), srv.SelfLearnerSyncHandler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        srv.DATA_DIR = self._orig_data_dir
        srv.USER_DIR = self._orig_user_dir
        srv.DECKS_DIR = self._orig_decks_dir
        srv.APKG_MEDIA_DIR = self._orig_media_dir
        srv.APKG_MEDIA_DIR_PATH = self._orig_media_dir_path
        srv.TOKENS_PATH = self._orig_tokens_path
        manage_user.DATA_DIR = self._orig_manage_data_dir
        manage_user.USER_DIR = self._orig_manage_user_dir
        manage_user.TOKENS_PATH = self._orig_manage_tokens_path
        audio_db.DATA_DIR = self._orig_adb_data_dir
        audio_db.DB_PATH = self._orig_adb_db_path
        os.environ.clear()
        os.environ.update(self._orig_env)
        self.tmp.cleanup()

    def _req(self, method: str, path: str, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        req_headers = {"Host": f"127.0.0.1:{self.port}"}
        if headers:
            req_headers.update(headers)
        payload = None
        if body is not None:
            payload = json.dumps(body).encode("utf-8")
            req_headers.setdefault("Content-Type", "application/json")
        conn.request(method, path, body=payload, headers=req_headers)
        resp = conn.getresponse()
        raw = resp.read()
        conn.close()
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except Exception:
            parsed = raw.decode("utf-8", errors="replace")
        return resp.status, dict(resp.getheaders()), parsed

    def test_healthz_and_dns_rebinding_host_defense(self) -> None:
        status, _hdrs, data = self._req("GET", "/healthz")
        self.assertEqual(status, 200)
        self.assertTrue(data.get("ok"))

        # Untrusted public Host header must be rejected with 403
        status_bad, _, err = self._req("GET", "/healthz", headers={"Host": "evil.example.com"})
        self.assertEqual(status_bad, 403)
        self.assertEqual(err.get("error"), "forbidden_host")

        # Private RFC1918 LAN IP is accepted when SELFLEARNER_ALLOW_PRIVATE_HOSTS=1
        status_lan, _, data_lan = self._req("GET", "/healthz", headers={"Host": "192.168.1.42:8091"})
        self.assertEqual(status_lan, 200)
        self.assertTrue(data_lan.get("ok"))

    def test_password_auth_progress_sync_idor_and_logout(self) -> None:
        # Unauthenticated request must return 401
        status_unauth, _, _ = self._req("GET", "/api/user/alice")
        self.assertEqual(status_unauth, 401)

        # Login via bare /api/auth/login (no /SelfLearner prefix needed)
        status_login, _, login_data = self._req(
            "POST",
            "/api/auth/login",
            body={"username": "alice", "password": "correct-horse-battery"},
        )
        self.assertEqual(status_login, 200)
        token = login_data["token"]
        auth = {"Authorization": f"Bearer {token}"}

        # IDOR protection: alice cannot access bob's progress
        status_idor, _, _ = self._req("GET", "/api/user/bob", headers=auth)
        self.assertEqual(status_idor, 403)

        # Save and fetch alice's progress
        status_put, _, saved = self._req(
            "PUT",
            "/api/user/alice",
            body={
                "user": "alice",
                "cards": {
                    "w_001": {
                        "interval": 6,
                        "easeFactor": 2.5,
                        "reps": 2,
                        "lapses": 0,
                        "state": "review",
                        "dueDate": "2026-12-20T00:00:00Z",
                        "lastReviewed": "2026-12-15T00:00:00Z",
                    }
                },
                "starred": ["w_001"],
                "stats": {"totalReviews": 2, "quizCorrect": 1, "quizTotal": 1},
            },
            headers=auth,
        )
        self.assertEqual(status_put, 200)
        self.assertIn("w_001", saved["cards"])

        # Dual reset clears alice's server progress
        status_reset, _, reset_data = self._req(
            "POST",
            "/api/user/alice/reset-progress",
            body={"confirm": True},
            headers=auth,
        )
        self.assertEqual(status_reset, 200)
        self.assertTrue(reset_data.get("ok"))
        self.assertEqual(reset_data["userState"]["cards"], {})

        # Logout revokes the session token immediately
        status_logout, _, _ = self._req("POST", "/api/auth/logout", body={}, headers=auth)
        self.assertEqual(status_logout, 200)
        status_after, _, _ = self._req("GET", "/api/user/alice", headers=auth)
        self.assertEqual(status_after, 401)

    def test_safe_xml_rejects_xxe_and_doctype(self) -> None:
        xxe = '<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><root>&xxe;</root>'
        with self.assertRaises(SafeXMLError):
            safe_xml_fromstring(xxe)

    def test_apkg_magic_byte_import_and_disabled_export(self) -> None:
        status_login, _, login_data = self._req(
            "POST",
            "/api/auth/login",
            body={"username": "alice", "password": "correct-horse-battery"},
        )
        self.assertEqual(status_login, 200)
        token = login_data["token"]
        auth = {"Authorization": f"Bearer {token}"}

        # Export endpoint returns 501 (build_apkg exporter removed)
        status_exp, _, exp_data = self._req("GET", "/api/user/alice/export-apkg", headers=auth)
        self.assertEqual(status_exp, 501)
        self.assertEqual(exp_data.get("error"), "export_apkg_not_supported")

        # Build a synthetic .apkg with a collection.sqlite2 SQLite DB (no brand name in extension)
        db_file = self.base / "tmp_col.sqlite"
        conn = sqlite3.connect(str(db_file))
        now_sec = int(time.time())
        decks_json = json.dumps({"1": {"id": 1, "name": "Demo Package"}})
        models_json = json.dumps({"100": {"id": 100, "name": "Basic", "flds": [{"name": "Word"}, {"name": "Meaning"}]}})
        conn.executescript(
            """
            CREATE TABLE col (id INTEGER PRIMARY KEY, crt INTEGER, decks TEXT, models TEXT);
            CREATE TABLE notes (id INTEGER PRIMARY KEY, guid TEXT, mid INTEGER, flds TEXT, sfld TEXT, tags TEXT DEFAULT '');
            CREATE TABLE cards (id INTEGER PRIMARY KEY, nid INTEGER, did INTEGER, mod INTEGER, type INTEGER, queue INTEGER, due INTEGER, ivl INTEGER, factor INTEGER, reps INTEGER, lapses INTEGER, flags INTEGER DEFAULT 0);
            CREATE TABLE revlog (id INTEGER PRIMARY KEY, cid INTEGER, ease INTEGER, ivl INTEGER, factor INTEGER);
            """
        )
        conn.execute("INSERT INTO col VALUES (1, ?, ?, ?)", (now_sec - 86400 * 30, decks_json, models_json))
        conn.execute("INSERT INTO notes VALUES (10, 'guid-alpha', 100, 'ubiquitous\x1f無所不在的', 'ubiquitous', '')")
        conn.execute("INSERT INTO cards VALUES (20, 10, 1, ?, 2, 2, 35, 7, 2500, 3, 0, 0)", (now_sec,))
        conn.commit()
        conn.close()

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.write(db_file, "collection.db21")
            zf.writestr("media", "{}")
        apkg_bytes = buf.getvalue()

        http_conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        http_conn.request(
            "POST",
            "/api/user/alice/import-apkg?conflictPolicy=overwrite_imported",
            body=apkg_bytes,
            headers={
                "Host": f"127.0.0.1:{self.port}",
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/octet-stream",
            },
        )
        resp = http_conn.getresponse()
        raw = resp.read()
        http_conn.close()
        self.assertEqual(resp.status, 200, raw.decode("utf-8", errors="replace"))
        parsed = json.loads(raw.decode("utf-8"))
        self.assertEqual(parsed.get("totalPackageCards"), 1)
        self.assertEqual(parsed.get("conflictPolicy"), "overwrite_imported")
        self.assertEqual(parsed.get("appliedCards"), 1)


if __name__ == "__main__":
    unittest.main()
