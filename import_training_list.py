#!/usr/bin/env python3
"""
Import a zero-duplication Training List (`sourceDeckId: "en_freq_20k"`,
`sourceWordIds: [...]`, `words: []`) from either:
  1. A Google Spreadsheet URL / ID + optional `--tab <sheet tab name>`
     (tries public gviz/export CSV first; falls back automatically to
     authenticated Google Drive XLSX export via ~/.config/gdrive-mcp/ OAuth), OR
  2. A local CSV/TSV file (`--csv <path>`).
"""
from __future__ import annotations

import argparse
import base64
import csv
import io
import ipaddress
import json
import os
import posixpath
import re
import shutil
import socket
import ssl
import subprocess
import tempfile
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from safe_xml import SafeXMLElement, SafeXMLError, safe_xml_fromstring

_HERE = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("SELFLEARNER_DATA_DIR", str(_HERE))).resolve()
_GDRIVE_MODULES_ENV = os.environ.get("GDRIVE_MCP_MODULES", "").strip()
GDRIVE_MODULES_DIR = Path(_GDRIVE_MODULES_ENV) if _GDRIVE_MODULES_ENV else None
SPREADSHEET_ID_RE = re.compile(r"/spreadsheets/d/([A-Za-z0-9_-]{12,128})")
GID_RE = re.compile(r"(?:[?#&]|^)gid=([0-9]+)")
BARE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{20,128}$")
COL_REF_RE = re.compile(r"^([A-Za-z]+)")
MAX_REMOTE_SHEET_BYTES = 10 * 1024 * 1024
MAX_XLSX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
_ALLOWED_GOOGLE_SHEET_HOSTS = ("docs.google.com", "sheets.googleapis.com")
_ALLOWED_GOOGLE_SHEET_SUFFIXES = (".googleusercontent.com", ".docs.google.com")

ID_HEADERS = {"word_db_id", "wordid", "word_id", "source_word_id", "sourcewordid", "id"}
WORD_HEADERS = {"word", "headword", "matched_headword", "source_word", "vocab", "vocabulary", "term", "front", "english", "單字", "英文"}
INCLUDE_HEADERS = {"in_word_database", "include", "selected", "enabled", "download", "勾選", "是否收錄"}
OTHER_KNOWN_HEADERS = {
    "pos", "phonetic", "pron_key", "meaning_zh", "meaning_en",
    "example_en", "example_zh", "freq_rank", "unit", "match_type",
    "詞性", "音標", "中文", "中文解釋", "釋義", "例句",
}
FALSE_VALUES = {"no", "false", "0", "n", "skip", "否", "x", "✗", "✕"}


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", str(text or ""))
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def write_json_atomic(path: Path, data: dict, compact: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = (
        json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        if compact
        else (json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    )
    fd, tmp_name = tempfile.mkstemp(prefix=f".tmp_{path.stem}_", suffix=".json", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(encoded)
        os.chmod(tmp_name, 0o644)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def _safe_xml_fromstring(data: bytes) -> SafeXMLElement:
    return safe_xml_fromstring(data, max_bytes=MAX_XLSX_UNCOMPRESSED_BYTES)


def _is_global_public_ip(ip_str: str) -> bool:
    clean = (ip_str or "").strip().split("%", 1)[0]
    if not clean:
        return False
    ip = ipaddress.ip_address(clean)
    if getattr(ip, "ipv4_mapped", None) is not None:
        ip = ip.ipv4_mapped
    return bool(
        ip.is_global
        and not (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        )
    )


def _validate_google_sheet_url(url: str) -> str:
    """Validate Google Sheets HTTPS URL against host allow-list and resolved public IPs (SSRF defense)."""
    clean_url = (url or "").strip()
    if not clean_url or any(ord(ch) < 32 for ch in clean_url):
        raise ValueError("Invalid URL characters")
    parsed = urllib.parse.urlparse(clean_url)
    if parsed.scheme.lower() != "https":
        raise ValueError("Only https:// Google Sheets URLs are allowed")
    if parsed.username or parsed.password:
        raise ValueError("URL credentials are not allowed")
    if parsed.port not in (None, 443):
        raise ValueError("Only standard HTTPS port 443 is allowed")
    host = (parsed.hostname or "").strip().rstrip(".").lower()
    if not host:
        raise ValueError("Missing URL hostname")
    host_ok = (host in _ALLOWED_GOOGLE_SHEET_HOSTS) or any(
        host.endswith(sfx) and len(host) > len(sfx) for sfx in _ALLOWED_GOOGLE_SHEET_SUFFIXES
    )
    if not host_ok:
        raise ValueError(f"Host {host!r} is not an allowed Google Sheets domain")

    try:
        infos = socket.getaddrinfo(host, parsed.port or 443, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError(f"Failed to resolve host {host!r}") from exc
    if not infos:
        raise ValueError(f"No IP addresses resolved for {host!r}")
    for _fam, _kind, _proto, _canon, sockaddr in infos:
        ip_raw = sockaddr[0] if isinstance(sockaddr, tuple) and sockaddr else ""
        if not _is_global_public_ip(str(ip_raw)):
            raise ValueError(f"Resolved non-public IP address for {host!r} rejected")
    return clean_url


class _SafeGoogleRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, max_redirects: int = 3) -> None:
        super().__init__()
        self.max_redirects = max_redirects
        self.redirect_count = 0

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        self.redirect_count += 1
        if self.redirect_count > self.max_redirects:
            raise ValueError(f"Exceeded max redirects ({self.max_redirects}) fetching Google Sheet")
        target = urllib.parse.urljoin(req.full_url, str(newurl))
        _validate_google_sheet_url(target)
        return super().redirect_request(req, fp, code, msg, headers, target)


def _safe_fetch_google_url(url: str, *, timeout: float = 15.0, max_bytes: int = MAX_REMOTE_SHEET_BYTES) -> str:
    validated = _validate_google_sheet_url(url)
    opener = urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=ssl.create_default_context()),
        _SafeGoogleRedirectHandler(max_redirects=3),
    )
    req = urllib.request.Request(validated, headers={"User-Agent": "Mozilla/5.0"})
    with opener.open(req, timeout=timeout) as resp:
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise ValueError("Remote Google Sheet CSV exceeds 10 MB limit")
            chunks.append(chunk)
    return b"".join(chunks).decode("utf-8-sig", errors="replace")


def parse_google_sheet_ref(raw: str) -> tuple[str | None, str | None, str | None]:
    """Return `(spreadsheet_id, gid, direct_csv_url)` from a URL or bare ID."""
    s = (raw or "").strip()
    if not s:
        return None, None, None
    if BARE_ID_RE.match(s):
        return s, None, None
    m = SPREADSHEET_ID_RE.search(s)
    if m:
        sid = m.group(1)
        gm = GID_RE.search(s)
        gid = gm.group(1) if gm else None
        return sid, gid, None
    if s.lower().startswith("https://") or s.lower().startswith("http://"):
        return None, None, s
    return None, None, None


def _looks_like_html(text: str) -> bool:
    low = text[:1024].lstrip().lower()
    return low.startswith("<!doctype html") or low.startswith("<html") or "accounts.google.com" in low


def _col_letters_to_idx(letters: str) -> int:
    idx = 0
    for ch in letters.upper():
        idx = idx * 26 + (ord(ch) - 64)
    return max(0, idx - 1)


def xlsx_bytes_to_tab_csv(xlsx_bytes: bytes, tab_name: str | None = None) -> tuple[str, str]:
    """Extract a named worksheet (case-insensitive, or first sheet) from XLSX bytes as UTF-8 CSV."""
    with zipfile.ZipFile(io.BytesIO(xlsx_bytes)) as zf:
        total_xml_est = sum(int(info.file_size or 0) for info in zf.infolist())
        if total_xml_est > MAX_XLSX_UNCOMPRESSED_BYTES:
            raise ValueError("XLSX archive uncompressed size exceeds limit")

        remaining_bytes = MAX_XLSX_UNCOMPRESSED_BYTES

        def _read_zip_limited(name: str, limit: int | None = None) -> bytes:
            nonlocal remaining_bytes
            cap = remaining_bytes if limit is None else min(limit, remaining_bytes)
            if cap < 0:
                raise ValueError("XLSX archive uncompressed size exceeds limit")
            with zf.open(name, "r") as src:
                buf = src.read(cap + 1)
            if len(buf) > cap:
                raise ValueError(f"XLSX member {name!r} exceeds size limit")
            remaining_bytes -= len(buf)
            return buf

        wb_xml = _safe_xml_fromstring(_read_zip_limited("xl/workbook.xml"))
        rels_xml = _safe_xml_fromstring(_read_zip_limited("xl/_rels/workbook.xml.rels"))

        ns_main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
        ns_r = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
        rel_map = {rel.attrib["Id"]: rel.attrib["Target"] for rel in rels_xml}

        sheets_meta: list[tuple[str, str]] = []
        for sh in wb_xml.findall(f".//{{{ns_main}}}sheet"):
            sname = sh.attrib.get("name", "")
            rid = sh.attrib.get(f"{{{ns_r}}}id", "")
            raw_target = rel_map.get(rid, "")
            if raw_target:
                if "\\" in raw_target:
                    raise ValueError(f"Invalid worksheet target path: {raw_target!r}")
                clean_target = raw_target.lstrip("/")
                if clean_target.startswith("xl/"):
                    norm_target = posixpath.normpath(clean_target)
                else:
                    norm_target = posixpath.normpath(posixpath.join("xl", clean_target))
                if not norm_target.startswith("xl/") or ".." in norm_target.split("/"):
                    raise ValueError(f"Worksheet target escapes xl/ directory: {raw_target!r}")
                sheets_meta.append((sname, norm_target))

        if not sheets_meta:
            raise RuntimeError("No worksheets found in exported XLSX workbook")

        chosen_name: str
        chosen_target: str
        want = (tab_name or "").strip()
        if want:
            exact = [it for it in sheets_meta if it[0].strip() == want]
            ci = [it for it in sheets_meta if it[0].strip().casefold() == want.casefold()]
            matched_pair = (exact or ci or [None])[0]
            if not matched_pair:
                avail = ", ".join(s for s, _ in sheets_meta)
                raise ValueError(f"Tab {want!r} not found in spreadsheet (available: {avail})")
            chosen_name, chosen_target = matched_pair
        else:
            chosen_name, chosen_target = sheets_meta[0]

        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            ss_xml = _safe_xml_fromstring(_read_zip_limited("xl/sharedStrings.xml"))
            for si in ss_xml.findall(f"{{{ns_main}}}si"):
                parts = [t.text or "" for t in si.iter(f"{{{ns_main}}}t")]
                shared_strings.append("".join(parts))

        ws_xml = _safe_xml_fromstring(_read_zip_limited(chosen_target))
        rows_out: list[list[str]] = []
        for row_el in ws_xml.findall(f".//{{{ns_main}}}sheetData/{{{ns_main}}}row"):
            row_vals: list[str] = []
            for c_el in row_el.findall(f"{{{ns_main}}}c"):
                ref = c_el.attrib.get("r", "")
                m_col = COL_REF_RE.match(ref)
                if m_col:
                    col_letters = m_col.group(1)
                    if len(col_letters) > 4:
                        raise ValueError("XLSX column index exceeds maximum (16384)")
                    col_idx = _col_letters_to_idx(col_letters)
                else:
                    col_idx = len(row_vals)
                if col_idx > 16384:
                    raise ValueError("XLSX column index exceeds maximum (16384)")
                while len(row_vals) <= col_idx:
                    row_vals.append("")

                ctype = c_el.attrib.get("t", "")
                val = ""
                if ctype == "inlineStr":
                    is_el = c_el.find(f"{{{ns_main}}}is")
                    if is_el is not None:
                        val = "".join((t.text or "") for t in is_el.iter(f"{{{ns_main}}}t"))
                elif ctype == "s":
                    v_el = c_el.find(f"{{{ns_main}}}v")
                    if v_el is not None and v_el.text is not None:
                        idx = int(v_el.text)
                        if 0 <= idx < len(shared_strings):
                            val = shared_strings[idx]
                elif ctype == "b":
                    v_el = c_el.find(f"{{{ns_main}}}v")
                    val = "TRUE" if (v_el is not None and v_el.text == "1") else "FALSE"
                else:
                    v_el = c_el.find(f"{{{ns_main}}}v")
                    if v_el is not None and v_el.text is not None:
                        val = v_el.text
                row_vals[col_idx] = val
            rows_out.append(row_vals)

    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    for row_vals in rows_out:
        if any("\r" in cell for cell in row_vals):
            # Python's csv.writer(lineterminator="\n") omits quotes around bare "\r",
            # which csv.reader would otherwise split as a line break.
            quoted = [
                ('"' + cell.replace('"', '""') + '"')
                if any(ch in cell for ch in (",", '"', "\n", "\r"))
                else cell
                for cell in row_vals
            ]
            buf.write(",".join(quoted) + "\n")
        else:
            writer.writerow(row_vals)
    return buf.getvalue(), chosen_name


def _export_google_sheet_xlsx_via_drive_oauth(spreadsheet_id: str) -> bytes:
    """Export a private Google Spreadsheet to XLSX bytes via optional GDRIVE_MCP_MODULES OAuth."""
    if GDRIVE_MODULES_DIR is None or not GDRIVE_MODULES_DIR.exists():
        raise RuntimeError(
            "Private Google Drive OAuth helper is not configured (set GDRIVE_MCP_MODULES or share sheet as 'Anyone with link can view')"
        )
    script = """
const fs = require('fs');
const path = require('path');
const os = require('os');
const { google } = require(path.join(process.env.GDRIVE_MODULES_DIR, 'googleapis'));
const sheetId = process.env.TARGET_SHEET_ID;
const oauthPath = process.env.GDRIVE_OAUTH_PATH || path.join(os.homedir(), '.config/gdrive-mcp/gcp-oauth.keys.json');
const credPath = process.env.GDRIVE_CREDENTIALS_PATH || path.join(os.homedir(), '.config/gdrive-mcp/.gdrive-server-credentials.json');
const raw = JSON.parse(fs.readFileSync(oauthPath, 'utf8'));
const info = raw.installed || raw.web;
const client = new google.auth.OAuth2(info.client_id, info.client_secret, info.redirect_uris ? info.redirect_uris[0] : 'http://localhost');
client.setCredentials(JSON.parse(fs.readFileSync(credPath, 'utf8')));
const drive = google.drive({ version: 'v3', auth: client });
(async () => {
  const res = await drive.files.export(
    { fileId: sheetId, mimeType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' },
    { responseType: 'arraybuffer' }
  );
  process.stdout.write(Buffer.from(res.data).toString('base64'));
})().catch((err) => {
  console.error(err && err.message ? err.message : String(err));
  process.exit(1);
});
"""
    env = dict(os.environ)
    env["PATH"] = f"/opt/homebrew/bin:/usr/local/bin:{env.get('PATH', '/usr/bin:/bin:/usr/sbin:/sbin')}"
    env["GDRIVE_MODULES_DIR"] = str(GDRIVE_MODULES_DIR)
    env["TARGET_SHEET_ID"] = spreadsheet_id
    node_bin = (
        shutil.which("node", path=env["PATH"])
        or next((p for p in ("/opt/homebrew/bin/node", "/usr/local/bin/node", "/usr/bin/node") if Path(p).exists()), "node")
    )
    proc = subprocess.run(
        [node_bin, "-e", script],
        capture_output=True,
        text=True,
        env=env,
        timeout=45,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Google Drive OAuth export failed: {proc.stderr.strip() or proc.stdout.strip()}")
    return base64.b64decode(proc.stdout.strip())


def fetch_google_sheet_tab_csv(
    url_or_id: str,
    tab_name: str | None = None,
    *,
    timeout: float = 15.0,
    allow_oauth: bool = True,
) -> tuple[str, str]:
    """
    Fetch a CSV string from a validated Google Spreadsheet URL/ID + optional tab name.
    Returns `(csv_text, resolved_source_label)`.
    """
    sid, gid, direct_url = parse_google_sheet_ref(url_or_id)
    clean_tab = (tab_name or "").strip() or None

    if direct_url and not sid:
        text = _safe_fetch_google_url(direct_url, timeout=timeout)
        if _looks_like_html(text):
            raise RuntimeError("Direct CSV URL returned HTML instead of CSV")
        return text, clean_tab or "CSV"

    if not sid:
        raise ValueError(f"Unrecognized Google Spreadsheet URL or ID: {url_or_id!r}")

    # Validate caller-supplied URL prefix when a URL was passed (even if it contains /spreadsheets/d/<sid>)
    raw_stripped = (url_or_id or "").strip()
    if "://" in raw_stripped:
        _validate_google_sheet_url(raw_stripped)

    # Prefer authenticated XLSX export when OAuth credentials exist AND tab_name is specified
    # (gviz/tq silently falls back to the first sheet if a tab name doesn't match or spreadsheet is private).
    cred_path = Path(
        os.environ.get("GDRIVE_CREDENTIALS_PATH", str(Path.home() / ".config/gdrive-mcp/.gdrive-server-credentials.json"))
    )
    if clean_tab:
        public_err: Exception | None = None
        if not (allow_oauth and cred_path.exists()):
            try:
                gviz_url = f"https://docs.google.com/spreadsheets/d/{sid}/gviz/tq?tqx=out:csv&sheet={urllib.parse.quote(clean_tab)}"
                text = _safe_fetch_google_url(gviz_url, timeout=timeout)
                if not _looks_like_html(text) and text.strip():
                    return text, clean_tab
            except Exception as exc:
                public_err = exc
            if public_err:
                raise public_err
        if not allow_oauth:
            raise RuntimeError("Spreadsheet requires Google Drive OAuth which is restricted to admin accounts")
        xlsx_bytes = _export_google_sheet_xlsx_via_drive_oauth(sid)
        return xlsx_bytes_to_tab_csv(xlsx_bytes, clean_tab)

    # No tab_name: try public CSV export first, then OAuth Drive XLSX export
    try_urls = [
        f"https://docs.google.com/spreadsheets/d/{sid}/export?format=csv" + (f"&gid={gid}" if gid else "")
    ]
    for csv_url in try_urls:
        try:
            text = _safe_fetch_google_url(csv_url, timeout=timeout)
            if not _looks_like_html(text) and text.strip():
                return text, (f"gid={gid}" if gid else "default")
        except ValueError:
            raise
        except Exception:
            pass

    if allow_oauth and cred_path.exists():
        xlsx_bytes = _export_google_sheet_xlsx_via_drive_oauth(sid)
        return xlsx_bytes_to_tab_csv(xlsx_bytes, None)
    raise RuntimeError("Spreadsheet is private or inaccessible")


def parse_and_match_training_csv(
    csv_text: str,
    *,
    word_db_path: Path,
    lemmas_path: Path | None = None,
) -> dict[str, Any]:
    """Parse CSV/TSV text and match rows to `en_freq_20k` IDs without duplicating cards."""
    db = json.loads(word_db_path.read_text(encoding="utf-8"))
    words20 = list(db.get("words") or [])
    by_id: dict[str, dict] = {w["id"]: w for w in words20 if isinstance(w, dict) and w.get("id")}
    by_id_lower: dict[str, dict] = {k.casefold(): v for k, v in by_id.items()}
    by_lower: dict[str, list[dict]] = {}
    for w in words20:
        hw = str(w.get("word") or "").strip().casefold()
        if hw:
            by_lower.setdefault(hw, []).append(w)

    lemma_map: dict[str, str] = {}
    if lemmas_path and lemmas_path.exists():
        try:
            ldata = json.loads(lemmas_path.read_text(encoding="utf-8"))
            raw_map = ldata.get("map") if isinstance(ldata, dict) else ldata
            if isinstance(raw_map, dict):
                lemma_map = {str(k).strip().casefold(): str(v).strip().casefold() for k, v in raw_map.items()}
        except Exception:
            lemma_map = {}

    cleaned = csv_text.replace("\ufeff", "").replace("\r\n", "\n").replace("\r", "\n")
    first_line = next((ln for ln in cleaned.split("\n") if ln.strip()), "")
    delimiter = "\t" if first_line.count("\t") > first_line.count(",") else ","
    raw_matrix = [r for r in csv.reader(io.StringIO(cleaned), delimiter=delimiter) if any(c.strip() for c in r)]
    if not raw_matrix:
        return {"wordIds": [], "unmatched": [], "excludedCount": 0, "totalRows": 0}

    first_row = raw_matrix[0]
    id_col: int | None = None
    word_col: int | None = None
    include_col: int | None = None
    recognized = 0

    for idx, cell in enumerate(first_row):
        norm = cell.strip().casefold()
        if norm in ID_HEADERS:
            if id_col is None:
                id_col = idx
            recognized += 1
        elif norm in WORD_HEADERS:
            if word_col is None:
                word_col = idx
            recognized += 1
        elif norm in INCLUDE_HEADERS:
            if include_col is None:
                include_col = idx
            recognized += 1
        elif norm in OTHER_KNOWN_HEADERS:
            recognized += 1

    has_header = (id_col is not None or word_col is not None) and recognized >= 1
    data_rows = raw_matrix[1:] if has_header else raw_matrix

    matched_ids: list[str] = []
    seen_ids: set[str] = set()
    unmatched: list[str] = []
    seen_unmatched: set[str] = set()
    excluded_count = 0

    def _add_matches(cands: list[dict]) -> None:
        for cand in cands:
            cid = cand["id"]
            if cid not in seen_ids:
                seen_ids.add(cid)
                matched_ids.append(cid)

    if not has_header and len(data_rows) == 1 and len(data_rows[0]) > 2:
        tokens = [c.strip() for c in data_rows[0] if c.strip()]
        for tok in tokens:
            low = tok.casefold()
            cands = by_lower.get(low) or (by_lower.get(strip_accents(low)) if strip_accents(low) != low else None)
            if cands:
                _add_matches(cands)
            elif low not in seen_unmatched:
                seen_unmatched.add(low)
                unmatched.append(tok)
        return {
            "wordIds": matched_ids,
            "unmatched": unmatched,
            "excludedCount": 0,
            "totalRows": len(tokens),
        }

    for row in data_rows:
        cells = [c.strip() for c in row]
        if include_col is not None and include_col < len(cells):
            if cells[include_col].casefold() in FALSE_VALUES:
                excluded_count += 1
                continue

        added_by_id = False
        if id_col is not None and id_col < len(cells) and cells[id_col]:
            for raw_id in re.split(r"[,;\s]+", cells[id_col]):
                tid = raw_id.strip()
                if not tid:
                    continue
                target = by_id.get(tid) or by_id_lower.get(tid.casefold())
                if target:
                    added_by_id = True
                    _add_matches([target])
        elif not has_header and cells and cells[0].startswith("en_freq_20k_"):
            target = by_id.get(cells[0]) or by_id_lower.get(cells[0].casefold())
            if target:
                added_by_id = True
                _add_matches([target])

        if added_by_id:
            continue

        word_val = ""
        if word_col is not None and word_col < len(cells):
            word_val = cells[word_col]
        elif not has_header and cells:
            word_val = cells[0]

        if not word_val:
            continue

        low = word_val.casefold()
        cands = by_lower.get(low)
        if not cands and low in lemma_map:
            mapped = lemma_map[low]
            if mapped in by_id_lower:
                t = by_id_lower[mapped]
                cands = by_lower.get(str(t.get("word") or "").strip().casefold()) or [t]
            else:
                cands = by_lower.get(mapped)
        if not cands:
            stripped = strip_accents(low)
            if stripped != low:
                cands = by_lower.get(stripped)
        if cands:
            _add_matches(cands)
        elif low not in seen_unmatched:
            seen_unmatched.add(low)
            unmatched.append(word_val)

    return {
        "wordIds": matched_ids,
        "unmatched": unmatched,
        "excludedCount": excluded_count,
        "totalRows": len(data_rows),
    }


def make_deck_slug(title: str, custom_id: str | None = None) -> str:
    raw = (custom_id or title or "training_list").strip().lower()
    slug = re.sub(r"[^a-z0-9_-]+", "_", raw).strip("_")[:40]
    return slug or f"list_{int(datetime.now().timestamp())}"


def create_or_update_training_list_deck(
    *,
    csv_text: str,
    title: str,
    deck_id: str | None = None,
    owner: str = "admin",
    visibility: str = "private",
    google_sheet_url: str | None = None,
    sheet_tab: str | None = None,
    data_dir: Path = DATA_DIR,
    dry_run: bool = False,
) -> dict[str, Any]:
    decks_dir = data_dir / "decks"
    word_db_path = decks_dir / "en_freq_20k.json"
    lemmas_path = data_dir / "en_freq_20k_lemmas.json"
    if not lemmas_path.exists():
        lemmas_path = decks_dir / "en_freq_20k_lemmas.json"

    parsed = parse_and_match_training_csv(csv_text, word_db_path=word_db_path, lemmas_path=lemmas_path)
    source_ids = parsed["wordIds"]
    resolved_id = make_deck_slug(title, deck_id)
    if resolved_id in {"gsat_level3", "en_freq_20k", "en_phrases_10k"} or resolved_id.endswith(("_priority", "_lemmas")):
        raise ValueError("Cannot overwrite system-protected or reserved deck")

    final_sheet_url = (google_sheet_url or "").strip() or None
    if final_sheet_url and sheet_tab and "sheet=" not in final_sheet_url:
        sep = "&" if "?" in final_sheet_url else "?"
        final_sheet_url = f"{final_sheet_url}{sep}sheet={urllib.parse.quote(sheet_tab.strip())}"

    if dry_run:
        return {
            "dryRun": True,
            "id": resolved_id,
            "title": title,
            "matchedCount": len(source_ids),
            "unmatchedCount": len(parsed["unmatched"]),
            "unmatched": parsed["unmatched"][:20],
            "excludedCount": parsed["excludedCount"],
            "totalRows": parsed["totalRows"],
            "googleSheetUrl": final_sheet_url,
        }

    if not source_ids:
        raise ValueError("No rows matched any card in Word database (en_freq_20k)")

    deck_file = decks_dir / f"{resolved_id}.json"
    ts = now_iso()
    created_at = ts
    if deck_file.exists():
        try:
            old = json.loads(deck_file.read_text(encoding="utf-8"))
            created_at = old.get("createdAt") or ts
        except Exception:
            pass

    vis_norm = visibility.strip().lower()
    if vis_norm not in ("private", "shared"):
        vis_norm = "private"

    deck_obj: dict[str, Any] = {
        "id": resolved_id,
        "title": title.strip(),
        "edition": "連結 Word database・零重複儲存",
        "owner": (owner or "admin").strip().lower(),
        "visibility": vis_norm,
        "createdAt": created_at,
        "updatedAt": ts,
        "totalWords": len(source_ids),
        "totalUnits": max(1, (len(source_ids) + 199) // 200),
        "pendingCount": 0,
        "enrichStatus": "idle",
        "isBuiltin": False,
        "isSystemProtected": False,
        "apkgUrl": None,
        "nextSeq": 1,
        "words": [],
        "sourceDeckId": "en_freq_20k",
        "sourceWordIds": source_ids,
    }
    if final_sheet_url:
        deck_obj["googleSheetUrl"] = final_sheet_url

    write_json_atomic(deck_file, deck_obj)

    # Enqueue sourceWordIds into priority queue cleanly
    prio_path = decks_dir / "en_freq_20k_priority.json"
    existing_prio: list[str] = []
    if prio_path.exists():
        try:
            existing_prio = list((json.loads(prio_path.read_text(encoding="utf-8")).get("wordIds")) or [])
        except Exception:
            existing_prio = []
    new_set = set(source_ids)
    merged = [wid for wid in source_ids] + [wid for wid in existing_prio if wid not in new_set]
    write_json_atomic(
        prio_path,
        {"updatedAt": ts, "source": f"training_list:{resolved_id}", "wordIds": merged[:25000]},
    )

    return {
        "dryRun": False,
        "id": resolved_id,
        "title": deck_obj["title"],
        "deckFile": str(deck_file),
        "matchedCount": len(source_ids),
        "unmatchedCount": len(parsed["unmatched"]),
        "unmatched": parsed["unmatched"][:20],
        "excludedCount": parsed["excludedCount"],
        "totalRows": parsed["totalRows"],
        "googleSheetUrl": final_sheet_url,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Import Training List deck from Google Spreadsheet tab or CSV.")
    parser.add_argument("--sheet-url", help="Google Spreadsheet URL or ID")
    parser.add_argument("--tab", help="Worksheet tab name inside Google Spreadsheet (e.g. '4000 test')")
    parser.add_argument("--csv", help="Path to local CSV/TSV file")
    parser.add_argument("--title", help="Training List title (defaults to tab name or CSV filename)")
    parser.add_argument("--id", help="Explicit deck ID slug (e.g. '4000_test')")
    parser.add_argument("--owner", default="admin", help="Deck owner username (default: admin)")
    parser.add_argument("--visibility", choices=["private", "shared"], default="private", help="Deck visibility")
    parser.add_argument("--dry-run", action="store_true", help="Match and print summary without saving")
    args = parser.parse_args()

    if not args.sheet_url and not args.csv:
        parser.error("Must provide either --sheet-url or --csv")

    resolved_tab = (args.tab or "").strip() or None
    sheet_url = (args.sheet_url or "").strip() or None

    if args.csv:
        csv_path = Path(args.csv).expanduser().resolve()
        csv_text = csv_path.read_text(encoding="utf-8-sig")
        default_title = csv_path.stem.replace("_", " ")
    else:
        csv_text, fetched_label = fetch_google_sheet_tab_csv(sheet_url or "", resolved_tab)
        resolved_tab = resolved_tab or fetched_label
        default_title = resolved_tab or "Imported Sheet List"

    title = (args.title or "").strip() or default_title
    res = create_or_update_training_list_deck(
        csv_text=csv_text,
        title=title,
        deck_id=args.id,
        owner=args.owner,
        visibility=args.visibility,
        google_sheet_url=sheet_url,
        sheet_tab=resolved_tab,
        data_dir=DATA_DIR,
        dry_run=args.dry_run,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
