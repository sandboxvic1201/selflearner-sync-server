#!/usr/bin/env python3
"""
Local SQLite + content-addressed MP3 reuse database and safe agy communication cleaner.

Every generated or imported audio file is verified with ffprobe, deduplicated by SHA-256
under audio/store/, and indexed in audio_reuse.sqlite
so subsequent decks, 20k dictionary syntheses, and .apkg imports reuse existing audio
before calling Gemini Charon TTS.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
import threading
import time
import urllib.parse
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

DATA_DIR = Path(os.environ.get("SELFLEARNER_DATA_DIR", str(Path(__file__).resolve().parent))).resolve()
DECKS_DIR = DATA_DIR / "decks"
VOCAB_PATH = DATA_DIR / "vocab_level3.json"
STORE_DIR = DATA_DIR / "audio" / "store"
DB_PATH = DATA_DIR / "audio_reuse.sqlite"

HANGUL_RE = re.compile(r"[\uAC00-\uD7A3\u1100-\u11FF\u3130-\u318F]")
KANA_RE = re.compile(r"[\u3040-\u309F\u30A0-\u30FF]")
WS_RE = re.compile(r"\s+")

_CONN_GUARD = threading.Lock()
_DB_LOCKS: dict[Path, threading.RLock] = {}
_CONNS: dict[Path, sqlite3.Connection] = {}


def _get_db_lock(db_path: Path = DB_PATH) -> threading.RLock:
    resolved = Path(db_path).resolve()
    with _CONN_GUARD:
        lock = _DB_LOCKS.get(resolved)
        if lock is None:
            lock = threading.RLock()
            _DB_LOCKS[resolved] = lock
        return lock


def normalize_word(word: str) -> str:
    return WS_RE.sub(" ", (word or "").strip()).casefold()


def normalize_text(text: str) -> str:
    return WS_RE.sub(" ", (text or "").strip()).casefold()


def full_cache_text(entry: dict[str, Any]) -> str:
    """Return the canonical spoken script key for a 'full' narration clip so decks with
    different meaningEn/pos/phrases never collide on a shared exampleEn."""
    ex = str(entry.get("exampleEn") or "").strip()
    if not ex:
        return ""
    lang = infer_lang(entry)
    if lang == "ja":
        return ex
    try:
        import charon_tts

        if lang == "ko":
            return charon_tts.build_spoken_ko(entry)
        return charon_tts.build_spoken_en(entry)
    except Exception:
        return ex


def infer_lang(entry: dict[str, Any]) -> str:
    explicit = str(entry.get("lang") or "").strip().lower()
    if explicit in ("en", "ko", "ja"):
        return explicit
    word = str(entry.get("word") or "")
    ex = str(entry.get("exampleEn") or "")
    if HANGUL_RE.search(word) or HANGUL_RE.search(ex):
        return "ko"
    if KANA_RE.search(word) or KANA_RE.search(ex):
        return "ja"
    return "en"


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    resolved = Path(db_path).resolve()
    with _get_db_lock(resolved):
        with _CONN_GUARD:
            cached = _CONNS.get(resolved)
            if cached is not None:
                return cached
        resolved.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(resolved), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA journal_size_limit = 8388608")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS audio_assets (
                cache_key TEXT PRIMARY KEY,
                kind TEXT NOT NULL,
                lang TEXT NOT NULL,
                word_norm TEXT NOT NULL,
                text_norm TEXT NOT NULL,
                voice TEXT NOT NULL,
                file_relpath TEXT NOT NULL,
                sha256 TEXT NOT NULL,
                byte_size INTEGER NOT NULL DEFAULT 0,
                sample_rate INTEGER NOT NULL DEFAULT 0,
                channels INTEGER NOT NULL DEFAULT 0,
                bit_rate INTEGER NOT NULL DEFAULT 0,
                duration REAL NOT NULL DEFAULT 0.0,
                source_hint TEXT NOT NULL DEFAULT '',
                hit_count INTEGER NOT NULL DEFAULT 0,
                created_at INTEGER NOT NULL,
                last_used_at INTEGER NOT NULL
            )
            """
        )
        conn.execute("DROP INDEX IF EXISTS idx_audio_lookup")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_audio_text_lookup "
            "ON audio_assets(lang, kind, word_norm, text_norm, voice)"
        )
        conn.commit()
        try:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        except sqlite3.OperationalError:
            pass
        with _CONN_GUARD:
            _CONNS[resolved] = conn
        return conn


def checkpoint_wal(db_path: Path = DB_PATH) -> tuple[int, int, int] | None:
    """Truncate the SQLite WAL file safely under the per-DB lock."""
    resolved = Path(db_path).resolve()
    with _get_db_lock(resolved):
        conn = get_connection(resolved)
        try:
            row = conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            return (int(row[0]), int(row[1]), int(row[2])) if row else None
        except sqlite3.OperationalError:
            return None


def probe_audio_meta(path: Path) -> dict[str, Any] | None:
    if not path.exists() or not path.is_file():
        return None
    byte_size = path.stat().st_size
    if byte_size < 256:
        return None
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "quiet",
                "-print_format",
                "json",
                "-show_streams",
                "-show_format",
                "--",
                str(path),
            ],
            stderr=subprocess.DEVNULL,
            timeout=15,
        )
        data = json.loads(out)
        streams = [s for s in (data.get("streams") or []) if s.get("codec_type") == "audio"]
        if not streams:
            return None
        st = streams[0]
        fmt = data.get("format") or {}
        return {
            "byte_size": byte_size,
            "sample_rate": int(st.get("sample_rate") or 0),
            "channels": int(st.get("channels") or 0),
            "bit_rate": int(st.get("bit_rate") or fmt.get("bit_rate") or 0),
            "duration": float(fmt.get("duration") or st.get("duration") or 0.0),
        }
    except Exception:
        return None


def is_valid_charon_meta(meta: dict[str, Any] | None) -> bool:
    if not meta:
        return False
    return (
        int(meta.get("byte_size", 0)) >= 1024
        and int(meta.get("sample_rate", 0)) == 24000
        and int(meta.get("channels", 0)) == 1
        and int(meta.get("bit_rate", 0)) >= 80000
        and float(meta.get("duration", 0.0)) > 0.05
    )


def _make_cache_key(lang: str, kind: str, voice: str, word_norm: str, text_norm: str) -> str:
    th = hashlib.sha1(text_norm.encode("utf-8"), usedforsecurity=False).hexdigest()[:16] if text_norm else "0"
    return f"{lang}|{kind}|{voice}|{word_norm}|{th}"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _atomic_copy(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_audio_", suffix=".mp3", dir=str(dest.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        shutil.copy2(str(src), str(tmp_path))
        os.chmod(str(tmp_path), 0o644)
        os.replace(str(tmp_path), str(dest))
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def register_audio(
    kind: str,
    word: str,
    text: str,
    src_path: Path | str,
    *,
    lang: str = "en",
    voice: str = "Charon",
    source_hint: str = "",
    verify_charon: bool = True,
    probe: bool = True,
    precomputed_meta: dict[str, Any] | None = None,
    store_dir: Path = STORE_DIR,
    base_dir: Path = DATA_DIR,
    db_path: Path = DB_PATH,
) -> dict[str, Any] | None:
    src = Path(src_path)
    if not src.exists() or not src.is_file() or src.stat().st_size < 256:
        return None
    word_norm = normalize_word(word)
    if not word_norm:
        return None
    text_norm = normalize_text(text)

    if precomputed_meta is not None:
        meta = dict(precomputed_meta)
        if float(meta.get("duration", 0.0)) <= 0.05:
            return None
        if voice == "Charon" and verify_charon and not is_valid_charon_meta(meta):
            return None
    elif probe:
        meta = probe_audio_meta(src)
        if not meta or float(meta.get("duration", 0.0)) <= 0.05:
            return None
        if voice == "Charon" and verify_charon and not is_valid_charon_meta(meta):
            return None
    else:
        meta = {
            "byte_size": src.stat().st_size,
            "sample_rate": 24000 if voice == "Charon" else 0,
            "channels": 1 if voice == "Charon" else 0,
            "bit_rate": 96000 if voice == "Charon" else 0,
            "duration": 0.5,
        }

    sha = _sha256_file(src)
    canonical = store_dir / lang / kind / sha[:2] / f"{sha}.mp3"
    if not canonical.exists() or canonical.stat().st_size != meta["byte_size"]:
        _atomic_copy(src, canonical)
    try:
        relpath = str(canonical.relative_to(base_dir))
    except ValueError:
        relpath = str(canonical)

    cache_key = _make_cache_key(lang, kind, voice, word_norm, text_norm)
    now = int(time.time())
    with _get_db_lock(db_path):
        conn = get_connection(db_path)
        conn.execute(
            """
            INSERT INTO audio_assets (
                cache_key, kind, lang, word_norm, text_norm, voice,
                file_relpath, sha256, byte_size, sample_rate, channels,
                bit_rate, duration, source_hint, hit_count, created_at, last_used_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
            ON CONFLICT(cache_key) DO UPDATE SET
                file_relpath=excluded.file_relpath,
                sha256=excluded.sha256,
                byte_size=excluded.byte_size,
                sample_rate=excluded.sample_rate,
                channels=excluded.channels,
                bit_rate=excluded.bit_rate,
                duration=excluded.duration,
                source_hint=CASE WHEN excluded.source_hint != '' THEN excluded.source_hint ELSE audio_assets.source_hint END,
                last_used_at=excluded.last_used_at
            """,
            (
                cache_key,
                kind,
                lang,
                word_norm,
                text_norm,
                voice,
                relpath,
                sha,
                int(meta["byte_size"]),
                int(meta["sample_rate"]),
                int(meta["channels"]),
                int(meta["bit_rate"]),
                float(meta["duration"]),
                source_hint,
                now,
                now,
            ),
        )
        conn.commit()
    return {
        "cache_key": cache_key,
        "kind": kind,
        "lang": lang,
        "voice": voice,
        "file_relpath": relpath,
        "abs_path": str(canonical),
        "sha256": sha,
        **meta,
    }


def lookup_audio(
    kind: str,
    word: str,
    text: str = "",
    *,
    lang: str = "en",
    require_charon: bool = True,
    record_hit: bool = False,
    base_dir: Path = DATA_DIR,
    db_path: Path = DB_PATH,
) -> dict[str, Any] | None:
    word_norm = normalize_word(word)
    if not word_norm:
        return None
    text_norm = normalize_text(text)
    if kind != "word" and not text_norm:
        return None

    kinds_to_try = [kind]
    if kind == "ex" and not require_charon:
        kinds_to_try = ["ex", "full"]
    elif kind == "full" and not require_charon:
        kinds_to_try = ["full", "ex"]

    candidates: list[dict[str, Any]] = []
    with _get_db_lock(db_path):
        conn = get_connection(db_path)
        for k in kinds_to_try:
            if require_charon:
                rows = conn.execute(
                    """
                    SELECT * FROM audio_assets
                    WHERE lang = ? AND kind = ? AND word_norm = ? AND text_norm = ? AND voice = 'Charon'
                    ORDER BY created_at DESC
                    """,
                    (lang, k, word_norm, text_norm),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM audio_assets
                    WHERE lang = ? AND kind = ? AND word_norm = ? AND text_norm = ?
                    ORDER BY CASE WHEN voice = 'Charon' THEN 0 ELSE 1 END, created_at DESC
                    """,
                    (lang, k, word_norm, text_norm),
                ).fetchall()
            if rows:
                candidates = [dict(r) for r in rows]
                break

    for d in candidates:
        rel = d["file_relpath"]
        p = Path(rel) if os.path.isabs(rel) else (base_dir / rel)
        if p.exists() and p.is_file() and p.stat().st_size > 256:
            if record_hit:
                now_ts = int(time.time())
                with _get_db_lock(db_path):
                    conn = get_connection(db_path)
                    if conn.in_transaction:
                        conn.commit()
                    try:
                        conn.execute("BEGIN IMMEDIATE")
                        row_now = conn.execute(
                            "SELECT hit_count FROM audio_assets WHERE cache_key = ?",
                            (d["cache_key"],),
                        ).fetchone()
                        if row_now is not None:
                            next_hit = int(row_now["hit_count"] or 0) + 1
                            conn.execute(
                                "UPDATE audio_assets SET hit_count = ?, last_used_at = ? WHERE cache_key = ?",
                                (next_hit, now_ts, d["cache_key"]),
                            )
                            conn.commit()
                            d["hit_count"] = next_hit
                        else:
                            conn.commit()
                            d["hit_count"] = int(d.get("hit_count") or 0) + 1
                    except Exception:
                        try:
                            conn.rollback()
                        except Exception:
                            pass
                        raise
                d["last_used_at"] = now_ts
            d["abs_path"] = str(p)
            return d
    return None


def materialize_audio(asset_row: dict[str, Any], dest_path: Path | str, *, base_dir: Path = DATA_DIR) -> bool:
    if not asset_row:
        return False
    src_s = asset_row.get("abs_path") or asset_row.get("file_relpath") or ""
    if not src_s:
        return False
    src = Path(src_s) if os.path.isabs(src_s) else (base_dir / src_s)
    if not src.exists() or src.stat().st_size < 256:
        return False
    _atomic_copy(src, Path(dest_path))
    return True


def _resolve_deck_audio_path(raw_url: str) -> tuple[Path | None, str]:
    if not raw_url:
        return None, ""
    parsed = urllib.parse.urlparse(raw_url)
    rel = urllib.parse.unquote(parsed.path).lstrip("/")
    if not rel or "\x00" in rel or "\\" in rel:
        return None, ""
    if any(part == ".." for part in rel.split("/")):
        return None, ""
    qs = urllib.parse.parse_qs(parsed.query)
    v = (qs.get("v") or [""])[0].lower()
    data_root = DATA_DIR.resolve()
    try:
        resolved = (data_root / rel).resolve()
    except OSError:
        return None, ""
    if not resolved.is_relative_to(data_root):
        return None, ""
    return (resolved if resolved.is_file() else None), v


def bootstrap_from_existing_decks(verbose: bool = True) -> dict[str, Any]:
    stats = {"scanned_entries": 0, "registered": 0, "already_indexed": 0, "skipped_invalid": 0}
    with _get_db_lock(DB_PATH):
        conn = get_connection(DB_PATH)
        existing = {
            row["cache_key"]: int(row["byte_size"])
            for row in conn.execute("SELECT cache_key, byte_size FROM audio_assets").fetchall()
        }

    # (kind, word, text, path, lang, expected_voice, source_hint, url_ver, has_enriched)
    candidates: list[tuple[str, str, str, Path, str, str, str, str, bool]] = []

    if VOCAB_PATH.exists():
        data = json.loads(VOCAB_PATH.read_text(encoding="utf-8"))
        for entry in (data.get("words") or []):
            stats["scanned_entries"] += 1
            word = str(entry.get("word") or "").strip()
            aid = str(entry.get("audioId") or "").strip()
            ex = str(entry.get("exampleEn") or "").strip()
            if not word or not aid:
                continue
            wp = DATA_DIR / "arch_intro_assets" / "audio" / "en" / f"{aid}_word.mp3"
            if wp.exists():
                candidates.append(("word", word, "", wp, "en", "Charon", "vocab_level3", "charon", True))
            fp = DATA_DIR / "arch_intro_assets" / "audio" / "en" / f"{aid}.mp3"
            if fp.exists() and ex:
                candidates.append(("full", word, full_cache_text(entry), fp, "en", "Charon", "vocab_level3", "charon", True))

    if DECKS_DIR.exists():
        for jp in sorted(DECKS_DIR.glob("*.json")):
            if jp.name.endswith("_lemmas.json") or jp.name.endswith("_priority.json"):
                continue
            try:
                deck = json.loads(jp.read_text(encoding="utf-8"))
            except Exception:
                continue
            for entry in (deck.get("words") or []):
                stats["scanned_entries"] += 1
                word = str(entry.get("word") or "").strip()
                pron_key = str(entry.get("pronKey") or "").strip()
                ex = str(entry.get("exampleEn") or "").strip()
                w_url = str(entry.get("wordAudioUrl") or "").strip()
                ex_url = str(entry.get("exAudioUrl") or "").strip()
                if not word or (not w_url and not ex_url):
                    continue
                lang = infer_lang(entry)
                has_enriched = bool(entry.get("enrichedAt"))
                if w_url:
                    wp, ver = _resolve_deck_audio_path(w_url)
                    if wp:
                        candidates.append(("word", word, pron_key, wp, lang, "", jp.stem, ver, has_enriched))
                if ex_url and ex:
                    ep, ver = _resolve_deck_audio_path(ex_url)
                    if ep:
                        ex_key = full_cache_text(entry) if (ver.startswith("charon") or has_enriched) else ex
                        candidates.append(("ex", word, ex_key, ep, lang, "", jp.stem, ver, has_enriched))

    to_probe: list[tuple[int, Path]] = []
    filtered: list[tuple[str, str, str, Path, str, str, str, str, bool]] = []
    for item in candidates:
        kind, word, text, path, lang, expected_voice, source_hint, ver, has_enriched = item
        wn = normalize_word(word)
        tn = "" if kind == "word" else normalize_text(text)
        try:
            fsize = path.stat().st_size
        except OSError:
            continue
        if fsize < 256:
            stats["skipped_invalid"] += 1
            continue
        possible_voices = [expected_voice] if expected_voice else ["Charon", "imported"]
        possible_kinds = ["full", "ex"] if kind == "ex" and not expected_voice else [kind]
        if any(
            existing.get(_make_cache_key(lang, pk, pv, wn, tn)) == fsize
            for pk in possible_kinds
            for pv in possible_voices
        ):
            stats["already_indexed"] += 1
            continue
        idx = len(filtered)
        filtered.append(item)
        to_probe.append((idx, path))

    probed_map: dict[int, dict[str, Any] | None] = {}
    if to_probe:
        with ThreadPoolExecutor(max_workers=8) as pool:
            for idx, meta in pool.map(lambda it: (it[0], probe_audio_meta(it[1])), to_probe):
                probed_map[idx] = meta

    for idx, item in enumerate(filtered):
        kind, word, text, path, lang, expected_voice, source_hint, ver, has_enriched = item
        meta = probed_map.get(idx)
        if not meta or float(meta.get("duration", 0.0)) <= 0.05:
            stats["skipped_invalid"] += 1
            continue
        if expected_voice == "Charon":
            voice = "Charon"
            reg_kind = kind
            verify = True
        else:
            is_ch = is_valid_charon_meta(meta) and (ver.startswith("charon") or has_enriched)
            voice = "Charon" if is_ch else "imported"
            reg_kind = ("full" if is_ch else "ex") if kind == "ex" else "word"
            verify = is_ch
        res = register_audio(
            reg_kind,
            word,
            text,
            path,
            lang=lang,
            voice=voice,
            source_hint=source_hint,
            verify_charon=verify,
            probe=False,
            precomputed_meta=meta,
        )
        if res:
            stats["registered"] += 1
        else:
            stats["skipped_invalid"] += 1

    if verbose:
        print(f"[audio_db bootstrap] {json.dumps(stats, ensure_ascii=False)}")
    return stats


def get_db_stats(db_path: Path = DB_PATH) -> dict[str, Any]:
    with _get_db_lock(db_path):
        conn = get_connection(db_path)
        rows = conn.execute(
            "SELECT lang, kind, voice, COUNT(*) AS cnt, COALESCE(SUM(hit_count), 0) AS hits, "
            "COALESCE(SUM(byte_size), 0) AS bytes FROM audio_assets GROUP BY lang, kind, voice"
        ).fetchall()
        unique_files = conn.execute("SELECT COUNT(DISTINCT sha256) FROM audio_assets").fetchone()[0]
    return {
        "db_path": str(db_path),
        "unique_files": unique_files,
        "buckets": [dict(r) for r in rows],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Local audio reuse SQLite index utility")
    parser.add_argument("--bootstrap", action="store_true", help="Index existing deck MP3s")
    parser.add_argument("--stats", action="store_true", help="Print DB asset counts")
    args = parser.parse_args()

    if args.bootstrap:
        bootstrap_from_existing_decks(verbose=True)
    if args.stats or not args.bootstrap:
        print(json.dumps(get_db_stats(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
