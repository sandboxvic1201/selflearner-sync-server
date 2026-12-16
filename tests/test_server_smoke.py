import email.message
import http.client
import io
import json
import os
import socket
import sqlite3
import stat
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import audio_db
import import_training_list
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

        with srv._LOGIN_RATE_LOCK:
            srv._LOGIN_ATTEMPTS_IP.clear()
            srv._LOGIN_ATTEMPTS_IP_USER.clear()
            srv._LOGIN_ATTEMPTS_USER.clear()
        with srv._DECK_CACHE_LOCK:
            srv._DECK_CACHE.clear()
        srv._invalidate_tokens_cache()

        self.server = srv.BoundedThreadingHTTPServer(("127.0.0.1", 0), srv.SelfLearnerSyncHandler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        with srv._LOGIN_RATE_LOCK:
            srv._LOGIN_ATTEMPTS_IP.clear()
            srv._LOGIN_ATTEMPTS_IP_USER.clear()
            srv._LOGIN_ATTEMPTS_USER.clear()
        with srv._DECK_CACHE_LOCK:
            srv._DECK_CACHE.clear()
        srv._invalidate_tokens_cache()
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

    def _login_token(self, username: str, password: str) -> str:
        status, _hdrs, data = self._req(
            "POST",
            "/api/auth/login",
            body={"username": username, "password": password},
        )
        self.assertEqual(status, 200)
        return data["token"]

    def test_google_sheet_csv_crlf_header_injection_stripped(self) -> None:
        token = self._login_token("alice", "correct-horse-battery")
        auth = {"Authorization": f"Bearer {token}"}
        evil_tab = "Sheet1\r\nX-Injected: pwned\nSet-Cookie: evil=1\x00\x7f"
        with mock.patch.object(
            import_training_list,
            "fetch_google_sheet_tab_csv",
            return_value=("word\nabandon\n", evil_tab),
        ):
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
            conn.request(
                "GET",
                "/api/google-sheet-csv?url=https://docs.google.com/spreadsheets/d/12345678901234567890/edit",
                headers={"Host": f"127.0.0.1:{self.port}", **auth},
            )
            resp = conn.getresponse()
            raw_headers = resp.getheaders()
            body = resp.read().decode("utf-8")
            conn.close()

        self.assertEqual(resp.status, 200)
        self.assertIn("abandon", body)
        hdr_map = {k.lower(): v for k, v in raw_headers}
        self.assertNotIn("x-injected", hdr_map)
        self.assertNotIn("set-cookie", hdr_map)
        self.assertIn("x-sheet-tab", hdr_map)
        self.assertNotIn("\r", hdr_map["x-sheet-tab"])
        self.assertNotIn("\n", hdr_map["x-sheet-tab"])
        self.assertEqual(hdr_map.get("cache-control"), "no-store")
        self.assertEqual(hdr_map.get("x-content-type-options"), "nosniff")

    def test_negative_chunk_size_and_trailer_cap_rejected(self) -> None:
        handler = srv.SelfLearnerSyncHandler.__new__(srv.SelfLearnerSyncHandler)
        hdrs = email.message.Message()
        hdrs["Transfer-Encoding"] = "chunked"
        handler.headers = hdrs
        handler.close_connection = False
        handler.rfile = io.BytesIO(b"-1\r\nhello\r\n0\r\n\r\n")
        with self.assertRaises(ValueError):
            handler.stream_body_to_temp(max_bytes=1024)
        self.assertTrue(handler.close_connection)

        # >32 trailer lines must also be rejected cleanly
        handler2 = srv.SelfLearnerSyncHandler.__new__(srv.SelfLearnerSyncHandler)
        handler2.headers = hdrs
        handler2.close_connection = False
        trailers = b"X-Trailer: val\r\n" * 33
        handler2.rfile = io.BytesIO(b"1\r\na\r\n0\r\n" + trailers + b"\r\n")
        with self.assertRaises(ValueError):
            handler2.stream_body_to_temp(max_bytes=1024)
        self.assertTrue(handler2.close_connection)

    def test_duplicate_content_length_and_mixed_te_cl_rejected_400(self) -> None:
        raw_dup_cl = (
            f"POST /api/auth/login HTTP/1.1\r\n"
            f"Host: 127.0.0.1:{self.port}\r\n"
            f"Content-Type: application/json\r\n"
            f"Content-Length: 2\r\n"
            f"Content-Length: 2\r\n"
            f"\r\n"
            f"{{}}"
        ).encode("ascii")
        with socket.create_connection(("127.0.0.1", self.port), timeout=5) as sock:
            sock.sendall(raw_dup_cl)
            resp_bytes = sock.recv(4096)
        resp_text = resp_bytes.decode("utf-8", errors="replace")
        self.assertTrue(resp_text.startswith("HTTP/1.1 400"), resp_text)
        self.assertIn("Connection: close", resp_text)

        raw_mixed = (
            f"POST /api/auth/login HTTP/1.1\r\n"
            f"Host: 127.0.0.1:{self.port}\r\n"
            f"Transfer-Encoding: chunked\r\n"
            f"Content-Length: 5\r\n"
            f"\r\n"
            f"0\r\n\r\n"
        ).encode("ascii")
        with socket.create_connection(("127.0.0.1", self.port), timeout=5) as sock:
            sock.sendall(raw_mixed)
            resp_bytes2 = sock.recv(4096)
        resp_text2 = resp_bytes2.decode("utf-8", errors="replace")
        self.assertTrue(resp_text2.startswith("HTTP/1.1 400"), resp_text2)
        self.assertIn("Connection: close", resp_text2)

    def test_xlsx_huge_column_index_and_cumulative_budget_rejected(self) -> None:
        ns_main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
        ns_r = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
        wb_xml = (
            f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<workbook xmlns="{ns_main}" xmlns:r="{ns_r}">'
            f'<sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets>'
            f'</workbook>'
        )
        rels_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Target="worksheets/sheet1.xml"/>'
            '</Relationships>'
        )
        ws_evil = (
            f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<worksheet xmlns="{ns_main}"><sheetData>'
            f'<row r="1"><c r="ZZZZZZZZZZ1"><v>1</v></c></row>'
            f'</sheetData></worksheet>'
        )
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("xl/workbook.xml", wb_xml)
            zf.writestr("xl/_rels/workbook.xml.rels", rels_xml)
            zf.writestr("xl/worksheets/sheet1.xml", ws_evil)

        with self.assertRaises(ValueError) as ctx:
            import_training_list.xlsx_bytes_to_tab_csv(buf.getvalue())
        self.assertIn("16384", str(ctx.exception))

        # Cumulative remaining_bytes budget across members
        ws_ok = (
            f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<worksheet xmlns="{ns_main}"><sheetData>'
            f'<row r="1"><c r="A1" t="inlineStr"><is><t>{"x" * 200}</t></is></c></row>'
            f'</sheetData></worksheet>'
        )
        buf2 = io.BytesIO()
        with zipfile.ZipFile(buf2, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("xl/workbook.xml", wb_xml)
            zf.writestr("xl/_rels/workbook.xml.rels", rels_xml)
            zf.writestr("xl/worksheets/sheet1.xml", ws_ok)

        orig_limit = import_training_list.MAX_XLSX_UNCOMPRESSED_BYTES
        try:
            # Each file is <500 bytes, but combined exceeds 600 bytes
            import_training_list.MAX_XLSX_UNCOMPRESSED_BYTES = 600
            with self.assertRaises(ValueError):
                import_training_list.xlsx_bytes_to_tab_csv(buf2.getvalue())
        finally:
            import_training_list.MAX_XLSX_UNCOMPRESSED_BYTES = orig_limit

    def test_safe_xml_enforces_max_attributes(self) -> None:
        ok_attrs = " ".join(f'a{i}="1"' for i in range(128))
        el = safe_xml_fromstring(f"<root {ok_attrs}/>")
        self.assertEqual(len(el.attrib), 128)

        too_many = " ".join(f'a{i}="1"' for i in range(129))
        with self.assertRaises(SafeXMLError):
            safe_xml_fromstring(f"<root {too_many}/>")

    def test_client_ip_cf_spoofing_ignored_and_ipv6_64_rate_limit(self) -> None:
        def _fake_handler(peer_ip: str, headers_dict: dict[str, str]):
            h = srv.SelfLearnerSyncHandler.__new__(srv.SelfLearnerSyncHandler)
            h.client_address = (peer_ip, 54321)
            msg = email.message.Message()
            for k, v in headers_dict.items():
                msg[k] = v
            h.headers = msg
            return h

        os.environ["SELFLEARNER_TRUST_CF_HEADER"] = "0"
        os.environ["SELFLEARNER_TRUSTED_PROXIES"] = "127.0.0.1,::1,::ffff:127.0.0.1"

        # Default SELFLEARNER_TRUST_CF_HEADER=0 MUST ignore CF-Connecting-IP spoofing
        h_cf = _fake_handler("127.0.0.1", {"CF-Connecting-IP": "203.0.113.99"})
        self.assertEqual(srv._extract_client_ip(h_cf), "127.0.0.1")

        # Rightmost non-trusted X-Forwarded-For entry wins (ignores attacker-prepended left IP)
        h_xff = _fake_handler("127.0.0.1", {"X-Forwarded-For": "9.9.9.9, 198.51.100.42, 127.0.0.1"})
        self.assertEqual(srv._extract_client_ip(h_xff), "198.51.100.42")

        # Untrusted peer cannot spoof any proxy headers even if CF trust is enabled
        os.environ["SELFLEARNER_TRUST_CF_HEADER"] = "1"
        h_untrusted = _fake_handler(
            "198.51.100.7",
            {"CF-Connecting-IP": "203.0.113.1", "X-Real-IP": "203.0.113.2", "X-Forwarded-For": "203.0.113.3"},
        )
        self.assertEqual(srv._extract_client_ip(h_untrusted), "198.51.100.7")

        # Trusted peer with SELFLEARNER_TRUST_CF_HEADER=1 accepts CF-Connecting-IP
        self.assertEqual(srv._extract_client_ip(h_cf), "203.0.113.99")
        os.environ["SELFLEARNER_TRUST_CF_HEADER"] = "0"

        # IPv4-mapped IPv6 is stripped to IPv4
        self.assertEqual(srv._canonicalize_client_ip("::ffff:203.0.113.5"), "203.0.113.5")

        # IPv6 addresses in the same /64 share one rate-limit bucket
        h_v6_a = _fake_handler("127.0.0.1", {"X-Real-IP": "2001:db8:abcd:0001::1"})
        h_v6_b = _fake_handler("127.0.0.1", {"X-Real-IP": "2001:db8:abcd:0001::ffff"})
        self.assertEqual(srv._extract_client_ip(h_v6_a), "2001:db8:abcd:1::/64")
        self.assertEqual(srv._extract_client_ip(h_v6_b), "2001:db8:abcd:1::/64")

        for i in range(srv.LOGIN_MAX_PER_IP_USER_5MIN):
            ok = srv._check_login_rate_limit(f"2001:db8:abcd:1::{i + 1:x}", "alice")
            self.assertTrue(ok)
        # Rotating to a brand-new host suffix in the same /64 must still be blocked
        self.assertFalse(srv._check_login_rate_limit("2001:db8:abcd:1::dead:beef", "alice"))

    def test_reserved_usernames_pbkdf2_and_user_file_permissions(self) -> None:
        for reserved in ("user", "users", "decks", "audio", "config", "tests", "api", "selflearner", "healthz", "static"):
            with self.assertRaises(ValueError):
                manage_user.validate_username(reserved)

        self.assertEqual(
            manage_user.parse_admin_users("admin, ../evil, decks, alice"),
            {"admin", "alice"},
        )
        self.assertEqual(manage_user.PBKDF2_ITERATIONS, 600_000)
        legacy_hash = manage_user.hash_password("legacy-secret-pw", iterations=260_000)
        self.assertTrue(manage_user.verify_password("legacy-secret-pw", legacy_hash))

        alice_mode = stat.S_IMODE((self.user_dir / "alice.json").stat().st_mode)
        self.assertEqual(alice_mode, 0o600)

    def test_private_deck_title_isolation_and_reserved_deck_suffixes(self) -> None:
        alice_tok = self._login_token("alice", "correct-horse-battery")
        bob_tok = self._login_token("bob", "another-secret-pw")
        alice_auth = {"Authorization": f"Bearer {alice_tok}"}
        bob_auth = {"Authorization": f"Bearer {bob_tok}"}

        # Alice creates a private deck
        st_a, _, deck_a = self._req(
            "POST",
            "/api/decks",
            body={"title": "Secret Notes", "visibility": "private"},
            headers=alice_auth,
        )
        self.assertEqual(st_a, 201)

        # Bob creates a deck with the exact same title -> must succeed (201) and NOT leak Alice's private deck
        st_b, _, deck_b = self._req(
            "POST",
            "/api/decks",
            body={"title": "Secret Notes", "visibility": "private"},
            headers=bob_auth,
        )
        self.assertEqual(st_b, 201)
        self.assertNotEqual(deck_a["id"], deck_b["id"])

        # Alice creating a duplicate of her own deck still returns 409
        st_a_dup, _, err_dup = self._req(
            "POST",
            "/api/decks",
            body={"title": "Secret Notes", "visibility": "private"},
            headers=alice_auth,
        )
        self.assertEqual(st_a_dup, 409)
        self.assertEqual(err_dup.get("existingDeckId"), deck_a["id"])

        # Protected suffixes _priority and _lemmas rejected in POST and PUT
        for bad_id in ("custom_priority", "custom_lemmas"):
            st_post, _, _ = self._req(
                "POST",
                "/api/decks",
                body={"title": f"Bad {bad_id}", "id": bad_id},
                headers=alice_auth,
            )
            self.assertEqual(st_post, 400)
            st_put, _, _ = self._req(
                "PUT",
                f"/api/decks/{bad_id}",
                body={"title": f"Bad {bad_id}", "words": []},
                headers=alice_auth,
            )
            self.assertEqual(st_put, 400)

    def test_apkg_rejects_sqlite_view_and_does_not_fanout_split_senses(self) -> None:
        token = self._login_token("alice", "correct-horse-battery")

        # 1. Malicious .apkg with a SQLite VIEW named 'cards' must be rejected with 400
        db_evil = self.base / "evil_view.sqlite"
        conn = sqlite3.connect(str(db_evil))
        conn.executescript(
            """
            CREATE TABLE col (id INTEGER PRIMARY KEY, crt INTEGER, decks TEXT, models TEXT);
            CREATE TABLE notes (id INTEGER PRIMARY KEY, guid TEXT, mid INTEGER, flds TEXT, sfld TEXT, tags TEXT DEFAULT '');
            CREATE VIEW cards AS SELECT 1 AS id, 1 AS nid, 1 AS did, 0 AS mod, 0 AS type, 0 AS queue, 0 AS due, 0 AS ivl, 2500 AS factor, 0 AS reps, 0 AS lapses, 0 AS flags;
            """
        )
        conn.commit()
        conn.close()
        buf_evil = io.BytesIO()
        with zipfile.ZipFile(buf_evil, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.write(db_evil, "collection.sqlite2")
        http_conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        http_conn.request(
            "POST",
            "/api/user/alice/import-apkg",
            body=buf_evil.getvalue(),
            headers={
                "Host": f"127.0.0.1:{self.port}",
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/octet-stream",
            },
        )
        resp_evil = http_conn.getresponse()
        resp_evil.read()
        http_conn.close()
        self.assertEqual(resp_evil.status, 400)

        # 2. _select_primary_wids prevents fanning progress onto split _s2/_b sense children
        split_deck = {
            "id": "split_demo",
            "title": "Split Demo",
            "owner": "alice",
            "visibility": "private",
            "words": [
                {"id": "split_demo_001", "word": "bank", "meaningZh": "銀行"},
                {"id": "split_demo_001_s2", "word": "bank", "meaningZh": "河岸"},
                {"id": "split_demo_001_b", "word": "bank", "meaningZh": "傾斜"},
            ],
        }
        (self.decks_dir / "split_demo.json").write_text(json.dumps(split_deck), encoding="utf-8")

        db_split = self.base / "split_col.sqlite"
        conn2 = sqlite3.connect(str(db_split))
        now_sec = int(time.time())
        conn2.executescript(
            """
            CREATE TABLE col (id INTEGER PRIMARY KEY, crt INTEGER, decks TEXT, models TEXT);
            CREATE TABLE notes (id INTEGER PRIMARY KEY, guid TEXT, mid INTEGER, flds TEXT, sfld TEXT, tags TEXT DEFAULT '');
            CREATE TABLE cards (id INTEGER PRIMARY KEY, nid INTEGER, did INTEGER, mod INTEGER, type INTEGER, queue INTEGER, due INTEGER, ivl INTEGER, factor INTEGER, reps INTEGER, lapses INTEGER, flags INTEGER DEFAULT 0);
            """
        )
        conn2.execute("INSERT INTO col VALUES (1, ?, '{}', '{}')", (now_sec - 86400 * 30,))
        conn2.execute("INSERT INTO notes VALUES (10, 'guid-bank-ext', 100, 'bank\x1f銀行', 'bank', '')")
        conn2.execute("INSERT INTO cards VALUES (20, 10, 1, ?, 2, 2, 35, 10, 2500, 4, 0, 0)", (now_sec,))
        conn2.commit()
        conn2.close()
        buf_split = io.BytesIO()
        with zipfile.ZipFile(buf_split, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.write(db_split, "collection.sqlite2")

        res = srv.import_apkg_progress_for_user(
            "alice",
            buf_split.getvalue(),
            conflict_policy="overwrite_imported",
            progress_only=True,
        )
        self.assertIn("split_demo_001", res["importedCardIds"])
        self.assertNotIn("split_demo_001_s2", res["importedCardIds"])
        self.assertNotIn("split_demo_001_b", res["importedCardIds"])

    def test_audio_db_path_traversal_and_cache_control_dedup(self) -> None:
        p_bad1, _ = audio_db._resolve_deck_audio_path("../../etc/passwd")
        p_bad2, _ = audio_db._resolve_deck_audio_path("/audio/../../etc/passwd")
        self.assertIsNone(p_bad1)
        self.assertIsNone(p_bad2)

        # Login response must emit only a single Cache-Control header (no duplicate)
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        payload = json.dumps({"username": "alice", "password": "correct-horse-battery"}).encode("utf-8")
        conn.request(
            "POST",
            "/api/auth/login",
            body=payload,
            headers={"Host": f"127.0.0.1:{self.port}", "Content-Type": "application/json"},
        )
        resp = conn.getresponse()
        cc_headers = [v for k, v in resp.getheaders() if k.lower() == "cache-control"]
        resp.read()
        conn.close()
        self.assertEqual(resp.status, 200)
        self.assertEqual(len(cc_headers), 1)
        self.assertEqual(cc_headers[0], "no-store")

    def test_bounded_server_rejects_excess_connections_with_503(self) -> None:
        tiny_srv = srv.BoundedThreadingHTTPServer(("127.0.0.1", 0), srv.SelfLearnerSyncHandler, max_connections=1)
        tiny_port = tiny_srv.server_address[1]
        t = threading.Thread(target=tiny_srv.serve_forever, daemon=True)
        t.start()
        try:
            # Hold the single connection slot open (without finishing request)
            holder = socket.create_connection(("127.0.0.1", tiny_port), timeout=5)
            time.sleep(0.05)
            try:
                with socket.create_connection(("127.0.0.1", tiny_port), timeout=5) as second:
                    second.sendall(f"GET /healthz HTTP/1.1\r\nHost: 127.0.0.1:{tiny_port}\r\n\r\n".encode("ascii"))
                    reply = second.recv(1024).decode("ascii", errors="replace")
                self.assertTrue(reply.startswith("HTTP/1.1 503"), reply)
            finally:
                holder.close()
        finally:
            tiny_srv.shutdown()
            tiny_srv.server_close()


if __name__ == "__main__":
    unittest.main()
