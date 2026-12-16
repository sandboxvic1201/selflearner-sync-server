#!/usr/bin/env python3
"""Lightweight server-side sync API for SelfLearner."""
from __future__ import annotations

import fcntl
import gzip
import hashlib
import hmac
import html
import ipaddress
import json
import os
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import zipfile
from collections import OrderedDict, deque
from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

_CODE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get('SELFLEARNER_DATA_DIR', str(_CODE_DIR))).resolve()
if str(_CODE_DIR) not in sys.path:
    sys.path.insert(0, str(_CODE_DIR))

import audio_db  # noqa: E402
import import_training_list  # noqa: E402
import manage_user  # noqa: E402
APKG_MEDIA_DIR = str(DATA_DIR / 'audio' / 'apkg_media')

USER_DIR = DATA_DIR / 'user'
DECKS_DIR = DATA_DIR / 'decks'
VOCAB_L3_PATH = DATA_DIR / 'vocab_level3.json'
FREQ20K_DECK_PATH = DECKS_DIR / 'en_freq_20k.json'
FREQ20K_LEMMAS_PATH = DATA_DIR / 'en_freq_20k_lemmas.json'
FREQ20K_PRIORITY_PATH = DATA_DIR / 'en_freq_20k.priority.json'
HYBRID_TTS_LOCK_PATH = DATA_DIR / '.hybrid_tts.lock'
FREQ20K_DECK_LOCK_PATH = DATA_DIR / '.freq20k_deck.lock'
PHRASES10K_DECK_LOCK_PATH = DATA_DIR / '.phrases10k_deck.lock'
APKG_MEDIA_DIR_PATH = Path(APKG_MEDIA_DIR)

MAX_APKG_UPLOAD_BYTES = 250 * 1024 * 1024  # 250 MB streaming upload cap
MAX_APKG_UNCOMPRESSED_BYTES = 500 * 1024 * 1024  # 500 MB cumulative zip/zstd cap
MAX_APKG_CARDS = 100_000
APKG_SQLITE_TIMEOUT_SEC: float = 15.0
ZSTD_DECOMPRESS_TIMEOUT_SEC: float = 60.0
MAX_JSON_BODY_BYTES = 4 * 1024 * 1024  # 4 MB JSON payload cap
MAX_WORDS_PER_REQUEST = 200
MAX_CONCURRENT_ENRICH_PROCS = 2
PREPARE_AUDIO_MAX_PER_MIN = 20
SUGGEST_SENSES_MAX_PER_MIN = 20
DAILY_ENRICH_MAX_WORDS = 500

USERNAME_RE = re.compile(r'^[a-z0-9_-]{1,32}$')
DECK_ID_RE = re.compile(r'^[a-z0-9_-]{1,48}$')
WORD_ID_RE = re.compile(r'^[A-Za-z0-9_-]{1,64}$')
WORD_INPUT_RE = re.compile(r"^[A-Za-z\u00C0-\u024F\uAC00-\uD7A3][A-Za-z\u00C0-\u024F\uAC00-\uD7A3' \-]{0,47}$")
_CONTROL_CHARS_RE = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')

_INITIAL_ADMIN_USERS = manage_user.parse_admin_users()
ADMIN_USERS = set(_INITIAL_ADMIN_USERS)
PRIORITY_USERS = sorted(_INITIAL_ADMIN_USERS) or ['admin']
_DEFAULT_TOKENS_PATH = (
    (DATA_DIR / 'config' / 'tokens.json')
    if os.environ.get('SELFLEARNER_DATA_DIR')
    else (Path.home() / '.config/selflearner/tokens.json')
)
_INITIAL_TOKENS_PATH = Path(
    os.environ.get('SELFLEARNER_TOKENS_PATH', str(_DEFAULT_TOKENS_PATH))
)
TOKENS_PATH = _INITIAL_TOKENS_PATH
_INITIAL_AUTH_REQUIRED = os.environ.get('SELFLEARNER_AUTH_REQUIRED', '1') != '0'
AUTH_REQUIRED = _INITIAL_AUTH_REQUIRED

_DEFAULT_ALLOWED_HOSTS = {'localhost', '127.0.0.1', '[::1]', '::1'}
_INITIAL_ALLOWED_HOSTS = set(_DEFAULT_ALLOWED_HOSTS)
if os.environ.get('SELFLEARNER_ALLOWED_HOSTS'):
    _INITIAL_ALLOWED_HOSTS |= {
        h.strip().lower() for h in os.environ['SELFLEARNER_ALLOWED_HOSTS'].split(',') if h.strip()
    }
ALLOWED_HOSTS = set(_INITIAL_ALLOWED_HOSTS)
_MDNS_LOCAL_RE = re.compile(r'^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.local$')

SYSTEM_PROTECTED_DECKS = {'gsat_level3', 'en_freq_20k', 'en_phrases_10k'}
_RESERVED_DECK_SUFFIXES = ('_priority', '_lemmas')
REFERENCE_SOURCE_DECKS = {'en_freq_20k', 'en_phrases_10k'}
_DEFAULT_TRUSTED_PROXIES = '127.0.0.1,::1,::ffff:127.0.0.1'
_INITIAL_TRUSTED_PROXIES = os.environ.get('SELFLEARNER_TRUSTED_PROXIES', _DEFAULT_TRUSTED_PROXIES)
SELFLEARNER_TRUSTED_PROXIES = _INITIAL_TRUSTED_PROXIES
_INITIAL_TRUST_CF_HEADER = os.environ.get('SELFLEARNER_TRUST_CF_HEADER', '0')
SELFLEARNER_TRUST_CF_HEADER = _INITIAL_TRUST_CF_HEADER
HOST = os.environ.get('SELFLEARNER_HOST', '127.0.0.1').strip() or '127.0.0.1'
PORT = int(os.environ.get('SELFLEARNER_PORT', '8091'))

USER_LOCKS: dict[str, threading.Lock] = {}
DECK_LOCKS: dict[str, threading.RLock] = {}
_DECK_CREATE_LOCK = threading.Lock()
ENRICH_PROCS: dict[str, subprocess.Popen] = {}
ENRICH_UNIT_PROC: tuple[int, subprocess.Popen] | None = None
LOCKS_GUARD = threading.Lock()
_HYBRID_LOCK_PROBE_GUARD = threading.Lock()
_FREQ20K_FLOCK_STATE = threading.local()
_TOKENS_CACHE_LOCK = threading.Lock()
_TOKENS_CACHE: dict[str, object] = {'key': None, 'entries': []}
_RATE_LIMIT_LOCK = threading.Lock()
_LOGIN_RATE_LOCK = threading.Lock()
_PREPARE_AUDIO_TIMESTAMPS: dict[str, deque] = {}
_SUGGEST_SENSES_TIMESTAMPS: dict[str, deque] = {}
_DAILY_ENRICH_COUNTS: dict[tuple[str, str], int] = {}
LOGIN_WINDOW_SEC = 300.0
LOGIN_MAX_PER_IP_USER_5MIN = 10
LOGIN_MAX_PER_IP_5MIN = 25
LOGIN_MAX_PER_USER_5MIN = 30
MAX_TRACKED_IPS = 10_000
_LOGIN_ATTEMPTS_IP_USER: OrderedDict[tuple[str, str], deque] = OrderedDict()
_LOGIN_ATTEMPTS_IP: OrderedDict[str, deque] = OrderedDict()
_LOGIN_ATTEMPTS_USER: OrderedDict[str, deque] = OrderedDict()
_DECK_CACHE_LOCK = threading.Lock()
_DECK_CACHE: OrderedDict = OrderedDict()
_DECK_CACHE_MAX = 512
_RAW_GZIP_CACHE_LOCK = threading.Lock()
_RAW_GZIP_CACHE: OrderedDict = OrderedDict()
_RAW_GZIP_CACHE_MAX = 12


def _get_admin_users() -> set[str]:
    if ADMIN_USERS != _INITIAL_ADMIN_USERS:
        return {str(u).strip().lower() for u in ADMIN_USERS if str(u).strip()}
    if 'SELFLEARNER_ADMIN_USERS' in os.environ:
        return manage_user.parse_admin_users(os.environ['SELFLEARNER_ADMIN_USERS'])
    return ADMIN_USERS


def _default_owner() -> str:
    admins = sorted(_get_admin_users())
    return admins[0] if admins else 'admin'


def _allow_private_hosts() -> bool:
    return os.environ.get('SELFLEARNER_ALLOW_PRIVATE_HOSTS', '0') == '1'


def _is_host_allowed(host_only: str, allowed_hosts: set[str]) -> bool:
    clean = (host_only or '').strip().lower()
    if not clean:
        return False
    if clean in allowed_hosts or f'[{clean}]' in allowed_hosts:
        return True
    if not _allow_private_hosts():
        return False
    bare = clean[1:-1] if (clean.startswith('[') and clean.endswith(']')) else clean
    if _MDNS_LOCAL_RE.match(bare):
        return True
    try:
        ip_obj = ipaddress.ip_address(bare)
        return ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local
    except ValueError:
        return False


def _get_tokens_path() -> Path:
    if TOKENS_PATH != _INITIAL_TOKENS_PATH:
        return TOKENS_PATH
    env_val = os.environ.get('SELFLEARNER_TOKENS_PATH', '').strip()
    if env_val:
        return Path(env_val)
    return TOKENS_PATH


def _is_auth_required() -> bool:
    if AUTH_REQUIRED != _INITIAL_AUTH_REQUIRED:
        return bool(AUTH_REQUIRED)
    return os.environ.get('SELFLEARNER_AUTH_REQUIRED', '1') != '0'


def _get_allowed_hosts() -> set[str]:
    if ALLOWED_HOSTS != _INITIAL_ALLOWED_HOSTS:
        return {str(h).strip().lower() for h in ALLOWED_HOSTS if str(h).strip()}
    env_val = os.environ.get('SELFLEARNER_ALLOWED_HOSTS', '').strip()
    if env_val:
        return _DEFAULT_ALLOWED_HOSTS | {h.strip().lower() for h in env_val.split(',') if h.strip()}
    return ALLOWED_HOSTS


@contextmanager
def _freq20k_rmw_lock():
    """Reentrant per-thread + process-wide LOCK_EX across full RMW cycles on en_freq_20k.json."""
    with get_deck_lock('en_freq_20k'):
        depth = getattr(_FREQ20K_FLOCK_STATE, 'depth', 0)
        if depth > 0:
            _FREQ20K_FLOCK_STATE.depth = depth + 1
            try:
                yield
            finally:
                _FREQ20K_FLOCK_STATE.depth = depth
            return
        FREQ20K_DECK_LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
        lock_f = FREQ20K_DECK_LOCK_PATH.open('a+', encoding='utf-8')
        fcntl.flock(lock_f.fileno(), fcntl.LOCK_EX)
        _FREQ20K_FLOCK_STATE.depth = 1
        try:
            yield
        finally:
            _FREQ20K_FLOCK_STATE.depth = 0
            try:
                fcntl.flock(lock_f.fileno(), fcntl.LOCK_UN)
            finally:
                lock_f.close()


def is_hybrid_tts_running() -> bool:
    """Return True while tts_hybrid_manager.py holds the exclusive .hybrid_tts.lock (probed via LOCK_SH)."""
    with _HYBRID_LOCK_PROBE_GUARD:
        try:
            fd = os.open(str(HYBRID_TTS_LOCK_PATH), os.O_CREAT | os.O_RDWR, 0o644)
        except OSError:
            return False
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except OSError:
                return True
            fcntl.flock(fd, fcntl.LOCK_UN)
            return False
        finally:
            os.close(fd)


WATCHDOG_INTERVAL_SEC = 600
WATCHDOG_COOLDOWN_SEC = 600
WATCHDOG_STATE: dict[str, object] = {
    'enabled': True,
    'intervalSec': WATCHDOG_INTERVAL_SEC,
    'cooldownSec': WATCHDOG_COOLDOWN_SEC,
    'lastCheckedAt': None,
    'lastAction': 'init',
    'lastTriggeredJob': None,
    'lastDeckAttemptAt': {},
    'lastUnitAttemptAt': {},
}


def get_user_lock(username: str) -> threading.Lock:
    with LOCKS_GUARD:
        if username not in USER_LOCKS:
            USER_LOCKS[username] = threading.Lock()
        return USER_LOCKS[username]


def get_deck_lock(deck_id: str) -> threading.RLock:
    with LOCKS_GUARD:
        if deck_id not in DECK_LOCKS:
            DECK_LOCKS[deck_id] = threading.RLock()
        return DECK_LOCKS[deck_id]


def is_enrich_running(deck_id: str) -> bool:
    with LOCKS_GUARD:
        proc = ENRICH_PROCS.get(deck_id)
        if proc is not None and proc.poll() is None:
            return True
        ENRICH_PROCS.pop(deck_id, None)
        return False


def _active_enrich_count_locked() -> int:
    global ENRICH_UNIT_PROC
    count = 0
    for did, proc in list(ENRICH_PROCS.items()):
        if proc.poll() is None:
            count += 1
        else:
            ENRICH_PROCS.pop(did, None)
    if ENRICH_UNIT_PROC is not None:
        if ENRICH_UNIT_PROC[1].poll() is None:
            count += 1
        else:
            ENRICH_UNIT_PROC = None
    return count


def active_enrich_proc_count() -> int:
    with LOCKS_GUARD:
        return _active_enrich_count_locked()


def is_any_enrich_running() -> dict[str, object]:
    global ENRICH_UNIT_PROC
    with LOCKS_GUARD:
        active_decks = []
        for did, proc in list(ENRICH_PROCS.items()):
            if proc.poll() is None:
                active_decks.append(did)
            else:
                ENRICH_PROCS.pop(did, None)
        active_unit = None
        if ENRICH_UNIT_PROC is not None:
            u_num, u_proc = ENRICH_UNIT_PROC
            if u_proc.poll() is None:
                active_unit = u_num
            else:
                ENRICH_UNIT_PROC = None
        return {
            'running': bool(active_decks or active_unit is not None),
            'activeDecks': active_decks,
            'activeUnit': active_unit,
            'activeCount': len(active_decks) + (1 if active_unit is not None else 0),
        }


def spawn_enrichment(
    deck_id: str,
    word_ids: list[str] | None = None,
    limit: int | None = None,
) -> bool:
    """Launch optional enrich_with_agy.py plugin in background if installed and global cap allows."""
    enrich_script = _CODE_DIR / 'enrich_with_agy.py'
    if not enrich_script.is_file():
        return False
    if deck_id in REFERENCE_SOURCE_DECKS and is_hybrid_tts_running():
        return False
    with LOCKS_GUARD:
        if _active_enrich_count_locked() >= MAX_CONCURRENT_ENRICH_PROCS:
            return False
        proc = ENRICH_PROCS.get(deck_id)
        if proc is not None and proc.poll() is None:
            return False
        DECKS_DIR.mkdir(parents=True, exist_ok=True)
        log_path = DECKS_DIR / f'{deck_id}.enrich.log'
        log_f = open(log_path, 'a', encoding='utf-8')
        env = dict(os.environ)
        cmd = [sys.executable, str(enrich_script), '--deck', deck_id]
        if word_ids:
            cmd.extend(['--word-ids', ','.join(word_ids)])
        if limit is not None and limit > 0:
            cmd.extend(['--limit', str(limit)])
        proc = subprocess.Popen(
            cmd,
            cwd=str(DATA_DIR),
            stdout=log_f,
            stderr=log_f,
            env=env,
            start_new_session=True,
        )
        log_f.close()
        ENRICH_PROCS[deck_id] = proc
        return True


def spawn_unit_enrichment(unit_num: int) -> bool:
    """Launch optional enrich_with_agy.py --unit <unit_num> plugin if installed."""
    global ENRICH_UNIT_PROC
    enrich_script = _CODE_DIR / 'enrich_with_agy.py'
    if not enrich_script.is_file():
        return False
    with LOCKS_GUARD:
        if _active_enrich_count_locked() >= MAX_CONCURRENT_ENRICH_PROCS:
            return False
        if ENRICH_UNIT_PROC is not None and ENRICH_UNIT_PROC[1].poll() is None:
            return False
        DECKS_DIR.mkdir(parents=True, exist_ok=True)
        log_path = DECKS_DIR / f'unit_{unit_num:02d}.enrich.log'
        log_f = open(log_path, 'a', encoding='utf-8')
        env = dict(os.environ)
        proc = subprocess.Popen(
            [sys.executable, str(enrich_script), '--unit', str(unit_num)],
            cwd=str(DATA_DIR),
            stdout=log_f,
            stderr=log_f,
            env=env,
            start_new_session=True,
        )
        log_f.close()
        ENRICH_UNIT_PROC = (unit_num, proc)
        return True


def _is_reserved_deck_id(deck_id: str) -> bool:
    clean = (deck_id or '').strip().lower()
    return clean in SYSTEM_PROTECTED_DECKS or clean.endswith(_RESERVED_DECK_SUFFIXES)


def _get_trusted_proxies_raw() -> str:
    if SELFLEARNER_TRUSTED_PROXIES != _INITIAL_TRUSTED_PROXIES:
        return str(SELFLEARNER_TRUSTED_PROXIES)
    return os.environ.get('SELFLEARNER_TRUSTED_PROXIES', _DEFAULT_TRUSTED_PROXIES)


def _trust_cf_header() -> bool:
    if SELFLEARNER_TRUST_CF_HEADER != _INITIAL_TRUST_CF_HEADER:
        return str(SELFLEARNER_TRUST_CF_HEADER).strip() == '1'
    return os.environ.get('SELFLEARNER_TRUST_CF_HEADER', '0').strip() == '1'


def _parse_ip_normalized(raw_ip: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    s = (raw_ip or '').strip()
    if not s:
        return None
    if s.startswith('[') and ']' in s:
        s = s[1 : s.index(']')]
    if '%' in s:
        s = s.split('%', 1)[0]
    try:
        ip_obj = ipaddress.ip_address(s)
    except ValueError:
        return None
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        return ip_obj.ipv4_mapped
    return ip_obj


def _canonicalize_client_ip(raw_ip: str) -> str:
    ip_obj = _parse_ip_normalized(raw_ip)
    if ip_obj is None:
        cleaned = (raw_ip or '').strip()[:64]
        return cleaned or 'unknown'
    if isinstance(ip_obj, ipaddress.IPv6Address):
        return str(ipaddress.IPv6Network((ip_obj, 64), strict=False))
    return str(ip_obj)


def _get_trusted_proxy_networks() -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
    raw = _get_trusted_proxies_raw()
    nets: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = []
    for part in raw.split(','):
        item = part.strip()
        if not item:
            continue
        if '/' in item:
            try:
                nets.append(ipaddress.ip_network(item, strict=False))
            except ValueError:
                continue
        else:
            ip_obj = _parse_ip_normalized(item)
            if ip_obj is not None:
                prefix = 32 if isinstance(ip_obj, ipaddress.IPv4Address) else 128
                nets.append(ipaddress.ip_network((ip_obj, prefix), strict=False))
    return nets


def _is_trusted_proxy(raw_ip: str, trusted_nets: list[ipaddress.IPv4Network | ipaddress.IPv6Network]) -> bool:
    ip_obj = _parse_ip_normalized(raw_ip)
    if ip_obj is None:
        return False
    return any(ip_obj in net for net in trusted_nets)


def _extract_client_ip(handler: BaseHTTPRequestHandler) -> str:
    peer_ip = (handler.client_address[0] or '').strip() if handler.client_address else ''
    trusted_nets = _get_trusted_proxy_networks()
    if _is_trusted_proxy(peer_ip, trusted_nets):
        if _trust_cf_header():
            for hdr in ('CF-Connecting-IP', 'True-Client-IP'):
                val = (handler.headers.get(hdr) or '').strip()
                if val and _parse_ip_normalized(val) is not None:
                    return _canonicalize_client_ip(val)
        x_real = (handler.headers.get('X-Real-IP') or '').strip()
        if x_real and _parse_ip_normalized(x_real) is not None:
            return _canonicalize_client_ip(x_real)
        if hasattr(handler.headers, 'get_all'):
            xff_vals = handler.headers.get_all('X-Forwarded-For') or []
        else:
            raw_xff = handler.headers.get('X-Forwarded-For')
            xff_vals = [raw_xff] if raw_xff else []
        if xff_vals:
            parts = [p.strip() for raw_hdr in xff_vals for p in str(raw_hdr).split(',') if p.strip()]
            valid_parts = [p for p in parts if _parse_ip_normalized(p) is not None]
            for cand in reversed(valid_parts):
                if not _is_trusted_proxy(cand, trusted_nets):
                    return _canonicalize_client_ip(cand)
            if valid_parts:
                return _canonicalize_client_ip(valid_parts[0])
    return _canonicalize_client_ip(peer_ip)


def _get_rate_deque_lru(store: OrderedDict, key: object, cutoff: float, cap: int) -> deque:
    dq = store.get(key)
    if dq is not None:
        store.move_to_end(key)
    else:
        for _ in range(min(32, len(store))):
            oldest_k, oldest_dq = next(iter(store.items()))
            if not oldest_dq or oldest_dq[-1] < cutoff:
                store.pop(oldest_k, None)
            else:
                break
        while len(store) >= cap:
            store.popitem(last=False)
        dq = deque()
        store[key] = dq
    while dq and dq[0] < cutoff:
        dq.popleft()
    return dq


def _check_login_rate_limit(client_ip: str, username: str) -> bool:
    """Return True if login attempt is under sliding-window rate limits, else False."""
    now = time.monotonic()
    cutoff = now - LOGIN_WINDOW_SEC
    ip_key = _canonicalize_client_ip(client_ip)
    user_key = (username or '').strip().lower()[:32]
    pair_key = (ip_key, user_key)
    with _LOGIN_RATE_LOCK:
        dq_ip = _get_rate_deque_lru(_LOGIN_ATTEMPTS_IP, ip_key, cutoff, MAX_TRACKED_IPS)
        dq_pair = _get_rate_deque_lru(_LOGIN_ATTEMPTS_IP_USER, pair_key, cutoff, MAX_TRACKED_IPS)
        dq_user = _get_rate_deque_lru(_LOGIN_ATTEMPTS_USER, user_key, cutoff, MAX_TRACKED_IPS) if user_key else None

        if (
            len(dq_ip) >= LOGIN_MAX_PER_IP_5MIN
            or len(dq_pair) >= LOGIN_MAX_PER_IP_USER_5MIN
            or (dq_user is not None and len(dq_user) >= LOGIN_MAX_PER_USER_5MIN)
        ):
            return False
        dq_ip.append(now)
        dq_pair.append(now)
        if dq_user is not None:
            dq_user.append(now)
        return True


def _invalidate_tokens_cache() -> None:
    with _TOKENS_CACHE_LOCK:
        _TOKENS_CACHE['key'] = None
        _TOKENS_CACHE['entries'] = []


def _check_prepare_audio_rate_limit(username: str) -> bool:
    """Return True if under PREPARE_AUDIO_MAX_PER_MIN sliding window, else False."""
    now = time.monotonic()
    cutoff = now - 60.0
    with _RATE_LIMIT_LOCK:
        dq = _PREPARE_AUDIO_TIMESTAMPS.get(username)
        if dq is None:
            dq = deque()
            _PREPARE_AUDIO_TIMESTAMPS[username] = dq
        while dq and dq[0] < cutoff:
            dq.popleft()
        if len(dq) >= PREPARE_AUDIO_MAX_PER_MIN:
            return False
        dq.append(now)
        return True


def _check_suggest_senses_rate_limit(username: str) -> bool:
    """Return True if under SUGGEST_SENSES_MAX_PER_MIN sliding window, else False."""
    now = time.monotonic()
    cutoff = now - 60.0
    with _RATE_LIMIT_LOCK:
        dq = _SUGGEST_SENSES_TIMESTAMPS.get(username)
        if dq is None:
            dq = deque()
            _SUGGEST_SENSES_TIMESTAMPS[username] = dq
        while dq and dq[0] < cutoff:
            dq.popleft()
        if len(dq) >= SUGGEST_SENSES_MAX_PER_MIN:
            return False
        dq.append(now)
        return True


def _reserve_daily_enrich_quota(username: str, word_count: int) -> bool:
    """Atomically check & increment per-user daily enrichment word quota (max 500/day)."""
    count = max(0, int(word_count))
    if count <= 0:
        return True
    today = datetime.now().strftime('%Y-%m-%d')
    with _RATE_LIMIT_LOCK:
        for k in list(_DAILY_ENRICH_COUNTS.keys()):
            if k[0] != today:
                _DAILY_ENRICH_COUNTS.pop(k, None)
        cur = _DAILY_ENRICH_COUNTS.get((today, username), 0)
        if cur + count > DAILY_ENRICH_MAX_WORDS:
            return False
        _DAILY_ENRICH_COUNTS[(today, username)] = cur + count
        return True


def _next_builtin_unit_missing_audio() -> int | None:
    if not VOCAB_L3_PATH.exists():
        return None
    try:
        vocab = json.loads(VOCAB_L3_PATH.read_text(encoding='utf-8'))
    except Exception:
        return None
    units = sorted({int(w.get('unit') or 0) for w in vocab.get('words', []) if int(w.get('unit') or 0) > 0})
    for u in units:
        u_words = [w for w in vocab.get('words', []) if int(w.get('unit') or 0) == u]
        if any(not w.get('audioId') for w in u_words):
            return u
    return None


def _is_deck_paused(d: dict) -> bool:
    return bool(d.get('enrichPaused')) or str(d.get('enrichStatus') or '') == 'paused'


def _iter_deck_json_files() -> list[Path]:
    """Yield real deck JSON files in DECKS_DIR, skipping *_priority.json and *_lemmas.json."""
    if DECKS_DIR.exists():
        files = [
            p
            for p in sorted(DECKS_DIR.glob('*.json'))
            if DECK_ID_RE.match(p.stem)
            and not p.name.endswith('_priority.json')
            and not p.name.endswith('_lemmas.json')
        ]
    else:
        files = []

    live_keys = {str(p.resolve()) for p in files}
    decks_root = DECKS_DIR.resolve()
    with _DECK_CACHE_LOCK:
        stale_keys = [
            k
            for k in _DECK_CACHE
            if k not in live_keys and Path(k).parent == decks_root
        ]
        for k in stale_keys:
            _DECK_CACHE.pop(k, None)
        external_candidates = [
            k
            for k in _DECK_CACHE
            if k not in live_keys and Path(k).parent != decks_root
        ]
    missing_external = [k for k in external_candidates if not Path(k).is_file()]
    if missing_external:
        with _DECK_CACHE_LOCK:
            for k in missing_external:
                _DECK_CACHE.pop(k, None)
    return files


def _count_ready_audio(words: list, is_builtin: bool = False) -> int:
    if is_builtin:
        return sum(1 for w in words if isinstance(w, dict) and w.get('audioId'))
    ready = 0
    for w in words:
        if not isinstance(w, dict):
            continue
        has_w = bool(w.get('wordAudioUrl'))
        has_e = bool(w.get('exAudioUrl')) or not str(w.get('exampleEn') or '').strip()
        if has_w and has_e:
            ready += 1
    return ready


def _get_cached_deck_meta(
    path: Path,
    *,
    default_id: str | None = None,
    is_builtin: bool = False,
) -> dict[str, object] | None:
    """Return mtime+size+ino cached deck summary metadata without re-parsing unchanged JSON files."""
    if not path.is_file():
        return None
    try:
        st = path.stat()
    except OSError:
        return None
    cache_key = str(path.resolve())
    sig = (st.st_mtime_ns, st.st_size, st.st_ino)
    with _DECK_CACHE_LOCK:
        cached = _DECK_CACHE.get(cache_key)
        if cached is not None and cached.get('sig') == sig:
            _DECK_CACHE.move_to_end(cache_key)
            return cached

    try:
        d = json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        return None
    if not isinstance(d, dict):
        return None

    deck_id = str(d.get('id') or default_id or path.stem).strip().lower()
    if is_builtin:
        deck_id = 'gsat_level3'
        owner = _default_owner()
        visibility = 'shared'
        builtin_flag = True
        enrich_status = 'idle'
        apkg_url = 'GSAT_Level3_Units1-24.apkg'
    else:
        owner = _deck_owner(d)
        visibility = _deck_visibility(d)
        builtin_flag = bool(d.get('isBuiltin', False))
        enrich_status = str(d.get('enrichStatus') or 'idle')
        apkg_url = d.get('apkgUrl')

    words = d.get('words') or []
    if not isinstance(words, list):
        words = []
    source_deck_id = d.get('sourceDeckId')
    source_word_ids = d.get('sourceWordIds') if isinstance(d.get('sourceWordIds'), list) else None

    if source_deck_id and source_word_ids is not None:
        inline_words_count = len(words)
        total_words = len(source_word_ids) + inline_words_count
        total_units = max(1, (total_words + 199) // 200)
        pending = sum(1 for w in words if isinstance(w, dict) and w.get('pendingEnrichment'))
        missing_audio = sum(
            1 for w in words if isinstance(w, dict) and (not w.get('wordAudioUrl') or not w.get('exAudioUrl'))
        )
        ready_audio = len(source_word_ids) + _count_ready_audio(words, is_builtin=False)
        clean_src_ids: tuple[str, ...] | None = tuple(str(x) for x in source_word_ids)
    else:
        inline_words_count = len(words)
        total_words = len(words)
        total_units = int(d.get('totalUnits') or 1)
        pending = sum(1 for w in words if isinstance(w, dict) and w.get('pendingEnrichment'))
        missing_audio = sum(
            1 for w in words if isinstance(w, dict) and (not w.get('wordAudioUrl') or not w.get('exAudioUrl'))
        )
        ready_audio = _count_ready_audio(words, is_builtin=is_builtin)
        clean_src_ids = None

    pending_ids: frozenset[str] | None = None
    if deck_id == 'en_freq_20k':
        pending_ids = frozenset(
            w['id']
            for w in words
            if isinstance(w, dict)
            and w.get('id')
            and (w.get('pendingEnrichment') or not w.get('wordAudioUrl') or not w.get('exAudioUrl'))
        )

    title_str = str(d.get('title') or deck_id)
    meta: dict[str, object] = {
        'sig': sig,
        'mtime_ns': st.st_mtime_ns,
        'size': st.st_size,
        'ino': st.st_ino,
        'id': deck_id,
        'title': title_str,
        'title_norm': _normalize_deck_title(title_str),
        'edition': str(d.get('edition') or ''),
        'totalWords': total_words,
        'totalUnits': total_units,
        'pendingCount': pending,
        'missingAudioCount': missing_audio,
        'readyAudioCount': ready_audio,
        'enrichStatus': enrich_status,
        'enrichPaused': _is_deck_paused(d),
        'quotaPausedAt': d.get('quotaPausedAt'),
        'apkgUrl': apkg_url,
        'googleSheetUrl': d.get('googleSheetUrl'),
        'isBuiltin': builtin_flag,
        'isSystemProtected': deck_id in SYSTEM_PROTECTED_DECKS or builtin_flag,
        'owner': owner,
        'visibility': visibility,
        'sourceDeckId': source_deck_id,
        'sourceWordIds': clean_src_ids,
        'sourceWordCount': len(clean_src_ids) if clean_src_ids is not None else None,
        'inlineWordCount': inline_words_count,
        'updatedAt': d.get('updatedAt'),
        'hasWords': bool(words),
        'pendingIds': pending_ids,
    }
    with _DECK_CACHE_LOCK:
        _DECK_CACHE[cache_key] = meta
        _DECK_CACHE.move_to_end(cache_key)
        while len(_DECK_CACHE) > _DECK_CACHE_MAX:
            _DECK_CACHE.popitem(last=False)
    return meta


def get_watchdog_snapshot() -> dict:
    active = is_any_enrich_running()
    paused_decks = []
    manually_paused_decks = []
    if DECKS_DIR.exists():
        for p in _iter_deck_json_files():
            if not DECK_ID_RE.match(p.stem):
                continue
            meta = _get_cached_deck_meta(p, default_id=p.stem)
            if not meta:
                continue
            pending = int(meta['pendingCount'])  # type: ignore[arg-type]
            missing_audio = int(meta['missingAudioCount'])  # type: ignore[arg-type]
            status = str(meta['enrichStatus'])
            if meta['enrichPaused']:
                manually_paused_decks.append(
                    {
                        'id': p.stem,
                        'enrichStatus': 'paused',
                        'pendingCount': pending,
                        'missingAudioCount': missing_audio,
                    }
                )
                continue
            if status in ('quota_paused', 'error') or pending > 0 or missing_audio > 0:
                paused_decks.append(
                    {
                        'id': p.stem,
                        'enrichStatus': status,
                        'pendingCount': pending,
                        'missingAudioCount': missing_audio,
                        'quotaPausedAt': meta.get('quotaPausedAt'),
                    }
                )
    with LOCKS_GUARD:
        state_copy = {
            'enabled': WATCHDOG_STATE['enabled'],
            'intervalSec': WATCHDOG_STATE['intervalSec'],
            'cooldownSec': WATCHDOG_STATE['cooldownSec'],
            'lastCheckedAt': WATCHDOG_STATE['lastCheckedAt'],
            'lastAction': WATCHDOG_STATE['lastAction'],
            'lastTriggeredJob': WATCHDOG_STATE['lastTriggeredJob'],
        }
    return {
        'runningJobs': active,
        'pausedDecks': paused_decks,
        'manuallyPausedDecks': manually_paused_decks,
        'nextBuiltinUnitMissingAudio': _next_builtin_unit_missing_audio(),
        'watchdogState': state_copy,
    }


def _load_freq20k_priority_ids() -> list[str]:
    if not FREQ20K_PRIORITY_PATH.exists():
        return []
    try:
        data = json.loads(FREQ20K_PRIORITY_PATH.read_text(encoding='utf-8'))
        raw = data.get('wordIds') if isinstance(data, dict) else []
        return [str(x).strip() for x in raw if WORD_ID_RE.match(str(x).strip())]
    except Exception:
        return []


def enqueue_freq20k_priority_ids(word_ids: list[str], *, prepend_front: bool = True) -> list[str]:
    """Queue requested Word database IDs for prioritized enrichment (front by default so user lists jump ahead of background queues)."""
    clean_new: list[str] = []
    seen_new: set[str] = set()
    for raw in word_ids:
        wid = str(raw).strip()
        if WORD_ID_RE.match(wid) and wid.startswith('en_freq_20k_') and wid not in seen_new:
            seen_new.add(wid)
            clean_new.append(wid)
    if not clean_new:
        return _load_freq20k_priority_ids()
    with get_deck_lock('en_freq_20k_priority'):
        existing = _load_freq20k_priority_ids()
        if prepend_front:
            merged = list(clean_new)
            for wid in existing:
                if wid not in seen_new:
                    seen_new.add(wid)
                    merged.append(wid)
        else:
            merged = list(existing)
            seen = set(existing)
            for wid in clean_new:
                if wid not in seen:
                    seen.add(wid)
                    merged.append(wid)
        merged = merged[:25000]
        write_json_atomic(FREQ20K_PRIORITY_PATH, {'updatedAt': now_iso(), 'wordIds': merged})
        return merged


def _pending_freq20k_priority_ids(limit: int = 16) -> list[str]:
    """Return prioritized 20k IDs needing enrichment/audio, putting text-pending items before audio-only retries."""
    queued = _load_freq20k_priority_ids()
    if not queued or not FREQ20K_DECK_PATH.exists():
        return []
    try:
        with get_deck_lock('en_freq_20k'):
            deck = json.loads(FREQ20K_DECK_PATH.read_text(encoding='utf-8'))
    except Exception:
        return []
    by_id = {w.get('id'): w for w in (deck.get('words') or []) if isinstance(w, dict) and w.get('id')}
    needs_text_ids: list[str] = []
    needs_audio_only_ids: list[str] = []
    remaining_queue: list[str] = []
    for wid in queued:
        w = by_id.get(wid)
        if not w:
            continue
        w_url_rel = str(w.get('wordAudioUrl') or '').split('?', 1)[0].lstrip('/')
        e_url_rel = str(w.get('exAudioUrl') or '').split('?', 1)[0].lstrip('/')
        w_mp3 = (DATA_DIR / w_url_rel) if w_url_rel else (APKG_MEDIA_DIR_PATH / f'sl_{wid}_word.mp3')
        e_mp3 = (DATA_DIR / e_url_rel) if e_url_rel else (APKG_MEDIA_DIR_PATH / f'sl_{wid}_ex.mp3')
        needs_text = (
            bool(w.get('pendingEnrichment'))
            or not str(w.get('exampleEn') or '').strip()
            or '待本機 agy' in str(w.get('meaningZh') or '')
        )
        needs_audio = not (w_mp3.exists() and e_mp3.exists() and w.get('wordAudioUrl') and w.get('exAudioUrl'))
        if needs_text or needs_audio:
            remaining_queue.append(wid)
            if needs_text:
                needs_text_ids.append(wid)
            else:
                needs_audio_only_ids.append(wid)
    if len(remaining_queue) != len(queued):
        with get_deck_lock('en_freq_20k_priority'):
            write_json_atomic(FREQ20K_PRIORITY_PATH, {'updatedAt': now_iso(), 'wordIds': remaining_queue})
    return (needs_text_ids + needs_audio_only_ids)[:limit]


def check_and_resume_quota_paused_jobs(force: bool = False) -> dict:
    active = is_any_enrich_running()
    now_ts = time.time()
    checked_at = now_iso()

    if active['running']:
        with LOCKS_GUARD:
            WATCHDOG_STATE['lastCheckedAt'] = checked_at
            WATCHDOG_STATE['lastAction'] = 'busy_skip'
        return get_watchdog_snapshot()

    DECKS_DIR.mkdir(parents=True, exist_ok=True)
    saw_cooldown_deck = False

    # 1. Resume any user custom non-reference deck needing word enrichment or Charon audio
    for p in _iter_deck_json_files():
        did = p.stem
        if not DECK_ID_RE.match(did) or did in REFERENCE_SOURCE_DECKS:
            continue
        try:
            meta = _get_cached_deck_meta(p, default_id=did)
            if not meta or meta['sourceDeckId'] or meta['enrichPaused'] or not meta['hasWords']:
                continue
            status = str(meta['enrichStatus'])
            needs_work = (
                status in ('quota_paused', 'error')
                or int(meta['pendingCount']) > 0  # type: ignore[arg-type]
                or int(meta['missingAudioCount']) > 0  # type: ignore[arg-type]
            )
            if not needs_work:
                continue
            with LOCKS_GUARD:
                last_attempts: dict = WATCHDOG_STATE['lastDeckAttemptAt']  # type: ignore[assignment]
                last_try = float(last_attempts.get(did, 0.0))
            if not force and (now_ts - last_try) < WATCHDOG_COOLDOWN_SEC:
                saw_cooldown_deck = True
                continue
            with get_deck_lock(did):
                d = json.loads(p.read_text(encoding='utf-8'))
                if d.get('sourceDeckId') or _is_deck_paused(d):
                    continue
                d['enrichStatus'] = 'running'
                d['updatedAt'] = now_iso()
                write_json_atomic(p, d)
            with LOCKS_GUARD:
                last_attempts = WATCHDOG_STATE['lastDeckAttemptAt']  # type: ignore[assignment]
                last_attempts[did] = now_ts
                WATCHDOG_STATE['lastCheckedAt'] = checked_at
                WATCHDOG_STATE['lastAction'] = f'resumed_deck:{did}'
                WATCHDOG_STATE['lastTriggeredJob'] = f'deck:{did}@{checked_at}'
            spawn_enrichment(did)
            return get_watchdog_snapshot()
        except Exception:
            continue

    # 2. Priority 20k words explicitly requested by Training Lists or active user queue
    hybrid_active = is_hybrid_tts_running()
    if not saw_cooldown_deck and not hybrid_active:
        prio_batch = _pending_freq20k_priority_ids(limit=16)
        if prio_batch:
            with LOCKS_GUARD:
                last_attempts = WATCHDOG_STATE['lastDeckAttemptAt']  # type: ignore[assignment]
                last_try = float(last_attempts.get('en_freq_20k_prio', 0.0))
            if force or (now_ts - last_try) >= WATCHDOG_COOLDOWN_SEC:
                with LOCKS_GUARD:
                    last_attempts = WATCHDOG_STATE['lastDeckAttemptAt']  # type: ignore[assignment]
                    last_attempts['en_freq_20k_prio'] = now_ts
                    WATCHDOG_STATE['lastCheckedAt'] = checked_at
                    WATCHDOG_STATE['lastAction'] = f'resumed_freq20k_prio:{len(prio_batch)}'
                    WATCHDOG_STATE['lastTriggeredJob'] = f'freq20k_prio:{len(prio_batch)}@{checked_at}'
                spawn_enrichment('en_freq_20k', word_ids=prio_batch)
                return get_watchdog_snapshot()
            saw_cooldown_deck = True

    # 3. Built-in GSAT Level 3 units missing Charon audio
    next_unit = _next_builtin_unit_missing_audio()
    if next_unit is not None and not saw_cooldown_deck:
        with LOCKS_GUARD:
            unit_attempts: dict = WATCHDOG_STATE['lastUnitAttemptAt']  # type: ignore[assignment]
            last_unit_try = float(unit_attempts.get(next_unit, 0.0))
        if force or (now_ts - last_unit_try) >= WATCHDOG_COOLDOWN_SEC:
            with LOCKS_GUARD:
                unit_attempts = WATCHDOG_STATE['lastUnitAttemptAt']  # type: ignore[assignment]
                unit_attempts[next_unit] = now_ts
                WATCHDOG_STATE['lastCheckedAt'] = checked_at
                WATCHDOG_STATE['lastAction'] = f'resumed_unit:{next_unit}'
                WATCHDOG_STATE['lastTriggeredJob'] = f'unit:{next_unit}@{checked_at}'
            spawn_unit_enrichment(next_unit)
            return get_watchdog_snapshot()

    # 4. Idle trickle for en_freq_20k starting at freqRank #1 -> #20,000
    if next_unit is None and not saw_cooldown_deck and FREQ20K_DECK_PATH.exists():
        if hybrid_active or is_hybrid_tts_running():
            with LOCKS_GUARD:
                WATCHDOG_STATE['lastCheckedAt'] = checked_at
                WATCHDOG_STATE['lastAction'] = 'hybrid_tts_lock_skip'
            return get_watchdog_snapshot()
        try:
            f20_meta = _get_cached_deck_meta(FREQ20K_DECK_PATH, default_id='en_freq_20k')
            has_pending = bool(f20_meta) and (not f20_meta['enrichPaused']) and (
                int(f20_meta['pendingCount']) > 0  # type: ignore[arg-type]
                or int(f20_meta['missingAudioCount']) > 0  # type: ignore[arg-type]
            )
            if has_pending:
                with LOCKS_GUARD:
                    last_attempts = WATCHDOG_STATE['lastDeckAttemptAt']  # type: ignore[assignment]
                    last_try = float(last_attempts.get('en_freq_20k', 0.0))
                if force or (now_ts - last_try) >= WATCHDOG_COOLDOWN_SEC:
                    with LOCKS_GUARD:
                        last_attempts = WATCHDOG_STATE['lastDeckAttemptAt']  # type: ignore[assignment]
                        last_attempts['en_freq_20k'] = now_ts
                        WATCHDOG_STATE['lastCheckedAt'] = checked_at
                        WATCHDOG_STATE['lastAction'] = 'resumed_deck:en_freq_20k'
                        WATCHDOG_STATE['lastTriggeredJob'] = f'deck:en_freq_20k@{checked_at}'
                    spawn_enrichment('en_freq_20k', limit=16)
                    return get_watchdog_snapshot()
        except Exception:
            pass

    with LOCKS_GUARD:
        WATCHDOG_STATE['lastCheckedAt'] = checked_at
        if hybrid_active:
            WATCHDOG_STATE['lastAction'] = 'hybrid_tts_lock_skip'
        else:
            WATCHDOG_STATE['lastAction'] = 'cooldown_waiting' if (saw_cooldown_deck or next_unit is not None) else 'idle'
    return get_watchdog_snapshot()


def quota_watchdog_loop(interval_sec: int = WATCHDOG_INTERVAL_SEC) -> None:
    time.sleep(15)
    while True:
        try:
            check_and_resume_quota_paused_jobs(force=False)
        except Exception as exc:
            with LOCKS_GUARD:
                WATCHDOG_STATE['lastAction'] = f'error:{exc}'
                WATCHDOG_STATE['lastCheckedAt'] = now_iso()
        time.sleep(interval_sec)


def _normalize_deck_title(title: str) -> str:
    return re.sub(r'\s+', ' ', str(title or '').strip()).casefold()


def find_deck_by_title(
    title: str,
    exclude_deck_id: str | None = None,
    *,
    owner: str | None = None,
) -> dict | None:
    target = _normalize_deck_title(title)
    if not target or not DECKS_DIR.exists():
        return None
    excl = (exclude_deck_id or '').strip().lower()
    owner_norm = (owner or '').strip().lower() or None
    for p in _iter_deck_json_files():
        did = p.stem.lower()
        if excl and did == excl:
            continue
        meta = _get_cached_deck_meta(p, default_id=p.stem)
        if not meta:
            continue
        if owner_norm is not None:
            vis = str(meta.get('visibility') or 'shared').strip().lower()
            deck_owner = str(meta.get('owner') or _default_owner()).strip().lower()
            if vis == 'private' and deck_owner != owner_norm:
                continue
        if meta['title_norm'] == target:
            return {'id': str(meta['id']), 'title': str(meta['title'])}
    return None


def make_deck_slug(title: str, custom_id: str = '') -> str:
    cand = re.sub(r'[^a-z0-9_-]+', '_', (custom_id or title).strip().lower()).strip('_-')
    if cand and not _is_reserved_deck_id(cand) and DECK_ID_RE.match(cand):
        if not (DECKS_DIR / f'{cand}.json').exists():
            return cand
        return f'{cand[:28]}_{int(time.time())}_{secrets.token_hex(2)}'
    return f'deck_{int(time.time())}_{secrets.token_hex(2)}'


def parse_word_inputs(raw_words) -> list[str]:
    if isinstance(raw_words, list):
        pieces = [str(x) for x in raw_words]
    else:
        pieces = re.split(r'[\n,;]+', str(raw_words or ''))
    out: list[str] = []
    seen: set[str] = set()
    for p in pieces:
        cleaned = re.sub(r'\s+', ' ', p).strip()
        if not cleaned:
            continue
        if not WORD_INPUT_RE.match(cleaned):
            raise ValueError('單字格式不符，僅允許英文字母、韓文、空白、連字號與撇號 (上限 48 字元)')
        if cleaned.lower() in seen:
            continue
        seen.add(cleaned.lower())
        out.append(cleaned)
        if len(out) > MAX_WORDS_PER_REQUEST:
            raise ValueError(f'單次最多新增 {MAX_WORDS_PER_REQUEST} 個單字')
    return out


def _sanitize_text_field(val: object, max_len: int, *, strip_newlines: bool = True) -> str:
    s = str(val if val is not None else '')
    s = _CONTROL_CHARS_RE.sub('', s)
    if strip_newlines:
        s = s.replace('\r', ' ').replace('\n', ' ')
    else:
        s = s.replace('\r\n', '\n').replace('\r', '\n')
    s = s.strip()
    if len(s) > max_len:
        s = s[:max_len]
    return s


def _sanitize_audio_url(val: object) -> str | None:
    if val is None:
        return None
    s = _CONTROL_CHARS_RE.sub('', str(val)).strip()
    if not s:
        return None
    low = s.lower()
    if low.startswith(('javascript:', 'data:', 'vbscript:', 'file:')):
        return None
    return s[:300]


def validate_and_sanitize_put_words(raw_words: list) -> list[dict]:
    """Validate PUT /api/decks/{id} words[] schema against ID/XSS/size bounds."""
    out: list[dict] = []
    for idx, item in enumerate(raw_words):
        if not isinstance(item, dict):
            raise ValueError('words[] 元素必須為物件')
        wid = str(item.get('id') or '').strip()
        if not WORD_ID_RE.match(wid):
            raise ValueError('單字 id 格式無效')
        raw_word = str(item.get('word') or '')
        if _CONTROL_CHARS_RE.search(raw_word) or '\n' in raw_word or '\r' in raw_word:
            raise ValueError('單字名稱不可包含控制字元')
        word_clean = raw_word.strip()
        if not word_clean or len(word_clean) > 64:
            raise ValueError('單字名稱長度必須介於 1~64 字元')

        raw_phrases = item.get('phrases')
        clean_phrases: list[dict[str, str]] = []
        if isinstance(raw_phrases, list):
            for p in raw_phrases[:10]:
                if isinstance(p, dict):
                    en_p = _sanitize_text_field(p.get('en'), 200)
                    zh_p = _sanitize_text_field(p.get('zh'), 200)
                    if en_p or zh_p:
                        clean_phrases.append({'en': en_p, 'zh': zh_p})

        try:
            unit_val = max(1, int(item.get('unit') or 1))
        except (TypeError, ValueError) as exc:
            raise ValueError('unit 必須為正整數') from exc

        sanitized: dict[str, object] = {
            'id': wid,
            'index': idx + 1,
            'unit': unit_val,
            'word': word_clean,
            'pos': _sanitize_text_field(item.get('pos'), 64),
            'phonetic': _sanitize_text_field(item.get('phonetic'), 128),
            'meaningZh': _sanitize_text_field(item.get('meaningZh'), 400, strip_newlines=False),
            'meaningEn': _sanitize_text_field(item.get('meaningEn'), 400, strip_newlines=False),
            'phrases': clean_phrases,
            'exampleEn': _sanitize_text_field(item.get('exampleEn'), 500, strip_newlines=False),
            'exampleZh': _sanitize_text_field(item.get('exampleZh'), 500, strip_newlines=False),
            'pendingEnrichment': bool(item.get('pendingEnrichment', False)),
        }
        if item.get('unitTitle') is not None:
            sanitized['unitTitle'] = _sanitize_text_field(item.get('unitTitle'), 120)
        if item.get('audioId') is not None:
            aid = _sanitize_text_field(item.get('audioId'), 64)
            sanitized['audioId'] = aid or None
        else:
            sanitized['audioId'] = None
        for url_k in ('wordAudioUrl', 'exAudioUrl'):
            cleaned_u = _sanitize_audio_url(item.get(url_k))
            if cleaned_u:
                sanitized[url_k] = cleaned_u
        if item.get('externalGuid') is not None:
            sanitized['externalGuid'] = _sanitize_text_field(item.get('externalGuid'), 64) or None
        if item.get('pronKey') is not None:
            sanitized['pronKey'] = _sanitize_text_field(item.get('pronKey'), 128)
        if item.get('freqRank') is not None:
            try:
                sanitized['freqRank'] = int(item['freqRank'])
            except (TypeError, ValueError):
                pass
        if item.get('freqZipf') is not None:
            try:
                sanitized['freqZipf'] = float(item['freqZipf'])
            except (TypeError, ValueError):
                pass
        if item.get('senseHint') is not None:
            sh = _sanitize_text_field(item.get('senseHint'), 120)
            if sh:
                sanitized['senseHint'] = sh
        if item.get('senseHintEn') is not None:
            she = _sanitize_text_field(item.get('senseHintEn'), 120)
            if she and not re.search(r'[\u3400-\u9FFF]', she):
                sanitized['senseHintEn'] = she
        if item.get('parentWordId') is not None:
            pwid = str(item.get('parentWordId') or '').strip()
            if WORD_ID_RE.match(pwid):
                sanitized['parentWordId'] = pwid
        if isinstance(item.get('translations'), dict):
            clean_trans: dict[str, dict[str, object]] = {}
            for lang_k, loc_v in list(item['translations'].items())[:10]:
                lk = _sanitize_text_field(lang_k, 16)
                if not lk or not isinstance(loc_v, dict):
                    continue
                loc_obj: dict[str, object] = {
                    'meaning': _sanitize_text_field(loc_v.get('meaning'), 400, strip_newlines=False),
                }
                if loc_v.get('example') is not None:
                    loc_obj['example'] = _sanitize_text_field(loc_v.get('example'), 500, strip_newlines=False)
                if loc_v.get('senseHint') is not None:
                    loc_obj['senseHint'] = _sanitize_text_field(loc_v.get('senseHint'), 120)
                if isinstance(loc_v.get('phrases'), list):
                    loc_obj['phrases'] = [_sanitize_text_field(x, 200) for x in loc_v['phrases'][:10] if x]
                clean_trans[lk] = loc_obj
            if clean_trans:
                sanitized['translations'] = clean_trans
        if item.get('enrichedAt') is not None:
            sanitized['enrichedAt'] = _sanitize_text_field(item.get('enrichedAt'), 64)
        out.append(sanitized)
    return out


def _sanitize_sense_cards_payload(
    raw_cards: list,
    *,
    deck_id: str,
    start_seq: int,
    existing_ids: set[str],
    default_unit: int = 1,
) -> tuple[list[dict], int]:
    """Validate and sanitize explicit sense-card objects for POST /decks/{id}/words."""
    if not isinstance(raw_cards, list) or not raw_cards:
        raise ValueError('cards 必須為非空陣列')
    if len(raw_cards) > 50:
        raise ValueError('單次最多新增 50 張詞義卡')
    out: list[dict] = []
    next_seq = max(1, int(start_seq))
    seen_ids = set(existing_ids)

    for raw in raw_cards:
        if not isinstance(raw, dict):
            raise ValueError('cards[] 元素必須為物件')
        raw_word = str(raw.get('word') or '')
        if _CONTROL_CHARS_RE.search(raw_word) or '\n' in raw_word or '\r' in raw_word:
            raise ValueError('單字名稱不可包含控制字元')
        word_clean = raw_word.strip()
        if not word_clean or len(word_clean) > 64:
            raise ValueError('單字名稱長度必須介於 1~64 字元')

        req_id = str(raw.get('id') or '').strip()
        if req_id and WORD_ID_RE.match(req_id) and req_id not in seen_ids:
            wid = req_id
        else:
            wid = f'{deck_id}_s{next_seq:04d}'
            while wid in seen_ids:
                next_seq += 1
                wid = f'{deck_id}_s{next_seq:04d}'
            next_seq += 1
        seen_ids.add(wid)

        try:
            unit_val = max(1, int(raw.get('unit') or default_unit))
        except (TypeError, ValueError):
            unit_val = max(1, int(default_unit))

        raw_phrases = raw.get('phrases')
        clean_phrases: list[dict[str, str]] = []
        if isinstance(raw_phrases, list):
            for p in raw_phrases[:10]:
                if isinstance(p, dict):
                    en_p = _sanitize_text_field(p.get('en'), 200)
                    zh_p = _sanitize_text_field(p.get('zh'), 200)
                    if en_p or zh_p:
                        clean_phrases.append({'en': en_p, 'zh': zh_p})

        meaning_zh = _sanitize_text_field(raw.get('meaningZh'), 400, strip_newlines=False)
        meaning_en = _sanitize_text_field(raw.get('meaningEn'), 400, strip_newlines=False)
        example_en = _sanitize_text_field(raw.get('exampleEn'), 500, strip_newlines=False)
        example_zh = _sanitize_text_field(raw.get('exampleZh'), 500, strip_newlines=False)
        sense_hint = _sanitize_text_field(raw.get('senseHint'), 120)
        sense_hint_en = _sanitize_text_field(raw.get('senseHintEn'), 120)
        if sense_hint_en and re.search(r'[\u3400-\u9FFF]', sense_hint_en):
            sense_hint_en = ''

        explicit_pending = raw.get('pendingEnrichment')
        if explicit_pending is None:
            is_pending = not meaning_zh and not meaning_en and not example_en
        else:
            is_pending = bool(explicit_pending)

        card_obj: dict[str, object] = {
            'id': wid,
            'index': 0,
            'unit': unit_val,
            'word': word_clean,
            'pos': _sanitize_text_field(raw.get('pos'), 64) or ('...' if is_pending else ''),
            'phonetic': _sanitize_text_field(raw.get('phonetic'), 128),
            'meaningZh': meaning_zh or ('⏳ 待本機 agy 自動補齊...' if is_pending else ''),
            'meaningEn': meaning_en or ('Pending enrichment...' if is_pending else ''),
            'phrases': clean_phrases,
            'exampleEn': example_en or (f'({word_clean} — waiting for enrichment)' if is_pending else ''),
            'exampleZh': example_zh or ('（等待自動補齊釋義與例句）' if is_pending else ''),
            'audioId': None,
            'pendingEnrichment': is_pending,
        }
        if sense_hint:
            card_obj['senseHint'] = sense_hint
        if sense_hint_en:
            card_obj['senseHintEn'] = sense_hint_en
        pwid = str(raw.get('parentWordId') or '').strip()
        if pwid and WORD_ID_RE.match(pwid):
            card_obj['parentWordId'] = pwid
        if raw.get('freqRank') is not None:
            try:
                card_obj['freqRank'] = int(raw['freqRank'])
            except (TypeError, ValueError):
                pass
        if raw.get('freqZipf') is not None:
            try:
                card_obj['freqZipf'] = float(raw['freqZipf'])
            except (TypeError, ValueError):
                pass
        out.append(card_obj)

    return out, next_seq


def _normalize_visibility(raw: object) -> str:
    return 'private' if str(raw or '').strip().lower() == 'private' else 'shared'


def _extract_requester_user(handler: BaseHTTPRequestHandler, body: dict | None = None) -> str:
    qs = parse_qs(urlparse(handler.path).query)
    raw = (
        (qs.get('user') or [''])[0]
        or handler.headers.get('X-SelfLearner-User', '')
        or (body.get('owner') if isinstance(body, dict) else '')
        or (body.get('user') if isinstance(body, dict) else '')
        or ''
    )
    cand = str(raw).strip().lower()
    return cand if USERNAME_RE.match(cand) else ''


def _extract_bearer_token(handler: BaseHTTPRequestHandler) -> str:
    auth_hdr = (handler.headers.get('Authorization') or '').strip()
    if auth_hdr:
        parts = auth_hdr.split(None, 1)
        if len(parts) == 2 and parts[0].lower() == 'bearer':
            tok = parts[1].strip()
            return tok if 0 < len(tok) <= 512 else ''
    x_tok = (handler.headers.get('X-SelfLearner-Token') or '').strip()
    return x_tok if 0 < len(x_tok) <= 512 else ''


def _load_cached_token_entries() -> list[tuple[str, str, bool]]:
    tpath = _get_tokens_path()
    if not tpath.is_file():
        return []
    try:
        st = tpath.stat()
    except OSError:
        return []
    cache_key = (str(tpath.resolve()), st.st_mtime_ns, st.st_size, st.st_ino)
    admins = _get_admin_users()
    with _TOKENS_CACHE_LOCK:
        if _TOKENS_CACHE.get('key') == (cache_key, frozenset(admins)):
            return _TOKENS_CACHE['entries']  # type: ignore[return-value]

    try:
        raw = json.loads(tpath.read_text(encoding='utf-8'))
        users_obj = raw.get('users') if isinstance(raw, dict) else None
    except Exception:
        return []
    if not isinstance(users_obj, dict):
        return []

    entries: list[tuple[str, str, bool]] = []
    seen_pairs: set[tuple[str, str]] = set()
    for raw_u, meta in users_obj.items():
        if not isinstance(meta, dict):
            continue
        uname = str(raw_u).strip().lower()
        if not USERNAME_RE.match(uname):
            continue
        is_adm = (uname in admins) or (str(meta.get('role') or '').strip().lower() == 'admin')
        primary_digest = str(meta.get('sha256') or '').strip().lower()
        if len(primary_digest) == 64 and (uname, primary_digest) not in seen_pairs:
            seen_pairs.add((uname, primary_digest))
            entries.append((uname, primary_digest, is_adm))
        sessions = meta.get('sessionTokens')
        if isinstance(sessions, list):
            for sess in sessions:
                if not isinstance(sess, dict):
                    continue
                s_digest = str(sess.get('sha256') or '').strip().lower()
                if len(s_digest) == 64 and (uname, s_digest) not in seen_pairs:
                    seen_pairs.add((uname, s_digest))
                    entries.append((uname, s_digest, is_adm))

    with _TOKENS_CACHE_LOCK:
        _TOKENS_CACHE['key'] = (cache_key, frozenset(admins))
        _TOKENS_CACHE['entries'] = entries
    return entries


def _verify_token_string(tok: str) -> tuple[str | None, bool]:
    if not tok:
        return None, False
    entries = _load_cached_token_entries()
    if not entries:
        return None, False
    tok_hex = hashlib.sha256(tok.encode('utf-8')).hexdigest()
    matched_user: str | None = None
    matched_admin = False
    # Constant-time full scan across ALL entries (never early-break on match)
    for uname, expected_hex, entry_admin in entries:
        if hmac.compare_digest(tok_hex, expected_hex):
            matched_user = uname
            matched_admin = entry_admin
    return matched_user, matched_admin


def _authenticate_request(
    handler: BaseHTTPRequestHandler,
    *,
    allow_legacy_fallback: bool = True,
) -> tuple[str | None, bool]:
    tok = _extract_bearer_token(handler)
    if tok:
        return _verify_token_string(tok)
    if allow_legacy_fallback and not _is_auth_required():
        legacy_u = _extract_requester_user(handler)
        if legacy_u:
            return legacy_u, (legacy_u in _get_admin_users())
    return None, False


def _deck_owner(deck: dict) -> str:
    fallback = _default_owner()
    owner = str(deck.get('owner') or fallback).strip().lower()
    return owner if USERNAME_RE.match(owner) else fallback


def _deck_visibility(deck: dict) -> str:
    return _normalize_visibility(deck.get('visibility') or 'shared')


def _can_manage_deck(deck: dict, auth_user: str | None, is_admin: bool) -> bool:
    did = str(deck.get('id') or '').strip().lower()
    if did in SYSTEM_PROTECTED_DECKS or deck.get('isBuiltin'):
        return False
    if not auth_user:
        return False
    if is_admin:
        return True
    return auth_user == _deck_owner(deck)


def _can_view_deck(
    deck_or_meta: dict,
    auth_user: str | None,
    is_admin: bool,
    hidden_set: set[str],
) -> bool:
    did = str(deck_or_meta.get('id') or '').strip().lower()
    if did in hidden_set:
        return False
    vis = str(deck_or_meta.get('visibility') or 'shared').strip().lower()
    if vis == 'private':
        owner = str(deck_or_meta.get('owner') or _default_owner()).strip().lower()
        return bool(auth_user) and (is_admin or auth_user == owner)
    return True


def _build_freq20k_pending_ids() -> frozenset[str] | set[str]:
    meta = _get_cached_deck_meta(FREQ20K_DECK_PATH, default_id='en_freq_20k')
    if meta and meta.get('pendingIds') is not None:
        return meta['pendingIds']  # type: ignore[return-value]
    return set()


def load_builtin_deck() -> dict:
    data = json.loads(VOCAB_L3_PATH.read_text(encoding='utf-8'))
    data['id'] = 'gsat_level3'
    data['owner'] = _default_owner()
    data['visibility'] = 'shared'
    data['isBuiltin'] = True
    data['pendingCount'] = 0
    data['enrichStatus'] = 'idle'
    data['apkgUrl'] = 'GSAT_Level3_Units1-24.apkg'
    return data


def deck_summary_from_meta(
    meta: dict[str, object],
    freq20k_pending_ids: set[str] | frozenset[str] | None = None,
) -> dict:
    deck_id = str(meta['id'])
    source_deck_id = meta.get('sourceDeckId')
    source_word_ids = meta.get('sourceWordIds')
    if source_deck_id and source_word_ids is not None:
        inline_count = int(meta.get('inlineWordCount') or 0)
        total_words = len(source_word_ids) + inline_count  # type: ignore[arg-type]
        total_units = max(1, (total_words + 199) // 200)
        src_pending = (
            sum(1 for wid in source_word_ids if wid in freq20k_pending_ids)  # type: ignore[attr-defined]
            if freq20k_pending_ids is not None
            else 0
        )
        inline_pending = int(meta.get('pendingCount') or 0)
        pending = src_pending + inline_pending
        running = (
            (is_enrich_running(str(source_deck_id)) and src_pending > 0)
            or is_enrich_running(deck_id)
            or meta.get('enrichStatus') == 'running'
        )
    else:
        total_words = int(meta['totalWords'])  # type: ignore[arg-type]
        total_units = int(meta['totalUnits'])  # type: ignore[arg-type]
        pending = int(meta['pendingCount'])  # type: ignore[arg-type]
        running = is_enrich_running(deck_id) or meta.get('enrichStatus') == 'running'
    return {
        'id': deck_id,
        'title': meta.get('title', deck_id),
        'edition': meta.get('edition', ''),
        'totalWords': total_words,
        'totalUnits': total_units,
        'pendingCount': pending,
        'enrichStatus': 'running' if running else meta.get('enrichStatus', 'idle'),
        'apkgUrl': meta.get('apkgUrl'),
        'googleSheetUrl': meta.get('googleSheetUrl'),
        'isBuiltin': bool(meta.get('isBuiltin', False)),
        'isSystemProtected': bool(meta.get('isSystemProtected', False)),
        'owner': meta.get('owner', _default_owner()),
        'visibility': meta.get('visibility', 'shared'),
        'sourceDeckId': source_deck_id,
        'sourceWordCount': meta.get('sourceWordCount'),
        'updatedAt': meta.get('updatedAt'),
    }


def deck_summary(deck: dict, freq20k_pending_ids: set[str] | frozenset[str] | None = None) -> dict:
    words = deck.get('words') or []
    deck_id = deck['id']
    source_deck_id = deck.get('sourceDeckId')
    source_word_ids = deck.get('sourceWordIds') if isinstance(deck.get('sourceWordIds'), list) else None
    if source_deck_id and source_word_ids is not None:
        total_words = len(source_word_ids) + len(words)
        total_units = max(1, (total_words + 199) // 200)
        src_pending = (
            sum(1 for wid in source_word_ids if wid in freq20k_pending_ids)
            if freq20k_pending_ids is not None
            else 0
        )
        inline_pending = sum(1 for w in words if isinstance(w, dict) and w.get('pendingEnrichment'))
        pending = src_pending + inline_pending
        running = (
            (is_enrich_running(str(source_deck_id)) and src_pending > 0)
            or is_enrich_running(deck_id)
            or deck.get('enrichStatus') == 'running'
        )
    else:
        total_words = len(words)
        total_units = deck.get('totalUnits', 1)
        pending = sum(1 for w in words if w.get('pendingEnrichment'))
        running = is_enrich_running(deck_id) or deck.get('enrichStatus') == 'running'
    return {
        'id': deck_id,
        'title': deck.get('title', deck_id),
        'edition': deck.get('edition', ''),
        'totalWords': total_words,
        'totalUnits': total_units,
        'pendingCount': pending,
        'enrichStatus': 'running' if running else deck.get('enrichStatus', 'idle'),
        'apkgUrl': deck.get('apkgUrl'),
        'googleSheetUrl': deck.get('googleSheetUrl'),
        'isBuiltin': bool(deck.get('isBuiltin', False)),
        'isSystemProtected': deck_id in SYSTEM_PROTECTED_DECKS or bool(deck.get('isBuiltin', False)),
        'owner': _deck_owner(deck),
        'visibility': _deck_visibility(deck),
        'sourceDeckId': source_deck_id,
        'sourceWordCount': len(source_word_ids) if source_word_ids is not None else None,
        'updatedAt': deck.get('updatedAt'),
    }


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds')


def create_empty_state(username: str) -> dict:
    ts = now_iso()
    return {
        'user': username,
        'createdAt': ts,
        'updatedAt': ts,
        'cards': {},
        'starred': [],
        'hiddenDecks': [],
        'stats': {
            'totalReviews': 0,
            'quizCorrect': 0,
            'quizTotal': 0,
            'lastStudyDate': None,
        },
    }


def make_guid(wid: str, seed: str = 'gsat-l3-liveabc') -> str:
    """Deterministic compact GUID for deck package card matching."""
    raw = hashlib.sha1(f'{seed}-{wid}'.encode('utf-8'), usedforsecurity=False).digest()[:8]
    alphabet = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz!#$%&()*+,-./:;<=>?@[]^_`{|}~'
    val = int.from_bytes(raw, 'big')
    out = []
    for _ in range(10):
        out.append(alphabet[val % len(alphabet)])
        val //= len(alphabet)
    return ''.join(out)


def build_package_word_lookup(username: str | None = None) -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    guid_to_wid, audio_to_wid, sfld_to_wids = build_package_word_lookup_multi(username=username)
    sfld_to_wid = {k: v[0] for k, v in sfld_to_wids.items() if v}
    return guid_to_wid, audio_to_wid, sfld_to_wid


def build_package_word_lookup_multi(username: str | None = None) -> tuple[dict[str, str], dict[str, str], dict[str, list[str]]]:
    """Build lookup maps from external GUID / audio filename / headword to all matching word IDs."""
    guid_to_wid: dict[str, str] = {}
    audio_to_wid: dict[str, str] = {}
    sfld_to_wids: dict[str, list[str]] = {}
    user_norm = (username or '').strip().lower() or None

    decks: list[tuple[str, dict]] = []
    try:
        decks.append(('gsat_level3', load_builtin_deck()))
    except Exception:
        pass
    DECKS_DIR.mkdir(parents=True, exist_ok=True)
    for p in _iter_deck_json_files():
        if not DECK_ID_RE.match(p.stem):
            continue
        try:
            with get_deck_lock(p.stem):
                d = json.loads(p.read_text(encoding='utf-8'))
            if user_norm is not None:
                if _deck_visibility(d) == 'private' and _deck_owner(d) != user_norm:
                    continue
            decks.append((p.stem, d))
        except Exception:
            continue

    for deck_id, d in decks:
        seed = 'gsat-l3-liveabc' if deck_id == 'gsat_level3' else f'deck-{deck_id}'
        for w in d.get('words') or []:
            wid = str(w.get('id') or '').strip()
            if not wid:
                continue
            ext_guid = str(w.get('externalGuid') or '').strip()
            if ext_guid:
                guid_to_wid[ext_guid] = wid
            guid_to_wid[make_guid(wid, seed)] = wid
            if deck_id == 'gsat_level3':
                guid_to_wid[make_guid(wid, 'deck-gsat_level3')] = wid
            else:
                guid_to_wid[make_guid(wid, 'gsat-l3-liveabc')] = wid

            audio_to_wid[f'sl_{wid}_word.mp3'] = wid
            audio_to_wid[f'sl_{wid}_ex.mp3'] = wid
            for _ak in ('wordAudioUrl', 'exAudioUrl', 'exampleAudioUrl'):
                _au = str(w.get(_ak) or '').split('?', 1)[0].strip()
                if _au:
                    audio_to_wid[Path(_au).name] = wid
            aid = w.get('audioId')
            if aid:
                audio_to_wid[f'{aid}_word.mp3'] = wid
                audio_to_wid[f'{aid}.mp3'] = wid

            word_norm = str(w.get('word') or '').strip().lower()
            if word_norm:
                bucket = sfld_to_wids.setdefault(word_norm, [])
                if wid not in bucket:
                    bucket.append(wid)

    return guid_to_wid, audio_to_wid, sfld_to_wids


def _clean_card_html(raw: str) -> str:
    s = re.sub(r'\[sound:[^\]]+\]', ' ', str(raw or ''))
    s = re.sub(r'<br\s*/?>|</div>|</p>|</li>', '\n', s, flags=re.IGNORECASE)
    s = re.sub(r'<style[^>]*>.*?</style>', ' ', s, flags=re.IGNORECASE | re.DOTALL)
    s = re.sub(r'<[^>]+>', '', s)
    s = html.unescape(s)
    lines = [re.sub(r'[ \t]+', ' ', ln).strip() for ln in s.splitlines()]
    return '\n'.join([ln for ln in lines if ln])


def _parse_apkg_note_fields(field_names: list[str], raw_fields: list[str], fallback_sfld: str) -> dict:
    sound_re = re.compile(r'\[sound:([^\]]+)\]')
    all_sounds: list[str] = []
    field_sounds: dict[int, list[str]] = {}
    cleaned_fields: list[str] = []

    for idx, val in enumerate(raw_fields):
        sounds = [s.strip() for s in sound_re.findall(str(val or '')) if s.strip()]
        if sounds:
            field_sounds[idx] = sounds
            all_sounds.extend(sounds)
        cleaned_fields.append(_clean_card_html(val))

    by_role: dict[str, str] = {}
    word_sound = ''
    ex_sound = ''

    for idx, text in enumerate(cleaned_fields):
        fname = (field_names[idx] if idx < len(field_names) else f'field_{idx}').strip().lower()
        snds = field_sounds.get(idx, [])
        if any(k in fname for k in ('wordaudio', 'word_audio', 'pronunciation_audio', 'audio_word')):
            if snds and not word_sound:
                word_sound = snds[0]
            continue
        if any(k in fname for k in ('exampleaudio', 'exaudio', 'example_audio', 'sentence_audio', 'audio_ex')):
            if snds and not ex_sound:
                ex_sound = snds[0]
            continue
        if any(k in fname for k in ('examplezh', 'example_zh', 'ex_zh', '例句翻譯', '中文例句', '例句中文')):
            if text and 'exampleZh' not in by_role:
                by_role['exampleZh'] = text
        elif any(k in fname for k in ('exampleen', 'example', 'sentence', 'context', '例句')):
            if text and 'exampleEn' not in by_role:
                by_role['exampleEn'] = text
            if snds and not ex_sound:
                ex_sound = snds[0]
        elif any(k in fname for k in ('meaningzh', 'chinese', 'zh', 'translation', '中文', '翻譯', '釋義', '解釋', '詞義')):
            if text and 'meaningZh' not in by_role:
                by_role['meaningZh'] = text
        elif any(k in fname for k in ('meaningen', 'definition', 'def', 'english', 'gloss', '英文釋義', '英文解釋')):
            if text and 'meaningEn' not in by_role:
                by_role['meaningEn'] = text
        elif any(k in fname for k in ('phonetic', 'ipa', 'pronunciation', 'kk', '音標', '發音')):
            if text and 'phonetic' not in by_role:
                by_role['phonetic'] = text
        elif fname in ('pos', 'part_of_speech', 'part of speech', '詞性'):
            if text and 'pos' not in by_role:
                by_role['pos'] = text
        elif any(k in fname for k in ('word', 'expression', 'headword', 'vocab', 'vocabulary', 'front', 'term', '英文', '單字', '詞彙', '題目')):
            if text and 'word' not in by_role:
                by_role['word'] = text
            if snds and not word_sound:
                word_sound = snds[0]
        elif fname in ('back', 'answer', 'meaning', '答案', '背面') and text:
            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            if lines:
                cjk_lines = [ln for ln in lines if re.search(r'[\u4e00-\u9fff]', ln)]
                en_lines = [ln for ln in lines if not re.search(r'[\u4e00-\u9fff]', ln)]
                if cjk_lines and 'meaningZh' not in by_role:
                    by_role['meaningZh'] = cjk_lines[0]
                    if len(cjk_lines) > 1 and 'exampleZh' not in by_role:
                        by_role['exampleZh'] = ' '.join(cjk_lines[1:])
                if en_lines:
                    if 'meaningEn' not in by_role:
                        by_role['meaningEn'] = en_lines[0]
                    if len(en_lines) > 1 and 'exampleEn' not in by_role:
                        by_role['exampleEn'] = ' '.join(en_lines[1:])
            if snds and not ex_sound:
                ex_sound = snds[0]

    word = by_role.get('word') or _clean_card_html(fallback_sfld)
    if not word:
        for txt in cleaned_fields:
            if txt:
                word = txt.splitlines()[0].strip()
                break
    word = word.splitlines()[0].strip() if word else ''

    # Fallback assignment for unlabeled multi-field notes
    if 'meaningZh' not in by_role:
        for txt in cleaned_fields[1:]:
            if txt and txt != word and re.search(r'[\u4e00-\u9fff]', txt):
                by_role['meaningZh'] = txt.splitlines()[0]
                break
    if 'exampleEn' not in by_role:
        for txt in cleaned_fields[1:]:
            if txt and txt != word and txt != by_role.get('meaningZh') and txt != by_role.get('phonetic') and ' ' in txt and not re.search(r'[\u4e00-\u9fff]', txt):
                by_role['exampleEn'] = txt
                break

    if not word_sound and all_sounds:
        word_sound = all_sounds[0]
    if not ex_sound and len(all_sounds) > 1:
        ex_sound = all_sounds[1]

    meaning_zh = by_role.get('meaningZh') or by_role.get('meaningEn') or '(自牌組套件匯入)'
    meaning_en = by_role.get('meaningEn') or ''
    example_en = by_role.get('exampleEn') or (f"Practice using '{word}' in context." if word else '')
    example_zh = by_role.get('exampleZh') or ''

    return {
        'word': word,
        'pos': by_role.get('pos', ''),
        'phonetic': by_role.get('phonetic', ''),
        'meaningZh': meaning_zh,
        'meaningEn': meaning_en,
        'exampleEn': example_en,
        'exampleZh': example_zh,
        'wordSound': word_sound,
        'exSound': ex_sound,
    }


def _slugify_deck_id(title: str) -> str:
    cand = re.sub(r'[^a-z0-9_-]+', '_', (title or '').strip().lower()).strip('_-')
    if not cand or _is_reserved_deck_id(cand):
        return f'pkg_{hashlib.sha1((title or "deck").encode("utf-8"), usedforsecurity=False).hexdigest()[:10]}'
    return cand[:44]


APKG_CONFLICT_POLICIES = {'prefer_newer', 'overwrite_imported', 'keep_local'}


def normalize_apkg_conflict_policy(raw: str | None) -> str:
    val = str(raw or '').strip().lower()
    return val if val in APKG_CONFLICT_POLICIES else 'prefer_newer'


def _normalize_package_epoch(raw_val: object, now_epoch: float) -> float | None:
    if raw_val is None:
        return None
    try:
        v = float(raw_val)
    except (TypeError, ValueError):
        return None
    if v > 10_000_000_000:
        v /= 1000.0
    if 100_000_000.0 <= v <= now_epoch + 86_400.0:
        return v
    return None


def _parse_iso_epoch_safe(raw: object) -> float | None:
    if not raw or not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace('Z', '+00:00'))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except Exception:
        return None


def _earliest_ymd(*vals: object) -> str | None:
    clean = [str(v).strip() for v in vals if isinstance(v, str) and str(v).strip()]
    return min(clean) if clean else None


def _apkg_card_strength_tuple(card: dict) -> tuple[int, int, float, float]:
    reps = int(card.get('reps') or 0)
    ivl = int(card.get('interval') or 0)
    stab = float(card.get('stability') or 0.0)
    due = _parse_iso_epoch_safe(card.get('dueDate')) or 0.0
    return (reps, ivl, stab, due)


def _merge_apkg_card(
    existing: dict | None,
    incoming: dict,
    policy: str,
    now_epoch: float,
) -> tuple[dict, bool]:
    """Merge a single studied package card against existing progress using a unified conflict policy."""
    pol = normalize_apkg_conflict_policy(policy)
    if not isinstance(existing, dict) or str(existing.get('state') or 'new') == 'new':
        chosen = dict(incoming)
        fl = _earliest_ymd(existing.get('firstLearnedDate') if isinstance(existing, dict) else None, incoming.get('firstLearnedDate'))
        if fl:
            chosen['firstLearnedDate'] = fl
        return chosen, True

    if pol == 'keep_local':
        return dict(existing), False

    if pol == 'overwrite_imported':
        chosen = dict(incoming)
        fl = _earliest_ymd(existing.get('firstLearnedDate'), incoming.get('firstLearnedDate'))
        if fl:
            chosen['firstLearnedDate'] = fl
        ex_ep = _parse_iso_epoch_safe(existing.get('lastReviewed'))
        in_ep = _parse_iso_epoch_safe(incoming.get('lastReviewed'))
        if ex_ep is not None and (in_ep is None or in_ep <= ex_ep + 1.0):
            bumped = max(now_epoch, ex_ep + 2.0)
            chosen['lastReviewed'] = datetime.fromtimestamp(bumped, tz=timezone.utc).isoformat().replace('+00:00', 'Z')
        return chosen, True

    # Default: prefer_newer (real lastReviewed timestamp wins; fallback to higher progress tuple)
    ex_ep = _parse_iso_epoch_safe(existing.get('lastReviewed'))
    in_ep = _parse_iso_epoch_safe(incoming.get('lastReviewed'))
    if in_ep is not None and ex_ep is not None and abs(in_ep - ex_ep) > 1.0:
        incoming_wins = in_ep > ex_ep
    else:
        incoming_wins = _apkg_card_strength_tuple(incoming) > _apkg_card_strength_tuple(existing)

    chosen = dict(incoming if incoming_wins else existing)
    fl = _earliest_ymd(existing.get('firstLearnedDate'), incoming.get('firstLearnedDate'))
    if fl:
        chosen['firstLearnedDate'] = fl
    return chosen, incoming_wins


def import_apkg_progress_for_user(
    username: str,
    raw_bytes: bytes,
    custom_title: str = '',
    conflict_policy: str = 'prefer_newer',
    progress_only: bool = False,
) -> dict:
    """Compatibility wrapper accepting in-memory .apkg bytes."""
    if not raw_bytes or len(raw_bytes) < 64:
        raise ValueError('上傳的 .apkg 檔案為空或格式不完整')
    with tempfile.NamedTemporaryFile(prefix='apkg_mem_', suffix='.apkg', delete=False) as tf:
        tf.write(raw_bytes)
        tmp_pkg = Path(tf.name)
    try:
        return import_apkg_progress_for_user_file(
            username,
            tmp_pkg,
            custom_title=custom_title,
            conflict_policy=conflict_policy,
            progress_only=progress_only,
        )
    finally:
        tmp_pkg.unlink(missing_ok=True)


def _read_zip_member_bounded(zf: zipfile.ZipFile, member_name: str, budget: list[int], max_single: int | None = None) -> bytes:
    chunks: list[bytes] = []
    single_read = 0
    with zf.open(member_name, 'r') as src:
        while True:
            chunk = src.read(1024 * 1024)
            if not chunk:
                break
            n = len(chunk)
            single_read += n
            budget[0] -= n
            if budget[0] < 0 or (max_single is not None and single_read > max_single):
                raise ValueError('壓縮檔解壓後大小超過 500 MB 上限')
            chunks.append(chunk)
    return b''.join(chunks)


def _extract_zip_member_to_path(
    zf: zipfile.ZipFile,
    member_name: str,
    dest_path: Path,
    budget: list[int] | None = None,
) -> None:
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    with zf.open(member_name, 'r') as src, dest_path.open('wb') as dst:
        while True:
            chunk = src.read(1024 * 1024)
            if not chunk:
                break
            if budget is not None:
                budget[0] -= len(chunk)
                if budget[0] < 0:
                    dst.close()
                    dest_path.unlink(missing_ok=True)
                    raise ValueError('壓縮檔解壓後大小超過 500 MB 上限')
            dst.write(chunk)


def _resolve_apkg_target_deck_id(root_title: str, username: str) -> str:
    """Resolve target deck_id for APKG import; NEVER overwrite protected or other users' decks."""
    dup_title = find_deck_by_title(root_title, owner=username)
    if dup_title:
        cand_id = str(dup_title['id']).strip().lower()
        cand_path = DECKS_DIR / f'{cand_id}.json'
        if not _is_reserved_deck_id(cand_id) and cand_path.is_file():
            try:
                existing = json.loads(cand_path.read_text(encoding='utf-8'))
                if not existing.get('isBuiltin') and _deck_owner(existing) == username:
                    return cand_id
            except Exception:
                pass
    base_slug = _slugify_deck_id(root_title)
    if not _is_reserved_deck_id(base_slug):
        cand_path = DECKS_DIR / f'{base_slug}.json'
        if not cand_path.exists():
            return base_slug
        try:
            existing = json.loads(cand_path.read_text(encoding='utf-8'))
            if (
                not existing.get('isBuiltin')
                and _deck_owner(existing) == username
                and _normalize_deck_title(existing.get('title', '')) == _normalize_deck_title(root_title)
            ):
                return base_slug
        except Exception:
            pass
    return make_deck_slug(root_title)


def import_apkg_progress_for_user_file(
    username: str,
    pkg_path: Path,
    custom_title: str = '',
    conflict_policy: str = 'prefer_newer',
    progress_only: bool = False,
) -> dict:
    """Parse a streamed .apkg / .colpkg archive on disk, import/create missing deck + media, and merge scheduling."""
    resolved_policy = normalize_apkg_conflict_policy(conflict_policy)
    user_file = USER_DIR / f'{username}.json'
    if not user_file.exists():
        raise FileNotFoundError(f'使用者 {username} 不存在')
    if not pkg_path.exists() or pkg_path.stat().st_size < 64:
        raise ValueError('上傳的 .apkg 檔案為空或格式不完整')

    guid_to_wid, audio_to_wid, sfld_to_wids = build_package_word_lookup_multi(username=username)
    wid_to_word: dict[str, str] = {}
    for w_norm, wids_list in sfld_to_wids.items():
        for w_id in wids_list:
            wid_to_word.setdefault(w_id, w_norm)
    lemma_map: dict[str, str] = {}
    if FREQ20K_LEMMAS_PATH.is_file():
        try:
            lem_obj = json.loads(FREQ20K_LEMMAS_PATH.read_text(encoding='utf-8'))
            if isinstance(lem_obj, dict) and isinstance(lem_obj.get('map'), dict):
                lemma_map = lem_obj['map']
        except Exception:
            pass
    sound_re = re.compile(r'\[sound:([^\]]+)\]')
    media_name_to_zip_key: dict[str, str] = {}
    deck_names_by_id: dict[int, str] = {}
    model_fields_by_id: dict[int, list[str]] = {}
    uncompressed_budget = [MAX_APKG_UNCOMPRESSED_BYTES]

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        db_path = tmp_path / 'collection.sqlite'
        try:
            zf = zipfile.ZipFile(pkg_path, 'r')
        except zipfile.BadZipFile as exc:
            raise ValueError('無效的 .apkg / .colpkg 壓縮檔格式') from exc

        with zf:
            declared_total = sum(max(0, int(info.file_size or 0)) for info in zf.infolist())
            if declared_total > MAX_APKG_UNCOMPRESSED_BYTES:
                raise ValueError('壓縮檔解壓後大小超過 500 MB 上限')

            names = set(zf.namelist())
            if 'media' in names:
                try:
                    raw_media = _read_zip_member_bounded(zf, 'media', uncompressed_budget, max_single=32 * 1024 * 1024)
                    media_obj = json.loads(raw_media.decode('utf-8'))
                    if isinstance(media_obj, dict):
                        for zkey, fname in media_obj.items():
                            if isinstance(fname, str) and fname.strip():
                                media_name_to_zip_key[fname.strip()] = str(zkey)
                except ValueError:
                    raise
                except Exception:
                    pass
            for zname in names:
                if zname.lower().endswith(('.mp3', '.wav', '.m4a', '.ogg')):
                    media_name_to_zip_key.setdefault(Path(zname).name, zname)

            zstd_members: list[tuple[int, int, str]] = []
            sqlite_members: list[tuple[int, int, str]] = []
            for zname in names:
                base_lower = Path(zname).name.lower()
                if not base_lower.startswith('collection.'):
                    continue
                try:
                    with zf.open(zname, 'r') as probe_fp:
                        magic = probe_fp.read(16)
                    fsize = zf.getinfo(zname).file_size
                except Exception:
                    continue
                if magic[:4] == b'\x28\xb5\x2f\xfd':
                    zstd_members.append((len(base_lower), fsize, zname))
                elif magic[:16] == b'SQLite format 3\x00':
                    sqlite_members.append((len(base_lower), fsize, zname))

            if zstd_members:
                zstd_members.sort(reverse=True)
                zstd_member = zstd_members[0][2]
                compressed = tmp_path / 'collection.zst'
                try:
                    _extract_zip_member_to_path(zf, zstd_member, compressed, uncompressed_budget)
                    zstd_bin = '/opt/homebrew/bin/zstd'
                    if not Path(zstd_bin).exists():
                        zstd_bin = 'zstd'
                    with tempfile.TemporaryFile() as err_file:
                        try:
                            popen_ctx = subprocess.Popen(
                                [zstd_bin, '-d', '-q', '-c', str(compressed)],
                                stdout=subprocess.PIPE,
                                stderr=err_file,
                            )
                        except FileNotFoundError as exc:
                            db_path.unlink(missing_ok=True)
                            raise ValueError('系統缺少 zstd 工具，無法解壓 Zstd 壓縮資料庫') from exc

                        with popen_ctx as proc:
                            timed_out = [False]

                            def _kill_on_timeout() -> None:
                                timed_out[0] = True
                                try:
                                    proc.kill()
                                except Exception:
                                    pass

                            timer = threading.Timer(float(ZSTD_DECOMPRESS_TIMEOUT_SEC), _kill_on_timeout)
                            timer.daemon = True
                            timer.start()
                            try:
                                if proc.stdout is None:
                                    raise ValueError('無法讀取 Zstd 資料庫解壓串流')
                                with db_path.open('wb') as dst:
                                    while True:
                                        chunk = proc.stdout.read(1024 * 1024)
                                        if not chunk:
                                            break
                                        uncompressed_budget[0] -= len(chunk)
                                        if uncompressed_budget[0] < 0:
                                            proc.kill()
                                            try:
                                                proc.stdout.close()
                                            except Exception:
                                                pass
                                            try:
                                                proc.wait(timeout=5.0)
                                            except subprocess.TimeoutExpired:
                                                pass
                                            raise ValueError('Zstd 資料庫解壓大小超過 500 MB 上限')
                                        dst.write(chunk)
                                if timed_out[0]:
                                    try:
                                        proc.kill()
                                        if proc.stdout is not None:
                                            proc.stdout.close()
                                        proc.wait(timeout=5.0)
                                    except Exception:
                                        pass
                                    raise ValueError('解壓 Zstd 資料庫逾時')
                                try:
                                    rc = proc.wait(timeout=max(1.0, float(ZSTD_DECOMPRESS_TIMEOUT_SEC)))
                                except subprocess.TimeoutExpired as exc:
                                    timed_out[0] = True
                                    try:
                                        proc.kill()
                                        if proc.stdout is not None:
                                            proc.stdout.close()
                                        proc.wait(timeout=5.0)
                                    except Exception:
                                        pass
                                    raise ValueError('解壓 Zstd 資料庫逾時') from exc
                                if timed_out[0]:
                                    raise ValueError('解壓 Zstd 資料庫逾時')
                                err_file.seek(0)
                                err_bytes = err_file.read(4096)
                                if rc != 0 or not db_path.exists():
                                    err_txt = err_bytes.decode('utf-8', errors='ignore').strip()
                                    print(f'[import_apkg] zstd failed rc={rc}: {err_txt[:300]}', file=sys.stderr, flush=True)
                                    raise ValueError('解壓 Zstd 資料庫失敗')
                            except ValueError:
                                db_path.unlink(missing_ok=True)
                                raise
                            except Exception as exc:
                                try:
                                    proc.kill()
                                    proc.wait()
                                except Exception:
                                    pass
                                db_path.unlink(missing_ok=True)
                                print(f'[import_apkg] zstd exception: {exc}', file=sys.stderr, flush=True)
                                raise ValueError('解壓 Zstd 資料庫失敗') from exc
                            finally:
                                timer.cancel()
                finally:
                    compressed.unlink(missing_ok=True)
            elif sqlite_members:
                sqlite_members.sort(reverse=True)
                _extract_zip_member_to_path(zf, sqlite_members[0][2], db_path, uncompressed_budget)
            else:
                raise ValueError('壓縮檔內找不到有效的 collection SQLite / Zstd 資料庫')

            conn = sqlite3.connect(str(db_path))
            try:
                sqlite_deadline = time.monotonic() + float(APKG_SQLITE_TIMEOUT_SEC)
                conn.set_progress_handler(lambda: 1 if time.monotonic() > sqlite_deadline else 0, 10_000)
                try:
                    conn.execute('PRAGMA query_only = ON')
                    conn.execute('PRAGMA trusted_schema = OFF')
                except sqlite3.OperationalError:
                    pass

                master_rows = conn.execute(
                    "SELECT name, type, COALESCE(sql, '') FROM sqlite_master "
                    "WHERE name IN ('col', 'notes', 'cards', 'decks', 'fields', 'revlog')"
                ).fetchall()
                real_tables: set[str] = set()
                for tbl_name, tbl_type, tbl_sql in master_rows:
                    sql_norm = ' '.join(str(tbl_sql or '').split()).upper()
                    if tbl_type != 'table' or sql_norm.startswith('CREATE VIRTUAL TABLE'):
                        raise ValueError(f'資料庫包含不允許的檢視表或虛擬表: {tbl_name}')
                    real_tables.add(str(tbl_name))
                if not {'col', 'notes', 'cards'}.issubset(real_tables):
                    raise ValueError('資料庫缺少必要的 col/notes/cards 資料表')

                row_col = conn.execute('SELECT crt, decks, models FROM col LIMIT 1').fetchone()
                crt = int(row_col[0]) if row_col and row_col[0] else int(time.time())
                if row_col and len(row_col) >= 3:
                    try:
                        decks_json = json.loads(row_col[1] or '{}')
                        for did_k, d_meta in decks_json.items():
                            if isinstance(d_meta, dict) and d_meta.get('name'):
                                deck_names_by_id[int(did_k)] = str(d_meta['name'])
                    except Exception:
                        pass
                    try:
                        models_json = json.loads(row_col[2] or '{}')
                        for mid_k, m_meta in models_json.items():
                            if isinstance(m_meta, dict) and isinstance(m_meta.get('flds'), list):
                                flds_sorted = sorted(m_meta['flds'], key=lambda x: int(x.get('ord', 0)))
                                model_fields_by_id[int(mid_k)] = [str(f.get('name', '')) for f in flds_sorted]
                    except Exception:
                        pass

                # Newer v18 schemas may store decks / fields in dedicated tables instead of col JSON
                if 'decks' in real_tables:
                    try:
                        for did_v, dname_v in conn.execute('SELECT id, name FROM decks LIMIT 10000').fetchall():
                            if dname_v:
                                deck_names_by_id[int(did_v)] = str(dname_v).replace('\x1f', '::')
                    except sqlite3.OperationalError as exc:
                        if 'interrupted' in str(exc).lower():
                            raise ValueError('資料庫查詢逾時') from exc
                if 'fields' in real_tables:
                    try:
                        fields_tmp: dict[int, list[tuple[int, str]]] = {}
                        for ntid_v, ord_v, fname_v in conn.execute(
                            'SELECT ntid, ord, name FROM fields ORDER BY ntid, ord LIMIT 10000'
                        ).fetchall():
                            fields_tmp.setdefault(int(ntid_v), []).append((int(ord_v), str(fname_v or '')))
                        for ntid_v, items in fields_tmp.items():
                            model_fields_by_id[ntid_v] = [nm for _, nm in sorted(items)]
                    except sqlite3.OperationalError as exc:
                        if 'interrupted' in str(exc).lower():
                            raise ValueError('資料庫查詢逾時') from exc

                now_epoch = time.time()
                revlog_bounds_by_cid: dict[int, tuple[float, float]] = {}
                if 'revlog' in real_tables:
                    try:
                        for cid_r, max_id_r, min_id_r in conn.execute(
                            'SELECT cid, MAX(id), MIN(id) FROM revlog GROUP BY cid LIMIT ?',
                            (MAX_APKG_CARDS + 1,),
                        ).fetchall():
                            max_ep = _normalize_package_epoch(max_id_r, now_epoch)
                            min_ep = _normalize_package_epoch(min_id_r, now_epoch)
                            if max_ep is not None:
                                revlog_bounds_by_cid[int(cid_r)] = (max_ep, min_ep or max_ep)
                    except sqlite3.OperationalError as exc:
                        if 'interrupted' in str(exc).lower():
                            raise ValueError('資料庫查詢逾時') from exc

                try:
                    rows = conn.execute(
                        'SELECT c.nid, c.did, c.type, c.queue, c.due, c.ivl, c.factor, c.reps, c.lapses, c.flags, '
                        'n.guid, n.mid, n.sfld, n.flds, n.tags, c.id, c.mod '
                        'FROM cards c JOIN notes n ON c.nid = n.id '
                        'ORDER BY c.did, c.id LIMIT ?',
                        (MAX_APKG_CARDS + 1,),
                    ).fetchall()
                except sqlite3.OperationalError as exc:
                    if 'interrupted' in str(exc).lower():
                        raise ValueError('資料庫查詢逾時') from exc
                    rows = conn.execute(
                        'SELECT c.nid, c.did, c.type, c.queue, c.due, c.ivl, c.factor, c.reps, c.lapses, c.flags, '
                        'n.guid, n.mid, n.sfld, n.flds, n.tags, c.id, 0 '
                        'FROM cards c JOIN notes n ON c.nid = n.id '
                        'ORDER BY c.did, c.id LIMIT ?',
                        (MAX_APKG_CARDS + 1,),
                    ).fetchall()
                if len(rows) > MAX_APKG_CARDS:
                    raise ValueError(f'卡片數量超過上限 ({MAX_APKG_CARDS})')
            except sqlite3.DatabaseError as exc:
                raise ValueError('無效或逾時的 collection SQLite 資料庫') from exc
            finally:
                conn.close()

            total_cards = len(rows)
            matched_notes = 0
            imported_card_map: dict[str, dict] = {}
            imported_starred: set[str] = set()

            # Check if any notes are unknown to SelfLearner by GUID -> import/build new deck(s) split by root package deck
            external_nid_to_wid: dict[int, str] = {}
            created_decks: list[dict] = []

            # Group unknown notes by root deck name (unless custom_title is explicitly forced)
            forced_title = custom_title.strip()
            default_fallback_title = f'匯入牌組 ({datetime.now().strftime("%Y-%m-%d")})'
            rows_by_root: dict[str, list[tuple]] = {}
            root_order: list[str] = []

            if not progress_only:
                for row in rows:
                    nid, did, c_type, queue, due, ivl, factor, reps, lapses, flags, guid, mid, sfld, flds, tags, _cid, _cmod = row
                    guid_str = str(guid or '').strip()
                    if guid_str and guid_str in guid_to_wid:
                        continue
                    if forced_title:
                        rname = forced_title
                    else:
                        dname = deck_names_by_id.get(int(did or 1), '')
                        rname = dname.split('::')[0].strip() if dname else ''
                        if not rname or rname == 'Default':
                            rname = default_fallback_title
                    if rname not in rows_by_root:
                        rows_by_root[rname] = []
                        root_order.append(rname)
                    rows_by_root[rname].append(row)

            if root_order:
                os.makedirs(APKG_MEDIA_DIR, exist_ok=True)

            for root_title in root_order:
                root_rows = rows_by_root[root_title]
                deck_id = _resolve_apkg_target_deck_id(root_title, username)

                did_order: list[int] = []
                did_to_unit: dict[int, int] = {}
                for row in root_rows:
                    did_i = int(row[1] or 1)
                    if did_i not in did_to_unit:
                        did_order.append(did_i)
                        did_to_unit[did_i] = len(did_order)

                unit_titles_map: dict[str, str] = {}
                use_chunk_units = len(did_order) <= 1
                if not use_chunk_units:
                    for did_val, u_idx in did_to_unit.items():
                        full_dn = deck_names_by_id.get(did_val, f'Unit {u_idx}')
                        sub_label = full_dn.split('::')[-1].strip() or f'Unit {u_idx}'
                        unit_titles_map[str(u_idx)] = sub_label

                ext_deck_file = DECKS_DIR / f'{deck_id}.json'
                existing_ext_words_by_guid: dict[str, dict] = {}
                if ext_deck_file.exists():
                    try:
                        prev_ext = json.loads(ext_deck_file.read_text(encoding='utf-8'))
                        for pw in prev_ext.get('words') or []:
                            if pw.get('externalGuid'):
                                existing_ext_words_by_guid[str(pw['externalGuid'])] = pw
                    except Exception:
                        pass

                deck_words: list[dict] = []
                for nid, did, c_type, queue, due, ivl, factor, reps, lapses, flags, guid, mid, sfld, flds, tags, _cid, _cmod in root_rows:
                    guid_str = str(guid or '').strip()
                    if guid_str and guid_str in guid_to_wid:
                        continue
                    nid_i = int(nid)
                    if nid_i in external_nid_to_wid:
                        continue

                    raw_flds = str(flds or '').split('\x1f')
                    f_names = model_fields_by_id.get(int(mid or 0), [])
                    parsed = _parse_apkg_note_fields(f_names, raw_flds, str(sfld or ''))
                    headword = parsed['word']
                    if not headword:
                        continue

                    idx_seq = len(deck_words) + 1
                    prev_entry = existing_ext_words_by_guid.get(guid_str) if guid_str else None
                    wid = (
                        str(prev_entry['id'])
                        if prev_entry and prev_entry.get('id')
                        else f'{deck_id}_{hashlib.sha1((guid_str or f"{nid_i}-{headword}").encode("utf-8"), usedforsecurity=False).hexdigest()[:10]}'
                    )
                    external_nid_to_wid[nid_i] = wid
                    if guid_str:
                        guid_to_wid[guid_str] = wid

                    unit_num = ((idx_seq - 1) // 50 + 1) if use_chunk_units else did_to_unit.get(int(did or 1), 1)
                    if use_chunk_units:
                        unit_titles_map.setdefault(str(unit_num), f'Unit {unit_num} ({(unit_num - 1) * 50 + 1}~{unit_num * 50})')

                    word_audio_url = None
                    ex_audio_url = None
                    entry_lang = audio_db.infer_lang({'word': headword, 'exampleEn': parsed['exampleEn']})
                    if parsed['wordSound']:
                        zkey = media_name_to_zip_key.get(parsed['wordSound'])
                        if zkey and zkey in names:
                            out_mp3 = Path(APKG_MEDIA_DIR) / f'sl_{wid}_word.mp3'
                            try:
                                _extract_zip_member_to_path(zf, zkey, out_mp3, uncompressed_budget)
                                if out_mp3.stat().st_size > 256:
                                    word_audio_url = f'audio/apkg_media/sl_{wid}_word.mp3?v=imported'
                                    audio_db.register_audio(
                                        'word',
                                        headword,
                                        '',
                                        out_mp3,
                                        lang=entry_lang,
                                        voice='imported',
                                        source_hint=deck_id or '',
                                        verify_charon=False,
                                        probe=False,
                                    )
                            except ValueError:
                                raise
                            except Exception:
                                pass
                    if not word_audio_url and not (prev_entry and prev_entry.get('wordAudioUrl')):
                        cached_w = audio_db.lookup_audio('word', headword, lang=entry_lang, require_charon=False)
                        if cached_w:
                            out_mp3 = Path(APKG_MEDIA_DIR) / f'sl_{wid}_word.mp3'
                            if audio_db.materialize_audio(cached_w, out_mp3):
                                ver = 'charon' if cached_w.get('voice') == 'Charon' else 'reused'
                                word_audio_url = f'audio/apkg_media/sl_{wid}_word.mp3?v={ver}'

                    if parsed['exSound']:
                        zkey = media_name_to_zip_key.get(parsed['exSound'])
                        if zkey and zkey in names:
                            out_mp3 = Path(APKG_MEDIA_DIR) / f'sl_{wid}_ex.mp3'
                            try:
                                _extract_zip_member_to_path(zf, zkey, out_mp3, uncompressed_budget)
                                if out_mp3.stat().st_size > 256:
                                    ex_audio_url = f'audio/apkg_media/sl_{wid}_ex.mp3?v=imported'
                                    if parsed['exampleEn']:
                                        audio_db.register_audio(
                                            'ex',
                                            headword,
                                            parsed['exampleEn'],
                                            out_mp3,
                                            lang=entry_lang,
                                            voice='imported',
                                            source_hint=deck_id or '',
                                            verify_charon=False,
                                            probe=False,
                                        )
                            except ValueError:
                                raise
                            except Exception:
                                pass
                    if not ex_audio_url and not (prev_entry and prev_entry.get('exAudioUrl')) and parsed['exampleEn']:
                        cached_ex = audio_db.lookup_audio(
                            'ex', headword, parsed['exampleEn'], lang=entry_lang, require_charon=False
                        )
                        if cached_ex:
                            out_mp3 = Path(APKG_MEDIA_DIR) / f'sl_{wid}_ex.mp3'
                            if audio_db.materialize_audio(cached_ex, out_mp3):
                                ver = 'charon' if cached_ex.get('voice') == 'Charon' else 'reused'
                                ex_audio_url = f'audio/apkg_media/sl_{wid}_ex.mp3?v={ver}'

                    w_entry = {
                        'id': wid,
                        'index': idx_seq,
                        'unit': unit_num,
                        'unitTitle': unit_titles_map.get(str(unit_num), f'Unit {unit_num}'),
                        'word': headword,
                        'pos': parsed['pos'],
                        'phonetic': parsed['phonetic'],
                        'meaningZh': parsed['meaningZh'],
                        'meaningEn': parsed['meaningEn'],
                        'phrases': prev_entry.get('phrases', []) if prev_entry else [],
                        'exampleEn': parsed['exampleEn'],
                        'exampleZh': parsed['exampleZh'],
                        'externalGuid': guid_str or None,
                        'pendingEnrichment': False,
                    }
                    if word_audio_url:
                        w_entry['wordAudioUrl'] = word_audio_url
                    elif prev_entry and prev_entry.get('wordAudioUrl'):
                        w_entry['wordAudioUrl'] = prev_entry['wordAudioUrl']
                    if ex_audio_url:
                        w_entry['exAudioUrl'] = ex_audio_url
                    elif prev_entry and prev_entry.get('exAudioUrl'):
                        w_entry['exAudioUrl'] = prev_entry['exAudioUrl']
                    deck_words.append(w_entry)

                if deck_words:
                    DECKS_DIR.mkdir(parents=True, exist_ok=True)
                    ts_now = now_iso()
                    units_set = {w['unit'] for w in deck_words}
                    deck_obj = {
                        'id': deck_id,
                        'title': root_title,
                        'edition': f'由 .apkg 匯入（共 {len(deck_words)} 字）',
                        'owner': username,
                        'visibility': 'private',
                        'createdAt': ts_now,
                        'updatedAt': ts_now,
                        'totalWords': len(deck_words),
                        'totalUnits': max(1, max(units_set) if units_set else 1),
                        'unitTitles': unit_titles_map,
                        'pendingCount': 0,
                        'enrichStatus': 'idle',
                        'isBuiltin': False,
                        'apkgUrl': None,
                        'nextSeq': len(deck_words) + 1,
                        'words': deck_words,
                    }
                    with get_deck_lock(deck_id):
                        write_json_atomic(ext_deck_file, deck_obj)
                    created_decks.append({
                        'id': deck_id,
                        'title': root_title,
                        'wordsCount': len(deck_words),
                    })

            primary_created = max(created_decks, key=lambda x: x['wordsCount']) if created_decks else None
            created_deck_id = primary_created['id'] if primary_created else None
            created_deck_title = primary_created['title'] if primary_created else None
            total_created_words = sum(d['wordsCount'] for d in created_decks)

    def _fold_apkg_headword(raw: str) -> str:
        s = unicodedata.normalize('NFKD', str(raw or ''))
        s = ''.join(ch for ch in s if unicodedata.category(ch) != 'Mn')
        s = re.sub(r'\s+', ' ', s).strip().lower()
        return s.strip(".,!?;:()[]\"'’`")

    split_child_wid_re = re.compile(r'(_s\d+|_b)$')

    def _select_primary_wids(cands: list[str]) -> list[str]:
        non_child = [x for x in cands if not split_child_wid_re.search(str(x or ''))]
        return non_child if non_child else cands

    # Merge scheduling for both matched existing notes & newly imported external deck notes
    for nid, did, c_type, queue, due, ivl, factor, reps, lapses, flags, guid, mid, sfld, flds, tags, cid, c_mod in rows:
        wid = guid_to_wid.get(str(guid or '').strip()) or external_nid_to_wid.get(int(nid))
        if not wid and flds:
            for snd in sound_re.findall(str(flds)):
                wid = audio_to_wid.get(snd.strip())
                if wid:
                    break
        head = str(sfld or '').strip()
        if not head and flds:
            head = str(flds).split('\x1f')[0].strip()
        cleaned_head_lines = _clean_card_html(head).splitlines() if head else []
        head_clean = cleaned_head_lines[0].strip().lower() if cleaned_head_lines else ''
        head_candidates: list[str] = []
        if head_clean:
            head_candidates.append(head_clean)
        if not head_clean or head_clean not in sfld_to_wids:
            parsed_row = _parse_apkg_note_fields(
                model_fields_by_id.get(int(mid or 0), []),
                str(flds or '').split('\x1f'),
                str(sfld or ''),
            )
            parsed_word = str(parsed_row.get('word') or '').strip().lower()
            if parsed_word and parsed_word not in head_candidates:
                head_candidates.append(parsed_word)
        target_wids: list[str] = []
        if wid:
            target_wids.append(wid)
        # Tier 1: Exact lowercased match (never fan out one imported card's progress onto split _s2/_s3 sense children)
        for cand_word in head_candidates:
            for matched_sfld_wid in _select_primary_wids(sfld_to_wids.get(cand_word, [])):
                if matched_sfld_wid not in target_wids:
                    target_wids.append(matched_sfld_wid)
        # Tier 2: Diacritic / punctuation-folded match (e.g. "café" -> "cafe", "etc." -> "etc")
        if not target_wids:
            for cand_word in head_candidates:
                folded = _fold_apkg_headword(cand_word)
                if folded and folded != cand_word:
                    for matched_sfld_wid in _select_primary_wids(sfld_to_wids.get(folded, [])):
                        if matched_sfld_wid not in target_wids:
                            target_wids.append(matched_sfld_wid)
        # Tier 3: Lemma fallback (e.g. "afflicted" -> "afflict", "criteria" -> "criterion", "fireworks" -> "firework")
        if not target_wids and lemma_map:
            for cand_word in head_candidates:
                folded = _fold_apkg_headword(cand_word)
                lem_wid = lemma_map.get(cand_word) or (lemma_map.get(folded) if folded else None)
                if lem_wid and (lem_wid in wid_to_word or lem_wid in guid_to_wid.values()):
                    canonical = wid_to_word.get(lem_wid, '')
                    if canonical:
                        for matched_sfld_wid in _select_primary_wids(sfld_to_wids.get(canonical, [])):
                            if matched_sfld_wid not in target_wids:
                                target_wids.append(matched_sfld_wid)
                    if lem_wid not in target_wids:
                        target_wids.append(lem_wid)
                    break
        if not target_wids:
            continue

        matched_notes += 1
        tag_tokens = str(tags or '').lower().split()
        if ((flags or 0) & 7) != 0 or 'marked' in tag_tokens:
            for tw in target_wids:
                imported_starred.add(tw)

        reps_i = int(reps or 0)
        lapses_i = int(lapses or 0)
        c_type_i = int(c_type or 0)
        queue_i = int(queue or 0)
        ivl_i = int(ivl or 0)
        due_i = int(due or 0)

        is_studied = reps_i > 0 or c_type_i != 0 or queue_i != 0 or ivl_i != 0
        if not is_studied:
            continue

        ease = round(max(1.3, (factor / 1000.0) if factor and factor > 0 else 2.5), 2)
        if c_type_i in (1, 3) or queue_i == 1:
            interval = max(0, ivl_i) if ivl_i > 0 else 0
            state = 'learning'
            if due_i > 10000000000:
                due_ts = due_i / 1000.0
            elif due_i > 100000000:
                due_ts = float(due_i)
            else:
                due_ts = float(crt + max(0, due_i) * 86400)
        elif c_type_i == 0:
            interval = 0
            state = 'learning' if queue_i < 0 else 'new'
            due_ts = now_epoch
        else:
            interval = max(1, ivl_i) if ivl_i > 0 else 1
            state = 'mastered' if interval >= 21 else 'review'
            if due_i > 10000000000:
                due_ts = due_i / 1000.0
            elif due_i > 100000000:
                due_ts = float(due_i)
            else:
                due_ts = float(crt + due_i * 86400)

        due_ts = max(0.0, min(due_ts, 4102444800.0))
        due_iso = datetime.fromtimestamp(due_ts, tz=timezone.utc).isoformat().replace('+00:00', 'Z')

        rev_bounds = revlog_bounds_by_cid.get(int(cid or 0))
        last_rev_ep = rev_bounds[0] if rev_bounds else _normalize_package_epoch(c_mod, now_epoch)
        first_rev_ep = rev_bounds[1] if rev_bounds else None

        entry: dict = {
            'interval': interval,
            'easeFactor': ease,
            'reps': max(reps_i, 1 if is_studied else 0),
            'lapses': lapses_i,
            'state': state,
            'dueDate': due_iso,
        }
        if last_rev_ep is not None:
            entry['lastReviewed'] = datetime.fromtimestamp(last_rev_ep, tz=timezone.utc).isoformat().replace('+00:00', 'Z')
        if first_rev_ep is not None:
            entry['firstLearnedDate'] = datetime.fromtimestamp(first_rev_ep, tz=timezone.utc).strftime('%Y-%m-%d')

        cand_rank = (last_rev_ep or 0.0, entry['reps'], interval, due_ts)
        for tw in target_wids:
            prev = imported_card_map.get(tw)
            if prev is None:
                imported_card_map[tw] = dict(entry)
            else:
                prev_ep = _parse_iso_epoch_safe(prev.get('lastReviewed')) or 0.0
                prev_due = _parse_iso_epoch_safe(prev.get('dueDate')) or 0.0
                prev_rank = (prev_ep, int(prev.get('reps') or 0), int(prev.get('interval') or 0), prev_due)
                if cand_rank >= prev_rank:
                    imported_card_map[tw] = dict(entry)

    imported_cards = len(imported_card_map)
    applied_cards = 0
    kept_local_cards = 0

    with get_user_lock(username):
        try:
            existing = json.loads(user_file.read_text(encoding='utf-8'))
        except Exception:
            existing = create_empty_state(username)

        cards = dict(existing.get('cards') or {})
        for wid_k, inc_prog in imported_card_map.items():
            chosen, was_applied = _merge_apkg_card(cards.get(wid_k), inc_prog, resolved_policy, now_epoch)
            cards[wid_k] = chosen
            if was_applied:
                applied_cards += 1
            else:
                kept_local_cards += 1

        starred_list = list(existing.get('starred') or [])
        starred_set = set(starred_list)
        for sw in imported_starred:
            if sw not in starred_set:
                starred_set.add(sw)
                starred_list.append(sw)

        stats = dict(existing.get('stats') or {})
        total_reps_sum = sum(int(v.get('reps', 0)) for v in cards.values())
        updated_state = {
            'user': username,
            'createdAt': existing.get('createdAt') or now_iso(),
            'updatedAt': now_iso(),
            'cards': cards,
            'starred': starred_list,
            'hiddenDecks': existing.get('hiddenDecks', []),
            'stats': {
                'totalReviews': max(int(stats.get('totalReviews', 0)), total_reps_sum),
                'quizCorrect': int(stats.get('quizCorrect', 0)),
                'quizTotal': int(stats.get('quizTotal', 0)),
                'lastStudyDate': datetime.now().strftime('%Y-%m-%d') if applied_cards > 0 else stats.get('lastStudyDate'),
            },
            'dailyHistory': existing.get('dailyHistory', {}),
        }
        write_json_atomic(user_file, updated_state, compact=True, mode=0o600)

    return {
        'userState': updated_state,
        'importedCards': imported_cards,
        'appliedCards': applied_cards,
        'keptLocalCards': kept_local_cards,
        'conflictPolicy': resolved_policy,
        'importedCardIds': sorted(imported_card_map.keys()),
        'matchedNotes': matched_notes,
        'totalPackageCards': total_cards,
        'createdDeckId': created_deck_id,
        'createdDeckTitle': created_deck_title,
        'createdWordsCount': total_created_words,
        'createdDecks': created_decks,
        'progressOnly': bool(progress_only),
    }


def write_json_atomic(path: Path, data: dict, *, compact: bool | None = None, mode: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    words = data.get('words') if isinstance(data, dict) else None
    use_compact = compact if compact is not None else (isinstance(words, list) and len(words) > 1000)
    if use_compact:
        encoded = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    else:
        encoded = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
    file_mode = mode if mode is not None else (0o600 if path.resolve().parent == USER_DIR.resolve() else 0o644)

    def _commit() -> None:
        fd, tmp_name = tempfile.mkstemp(prefix=f'.tmp_{path.stem}_', suffix='.json', dir=str(path.parent))
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                f.write(encoded)
            os.chmod(tmp_name, file_mode)
            os.replace(tmp_name, path)
        finally:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)

    if path.resolve() == FREQ20K_DECK_PATH.resolve():
        if getattr(_FREQ20K_FLOCK_STATE, 'depth', 0) > 0:
            _commit()
        else:
            with _freq20k_rmw_lock():
                _commit()
    else:
        _commit()


def ensure_redirect_page(username: str) -> None:
    clean = str(username or '').strip().lower()
    if not USERNAME_RE.match(clean) or clean in manage_user.RESERVED_USERNAMES:
        raise ValueError('Invalid username')
    safe_u = html.escape(clean, quote=True)
    redirect_dir = DATA_DIR / clean
    redirect_dir.mkdir(parents=True, exist_ok=True)
    redirect_file = redirect_dir / 'index.html'
    page_html = f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
  <meta charset="UTF-8">
  <title>Redirecting to SelfLearner ({safe_u})...</title>
  <meta http-equiv="refresh" content="0;url=/SelfLearner/?user={safe_u}">
</head>
<body>
  <p>Redirecting to <a href="/SelfLearner/?user={safe_u}">SelfLearner ({safe_u})</a>...</p>
</body>
</html>
"""
    redirect_file.write_text(page_html, encoding='utf-8')


def _is_private_or_loopback_ip(raw_ip: str) -> bool:
    ip_str = (raw_ip or '').strip().split('%', 1)[0]
    if not ip_str:
        return False
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    if getattr(ip, 'ipv4_mapped', None) is not None:
        ip = ip.ipv4_mapped
    return bool((ip.is_loopback or ip.is_private) and not ip.is_unspecified and not ip.is_multicast)


def is_local_or_lan_request(handler: BaseHTTPRequestHandler) -> bool:
    for hdr in ('CF-Connecting-IP', 'CF-Ray', 'CF-Visitor', 'True-Client-IP'):
        if handler.headers.get(hdr):
            return False
    peer_ip = (handler.client_address[0] or '').strip()
    if not _is_private_or_loopback_ip(peer_ip):
        return False
    xff = handler.headers.get('X-Forwarded-For', '')
    if xff:
        parts = [p.strip() for p in xff.split(',') if p.strip()]
        if not parts or not all(_is_private_or_loopback_ip(p) for p in parts):
            return False
    x_real_ip = handler.headers.get('X-Real-IP', '').strip()
    if x_real_ip and not _is_private_or_loopback_ip(x_real_ip):
        return False
    return True


def is_localhost_request(handler: BaseHTTPRequestHandler) -> bool:
    for hdr in ('CF-Connecting-IP', 'CF-Ray', 'CF-Visitor', 'True-Client-IP'):
        if handler.headers.get(hdr):
            return False
    xff = handler.headers.get('X-Forwarded-For', '')
    if xff:
        client_ip = xff.split(',')[0].strip().lower()
    else:
        client_ip = (handler.client_address[0] or '').strip().lower()

    host = (handler.headers.get('Host') or '').strip().lower()
    if host.startswith('['):
        end = host.find(']')
        host_only = host[: end + 1] if end != -1 else host
    else:
        host_only = host.split(':', 1)[0]

    return (
        client_ip in {'127.0.0.1', '::1', '::ffff:127.0.0.1'}
        and host_only in {'localhost', '127.0.0.1', '[::1]'}
    )


def ordered_usernames() -> list[str]:
    USER_DIR.mkdir(parents=True, exist_ok=True)
    found = [p.stem for p in USER_DIR.glob('*.json') if USERNAME_RE.match(p.stem)]
    priority = [u for u in PRIORITY_USERS if u in found]
    others = sorted(u for u in found if u not in PRIORITY_USERS)
    return priority + others


def load_user_json(username: str) -> dict | None:
    user_file = USER_DIR / f'{username}.json'
    if not user_file.exists():
        return None
    with get_user_lock(username):
        return json.loads(user_file.read_text(encoding='utf-8'))


class PayloadTooLargeError(ValueError):
    """Raised when request body exceeds configured size limit."""


class UnsupportedMediaTypeError(ValueError):
    """Raised when JSON endpoint receives non-application/json Content-Type."""


def _extract_host_only(raw_host: str) -> str:
    h = (raw_host or '').strip().lower()
    if not h:
        return ''
    if h.startswith('['):
        end = h.find(']')
        if end == -1:
            return ''
        rest = h[end + 1 :]
        if rest and not (rest.startswith(':') and rest[1:].isdigit()):
            return ''
        return h[: end + 1]
    if ':' in h:
        name, port = h.rsplit(':', 1)
        if not port.isdigit():
            return ''
        return name
    return h


def _is_allowed_origin_value(raw_origin: str, allowed_hosts: set[str]) -> bool:
    val = (raw_origin or '').strip()
    if not val or val.lower() == 'null':
        return False
    parsed = urlparse(val)
    if parsed.scheme.lower() not in ('http', 'https') or not parsed.netloc:
        return False
    host_only = (parsed.hostname or '').strip().lower()
    if not host_only:
        return False
    return _is_host_allowed(host_only, allowed_hosts)


def _etag_matches(if_none_match: str, etag: str) -> bool:
    if not if_none_match:
        return False
    target = etag.strip()
    if target.startswith('W/'):
        target = target[2:].strip()
    for part in if_none_match.split(','):
        cand = part.strip()
        if cand == '*':
            return True
        if cand.startswith('W/'):
            cand = cand[2:].strip()
        if cand == target:
            return True
    return False


class SelfLearnerSyncHandler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    SOCKET_TIMEOUT_SEC = 30.0

    def setup(self) -> None:
        if self.request is not None:
            self.request.settimeout(self.SOCKET_TIMEOUT_SEC)
        super().setup()

    def log_message(self, fmt: str, *args) -> None:
        ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        print(f'[{ts}] {self.address_string()} - {fmt % args}', flush=True)

    def send_json(
        self,
        status: int,
        payload: dict,
        close: bool = False,
        compact: bool = False,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        if compact or (isinstance(payload.get('words'), list) and len(payload['words']) > 1000) or isinstance(payload.get('map'), dict):
            raw_bytes = json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        else:
            raw_bytes = json.dumps(payload, ensure_ascii=False, indent=2).encode('utf-8')
        accept_enc = (self.headers.get('Accept-Encoding') or '').lower()
        use_gzip = 'gzip' in accept_enc and len(raw_bytes) > 16384
        body = gzip.compress(raw_bytes, compresslevel=5) if use_gzip else raw_bytes
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        if use_gzip:
            self.send_header('Content-Encoding', 'gzip')
            self.send_header('Vary', 'Accept-Encoding')
        self.send_header('Content-Length', str(len(body)))
        has_custom_cache_control = bool(
            extra_headers and any(str(hk).lower() == 'cache-control' for hk in extra_headers)
        )
        if not has_custom_cache_control:
            self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate')
        if extra_headers:
            for hk, hv in extra_headers.items():
                self.send_header(hk, hv)
        if close:
            self.send_header('Connection', 'close')
            self.close_connection = True
        self.end_headers()
        self.wfile.write(body)

    def _send_cached_json_file(
        self,
        file_path: Path,
        kind_tag: str,
        *,
        is_builtin: bool = False,
        deck_id: str | None = None,
        running: bool = False,
    ) -> None:
        try:
            st = file_path.stat()
        except OSError:
            self.send_json(404, {'error': 'not_found', 'message': '找不到指定的資源'})
            return

        etag = f'"{st.st_mtime_ns}-{st.st_size}{"-r" if running else ""}"'
        if _etag_matches(self.headers.get('If-None-Match', ''), etag):
            self.send_response(304)
            self.send_header('ETag', etag)
            self.send_header('Cache-Control', 'private, no-cache')
            self.send_header('Vary', 'Accept-Encoding')
            self.send_header('Content-Length', '0')
            self.end_headers()
            return

        cache_key = (str(file_path.resolve()), st.st_mtime_ns, st.st_size, st.st_ino, bool(running), kind_tag)
        with _RAW_GZIP_CACHE_LOCK:
            cached = _RAW_GZIP_CACHE.get(cache_key)
            if cached is not None:
                _RAW_GZIP_CACHE.move_to_end(cache_key)
                raw_bytes, gzip_bytes = cached

        if cached is None:
            data = json.loads(file_path.read_text(encoding='utf-8'))
            if kind_tag == 'builtin':
                data['id'] = 'gsat_level3'
                data['owner'] = _default_owner()
                data['visibility'] = 'shared'
                data['isBuiltin'] = True
                data['pendingCount'] = 0
                data['enrichStatus'] = 'idle'
                data['apkgUrl'] = 'GSAT_Level3_Units1-24.apkg'
            elif kind_tag == 'deck' and deck_id:
                data.setdefault('id', deck_id)
                data['owner'] = _deck_owner(data)
                data['visibility'] = _deck_visibility(data)
                data['isSystemProtected'] = deck_id in SYSTEM_PROTECTED_DECKS or bool(data.get('isBuiltin', False))
                if running:
                    data['enrichStatus'] = 'running'
                data['pendingCount'] = sum(1 for w in data.get('words', []) if isinstance(w, dict) and w.get('pendingEnrichment'))

            use_compact = (
                kind_tag == 'lemmas'
                or (isinstance(data.get('words'), list) and len(data['words']) > 1000)
                or isinstance(data.get('map'), dict)
            )
            if use_compact:
                raw_bytes = json.dumps(data, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
            else:
                raw_bytes = json.dumps(data, ensure_ascii=False, indent=2).encode('utf-8')
            gzip_bytes = gzip.compress(raw_bytes, compresslevel=5) if len(raw_bytes) > 16384 else None
            with _RAW_GZIP_CACHE_LOCK:
                _RAW_GZIP_CACHE[cache_key] = (raw_bytes, gzip_bytes)
                _RAW_GZIP_CACHE.move_to_end(cache_key)
                while len(_RAW_GZIP_CACHE) > _RAW_GZIP_CACHE_MAX:
                    _RAW_GZIP_CACHE.popitem(last=False)

        accept_enc = (self.headers.get('Accept-Encoding') or '').lower()
        use_gzip = ('gzip' in accept_enc) and (gzip_bytes is not None)
        body = gzip_bytes if use_gzip else raw_bytes
        if body is None:
            raise RuntimeError('Missing serialized response body')
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        if use_gzip:
            self.send_header('Content-Encoding', 'gzip')
        self.send_header('Vary', 'Accept-Encoding')
        self.send_header('ETag', etag)
        self.send_header('Cache-Control', 'private, no-cache')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _get_header_list(self, name: str) -> list[str]:
        if hasattr(self.headers, 'get_all'):
            return list(self.headers.get_all(name) or [])
        val = self.headers.get(name)
        return [val] if val is not None else []

    def _check_framing(self) -> bool:
        cl_headers = self._get_header_list('Content-Length')
        te_headers = self._get_header_list('Transfer-Encoding')
        if len(cl_headers) > 1 or (te_headers and cl_headers):
            self.close_connection = True
            self.send_json(
                400,
                {'error': 'bad_request', 'message': '無效的 HTTP 內容長度標頭'},
                close=True,
            )
            return False
        if cl_headers:
            raw_cl = str(cl_headers[0]).strip()
            if not re.match(r'^[0-9]+$', raw_cl):
                self.close_connection = True
                self.send_json(
                    400,
                    {'error': 'bad_request', 'message': '無效的 Content-Length 標頭'},
                    close=True,
                )
                return False
        if te_headers:
            joined_te = ','.join(str(x) for x in te_headers).lower()
            tokens = [t.strip() for t in joined_te.split(',') if t.strip()]
            if tokens != ['chunked']:
                self.close_connection = True
                self.send_json(
                    400,
                    {'error': 'bad_request', 'message': '不支援的 Transfer-Encoding 標頭'},
                    close=True,
                )
                return False
        return True

    def drain_body(self) -> None:
        if 'Transfer-Encoding' in self.headers:
            self.close_connection = True
            return
        cl_headers = self._get_header_list('Content-Length')
        if len(cl_headers) > 1:
            self.close_connection = True
            return
        try:
            length = int(str(cl_headers[0]).strip()) if cl_headers else 0
        except ValueError:
            self.close_connection = True
            return
        if length < 0:
            self.close_connection = True
            return
        if 0 < length <= 10 * 1024 * 1024:
            self.rfile.read(length)
        elif length > 10 * 1024 * 1024:
            self.close_connection = True

    def read_json_body(self, max_bytes: int = MAX_JSON_BODY_BYTES) -> dict:
        ct_raw = (self.headers.get('Content-Type') or '').strip()
        media_type = ct_raw.split(';', 1)[0].strip().lower()
        if media_type != 'application/json':
            self.drain_body()
            raise UnsupportedMediaTypeError('Content-Type 必須為 application/json')
        try:
            length = int(self.headers.get('Content-Length') or '0')
        except ValueError as exc:
            self.close_connection = True
            raise ValueError('Invalid Content-Length') from exc
        if length <= 0:
            raise ValueError('Invalid Content-Length')
        if length > max_bytes:
            self.close_connection = True
            raise PayloadTooLargeError(f'JSON 內容超過 {max_bytes // (1024 * 1024)} MB 上限')
        raw = self.rfile.read(length)
        if len(raw) != length:
            raise ValueError('Incomplete request body')
        data = json.loads(raw.decode('utf-8'))
        if not isinstance(data, dict):
            raise ValueError('JSON body must be an object')
        return data

    def _read_json_or_error(self, max_bytes: int = MAX_JSON_BODY_BYTES) -> dict | None:
        try:
            return self.read_json_body(max_bytes=max_bytes)
        except UnsupportedMediaTypeError:
            self.send_json(
                415,
                {'error': 'unsupported_media_type', 'message': 'Content-Type 必須為 application/json'},
                close=self.close_connection,
            )
            return None
        except PayloadTooLargeError:
            self.send_json(
                413,
                {'error': 'payload_too_large', 'message': '請求內容超過 4 MB 上限'},
                close=True,
            )
            return None
        except Exception as exc:
            print(f'[read_json_body] {exc}', file=sys.stderr, flush=True)
            self.send_json(400, {'error': 'bad_request', 'message': '請求格式錯誤'}, close=True)
            return None

    def stream_body_to_temp(self, max_bytes: int = MAX_APKG_UPLOAD_BYTES) -> tuple[Path, int]:
        """Stream Content-Length or chunked HTTP body into a temp .apkg file without buffering in RAM."""
        cl_headers = self._get_header_list('Content-Length')
        te_headers = self._get_header_list('Transfer-Encoding')
        if len(cl_headers) > 1 or (te_headers and cl_headers):
            self.close_connection = True
            raise ValueError('無效的 HTTP 內容長度標頭')
        te = ','.join(str(x) for x in te_headers).lower()
        raw_cl = (str(cl_headers[0]).strip() if cl_headers else '')
        chunk_buf = 1024 * 1024  # 1 MB streaming read blocks

        tf = tempfile.NamedTemporaryFile(prefix='apkg_upload_', suffix='.apkg', delete=False)
        tmp_path = Path(tf.name)
        total = 0
        try:
            with tf:
                if 'chunked' in te:
                    while True:
                        size_line = self.rfile.readline(65536)
                        if not size_line:
                            self.close_connection = True
                            raise ValueError('Chunked 上傳連線提前中斷')
                        if not size_line.endswith(b'\n'):
                            self.close_connection = True
                            raise ValueError('Chunked 區塊標頭過長')
                        hex_part = size_line.split(b';', 1)[0].strip()
                        if not re.match(rb'^[0-9a-fA-F]{1,8}$', hex_part):
                            self.close_connection = True
                            raise ValueError('無效的 Chunked 區塊大小')
                        csize = int(hex_part, 16)
                        if csize == 0:
                            trailer_lines = 0
                            while True:
                                trailer = self.rfile.readline(65536)
                                if not trailer or trailer in (b'\r\n', b'\n'):
                                    break
                                if not trailer.endswith(b'\n'):
                                    self.close_connection = True
                                    raise ValueError('Chunked trailer 格式過長')
                                trailer_lines += 1
                                if trailer_lines > 32:
                                    self.close_connection = True
                                    raise ValueError('Chunked trailer 行數超過上限')
                            break
                        if total + csize > max_bytes:
                            self.close_connection = True
                            raise PayloadTooLargeError('檔案大小超過 250 MB 上限')
                        rem = csize
                        while rem > 0:
                            data = self.rfile.read(min(rem, chunk_buf))
                            if not data:
                                self.close_connection = True
                                raise ValueError('上傳內容未完成，連線中斷')
                            tf.write(data)
                            rem -= len(data)
                            total += len(data)
                        crlf = self.rfile.readline(16)
                        if crlf not in (b'\r\n', b'\n'):
                            self.close_connection = True
                            raise ValueError('Chunked 結尾格式錯誤')
                    if total <= 0:
                        raise ValueError('上傳的檔案為空 (0 bytes)')
                    return tmp_path, total

                if raw_cl and not re.match(r'^[0-9]+$', raw_cl):
                    self.close_connection = True
                    raise ValueError('Content-Length 格式無效')
                try:
                    length = int(raw_cl or '0')
                except ValueError as exc:
                    self.close_connection = True
                    raise ValueError('Content-Length 格式無效') from exc

                if length <= 0:
                    raise ValueError('上傳的檔案為空 (0 bytes)')
                if length > max_bytes:
                    self.close_connection = True
                    raise PayloadTooLargeError('檔案大小超過 250 MB 上限')

                rem = length
                while rem > 0:
                    data = self.rfile.read(min(rem, chunk_buf))
                    if not data:
                        raise ValueError('上傳內容未完成，連線中斷')
                    tf.write(data)
                    rem -= len(data)
                    total += len(data)
                return tmp_path, total
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise

    def _check_host(self) -> bool:
        allowed = _get_allowed_hosts()
        host_only = _extract_host_only(self.headers.get('Host', ''))
        if not _is_host_allowed(host_only, allowed):
            self.drain_body()
            self.send_json(
                403,
                {'error': 'forbidden_host', 'message': '禁止存取無效的主機標頭'},
                close=self.close_connection,
            )
            return False
        return True

    def _check_origin(self) -> bool:
        allowed = _get_allowed_hosts()
        if 'Origin' in self.headers:
            if not _is_allowed_origin_value(self.headers.get('Origin', ''), allowed):
                self.drain_body()
                self.send_json(
                    403,
                    {'error': 'forbidden_origin', 'message': '禁止跨來源請求'},
                    close=self.close_connection,
                )
                return False
        elif 'Referer' in self.headers:
            if not _is_allowed_origin_value(self.headers.get('Referer', ''), allowed):
                self.drain_body()
                self.send_json(
                    403,
                    {'error': 'forbidden_origin', 'message': '禁止跨來源請求'},
                    close=self.close_connection,
                )
                return False
        return True

    def _require_auth(self, *, allow_legacy_fallback: bool = True) -> tuple[str | None, bool]:
        auth_user, is_admin = _authenticate_request(self, allow_legacy_fallback=allow_legacy_fallback)
        if not auth_user:
            self.drain_body()
            self.send_json(
                401,
                {'error': 'unauthorized', 'message': '請提供有效的同步權杖 (Sync Token)'},
                close=self.close_connection,
                extra_headers={'WWW-Authenticate': 'Bearer'},
            )
            return None, False
        return auth_user, is_admin

    def _require_local_or_lan(self) -> bool:
        if is_local_or_lan_request(self):
            return True
        self.drain_body()
        self.send_json(
            403,
            {
                'error': 'lan_or_localhost_only',
                'message': '基於隱私與安全限制，此操作僅限本機或區域網路 (LAN) 存取',
            },
            close=self.close_connection,
        )
        return False

    def _normalized_api_path(self) -> str:
        raw_path = urlparse(self.path).path.rstrip('/')
        if raw_path == '/selflearner/api' or raw_path.startswith('/selflearner/api/'):
            return '/SelfLearner/api' + raw_path[len('/selflearner/api'):]
        if raw_path == '/api' or raw_path.startswith('/api/'):
            return '/SelfLearner' + raw_path
        return raw_path

    def do_GET(self) -> None:
        if not self._check_framing() or not self._check_host():
            return
        path = self._normalized_api_path()
        if path in ('/healthz', '/SelfLearner/api/health'):
            self.send_json(200, {'ok': True, 'service': 'selflearner-sync-server'})
            return
        if path == '/SelfLearner/api/auth/me':
            auth_user, is_admin = self._require_auth(allow_legacy_fallback=False)
            if not auth_user:
                return
            payload: dict[str, object] = {'user': auth_user, 'isAdmin': is_admin}
            qs = parse_qs(urlparse(self.path).query)
            if qs.get('detail') == ['1']:
                payload['hasPassword'] = manage_user.user_has_password(auth_user, tokens_path=_get_tokens_path())
            self.send_json(200, payload)
            return

        auth_user, is_admin = self._require_auth()
        if not auth_user:
            return

        if path == '/SelfLearner/api/enrich/watchdog':
            if not is_admin:
                self.send_json(403, {'error': 'forbidden', 'message': '僅管理員可查看背景補齊狀態'})
                return
            self.send_json(200, get_watchdog_snapshot())
            return

        if path == '/SelfLearner/api/users':
            qs = parse_qs(urlparse(self.path).query)
            summary_only = qs.get('summary') == ['1']
            users = ordered_usernames() if is_admin else [auth_user]
            profiles: dict[str, dict] = {}
            for u in users:
                prof = load_user_json(u)
                if prof is None:
                    continue
                if summary_only:
                    profiles[u] = {
                        'user': u,
                        'createdAt': prof.get('createdAt'),
                        'updatedAt': prof.get('updatedAt'),
                        'cardsCount': len(prof.get('cards') or {}),
                        'starredCount': len(prof.get('starred') or []),
                        'hiddenDecks': prof.get('hiddenDecks') or [],
                        'stats': prof.get('stats') or {},
                    }
                else:
                    profiles[u] = prof
            if not is_admin:
                users = [u for u in users if u in profiles]
            self.send_json(
                200,
                {
                    'users': users,
                    'profiles': profiles,
                    'isLocalhost': is_localhost_request(self),
                    'canCreateUser': bool(is_admin and is_local_or_lan_request(self)),
                },
            )
            return

        m_export_apkg = re.match(r'^/SelfLearner/api/user/([^/]+)/export-apkg$', path)
        if m_export_apkg:
            self.send_json(
                501,
                {
                    'error': 'export_apkg_not_supported',
                    'message': 'Deck package export (.apkg) is not enabled; please use JSON progress export instead.',
                },
            )
            return

        if path.startswith('/SelfLearner/api/user/'):
            username = path[len('/SelfLearner/api/user/') :].strip().lower()
            if not USERNAME_RE.match(username):
                self.send_json(
                    400,
                    {'error': 'invalid_username', 'message': '無效的使用者名稱格式'},
                )
                return
            if not (is_admin or auth_user == username):
                self.send_json(403, {'error': 'forbidden', 'message': '無權限存取其他使用者的學習進度'})
                return
            prof = load_user_json(username)
            if prof is None:
                self.send_json(
                    404,
                    {
                        'error': 'user_not_found',
                        'message': '使用者不存在，僅限於伺服器本機新增帳號',
                    },
                )
                return
            prof.setdefault('hiddenDecks', [])
            self.send_json(200, prof)
            return

        if path == '/SelfLearner/api/decks':
            DECKS_DIR.mkdir(parents=True, exist_ok=True)
            qs = parse_qs(urlparse(self.path).query)
            include_hidden = qs.get('includeHidden') == ['1']
            raw_hidden_set: set[str] = set()
            prof = load_user_json(auth_user)
            if prof and isinstance(prof.get('hiddenDecks'), list):
                raw_hidden_set = {str(x).strip().lower() for x in prof['hiddenDecks'] if DECK_ID_RE.match(str(x).strip().lower())}
            effective_hidden = set() if include_hidden else raw_hidden_set

            loaded_metas: list[dict[str, object]] = []
            builtin_meta = _get_cached_deck_meta(VOCAB_L3_PATH, default_id='gsat_level3', is_builtin=True)
            if builtin_meta:
                loaded_metas.append(builtin_meta)
            freq20k_pending_ids: frozenset[str] | set[str] | None = None
            for p in _iter_deck_json_files():
                if not DECK_ID_RE.match(p.stem):
                    continue
                meta = _get_cached_deck_meta(p, default_id=p.stem)
                if not meta:
                    continue
                loaded_metas.append(meta)
                if meta['id'] == 'en_freq_20k' and meta.get('pendingIds') is not None:
                    freq20k_pending_ids = meta['pendingIds']  # type: ignore[assignment]

            decks_list = []
            for meta in loaded_metas:
                if not _can_view_deck(meta, auth_user, is_admin, effective_hidden):
                    continue
                summary = deck_summary_from_meta(meta, freq20k_pending_ids=freq20k_pending_ids)
                summary['isHidden'] = str(meta.get('id') or '').strip().lower() in raw_hidden_set
                decks_list.append(summary)
            self.send_json(200, {'decks': decks_list})
            return

        if path == '/SelfLearner/api/google-sheet-csv':
            qs = parse_qs(urlparse(self.path).query)
            sheet_url = (qs.get('url') or [''])[0].strip()
            tab_name = (qs.get('tab') or [''])[0].strip() or None
            if not sheet_url:
                self.send_json(400, {'error': 'missing_url', 'message': '請提供 Google Spreadsheet URL 或 ID'})
                return
            try:
                csv_text, resolved_label = import_training_list.fetch_google_sheet_tab_csv(
                    sheet_url, tab_name, allow_oauth=is_admin
                )
                csv_bytes = csv_text.encode('utf-8')
                safe_tab = (
                    re.sub(r'[\x00-\x1f\x7f]+', ' ', str(resolved_label or ''))
                    .encode('ascii', 'ignore')
                    .decode('ascii')
                    .strip()[:128]
                    or 'sheet'
                )
                self.send_response(200)
                self.send_header('Content-Type', 'text/csv; charset=utf-8')
                self.send_header('X-Sheet-Tab', safe_tab)
                self.send_header('Cache-Control', 'no-store')
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.send_header('Content-Length', str(len(csv_bytes)))
                self.end_headers()
                self.wfile.write(csv_bytes)
            except Exception as exc:
                print(f'[google-sheet-csv] fetch failed: {exc}', file=sys.stderr, flush=True)
                self.send_json(400, {'error': 'sheet_fetch_failed', 'message': '讀取試算表失敗'})
            return

        if path == '/SelfLearner/api/decks/en_freq_20k/lemmas':
            if not FREQ20K_LEMMAS_PATH.exists():
                self.send_json(404, {'error': 'lemmas_not_found', 'message': '尚未建立 20,000 字詞幹索引'})
                return
            try:
                self._send_cached_json_file(FREQ20K_LEMMAS_PATH, 'lemmas')
            except Exception as exc:
                print(f'[lemmas] read failed: {exc}', file=sys.stderr, flush=True)
                self.send_json(500, {'error': 'lemmas_read_error', 'message': '讀取詞幹索引失敗'})
            return

        m_status = re.match(r'^/SelfLearner/api/decks/([^/]+)/status$', path)
        if m_status:
            deck_id = m_status.group(1).strip().lower()
            if not DECK_ID_RE.match(deck_id) or deck_id.endswith(_RESERVED_DECK_SUFFIXES):
                self.send_json(400, {'error': 'invalid_deck_id', 'message': '無效的牌組 ID'})
                return
            if deck_id == 'gsat_level3':
                meta = _get_cached_deck_meta(VOCAB_L3_PATH, default_id='gsat_level3', is_builtin=True)
                if not meta:
                    self.send_json(404, {'error': 'deck_not_found', 'message': '找不到指定的牌組'})
                    return
                self.send_json(
                    200,
                    {
                        'id': 'gsat_level3',
                        'updatedAt': meta.get('updatedAt'),
                        'enrichStatus': 'idle',
                        'enrichPaused': False,
                        'pendingCount': 0,
                        'totalWords': int(meta['totalWords']),  # type: ignore[arg-type]
                        'readyAudioCount': int(meta['readyAudioCount']),  # type: ignore[arg-type]
                    },
                )
                return
            deck_file = DECKS_DIR / f'{deck_id}.json'
            if not deck_file.exists():
                self.send_json(404, {'error': 'deck_not_found', 'message': '找不到指定的牌組'})
                return
            meta = _get_cached_deck_meta(deck_file, default_id=deck_id)
            if not meta:
                self.send_json(500, {'error': 'deck_read_error', 'message': '讀取牌組失敗'})
                return
            if meta['visibility'] == 'private' and not (is_admin or auth_user == meta['owner']):
                self.send_json(403, {'error': 'forbidden', 'message': '此為私人牌組，僅建立者帳號可存取'})
                return
            src_deck_id = meta.get('sourceDeckId')
            src_ids = meta.get('sourceWordIds')
            if src_deck_id and src_ids is not None:
                p_ids = _build_freq20k_pending_ids()
                pending_cnt = sum(1 for wid in src_ids if wid in p_ids)  # type: ignore[attr-defined]
                total_w = len(src_ids)  # type: ignore[arg-type]
                ready_cnt = max(0, total_w - pending_cnt)
                running = is_enrich_running(str(src_deck_id)) and pending_cnt > 0
            else:
                pending_cnt = int(meta['pendingCount'])  # type: ignore[arg-type]
                total_w = int(meta['totalWords'])  # type: ignore[arg-type]
                ready_cnt = int(meta['readyAudioCount'])  # type: ignore[arg-type]
                running = is_enrich_running(deck_id) or meta.get('enrichStatus') == 'running'
            self.send_json(
                200,
                {
                    'id': deck_id,
                    'updatedAt': meta.get('updatedAt'),
                    'enrichStatus': 'running' if running else meta.get('enrichStatus', 'idle'),
                    'enrichPaused': bool(meta.get('enrichPaused', False)),
                    'pendingCount': pending_cnt,
                    'totalWords': total_w,
                    'readyAudioCount': ready_cnt,
                },
            )
            return

        if path.startswith('/SelfLearner/api/decks/'):
            deck_id = path[len('/SelfLearner/api/decks/') :].strip().lower()
            if not DECK_ID_RE.match(deck_id) or deck_id.endswith(_RESERVED_DECK_SUFFIXES):
                self.send_json(400, {'error': 'invalid_deck_id', 'message': '無效的牌組 ID'})
                return
            if deck_id == 'gsat_level3':
                self._send_cached_json_file(VOCAB_L3_PATH, 'builtin', is_builtin=True, deck_id='gsat_level3')
                return
            deck_file = DECKS_DIR / f'{deck_id}.json'
            if not deck_file.exists():
                self.send_json(404, {'error': 'deck_not_found', 'message': '找不到指定的牌組'})
                return
            meta = _get_cached_deck_meta(deck_file, default_id=deck_id)
            if not meta:
                self.send_json(500, {'error': 'deck_read_error', 'message': '讀取牌組失敗'})
                return
            if meta['visibility'] == 'private' and not (is_admin or auth_user == meta['owner']):
                self.send_json(403, {'error': 'forbidden', 'message': '此為私人牌組，僅建立者帳號可存取'})
                return
            running = is_enrich_running(deck_id)
            self._send_cached_json_file(deck_file, 'deck', deck_id=deck_id, running=running)
            return

        self.send_json(404, {'error': 'not_found', 'message': 'API endpoint not found'})

    def do_PUT(self) -> None:
        if not self._check_framing() or not self._check_host() or not self._check_origin():
            return
        auth_user, is_admin = self._require_auth()
        if not auth_user:
            return
        path = self._normalized_api_path()
        m_deck = re.match(r'^/SelfLearner/api/decks/([^/]+)$', path)
        if m_deck:
            deck_id = m_deck.group(1).strip().lower()
            if not DECK_ID_RE.match(deck_id) or _is_reserved_deck_id(deck_id):
                self.drain_body()
                self.send_json(400, {'error': 'invalid_deck_id', 'message': '不允許修改內建核心字庫或無效牌組 ID'})
                return
            body = self._read_json_or_error()
            if body is None:
                return

            DECKS_DIR.mkdir(parents=True, exist_ok=True)
            deck_file = DECKS_DIR / f'{deck_id}.json'
            auto_enrich = bool(body.get('autoEnrich', False))
            requested_title = _sanitize_text_field(body.get('title'), 120) if body.get('title') is not None else ''
            with _DECK_CREATE_LOCK, get_deck_lock(deck_id):
                if deck_file.exists():
                    existing = json.loads(deck_file.read_text(encoding='utf-8'))
                    existing.setdefault('id', deck_id)
                    if not _can_manage_deck(existing, auth_user, is_admin):
                        self.send_json(
                            403,
                            {
                                'error': 'forbidden',
                                'message': f"此牌組由「{_deck_owner(existing)}」擁有，僅建立者或管理員可修改或重新命名",
                            },
                        )
                        return
                else:
                    existing = {
                        'id': deck_id,
                        'title': deck_id,
                        'edition': '自訂單字牌組',
                        'owner': auth_user,
                        'visibility': _normalize_visibility(body.get('visibility') or 'private'),
                        'createdAt': now_iso(),
                        'isBuiltin': False,
                        'nextSeq': 1,
                        'words': [],
                    }
                resolved_title = requested_title or str(existing.get('title') or deck_id).strip()
                dup = find_deck_by_title(
                    resolved_title,
                    exclude_deck_id=deck_id,
                    owner=None if is_admin else auth_user,
                )
                if dup:
                    self.send_json(
                        409,
                        {
                            'error': 'duplicate_deck_title',
                            'message': f"已存在相同名稱的牌組「{dup['title']}」，不允許建立重複名稱的牌組",
                            'existingDeckId': dup['id'],
                        },
                    )
                    return

                resolved_owner = _deck_owner(existing) if deck_file.exists() else auth_user
                resolved_visibility = (
                    _normalize_visibility(body.get('visibility'))
                    if 'visibility' in body
                    else _deck_visibility(existing)
                )
                source_deck_id = body.get('sourceDeckId') if 'sourceDeckId' in body else existing.get('sourceDeckId')
                source_word_ids_raw = (
                    body.get('sourceWordIds') if 'sourceWordIds' in body else existing.get('sourceWordIds')
                )
                raw_sheet_url = body.get('googleSheetUrl') if 'googleSheetUrl' in body else existing.get('googleSheetUrl')
                clean_sheet_url = _sanitize_audio_url(raw_sheet_url) if raw_sheet_url else None

                if source_deck_id in REFERENCE_SOURCE_DECKS and isinstance(source_word_ids_raw, list):
                    dedup_ids: list[str] = []
                    seen_ids = set()
                    for raw_wid in source_word_ids_raw:
                        wid_s = str(raw_wid).strip()
                        if WORD_ID_RE.match(wid_s) and wid_s not in seen_ids:
                            seen_ids.add(wid_s)
                            dedup_ids.append(wid_s)
                    if 'words' in body:
                        if not isinstance(body['words'], list):
                            self.send_json(400, {'error': 'invalid_words', 'message': 'words 必須為陣列'})
                            return
                        try:
                            words = validate_and_sanitize_put_words(body['words'])
                        except ValueError as exc:
                            self.send_json(400, {'error': 'invalid_words_schema', 'message': str(exc)})
                            return
                    else:
                        words = existing.get('words', [])
                        if not isinstance(words, list):
                            words = []
                        for i, w in enumerate(words):
                            if isinstance(w, dict):
                                w['index'] = i + 1
                    total_words = len(dedup_ids) + len(words)
                    total_units = max(1, (total_words + 199) // 200)
                    pending = sum(1 for w in words if isinstance(w, dict) and w.get('pendingEnrichment'))
                    inline_missing_audio = sum(
                        1
                        for w in words
                        if isinstance(w, dict)
                        and not w.get('pendingEnrichment')
                        and (not w.get('wordAudioUrl') or not w.get('exAudioUrl'))
                    )
                    inline_work = pending + inline_missing_audio
                    if auto_enrich and inline_work > 0:
                        if not _reserve_daily_enrich_quota(auth_user, inline_work):
                            self.send_json(
                                429,
                                {'error': 'daily_quota_exceeded', 'message': '今日單字補齊額度已達上限 (500 字/日)'},
                            )
                            return
                    deck_obj = {
                        'id': deck_id,
                        'title': resolved_title,
                        'edition': _sanitize_text_field(
                            body.get('edition') if body.get('edition') is not None else existing.get('edition', ''), 200
                        ),
                        'owner': resolved_owner,
                        'visibility': resolved_visibility,
                        'sourceDeckId': source_deck_id,
                        'sourceWordIds': dedup_ids,
                        'createdAt': existing.get('createdAt') or now_iso(),
                        'updatedAt': now_iso(),
                        'totalWords': total_words,
                        'totalUnits': total_units,
                        'pendingCount': pending,
                        'enrichStatus': existing.get('enrichStatus', 'idle'),
                        'isBuiltin': False,
                        'isSystemProtected': False,
                        'apkgUrl': None,
                        'googleSheetUrl': clean_sheet_url,
                        'nextSeq': max(int(existing.get('nextSeq') or 1), len(words) + 1),
                        'words': words,
                    }
                    if auto_enrich and inline_work > 0 and spawn_enrichment(deck_id):
                        deck_obj['enrichStatus'] = 'running'
                    write_json_atomic(deck_file, deck_obj)
                else:
                    if 'words' in body:
                        if not isinstance(body['words'], list):
                            self.send_json(400, {'error': 'invalid_words', 'message': 'words 必須為陣列'})
                            return
                        try:
                            words = validate_and_sanitize_put_words(body['words'])
                        except ValueError as exc:
                            self.send_json(400, {'error': 'invalid_words_schema', 'message': str(exc)})
                            return
                    else:
                        words = existing.get('words', [])
                        for i, w in enumerate(words):
                            if isinstance(w, dict):
                                w['index'] = i + 1

                    units = {int(w.get('unit') or 1) for w in words if isinstance(w, dict)}
                    pending = sum(1 for w in words if isinstance(w, dict) and w.get('pendingEnrichment'))
                    if auto_enrich and pending > 0:
                        if not _reserve_daily_enrich_quota(auth_user, pending):
                            self.send_json(
                                429,
                                {'error': 'daily_quota_exceeded', 'message': '今日單字補齊額度已達上限 (500 字/日)'},
                            )
                            return

                    deck_obj = {
                        'id': deck_id,
                        'title': resolved_title,
                        'edition': _sanitize_text_field(
                            body.get('edition') if body.get('edition') is not None else existing.get('edition', ''), 200
                        ),
                        'owner': resolved_owner,
                        'visibility': resolved_visibility,
                        'createdAt': existing.get('createdAt') or now_iso(),
                        'updatedAt': now_iso(),
                        'totalWords': len(words),
                        'totalUnits': max(1, max(units) if units else 1),
                        'pendingCount': pending,
                        'enrichStatus': existing.get('enrichStatus', 'idle'),
                        'isBuiltin': False,
                        'isSystemProtected': False,
                        'apkgUrl': existing.get('apkgUrl'),
                        'googleSheetUrl': clean_sheet_url,
                        'nextSeq': max(int(existing.get('nextSeq') or 1), len(words) + 1),
                        'words': words,
                    }
                    if auto_enrich and pending > 0 and spawn_enrichment(deck_id):
                        deck_obj['enrichStatus'] = 'running'
                    write_json_atomic(deck_file, deck_obj)

            if deck_obj.get('sourceDeckId') == 'en_freq_20k' and deck_obj.get('sourceWordIds'):
                enqueue_freq20k_priority_ids(deck_obj['sourceWordIds'])
                if not is_any_enrich_running()['running']:
                    pending_prio = _pending_freq20k_priority_ids(limit=16)
                    if pending_prio:
                        spawn_enrichment('en_freq_20k', word_ids=pending_prio)

            self.send_json(200, deck_obj)
            return

        self._handle_user_save(auth_user, is_admin)

    def do_DELETE(self) -> None:
        if not self._check_framing() or not self._check_host() or not self._check_origin():
            return
        auth_user, is_admin = self._require_auth()
        if not auth_user:
            return
        path = self._normalized_api_path()
        m = re.match(r'^/SelfLearner/api/decks/([^/]+)/words/([^/]+)$', path)
        if m:
            deck_id = m.group(1).strip().lower()
            word_id = m.group(2).strip()
            if not DECK_ID_RE.match(deck_id) or not WORD_ID_RE.match(word_id) or _is_reserved_deck_id(deck_id):
                self.drain_body()
                self.send_json(400, {'error': 'invalid_request', 'message': '不允許刪除內建字庫或無效 ID'})
                return
            deck_file = DECKS_DIR / f'{deck_id}.json'
            if not deck_file.exists():
                self.drain_body()
                self.send_json(404, {'error': 'deck_not_found', 'message': '找不到指定的牌組'})
                return
            self.drain_body()
            with get_deck_lock(deck_id):
                deck = json.loads(deck_file.read_text(encoding='utf-8'))
                deck.setdefault('id', deck_id)
                if not _can_manage_deck(deck, auth_user, is_admin):
                    self.send_json(
                        403,
                        {'error': 'forbidden', 'message': f"此牌組由「{_deck_owner(deck)}」擁有，僅建立者或管理員可編輯單字"},
                    )
                    return
                if deck.get('sourceDeckId') in REFERENCE_SOURCE_DECKS and isinstance(deck.get('sourceWordIds'), list):
                    orig_src = list(deck['sourceWordIds'])
                    kept_ids = [wid for wid in orig_src if wid != word_id]
                    orig_words = deck.get('words') or []
                    kept_words = [w for w in orig_words if isinstance(w, dict) and w.get('id') != word_id]
                    if len(kept_ids) == len(orig_src) and len(kept_words) == len(orig_words):
                        self.send_json(404, {'error': 'word_not_found', 'message': '找不到指定單字'})
                        return
                    for i, w in enumerate(kept_words):
                        w['index'] = i + 1
                    deck['sourceWordIds'] = kept_ids
                    deck['words'] = kept_words
                    deck['totalWords'] = len(kept_ids) + len(kept_words)
                    deck['totalUnits'] = max(1, (deck['totalWords'] + 199) // 200)
                    deck['pendingCount'] = sum(1 for w in kept_words if w.get('pendingEnrichment'))
                    deck['updatedAt'] = now_iso()
                    write_json_atomic(deck_file, deck)
                    self.send_json(200, deck)
                    return
                orig_words = deck.get('words', [])
                kept = [w for w in orig_words if w.get('id') != word_id]
                if len(kept) == len(orig_words):
                    self.send_json(404, {'error': 'word_not_found', 'message': '找不到指定單字'})
                    return
                for i, w in enumerate(kept):
                    w['index'] = i + 1
                deck['words'] = kept
                deck['totalWords'] = len(kept)
                deck['pendingCount'] = sum(1 for w in kept if w.get('pendingEnrichment'))
                deck['updatedAt'] = now_iso()
                write_json_atomic(deck_file, deck)
            self.send_json(200, deck)
            return

        m_deck = re.match(r'^/SelfLearner/api/decks/([^/]+)$', path)
        if m_deck:
            deck_id = m_deck.group(1).strip().lower()
            self.drain_body()
            if not DECK_ID_RE.match(deck_id) or _is_reserved_deck_id(deck_id):
                self.send_json(400, {'error': 'invalid_request', 'message': '系統核心字庫無法刪除，僅可於帳號設定中隱藏或自手機移除'})
                return
            deck_file = DECKS_DIR / f'{deck_id}.json'
            if not deck_file.exists():
                self.send_json(404, {'error': 'deck_not_found', 'message': '找不到指定的牌組'})
                return
            with get_deck_lock(deck_id):
                try:
                    existing_deck = json.loads(deck_file.read_text(encoding='utf-8'))
                except Exception:
                    existing_deck = {'id': deck_id, 'owner': _default_owner(), 'visibility': 'shared'}
                existing_deck.setdefault('id', deck_id)
                if not _can_manage_deck(existing_deck, auth_user, is_admin):
                    self.send_json(
                        403,
                        {
                            'error': 'forbidden',
                            'message': f"此共用牌組由「{_deck_owner(existing_deck)}」建立，只有建立者或管理員可從伺服器永久刪除",
                        },
                    )
                    return
            with LOCKS_GUARD:
                proc = ENRICH_PROCS.pop(deck_id, None)
                attempts = WATCHDOG_STATE.get('lastDeckAttemptAt')
                if isinstance(attempts, dict):
                    attempts.pop(deck_id, None)
            if proc is not None and proc.poll() is None:
                try:
                    proc.terminate()
                    try:
                        proc.wait(timeout=1.0)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(timeout=1.0)
                except Exception:
                    pass
            with get_deck_lock(deck_id):
                for candidate in (
                    deck_file,
                    DECKS_DIR / f'{deck_id}.apkg',
                    DECKS_DIR / f'{deck_id}.enrich.log',
                ):
                    try:
                        if candidate.exists():
                            candidate.unlink()
                    except Exception:
                        pass
            with _DECK_CACHE_LOCK:
                _DECK_CACHE.pop(str(deck_file.resolve()), None)
            self.send_json(200, {'deleted': True, 'id': deck_id})
            return

        self.drain_body()
        self.send_json(404, {'error': 'not_found', 'message': 'API endpoint not found'}, close=self.close_connection)

    def do_POST(self) -> None:
        if not self._check_framing() or not self._check_host() or not self._check_origin():
            return
        path = self._normalized_api_path()

        if path == '/SelfLearner/api/auth/login':
            body = self._read_json_or_error(max_bytes=4096)
            if body is None:
                return
            raw_user = str(body.get('user') or body.get('username') or '').strip().lower()
            raw_password = body.get('password')
            client_ip = _extract_client_ip(self)
            if not _check_login_rate_limit(client_ip, raw_user):
                self.send_json(
                    429,
                    {'error': 'rate_limited', 'message': '登入嘗試過於頻繁，請 5 分鐘後再試'},
                    extra_headers={'Cache-Control': 'no-store'},
                )
                return
            if not isinstance(raw_password, str) or not raw_user or not raw_password:
                self.send_json(
                    400,
                    {'error': 'missing_credentials', 'message': '請輸入帳號與密碼'},
                    extra_headers={'Cache-Control': 'no-store'},
                )
                return
            verified = manage_user.verify_user_password_and_issue_token(
                raw_user,
                raw_password,
                tokens_path=_get_tokens_path(),
                admin_users=_get_admin_users(),
            )
            if not verified:
                self.send_json(
                    401,
                    {
                        'error': 'invalid_credentials',
                        'message': '帳號或密碼錯誤（若尚未設定密碼，請先用同步金鑰登入或在伺服器設定密碼）',
                    },
                    extra_headers={'Cache-Control': 'no-store'},
                )
                return
            issued_token, role, is_adm = verified
            _invalidate_tokens_cache()
            self.send_json(
                200,
                {
                    'user': raw_user,
                    'role': role,
                    'isAdmin': is_adm,
                    'token': issued_token,
                    'hasPassword': True,
                },
                extra_headers={'Cache-Control': 'no-store'},
            )
            return

        auth_user, is_admin = self._require_auth()
        if not auth_user:
            return

        if path == '/SelfLearner/api/auth/logout':
            self.drain_body()
            tok = _extract_bearer_token(self)
            revoked = manage_user.revoke_session_token(tok, tokens_path=_get_tokens_path()) if tok else False
            if revoked:
                _invalidate_tokens_cache()
            self.send_json(200, {'status': 'ok', 'revoked': revoked}, extra_headers={'Cache-Control': 'no-store'})
            return

        if path == '/SelfLearner/api/auth/password':
            if not _extract_bearer_token(self):
                self.drain_body()
                self.send_json(
                    401,
                    {'error': 'unauthorized', 'message': '變更密碼需要有效的登入憑證'},
                    extra_headers={'Cache-Control': 'no-store'},
                )
                return
            body = self._read_json_or_error(max_bytes=4096)
            if body is None:
                return
            new_pw = body.get('newPassword')
            cur_pw = body.get('currentPassword')
            if not isinstance(new_pw, str):
                self.send_json(400, {'error': 'invalid_password', 'message': '請提供有效的新密碼'})
                return
            tpath = _get_tokens_path()
            already_has_pw = manage_user.user_has_password(auth_user, tokens_path=tpath)
            if already_has_pw:
                if not _check_login_rate_limit(_extract_client_ip(self), auth_user):
                    self.send_json(
                        429,
                        {'error': 'rate_limited', 'message': '密碼驗證嘗試過於頻繁，請 5 分鐘後再試'},
                        extra_headers={'Cache-Control': 'no-store'},
                    )
                    return
                if not isinstance(cur_pw, str) or not manage_user.verify_user_password(auth_user, cur_pw, tokens_path=tpath):
                    self.send_json(
                        401,
                        {'error': 'invalid_current_password', 'message': '目前密碼不正確'},
                        extra_headers={'Cache-Control': 'no-store'},
                    )
                    return
            try:
                role, fresh_token = manage_user.set_user_password(
                    auth_user,
                    new_pw,
                    tokens_path=tpath,
                    admin_users=_get_admin_users(),
                    revoke_sessions=True,
                    issue_session_token=True,
                )
            except ValueError as exc:
                self.send_json(400, {'error': 'invalid_password', 'message': str(exc)})
                return
            _invalidate_tokens_cache()
            self.send_json(
                200,
                {
                    'status': 'ok',
                    'user': auth_user,
                    'role': role,
                    'hasPassword': True,
                    'token': fresh_token,
                },
                extra_headers={'Cache-Control': 'no-store'},
            )
            return
        if path == '/SelfLearner/api/enrich/watchdog':
            self.drain_body()
            if not is_admin:
                self.send_json(403, {'error': 'forbidden', 'message': '僅管理員可觸發背景補齊檢修'})
                return
            snapshot = check_and_resume_quota_paused_jobs(force=True)
            self.send_json(200, snapshot)
            return

        if path == '/SelfLearner/api/words/suggest-senses':
            if not _check_suggest_senses_rate_limit(auth_user):
                self.drain_body()
                self.send_json(429, {'error': 'rate_limited', 'message': '詞義拆分建議請求過於頻繁，請稍後再試'})
                return
            body = self._read_json_or_error(max_bytes=16384)
            if body is None:
                return
            raw_word = str(body.get('word') or '')
            if _CONTROL_CHARS_RE.search(raw_word) or '\n' in raw_word or '\r' in raw_word:
                self.send_json(400, {'error': 'invalid_word', 'message': '單字格式無效'})
                return
            clean_word = raw_word.strip()
            if not clean_word or len(clean_word) > 64:
                self.send_json(400, {'error': 'invalid_word', 'message': '請提供有效的英文單字'})
                return
            if not _reserve_daily_enrich_quota(auth_user, 1):
                self.send_json(429, {'error': 'daily_quota_exceeded', 'message': '今日單字補齊額度已達上限 (500 字/日)'})
                return
            existing_zh = _sanitize_text_field(body.get('existingMeaningZh'), 400, strip_newlines=False)
            existing_en = _sanitize_text_field(body.get('existingMeaningEn'), 400, strip_newlines=False)
            existing_pos = _sanitize_text_field(body.get('existingPos'), 64)
            try:
                max_senses = max(2, min(6, int(body.get('count') or 5)))
            except (TypeError, ValueError):
                max_senses = 5
            try:
                import enrich_with_agy

                senses, provider = enrich_with_agy.suggest_word_senses(
                    clean_word,
                    existing_meaning_zh=existing_zh,
                    existing_meaning_en=existing_en,
                    existing_pos=existing_pos,
                    max_senses=max_senses,
                )
            except ImportError:
                self.send_json(
                    501,
                    {
                        'error': 'not_configured',
                        'message': 'Optional AI sense suggestion plugin is not installed on this self-hosted server.',
                    },
                )
                return
            except Exception as exc:
                msg = str(exc)
                if 'quota' in msg.lower() or '429' in msg:
                    self.send_json(429, {'error': 'quota_exhausted', 'message': 'AI 詞義拆解額度暫時用盡，請稍後再試或改用手動拆卡'})
                    return
                print(f'[suggest-senses] failed for {clean_word!r}: {exc}', file=sys.stderr, flush=True)
                self.send_json(502, {'error': 'suggest_failed', 'message': 'AI 詞義建議暫時無法使用，請改用手動新增或離線快速拆分'})
                return
            self.send_json(200, {'word': clean_word, 'senses': senses, 'provider': provider})
            return

        if path == '/SelfLearner/api/decks/en_freq_20k/prepare-audio':
            if not _check_prepare_audio_rate_limit(auth_user):
                self.drain_body()
                self.send_json(429, {'error': 'rate_limited', 'message': '語音準備請求過於頻繁，請稍後再試'})
                return
            body = self._read_json_or_error()
            if body is None:
                return
            raw_ids = body.get('wordIds')
            if not isinstance(raw_ids, list):
                self.send_json(400, {'error': 'invalid_word_ids', 'message': '請提供 wordIds 陣列'})
                return
            clean_ids = [
                str(x).strip()
                for x in raw_ids[:200]
                if WORD_ID_RE.match(str(x).strip()) and str(x).strip().startswith('en_freq_20k_')
            ]
            enqueue_freq20k_priority_ids(clean_ids)
            pending_prio = _pending_freq20k_priority_ids(limit=16)
            active = is_any_enrich_running()
            triggered = False
            if pending_prio and not active['running']:
                if _reserve_daily_enrich_quota(auth_user, len(pending_prio)):
                    triggered = spawn_enrichment('en_freq_20k', word_ids=pending_prio)
            self.send_json(
                200,
                {
                    'queued': len(clean_ids),
                    'pendingAudioCount': len(pending_prio),
                    'triggered': triggered,
                    'running': triggered or bool(active['running']),
                },
            )
            return

        if path == '/SelfLearner/api/decks/import-training-list':
            body = self._read_json_or_error()
            if body is None:
                return
            owner = auth_user
            visibility = _normalize_visibility(body.get('visibility') or 'private')
            sheet_url = str(body.get('googleSheetUrl') or body.get('sheetUrl') or '').strip() or None
            sheet_tab = str(body.get('sheetTab') or body.get('tab') or '').strip() or None
            csv_text = body.get('csvText')
            raw_title = _sanitize_text_field(body.get('title'), 120)
            custom_id = str(body.get('id') or '').strip() or None
            try:
                if not csv_text:
                    if not sheet_url:
                        self.send_json(400, {'error': 'missing_source', 'message': '請提供 googleSheetUrl 或 csvText'})
                        return
                    csv_text, resolved_label = import_training_list.fetch_google_sheet_tab_csv(
                        sheet_url, sheet_tab, allow_oauth=is_admin
                    )
                    if not sheet_tab and resolved_label not in ('default', 'CSV'):
                        sheet_tab = resolved_label
                title = raw_title or _sanitize_text_field(sheet_tab, 120) or 'Imported Training List'
                if custom_id:
                    norm_cid = re.sub(r'[^a-z0-9_-]+', '_', custom_id.strip().lower()).strip('_-')
                    if _is_reserved_deck_id(custom_id) or _is_reserved_deck_id(norm_cid):
                        self.send_json(400, {'error': 'invalid_deck_id', 'message': '不允許覆寫系統保護字庫或保留名稱'})
                        return
                deck_slug = import_training_list.make_deck_slug(title, custom_id)
                if _is_reserved_deck_id(deck_slug):
                    self.send_json(400, {'error': 'invalid_deck_id', 'message': '不允許覆寫系統保護字庫或保留名稱'})
                    return
                with get_deck_lock(deck_slug):
                    existing_path = DECKS_DIR / f'{deck_slug}.json'
                    if existing_path.is_file():
                        existing_deck = json.loads(existing_path.read_text(encoding='utf-8'))
                        if not _can_manage_deck(existing_deck, auth_user, is_admin):
                            self.send_json(403, {'error': 'forbidden', 'message': '無權限覆寫其他使用者的訓練清單'})
                            return
                        owner = _deck_owner(existing_deck)
                    res = import_training_list.create_or_update_training_list_deck(
                        csv_text=str(csv_text),
                        title=title,
                        deck_id=deck_slug,
                        owner=owner,
                        visibility=visibility,
                        google_sheet_url=sheet_url,
                        sheet_tab=sheet_tab,
                        data_dir=DATA_DIR,
                        dry_run=False,
                    )
                deck_obj = json.loads((DECKS_DIR / f"{res['id']}.json").read_text(encoding='utf-8'))
                if not is_any_enrich_running()['running']:
                    pending_prio = _pending_freq20k_priority_ids(limit=16)
                    if pending_prio and _reserve_daily_enrich_quota(auth_user, len(pending_prio)):
                        spawn_enrichment('en_freq_20k', word_ids=pending_prio)
                self.send_json(201, {'result': res, 'deck': deck_obj})
            except ValueError as exc:
                print(f'[import-training-list] invalid input: {exc}', file=sys.stderr, flush=True)
                self.send_json(400, {'error': 'import_failed', 'message': '匯入失敗'})
            except Exception as exc:
                print(f'[import-training-list] failed: {exc}', file=sys.stderr, flush=True)
                self.send_json(500, {'error': 'import_failed', 'message': '匯入失敗'})
            return

        if path == '/SelfLearner/api/decks':
            body = self._read_json_or_error()
            if body is None:
                return
            owner = auth_user
            visibility = _normalize_visibility(body.get('visibility') or 'private')
            title = _sanitize_text_field(body.get('title', ''), 120)
            edition = _sanitize_text_field(body.get('edition', ''), 200) or '自訂英文單字牌組 (本機雲端自動補齊)'
            custom_id = str(body.get('id', '')).strip()
            source_deck_id = str(body.get('sourceDeckId') or '').strip().lower() or None
            source_word_ids_raw = body.get('sourceWordIds') if isinstance(body.get('sourceWordIds'), list) else None
            google_sheet_url = _sanitize_audio_url(body.get('googleSheetUrl')) if body.get('googleSheetUrl') else None

            if not title:
                self.send_json(400, {'error': 'missing_title', 'message': '請輸入牌組名稱'})
                return
            if custom_id:
                norm_cid = re.sub(r'[^a-z0-9_-]+', '_', custom_id.strip().lower()).strip('_-')
                if _is_reserved_deck_id(custom_id) or _is_reserved_deck_id(norm_cid):
                    self.send_json(400, {'error': 'invalid_deck_id', 'message': '不允許使用系統保留的牌組 ID'})
                    return

            clean_source_ids: list[str] | None = None
            if source_deck_id in REFERENCE_SOURCE_DECKS and source_word_ids_raw is not None:
                seen_src = set()
                clean_source_ids = []
                for x in source_word_ids_raw:
                    xs = str(x).strip()
                    if WORD_ID_RE.match(xs) and xs not in seen_src:
                        seen_src.add(xs)
                        clean_source_ids.append(xs)
                if not edition or edition.startswith('自訂英文單字牌組'):
                    edition = (
                        '連結 Phrase Database・零重複儲存'
                        if source_deck_id == 'en_phrases_10k'
                        else '連結 Word database・零重複儲存'
                    )

            with _DECK_CREATE_LOCK:
                dup = find_deck_by_title(title, owner=None if is_admin else auth_user)
                if dup:
                    self.send_json(
                        409,
                        {
                            'error': 'duplicate_deck_title',
                            'message': f"已存在相同名稱的牌組「{dup['title']}」，不允許建立重複名稱的牌組",
                            'existingDeckId': dup['id'],
                        },
                    )
                    return
                DECKS_DIR.mkdir(parents=True, exist_ok=True)
                deck_id = make_deck_slug(title, custom_id)
                ts = now_iso()

                deck_obj = {
                    'id': deck_id,
                    'title': title,
                    'edition': edition,
                    'owner': owner,
                    'visibility': visibility,
                    'createdAt': ts,
                    'updatedAt': ts,
                    'totalWords': len(clean_source_ids) if clean_source_ids is not None else 0,
                    'totalUnits': max(1, (len(clean_source_ids) + 199) // 200) if clean_source_ids is not None else 1,
                    'pendingCount': 0,
                    'enrichStatus': 'idle',
                    'isBuiltin': False,
                    'isSystemProtected': False,
                    'apkgUrl': None,
                    'nextSeq': 1,
                    'words': [],
                }
                if source_deck_id and clean_source_ids is not None:
                    deck_obj['sourceDeckId'] = source_deck_id
                    deck_obj['sourceWordIds'] = clean_source_ids
                if google_sheet_url:
                    deck_obj['googleSheetUrl'] = google_sheet_url

                deck_file = DECKS_DIR / f'{deck_id}.json'
                with get_deck_lock(deck_id):
                    write_json_atomic(deck_file, deck_obj)

            if clean_source_ids and source_deck_id == 'en_freq_20k':
                enqueue_freq20k_priority_ids(clean_source_ids)
                if not is_any_enrich_running()['running']:
                    pending_prio = _pending_freq20k_priority_ids(limit=16)
                    if pending_prio and _reserve_daily_enrich_quota(auth_user, len(pending_prio)):
                        spawn_enrichment('en_freq_20k', word_ids=pending_prio)

            self.send_json(201, deck_obj)
            return

        m_words = re.match(r'^/SelfLearner/api/decks/([^/]+)/words$', path)
        if m_words:
            deck_id = m_words.group(1).strip().lower()
            if not DECK_ID_RE.match(deck_id) or _is_reserved_deck_id(deck_id):
                self.drain_body()
                self.send_json(400, {'error': 'invalid_deck_id', 'message': '不允許修改內建核心字庫或無效牌組 ID'})
                return
            deck_file = DECKS_DIR / f'{deck_id}.json'
            if not deck_file.exists():
                self.drain_body()
                self.send_json(404, {'error': 'deck_not_found', 'message': '找不到指定的牌組'})
                return
            body = self._read_json_or_error()
            if body is None:
                return
            with get_deck_lock(deck_id):
                deck = json.loads(deck_file.read_text(encoding='utf-8'))
                deck.setdefault('id', deck_id)
                if not _can_manage_deck(deck, auth_user, is_admin):
                    self.send_json(
                        403,
                        {'error': 'forbidden', 'message': f"此牌組由「{_deck_owner(deck)}」擁有，僅建立者或管理員可新增單字"},
                    )
                    return

                raw_cards_payload = None
                if isinstance(body.get('cards'), list):
                    raw_cards_payload = body['cards']
                elif isinstance(body.get('card'), dict):
                    raw_cards_payload = [body['card']]

                added_word_ids: list[str] = []
                if raw_cards_payload is not None:
                    try:
                        unit_num = max(1, int(body.get('unit') or 1))
                    except (ValueError, TypeError):
                        unit_num = 1
                    existing_list = list(deck.get('words') or [])
                    existing_ids = {
                        str(w.get('id')) for w in existing_list if isinstance(w, dict) and w.get('id')
                    }
                    if isinstance(deck.get('sourceWordIds'), list):
                        existing_ids.update(str(x) for x in deck['sourceWordIds'])
                    next_seq = int(deck.get('nextSeq') or (len(existing_list) + 1))
                    try:
                        new_cards, next_seq = _sanitize_sense_cards_payload(
                            raw_cards_payload,
                            deck_id=deck_id,
                            start_seq=next_seq,
                            existing_ids=existing_ids,
                            default_unit=unit_num,
                        )
                    except ValueError as exc:
                        self.send_json(400, {'error': 'invalid_cards', 'message': str(exc)})
                        return

                    auto_enrich = bool(body.get('autoEnrich', True))
                    generate_audio = bool(body.get('generateAudio', True))
                    need_enrich_cnt = sum(1 for c in new_cards if c.get('pendingEnrichment'))
                    need_audio_cnt = len(new_cards) if generate_audio else 0
                    quota_need = max(need_enrich_cnt, need_audio_cnt) if auto_enrich else 0
                    if quota_need > 0 and not _reserve_daily_enrich_quota(auth_user, quota_need):
                        self.send_json(
                            429,
                            {'error': 'daily_quota_exceeded', 'message': '今日單字補齊額度已達上限 (500 字/日)'},
                        )
                        return

                    existing_list.extend(new_cards)
                    for i, w in enumerate(existing_list):
                        if isinstance(w, dict):
                            w['index'] = i + 1
                    added_count = len(new_cards)
                    added_word_ids = [str(c['id']) for c in new_cards]

                    deck['words'] = existing_list
                    deck['nextSeq'] = next_seq
                    is_ref_deck = deck.get('sourceDeckId') in REFERENCE_SOURCE_DECKS and isinstance(deck.get('sourceWordIds'), list)
                    if is_ref_deck:
                        deck['totalWords'] = len(deck['sourceWordIds']) + len(existing_list)
                        deck['totalUnits'] = max(1, (deck['totalWords'] + 199) // 200)
                    else:
                        units = {int(w.get('unit') or 1) for w in existing_list}
                        deck['totalWords'] = len(existing_list)
                        deck['totalUnits'] = max(1, max(units) if units else 1)
                    deck['pendingCount'] = sum(1 for w in existing_list if w.get('pendingEnrichment'))
                    deck['updatedAt'] = now_iso()
                    if auto_enrich and (need_enrich_cnt > 0 or generate_audio):
                        if spawn_enrichment(deck_id):
                            deck['enrichStatus'] = 'running'
                    write_json_atomic(deck_file, deck)
                elif deck.get('sourceDeckId') in REFERENCE_SOURCE_DECKS and isinstance(body.get('sourceWordIds'), list):
                    existing_ids = list(deck.get('sourceWordIds') or [])
                    seen_ids = set(existing_ids)
                    new_ids = []
                    for raw_wid in body['sourceWordIds'][:MAX_WORDS_PER_REQUEST]:
                        wid_s = str(raw_wid).strip()
                        if WORD_ID_RE.match(wid_s) and wid_s not in seen_ids:
                            seen_ids.add(wid_s)
                            existing_ids.append(wid_s)
                            new_ids.append(wid_s)
                    inline_words = deck.get('words') or []
                    deck['sourceWordIds'] = existing_ids
                    deck['totalWords'] = len(existing_ids) + len(inline_words)
                    deck['totalUnits'] = max(1, (deck['totalWords'] + 199) // 200)
                    deck['updatedAt'] = now_iso()
                    write_json_atomic(deck_file, deck)
                    added_count = len(new_ids)
                    added_word_ids = new_ids
                else:
                    try:
                        parsed_words = parse_word_inputs(body.get('words', ''))
                    except ValueError as exc:
                        self.send_json(400, {'error': 'invalid_words', 'message': str(exc)})
                        return
                    if not parsed_words:
                        self.send_json(400, {'error': 'empty_words', 'message': '請至少輸入一個英文單字'})
                        return
                    try:
                        unit_num = max(1, int(body.get('unit') or 1))
                    except (ValueError, TypeError):
                        self.send_json(400, {'error': 'invalid_unit', 'message': '無效的單元編號'})
                        return
                    auto_enrich = bool(body.get('autoEnrich', True))
                    allow_duplicates = bool(body.get('allowDuplicates', False))

                    added_count = 0
                    existing_list = deck.get('words') or []
                    existing_lower = {str(w.get('word', '')).strip().lower() for w in existing_list}
                    next_seq = int(deck.get('nextSeq') or (len(existing_list) + 1))

                    to_add: list[str] = []
                    for w_str in parsed_words:
                        if not allow_duplicates and w_str.lower() in existing_lower:
                            continue
                        existing_lower.add(w_str.lower())
                        to_add.append(w_str)

                    if auto_enrich and to_add:
                        if not _reserve_daily_enrich_quota(auth_user, len(to_add)):
                            self.send_json(
                                429,
                                {'error': 'daily_quota_exceeded', 'message': '今日單字補齊額度已達上限 (500 字/日)'},
                            )
                            return

                    for w_str in to_add:
                        wid = f'{deck_id}_w{next_seq:04d}'
                        next_seq += 1
                        added_count += 1
                        added_word_ids.append(wid)
                        existing_list.append(
                            {
                                'id': wid,
                                'index': len(existing_list) + 1,
                                'unit': unit_num,
                                'word': w_str,
                                'pos': '...',
                                'phonetic': '',
                                'meaningZh': '⏳ 待本機 agy 自動補齊...',
                                'meaningEn': 'Pending enrichment...',
                                'phrases': [],
                                'exampleEn': f'({w_str} — waiting for enrichment)',
                                'exampleZh': '（等待自動補齊釋義與例句）',
                                'audioId': None,
                                'pendingEnrichment': True,
                            }
                        )

                    units = {int(w.get('unit') or 1) for w in existing_list}
                    deck['words'] = existing_list
                    deck['nextSeq'] = next_seq
                    deck['totalWords'] = len(existing_list)
                    deck['totalUnits'] = max(1, max(units) if units else 1)
                    deck['pendingCount'] = sum(1 for w in existing_list if w.get('pendingEnrichment'))
                    deck['updatedAt'] = now_iso()
                    spawned = False
                    if auto_enrich and (added_count > 0 or deck['pendingCount'] > 0):
                        spawned = spawn_enrichment(deck_id)
                        if spawned:
                            deck['enrichStatus'] = 'running'
                    write_json_atomic(deck_file, deck)

            if raw_cards_payload is None and deck.get('sourceDeckId') == 'en_freq_20k':
                src_ids = deck.get('sourceWordIds') or []
                if src_ids:
                    enqueue_freq20k_priority_ids(src_ids)
                    if bool(body.get('autoEnrich', True)) and not is_any_enrich_running()['running']:
                        pending_prio = _pending_freq20k_priority_ids(limit=16)
                        if pending_prio and _reserve_daily_enrich_quota(auth_user, len(pending_prio)):
                            spawn_enrichment('en_freq_20k', word_ids=pending_prio)

            self.send_json(200, {'deck': deck, 'addedCount': added_count, 'addedWordIds': added_word_ids})
            return

        m_pause = re.match(r'^/SelfLearner/api/decks/([^/]+)/(pause|resume)$', path)
        if m_pause:
            deck_id = m_pause.group(1).strip().lower()
            action = m_pause.group(2)
            if not DECK_ID_RE.match(deck_id) or deck_id == 'gsat_level3' or deck_id.endswith(_RESERVED_DECK_SUFFIXES):
                self.drain_body()
                self.send_json(400, {'error': 'invalid_deck_id', 'message': '無效的牌組 ID'})
                return
            deck_file = DECKS_DIR / f'{deck_id}.json'
            if not deck_file.exists():
                self.drain_body()
                self.send_json(404, {'error': 'deck_not_found', 'message': '找不到指定的牌組'})
                return
            if int(self.headers.get('Content-Length') or '0') > 0:
                if self._read_json_or_error() is None:
                    return
            else:
                self.drain_body()

            if deck_id in REFERENCE_SOURCE_DECKS:
                if not is_admin:
                    self.send_json(403, {'error': 'forbidden', 'message': '僅管理員可調整核心字庫更新狀態'})
                    return
                lock_ctx = _freq20k_rmw_lock() if deck_id == 'en_freq_20k' else get_deck_lock(deck_id)
                with lock_ctx:
                    deck = json.loads(deck_file.read_text(encoding='utf-8'))
                    deck.setdefault('id', deck_id)
                    if action == 'pause':
                        deck['enrichPaused'] = True
                        deck['enrichStatus'] = 'paused'
                        deck['enrichError'] = '已手動暫停背景補齊'
                    else:
                        deck['enrichPaused'] = False
                        deck['enrichStatus'] = 'idle'
                        deck.pop('enrichError', None)
                    deck['updatedAt'] = now_iso()
                    write_json_atomic(deck_file, deck)
            else:
                with get_deck_lock(deck_id):
                    deck = json.loads(deck_file.read_text(encoding='utf-8'))
                    deck.setdefault('id', deck_id)
                    if not _can_manage_deck(deck, auth_user, is_admin):
                        self.send_json(403, {'error': 'forbidden', 'message': '無權限修改此牌組更新狀態'})
                        return
                    if action == 'pause':
                        deck['enrichPaused'] = True
                        deck['enrichStatus'] = 'paused'
                        deck['enrichError'] = '已手動暫停背景補齊'
                    else:
                        deck['enrichPaused'] = False
                        deck['enrichStatus'] = 'idle'
                        deck.pop('enrichError', None)
                    deck['updatedAt'] = now_iso()
                    write_json_atomic(deck_file, deck)
            self.send_json(200, {'status': deck['enrichStatus'], 'enrichPaused': bool(deck.get('enrichPaused')), 'deckId': deck_id})
            return

        m_enrich = re.match(r'^/SelfLearner/api/decks/([^/]+)/enrich$', path)
        if m_enrich:
            deck_id = m_enrich.group(1).strip().lower()
            if not DECK_ID_RE.match(deck_id) or deck_id == 'gsat_level3' or deck_id.endswith(_RESERVED_DECK_SUFFIXES):
                self.drain_body()
                self.send_json(400, {'error': 'invalid_deck_id', 'message': '內建字庫無須補齊或無效牌組 ID'})
                return
            deck_file = DECKS_DIR / f'{deck_id}.json'
            if not deck_file.exists():
                self.drain_body()
                self.send_json(404, {'error': 'deck_not_found', 'message': '找不到指定的牌組'})
                return
            self.drain_body()
            if deck_id in REFERENCE_SOURCE_DECKS:
                if not is_admin:
                    self.send_json(403, {'error': 'forbidden', 'message': '僅管理員可手動觸發核心字庫補齊'})
                    return
                if active_enrich_proc_count() >= MAX_CONCURRENT_ENRICH_PROCS:
                    self.send_json(429, {'error': 'too_many_concurrent_jobs', 'message': '同時執行的補齊任務已達上限 (2 個)'})
                    return
                if not _reserve_daily_enrich_quota(auth_user, 16):
                    self.send_json(429, {'error': 'daily_quota_exceeded', 'message': '今日單字補齊額度已達上限 (500 字/日)'})
                    return
                lock_ctx = _freq20k_rmw_lock() if deck_id == 'en_freq_20k' else get_deck_lock(deck_id)
                with lock_ctx:
                    ref_deck = json.loads(deck_file.read_text(encoding='utf-8'))
                    ref_deck['enrichPaused'] = False
                    ref_deck['updatedAt'] = now_iso()
                    write_json_atomic(deck_file, ref_deck)
                if deck_id == 'en_freq_20k':
                    pending_prio = _pending_freq20k_priority_ids(limit=16)
                    spawn_enrichment('en_freq_20k', word_ids=pending_prio or None, limit=None if pending_prio else 16)
                else:
                    spawn_enrichment(deck_id, limit=16)
                self.send_json(200, {'status': 'running', 'deckId': deck_id})
                return
            with get_deck_lock(deck_id):
                deck = json.loads(deck_file.read_text(encoding='utf-8'))
                deck.setdefault('id', deck_id)
                if not _can_manage_deck(deck, auth_user, is_admin):
                    self.send_json(403, {'error': 'forbidden', 'message': '無權限觸發此牌組補齊'})
                    return
                if active_enrich_proc_count() >= MAX_CONCURRENT_ENRICH_PROCS and not is_enrich_running(deck_id):
                    self.send_json(429, {'error': 'too_many_concurrent_jobs', 'message': '同時執行的補齊任務已達上限 (2 個)'})
                    return
                inline_needs_work = False
                if deck.get('sourceDeckId') in REFERENCE_SOURCE_DECKS:
                    src_ids = deck.get('sourceWordIds') or [] if deck.get('sourceDeckId') == 'en_freq_20k' else []
                    words_l = deck.get('words') or []
                    inline_quota = sum(
                        1
                        for w in words_l
                        if isinstance(w, dict)
                        and (w.get('pendingEnrichment') or not w.get('wordAudioUrl') or not w.get('exAudioUrl'))
                    )
                    inline_needs_work = inline_quota > 0
                    quota_need = min(16, len(src_ids)) + inline_quota
                    if not _reserve_daily_enrich_quota(auth_user, quota_need):
                        self.send_json(429, {'error': 'daily_quota_exceeded', 'message': '今日單字補齊額度已達上限 (500 字/日)'})
                        return
                    if inline_needs_work:
                        deck['enrichPaused'] = False
                        deck['enrichStatus'] = 'running'
                        deck.pop('enrichError', None)
                        deck['updatedAt'] = now_iso()
                        write_json_atomic(deck_file, deck)
                else:
                    src_ids = None
                    words_l = deck.get('words') or []
                    quota_need = sum(
                        1
                        for w in words_l
                        if isinstance(w, dict)
                        and (w.get('pendingEnrichment') or not w.get('wordAudioUrl') or not w.get('exAudioUrl'))
                    )
                    if not _reserve_daily_enrich_quota(auth_user, quota_need):
                        self.send_json(429, {'error': 'daily_quota_exceeded', 'message': '今日單字補齊額度已達上限 (500 字/日)'})
                        return
                    deck['enrichPaused'] = False
                    deck['enrichStatus'] = 'running'
                    deck.pop('enrichError', None)
                    deck['updatedAt'] = now_iso()
                    write_json_atomic(deck_file, deck)
            if src_ids is not None:
                if inline_needs_work:
                    spawn_enrichment(deck_id)
                enqueue_freq20k_priority_ids(src_ids)
                pending_prio = _pending_freq20k_priority_ids(limit=16)
                if pending_prio:
                    spawn_enrichment('en_freq_20k', word_ids=pending_prio)
            else:
                spawn_enrichment(deck_id)
            self.send_json(200, {'status': 'running', 'deckId': deck_id})
            return

        if path == '/SelfLearner/api/users':
            if not is_admin:
                self.drain_body()
                self.send_json(403, {'error': 'forbidden', 'message': '僅管理員可建立使用者帳號'}, close=self.close_connection)
                return
            if not is_local_or_lan_request(self):
                self.drain_body()
                self.send_json(
                    403,
                    {
                        'error': 'lan_only',
                        'message': '僅限伺服器本機或區網 (LAN) 可新增使用者',
                    },
                    close=self.close_connection,
                )
                return
            body = self._read_json_or_error()
            if body is None:
                return
            username = str(body.get('user', '')).strip().lower()
            if not USERNAME_RE.match(username) or username in manage_user.RESERVED_USERNAMES:
                self.send_json(
                    400,
                    {
                        'error': 'invalid_username',
                        'message': '使用者名稱僅限英數字、底線與連字號 (1~32 字元)，且不可使用系統保留名稱',
                    },
                )
                return

            USER_DIR.mkdir(parents=True, exist_ok=True)
            user_file = USER_DIR / f'{username}.json'
            with get_user_lock(username):
                if user_file.exists():
                    self.send_json(
                        409,
                        {'error': 'user_exists', 'message': f'使用者 {username} 已存在'},
                    )
                    return
                new_state = create_empty_state(username)
                write_json_atomic(user_file, new_state, compact=True, mode=0o600)
                ensure_redirect_page(username)
                raw_tok, _role = manage_user.issue_user_token(
                    username,
                    rotate=True,
                    tokens_path=_get_tokens_path(),
                    admin_users=_get_admin_users(),
                )
                _invalidate_tokens_cache()
            resp_payload = dict(new_state)
            resp_payload['token'] = raw_tok
            self.send_json(201, resp_payload, extra_headers={'Cache-Control': 'no-store'})
            return

        m_import_apkg = re.match(r'^/SelfLearner/api/user/([^/]+)/import-apkg$', path)
        if m_import_apkg:
            username = m_import_apkg.group(1).strip().lower()
            if not USERNAME_RE.match(username):
                self.drain_body()
                self.send_json(400, {'error': 'invalid_username', 'message': '無效的使用者名稱格式'}, close=True)
                return
            if not (is_admin or auth_user == username):
                self.drain_body()
                self.send_json(403, {'error': 'forbidden', 'message': '無權限匯入其他使用者的牌組'}, close=self.close_connection)
                return
            tmp_pkg: Path | None = None
            try:
                tmp_pkg, _bytes_received = self.stream_body_to_temp(max_bytes=MAX_APKG_UPLOAD_BYTES)
                qs = parse_qs(urlparse(self.path).query)
                custom_title = (qs.get('title') or [self.headers.get('X-Deck-Title', '')])[0]
                raw_policy = (qs.get('conflictPolicy') or [self.headers.get('X-Conflict-Policy', 'prefer_newer')])[0]
                raw_progress_only = (qs.get('progressOnly') or [self.headers.get('X-Progress-Only', '')])[0]
                progress_only = str(raw_progress_only or '').strip().lower() in ('1', 'true', 'yes', 'on')
                result = import_apkg_progress_for_user_file(
                    username,
                    tmp_pkg,
                    custom_title=_sanitize_text_field(custom_title, 120),
                    conflict_policy=normalize_apkg_conflict_policy(raw_policy),
                    progress_only=progress_only,
                )
            except PayloadTooLargeError:
                self.drain_body()
                self.send_json(
                    413,
                    {'error': 'payload_too_large', 'message': '檔案大小超過 250 MB 上限'},
                    close=True,
                )
                return
            except FileNotFoundError:
                self.send_json(404, {'error': 'user_not_found', 'message': '找不到使用者'})
                return
            except ValueError as exc:
                print(f'[import-apkg] invalid apkg: {exc}', file=sys.stderr, flush=True)
                self.send_json(
                    400,
                    {'error': 'invalid_apkg', 'message': '無效的 APKG 檔案或解壓縮大小超過上限'},
                    close=self.close_connection,
                )
                return
            except Exception as exc:
                print(f'[import-apkg] failed: {exc}', file=sys.stderr, flush=True)
                self.send_json(500, {'error': 'import_failed', 'message': '匯入失敗'})
                return
            finally:
                if tmp_pkg is not None:
                    tmp_pkg.unlink(missing_ok=True)
            self.send_json(200, result)
            return

        m_reset = re.match(r'^/SelfLearner/api/user/([^/]+)/reset-progress$', path)
        if m_reset:
            username = m_reset.group(1).strip().lower()
            if not USERNAME_RE.match(username):
                self.drain_body()
                self.send_json(400, {'error': 'invalid_username', 'message': '無效的使用者名稱格式'})
                return
            if not (is_admin or auth_user == username):
                self.drain_body()
                self.send_json(403, {'error': 'forbidden', 'message': '無權限重置其他使用者的學習進度'})
                return
            user_file = USER_DIR / f'{username}.json'
            if not user_file.exists():
                self.drain_body()
                self.send_json(404, {'error': 'user_not_found', 'message': '找不到使用者'})
                return
            body = self._read_json_or_error(max_bytes=4096)
            if body is None:
                return
            if body.get('confirm') is not True:
                self.send_json(400, {'error': 'confirmation_required', 'message': '請確認要清空學習進度'})
                return
            with get_user_lock(username):
                try:
                    existing = json.loads(user_file.read_text(encoding='utf-8'))
                except Exception:
                    existing = {}
                preserved_hidden = [
                    str(x).strip().lower()
                    for x in (existing.get('hiddenDecks') or [])
                    if DECK_ID_RE.match(str(x).strip().lower())
                ]
                fresh = create_empty_state(username)
                fresh['createdAt'] = existing.get('createdAt') or fresh['createdAt']
                fresh['hiddenDecks'] = preserved_hidden
                fresh['dailyHistory'] = {}
                write_json_atomic(user_file, fresh, compact=True, mode=0o600)
            self.send_json(
                200,
                {
                    'ok': True,
                    'user': username,
                    'resetAt': fresh['updatedAt'],
                    'userState': fresh,
                },
            )
            return

        m_hidden = re.match(r'^/SelfLearner/api/user/([^/]+)/hidden-decks$', path)
        if m_hidden:
            username = m_hidden.group(1).strip().lower()
            if not USERNAME_RE.match(username):
                self.drain_body()
                self.send_json(400, {'error': 'invalid_username', 'message': '無效的使用者名稱格式'})
                return
            if not (is_admin or auth_user == username):
                self.drain_body()
                self.send_json(403, {'error': 'forbidden', 'message': '無權限修改其他使用者的隱藏牌組設定'})
                return
            user_file = USER_DIR / f'{username}.json'
            if not user_file.exists():
                self.drain_body()
                self.send_json(404, {'error': 'user_not_found', 'message': '找不到使用者'})
                return
            body = self._read_json_or_error()
            if body is None:
                return
            target_deck = str(body.get('deckId') or '').strip().lower()
            hide_flag = bool(body.get('hidden', True))
            if not DECK_ID_RE.match(target_deck):
                self.send_json(400, {'error': 'invalid_deck_id', 'message': '無效的牌組 ID'})
                return
            with get_user_lock(username):
                try:
                    existing = json.loads(user_file.read_text(encoding='utf-8'))
                except Exception:
                    existing = create_empty_state(username)
                cur_hidden = [
                    str(x).strip().lower()
                    for x in (existing.get('hiddenDecks') or [])
                    if DECK_ID_RE.match(str(x).strip().lower())
                ]
                if hide_flag and target_deck not in cur_hidden:
                    cur_hidden.append(target_deck)
                elif not hide_flag:
                    cur_hidden = [d for d in cur_hidden if d != target_deck]
                existing['hiddenDecks'] = cur_hidden
                existing['updatedAt'] = now_iso()
                write_json_atomic(user_file, existing, compact=True, mode=0o600)
            self.send_json(200, existing)
            return

        self._handle_user_save(auth_user, is_admin)

    def _handle_user_save(self, auth_user: str, is_admin: bool) -> None:
        path = self._normalized_api_path()
        if not path.startswith('/SelfLearner/api/user/'):
            self.drain_body()
            self.send_json(404, {'error': 'not_found', 'message': 'API endpoint not found'}, close=self.close_connection)
            return

        username = path[len('/SelfLearner/api/user/') :].strip().lower()
        if not USERNAME_RE.match(username):
            self.drain_body()
            self.send_json(
                400,
                {'error': 'invalid_username', 'message': '無效的使用者名稱格式'},
                close=self.close_connection,
            )
            return

        if not (is_admin or auth_user == username):
            self.drain_body()
            self.send_json(
                403,
                {'error': 'forbidden', 'message': '無權限修改其他使用者的學習進度'},
                close=self.close_connection,
            )
            return

        user_file = USER_DIR / f'{username}.json'
        if not user_file.exists():
            self.drain_body()
            self.send_json(
                403,
                {
                    'error': 'user_creation_forbidden',
                    'message': '不允許直接新增使用者，僅限於伺服器本機新增',
                },
                close=self.close_connection,
            )
            return

        payload = self._read_json_or_error()
        if payload is None:
            return

        is_delta = bool(payload.get('delta'))
        qs = parse_qs(urlparse(self.path).query)
        compact_reply = is_delta or (qs.get('compactReply') == ['1'])

        with get_user_lock(username):
            try:
                existing = json.loads(user_file.read_text(encoding='utf-8'))
            except Exception:
                existing = create_empty_state(username)

            if is_delta:
                cards = dict(existing.get('cards') or {})
                patch_cards = payload.get('cards')
                if patch_cards is not None:
                    if not isinstance(patch_cards, dict):
                        self.send_json(400, {'error': 'invalid_payload', 'message': 'cards 格式錯誤'})
                        return
                    for cid_k, cval in patch_cards.items():
                        cid_s = str(cid_k).strip()
                        if not cid_s:
                            continue
                        if cval is None:
                            cards.pop(cid_s, None)
                        elif isinstance(cval, dict):
                            cards[cid_s] = cval
                deleted_ids = payload.get('deletedCardIds')
                if isinstance(deleted_ids, list):
                    for dcid in deleted_ids:
                        cards.pop(str(dcid).strip(), None)
            else:
                cards = payload.get('cards', existing.get('cards', {}))

            starred = payload.get('starred', existing.get('starred', []))
            stats = payload.get('stats', existing.get('stats', {}))
            if not isinstance(cards, dict) or not isinstance(starred, list) or not isinstance(stats, dict):
                self.send_json(
                    400,
                    {'error': 'invalid_payload', 'message': 'cards/starred/stats 格式錯誤'},
                )
                return

            daily_history = payload.get('dailyHistory') if isinstance(payload.get('dailyHistory'), dict) else existing.get('dailyHistory', {})
            raw_hidden = payload.get('hiddenDecks') if isinstance(payload.get('hiddenDecks'), list) else existing.get('hiddenDecks', [])
            clean_hidden: list[str] = []
            seen_hidden = set()
            for item in raw_hidden:
                did = str(item).strip().lower()
                if DECK_ID_RE.match(did) and did not in seen_hidden:
                    seen_hidden.add(did)
                    clean_hidden.append(did)

            try:
                total_reviews = int(stats.get('totalReviews', 0))
                quiz_correct = int(stats.get('quizCorrect', 0))
                quiz_total = int(stats.get('quizTotal', 0))
            except (ValueError, TypeError):
                self.send_json(400, {'error': 'invalid_stats', 'message': 'stats 數值格式錯誤'})
                return

            updated_state = {
                'user': username,
                'createdAt': existing.get('createdAt') or now_iso(),
                'updatedAt': now_iso(),
                'cards': cards,
                'starred': starred,
                'hiddenDecks': clean_hidden,
                'stats': {
                    'totalReviews': total_reviews,
                    'quizCorrect': quiz_correct,
                    'quizTotal': quiz_total,
                    'lastStudyDate': stats.get('lastStudyDate'),
                },
                'dailyHistory': daily_history,
            }
            write_json_atomic(user_file, updated_state, compact=True, mode=0o600)

        if compact_reply:
            self.send_json(
                200,
                {
                    'user': username,
                    'updatedAt': updated_state['updatedAt'],
                    'cardsCount': len(updated_state['cards']),
                },
                compact=True,
            )
        else:
            self.send_json(200, updated_state, compact=True)


class BoundedThreadingHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    block_on_close = False
    request_queue_size = 128

    def __init__(
        self,
        server_address,
        RequestHandlerClass,
        bind_and_activate: bool = True,
        max_connections: int | None = None,
    ) -> None:
        if max_connections is None:
            try:
                max_connections = int(os.environ.get('SELFLEARNER_MAX_CONNECTIONS', '128'))
            except ValueError:
                max_connections = 128
        self._conn_sem = threading.Semaphore(max(1, max_connections))
        super().__init__(server_address, RequestHandlerClass, bind_and_activate=bind_and_activate)

    def process_request(self, request, client_address) -> None:
        if not self._conn_sem.acquire(blocking=False):
            try:
                request.settimeout(2.0)
                request.sendall(
                    b'HTTP/1.1 503 Service Unavailable\r\n'
                    b'Connection: close\r\n'
                    b'Content-Length: 0\r\n\r\n'
                )
            except OSError:
                pass
            finally:
                self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._conn_sem.release()
            self.shutdown_request(request)
            raise

    def process_request_thread(self, request, client_address) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._conn_sem.release()


def main() -> None:
    USER_DIR.mkdir(parents=True, exist_ok=True)
    DECKS_DIR.mkdir(parents=True, exist_ok=True)
    threading.Thread(target=quota_watchdog_loop, daemon=True, name='quota-watchdog').start()
    server = BoundedThreadingHTTPServer((HOST, PORT), SelfLearnerSyncHandler)
    print(
        f'SelfLearner Sync Server listening on {HOST}:{PORT} '
        f'(USER_DIR={USER_DIR}, DECKS_DIR={DECKS_DIR}, watchdog={WATCHDOG_INTERVAL_SEC}s)',
        flush=True,
    )
    server.serve_forever()


if __name__ == '__main__':
    main()
