#!/usr/bin/env python3
"""Server-side user management CLI for SelfLearner."""
from __future__ import annotations

import argparse
import base64
import fcntl
import getpass
import hashlib
import hmac
import html
import json
import os
import re
import secrets
import sys
import tempfile
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

DATA_DIR = Path(os.environ.get('SELFLEARNER_DATA_DIR', str(Path(__file__).resolve().parent))).resolve()
USER_DIR = DATA_DIR / 'user'
USERNAME_RE = re.compile(r'^[a-z0-9_-]{1,32}$')
RESERVED_USERNAMES = frozenset({
    'user', 'users', 'decks', 'audio', 'config', 'tests',
    'api', 'selflearner', 'healthz', 'static',
})
DEFAULT_USERS = ['admin']

PBKDF2_ITERATIONS = 600_000
MIN_PASSWORD_LEN = 6
MAX_PASSWORD_LEN = 128
MAX_SESSION_TOKENS = 10

_DEFAULT_TOKENS_PATH = (
    (DATA_DIR / 'config' / 'tokens.json')
    if os.environ.get('SELFLEARNER_DATA_DIR')
    else (Path.home() / '.config/selflearner/tokens.json')
)
_INITIAL_TOKENS_PATH = Path(
    os.environ.get('SELFLEARNER_TOKENS_PATH', str(_DEFAULT_TOKENS_PATH))
)
TOKENS_PATH = _INITIAL_TOKENS_PATH
_TOKEN_STORE_THREAD_LOCK = threading.Lock()


def get_tokens_path() -> Path:
    if TOKENS_PATH != _INITIAL_TOKENS_PATH:
        return TOKENS_PATH
    env_val = os.environ.get('SELFLEARNER_TOKENS_PATH', '').strip()
    if env_val:
        return Path(env_val)
    return TOKENS_PATH


def parse_admin_users(raw: str | None = None) -> set[str]:
    val = raw if raw is not None else os.environ.get('SELFLEARNER_ADMIN_USERS', 'admin')
    parsed = {
        clean
        for u in val.split(',')
        if (clean := u.strip().lower())
        and USERNAME_RE.match(clean)
        and clean not in RESERVED_USERNAMES
    }
    return parsed or {'admin'}


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds')


def validate_username(name: str) -> str:
    clean = name.strip().lower()
    if not USERNAME_RE.match(clean):
        raise ValueError(
            f"Invalid username '{name}'. Must match ^[a-z0-9_-]{{1,32}}$."
        )
    if clean in RESERVED_USERNAMES:
        raise ValueError(f"Reserved username '{clean}' is not allowed.")
    return clean


def create_empty_state(username: str) -> dict:
    ts = now_iso()
    return {
        'user': username,
        'createdAt': ts,
        'updatedAt': ts,
        'cards': {},
        'starred': [],
        'stats': {
            'totalReviews': 0,
            'quizCorrect': 0,
            'quizTotal': 0,
            'lastStudyDate': None,
        },
    }


def write_json_atomic(path: Path, data: dict, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f'.tmp_{path.stem}_', suffix='.json', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
        os.chmod(tmp_name, mode)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


@contextmanager
def _tokens_store_lock(tokens_path: Path):
    tokens_path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(tokens_path.parent, 0o700)
    lock_path = tokens_path.parent / f'.{tokens_path.name}.lock'
    with _TOKEN_STORE_THREAD_LOCK:
        fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
        try:
            os.chmod(lock_path, 0o600)
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)


def _load_tokens_store_unlocked(tokens_path: Path) -> dict:
    if not tokens_path.exists():
        return {'users': {}}
    try:
        data = json.loads(tokens_path.read_text(encoding='utf-8'))
        if isinstance(data, dict) and isinstance(data.get('users'), dict):
            return data
    except Exception:
        pass
    return {'users': {}}


def validate_password(password: str) -> str:
    if not isinstance(password, str):
        raise ValueError('Password must be a string.')
    if len(password) < MIN_PASSWORD_LEN:
        raise ValueError(f'Password must be at least {MIN_PASSWORD_LEN} characters long.')
    if len(password) > MAX_PASSWORD_LEN:
        raise ValueError(f'Password must be at most {MAX_PASSWORD_LEN} characters long.')
    if any(ch in password for ch in ('\x00', '\r', '\n')):
        raise ValueError('Password must not contain control characters.')
    return password


def hash_password(password: str, *, iterations: int = PBKDF2_ITERATIONS) -> str:
    """Hash a user password using PBKDF2-HMAC-SHA256 with a 16-byte random salt."""
    clean_pw = validate_password(password)
    iters = max(10_000, min(2_000_000, int(iterations)))
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac('sha256', clean_pw.encode('utf-8'), salt, iters)
    salt_b64 = base64.urlsafe_b64encode(salt).decode('ascii').rstrip('=')
    dk_b64 = base64.urlsafe_b64encode(dk).decode('ascii').rstrip('=')
    return f'pbkdf2_sha256${iters}${salt_b64}${dk_b64}'


def _b64url_decode(val: str) -> bytes:
    pad = '=' * (-len(val) % 4)
    return base64.urlsafe_b64decode(val + pad)


def verify_password(password: str, encoded_hash: str) -> bool:
    """Verify a password against a stored pbkdf2_sha256$... hash in constant time."""
    if not isinstance(password, str) or not isinstance(encoded_hash, str):
        return False
    if not password or len(password) > MAX_PASSWORD_LEN:
        return False
    parts = encoded_hash.strip().split('$')
    if len(parts) != 4 or parts[0] != 'pbkdf2_sha256':
        return False
    try:
        iters = int(parts[1])
        if iters < 10_000 or iters > 2_000_000:
            return False
        salt = _b64url_decode(parts[2])
        expected_dk = _b64url_decode(parts[3])
    except Exception:
        return False
    if len(salt) < 8 or len(expected_dk) < 16:
        return False
    computed_dk = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, iters, dklen=len(expected_dk))
    return hmac.compare_digest(computed_dk, expected_dk)


def _dummy_password_work() -> None:
    hashlib.pbkdf2_hmac('sha256', b'dummy-password', secrets.token_bytes(16), PBKDF2_ITERATIONS)


def issue_user_token(
    username: str,
    *,
    rotate: bool = False,
    tokens_path: Path | None = None,
    admin_users: set[str] | None = None,
) -> tuple[str, str]:
    """Generate a random sync token for username, saving ONLY its SHA-256 hash to tokens.json (0o600)."""
    username = validate_username(username)
    target_path = tokens_path or get_tokens_path()
    admins = admin_users if admin_users is not None else parse_admin_users()
    role = 'admin' if username in admins else 'user'

    with _tokens_store_lock(target_path):
        store = _load_tokens_store_unlocked(target_path)
        users_map = store.setdefault('users', {})
        existing = users_map.get(username)
        if not rotate and isinstance(existing, dict) and str(existing.get('sha256') or '').strip():
            raise FileExistsError(f"Token already exists for '{username}'. Pass --rotate to replace it.")
        raw_token = secrets.token_urlsafe(32)
        digest = hashlib.sha256(raw_token.encode('utf-8')).hexdigest()
        new_entry: dict[str, object] = {
            'sha256': digest,
            'role': role,
            'updatedAt': now_iso(),
        }
        if isinstance(existing, dict):
            if existing.get('passwordHash'):
                new_entry['passwordHash'] = existing['passwordHash']
            if existing.get('passwordUpdatedAt'):
                new_entry['passwordUpdatedAt'] = existing['passwordUpdatedAt']
        users_map[username] = new_entry
        write_json_atomic(target_path, store, mode=0o600)
        return raw_token, role


def user_has_password(username: str, *, tokens_path: Path | None = None) -> bool:
    try:
        uname = validate_username(username)
    except ValueError:
        return False
    target_path = tokens_path or get_tokens_path()
    store = _load_tokens_store_unlocked(target_path)
    entry = (store.get('users') or {}).get(uname)
    return bool(isinstance(entry, dict) and str(entry.get('passwordHash') or '').strip())


def set_user_password(
    username: str,
    password: str,
    *,
    tokens_path: Path | None = None,
    admin_users: set[str] | None = None,
    revoke_sessions: bool = True,
    issue_session_token: bool = False,
) -> tuple[str, str | None]:
    """Set or replace a user's PBKDF2-HMAC-SHA256 password hash in tokens.json (0o600)."""
    uname = validate_username(username)
    pw_hash = hash_password(password)
    target_path = tokens_path or get_tokens_path()
    admins = admin_users if admin_users is not None else parse_admin_users()
    role = 'admin' if uname in admins else 'user'
    ts = now_iso()

    with _tokens_store_lock(target_path):
        store = _load_tokens_store_unlocked(target_path)
        users_map = store.setdefault('users', {})
        existing = users_map.get(uname)
        entry: dict[str, object] = dict(existing) if isinstance(existing, dict) else {}
        if not str(entry.get('sha256') or '').strip():
            # Ensure a primary token hash always exists so user entry remains valid
            bootstrap_tok = secrets.token_urlsafe(32)
            entry['sha256'] = hashlib.sha256(bootstrap_tok.encode('utf-8')).hexdigest()
        entry['role'] = role
        entry['passwordHash'] = pw_hash
        entry['passwordUpdatedAt'] = ts
        entry['updatedAt'] = ts
        if revoke_sessions:
            entry['sessionTokens'] = []
        issued_raw: str | None = None
        if issue_session_token:
            issued_raw = secrets.token_urlsafe(32)
            sess_digest = hashlib.sha256(issued_raw.encode('utf-8')).hexdigest()
            sessions = list(entry.get('sessionTokens') or []) if isinstance(entry.get('sessionTokens'), list) else []
            sessions.append({'sha256': sess_digest, 'createdAt': ts})
            entry['sessionTokens'] = sessions[-MAX_SESSION_TOKENS:]
        users_map[uname] = entry
        write_json_atomic(target_path, store, mode=0o600)
        return role, issued_raw


def verify_user_password(
    username: str,
    password: str,
    *,
    tokens_path: Path | None = None,
) -> bool:
    """Verify username + password against tokens.json with timing-resistant dummy work on miss."""
    try:
        uname = validate_username(username)
    except ValueError:
        _dummy_password_work()
        return False
    if not isinstance(password, str) or not password or len(password) > MAX_PASSWORD_LEN:
        _dummy_password_work()
        return False
    target_path = tokens_path or get_tokens_path()
    store = _load_tokens_store_unlocked(target_path)
    entry = (store.get('users') or {}).get(uname)
    pw_hash = str(entry.get('passwordHash') or '').strip() if isinstance(entry, dict) else ''
    if not pw_hash:
        _dummy_password_work()
        return False
    return verify_password(password, pw_hash)


def verify_user_password_and_issue_token(
    username: str,
    password: str,
    *,
    tokens_path: Path | None = None,
    admin_users: set[str] | None = None,
) -> tuple[str, str, bool] | None:
    """Verify username + password and issue a fresh multi-device session token hash in tokens.json."""
    try:
        uname = validate_username(username)
    except ValueError:
        _dummy_password_work()
        return None
    if not isinstance(password, str) or not password or len(password) > MAX_PASSWORD_LEN:
        _dummy_password_work()
        return None

    target_path = tokens_path or get_tokens_path()
    admins = admin_users if admin_users is not None else parse_admin_users()

    # Perform CPU-bound PBKDF2 outside the store lock to avoid blocking concurrent requests.
    store_snapshot = _load_tokens_store_unlocked(target_path)
    snap_entry = (store_snapshot.get('users') or {}).get(uname)
    snap_hash = str(snap_entry.get('passwordHash') or '').strip() if isinstance(snap_entry, dict) else ''
    if not snap_hash:
        _dummy_password_work()
        return None
    if not verify_password(password, snap_hash):
        return None

    with _tokens_store_lock(target_path):
        store = _load_tokens_store_unlocked(target_path)
        users_map = store.setdefault('users', {})
        entry = users_map.get(uname)
        if not isinstance(entry, dict):
            return None
        current_hash = str(entry.get('passwordHash') or '').strip()
        if not current_hash:
            return None
        if current_hash != snap_hash and not verify_password(password, current_hash):
            return None
        role = 'admin' if (uname in admins or str(entry.get('role') or '').strip().lower() == 'admin') else 'user'
        is_admin = role == 'admin'
        raw_token = secrets.token_urlsafe(32)
        digest = hashlib.sha256(raw_token.encode('utf-8')).hexdigest()
        sessions = list(entry.get('sessionTokens') or []) if isinstance(entry.get('sessionTokens'), list) else []
        sessions.append({'sha256': digest, 'createdAt': now_iso()})
        entry['sessionTokens'] = sessions[-MAX_SESSION_TOKENS:]
        entry['role'] = role
        entry['updatedAt'] = now_iso()
        users_map[uname] = entry
        write_json_atomic(target_path, store, mode=0o600)
        return raw_token, role, is_admin


def revoke_session_token(
    raw_token: str,
    *,
    tokens_path: Path | None = None,
) -> bool:
    """Revoke a password-issued session token by SHA-256 digest (leaves primary CLI token intact)."""
    if not raw_token or not isinstance(raw_token, str):
        return False
    target_path = tokens_path or get_tokens_path()
    if not target_path.exists():
        return False
    target_hex = hashlib.sha256(raw_token.encode('utf-8')).hexdigest()
    with _tokens_store_lock(target_path):
        store = _load_tokens_store_unlocked(target_path)
        users_map = store.get('users')
        if not isinstance(users_map, dict):
            return False
        changed = False
        for entry in users_map.values():
            if not isinstance(entry, dict):
                continue
            sessions = entry.get('sessionTokens')
            if not isinstance(sessions, list) or not sessions:
                continue
            kept = [
                item
                for item in sessions
                if not (
                    isinstance(item, dict)
                    and hmac.compare_digest(str(item.get('sha256') or '').strip().lower(), target_hex)
                )
            ]
            if len(kept) != len(sessions):
                entry['sessionTokens'] = kept
                entry['updatedAt'] = now_iso()
                changed = True
        if changed:
            write_json_atomic(target_path, store, mode=0o600)
        return changed


def init_missing_tokens(
    out_path: Path,
    *,
    user_dir: Path | None = None,
    tokens_path: Path | None = None,
    admin_users: set[str] | None = None,
) -> tuple[int, int]:
    """Issue tokens for all existing users lacking a token hash and write username: token lines to out_path (0o600)."""
    udir = user_dir or USER_DIR
    udir.mkdir(parents=True, exist_ok=True)
    target_path = tokens_path or get_tokens_path()
    admins = admin_users if admin_users is not None else parse_admin_users()
    usernames = sorted(p.stem for p in udir.glob('*.json') if USERNAME_RE.match(p.stem))

    issued_lines: list[str] = []
    skipped = 0
    with _tokens_store_lock(target_path):
        store = _load_tokens_store_unlocked(target_path)
        users_map = store.setdefault('users', {})
        changed = False
        for uname in usernames:
            existing = users_map.get(uname)
            if isinstance(existing, dict) and str(existing.get('sha256') or '').strip():
                skipped += 1
                continue
            raw_token = secrets.token_urlsafe(32)
            digest = hashlib.sha256(raw_token.encode('utf-8')).hexdigest()
            role = 'admin' if uname in admins else 'user'
            users_map[uname] = {
                'sha256': digest,
                'role': role,
                'updatedAt': now_iso(),
            }
            issued_lines.append(f'{uname}: {raw_token}')
            changed = True
        if changed or not target_path.exists():
            write_json_atomic(target_path, store, mode=0o600)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix='.tmp_tokens_out_', suffix='.txt', dir=str(out_path.parent))
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            if issued_lines:
                f.write('\n'.join(issued_lines) + '\n')
        os.chmod(tmp_name, 0o600)
        os.replace(tmp_name, out_path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)

    return len(issued_lines), skipped


def ensure_redirect_page(username: str) -> Path:
    username = validate_username(username)
    safe_u = html.escape(username, quote=True)
    redirect_dir = DATA_DIR / username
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
    return redirect_file


def add_user(username: str, exist_ok: bool = False) -> dict:
    username = validate_username(username)
    USER_DIR.mkdir(parents=True, exist_ok=True)
    user_file = USER_DIR / f'{username}.json'
    if user_file.exists():
        if not exist_ok:
            raise FileExistsError(f"User '{username}' already exists at {user_file}")
        data = json.loads(user_file.read_text(encoding='utf-8'))
    else:
        data = create_empty_state(username)
        write_json_atomic(user_file, data, mode=0o600)
    ensure_redirect_page(username)
    return data


def cmd_init(_args: argparse.Namespace) -> int:
    USER_DIR.mkdir(parents=True, exist_ok=True)
    for u in DEFAULT_USERS:
        user_file = USER_DIR / f'{u}.json'
        existed = user_file.exists()
        add_user(u, exist_ok=True)
        status = 'exists' if existed else 'created'
        print(f'[init] {u}: {user_file} ({status})')
    return 0


def cmd_list(_args: argparse.Namespace) -> int:
    USER_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(USER_DIR.glob('*.json'))
    if not files:
        print('No users found.')
        return 0
    for f in files:
        try:
            data = json.loads(f.read_text(encoding='utf-8'))
            studied = len(data.get('cards', {}))
            reviews = data.get('stats', {}).get('totalReviews', 0)
            updated = data.get('updatedAt', '-')
            print(f"{f.stem:16s} studied={studied:<4d} reviews={reviews:<5d} updated={updated}")
        except Exception as exc:
            print(f"{f.stem:16s} ERROR: {exc}")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    try:
        username = validate_username(args.username)
        add_user(username, exist_ok=False)
        print(f"[add] Created user '{username}' -> {USER_DIR / (username + '.json')}")
        print(f"[add] Redirect page -> {DATA_DIR / username / 'index.html'}")
        return 0
    except Exception as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


def cmd_reset(args: argparse.Namespace) -> int:
    try:
        username = validate_username(args.username)
        user_file = USER_DIR / f'{username}.json'
        if not user_file.exists():
            print(f"Error: User '{username}' does not exist.", file=sys.stderr)
            return 1
        data = create_empty_state(username)
        write_json_atomic(user_file, data, mode=0o600)
        print(f"[reset] Reset progress for '{username}' -> {user_file}")
        return 0
    except Exception as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


def cmd_token(args: argparse.Namespace) -> int:
    try:
        username = validate_username(args.username)
        user_file = USER_DIR / f'{username}.json'
        if not user_file.exists():
            print(f"Error: User '{username}' does not exist.", file=sys.stderr)
            return 1
        raw_token, role = issue_user_token(username, rotate=bool(args.rotate))
        print(
            f"[token] Saved SHA-256 hash for '{username}' (role={role}) -> {get_tokens_path()}",
            file=sys.stderr,
        )
        print(raw_token)
        return 0
    except Exception as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


def cmd_set_password(args: argparse.Namespace) -> int:
    try:
        username = validate_username(args.username)
        user_file = USER_DIR / f'{username}.json'
        if not user_file.exists():
            print(f"Error: User '{username}' does not exist.", file=sys.stderr)
            return 1
        if args.password_stdin:
            pw = sys.stdin.readline().rstrip('\r\n')
        else:
            pw = getpass.getpass(f"New password for '{username}' (min {MIN_PASSWORD_LEN} chars): ")
            pw2 = getpass.getpass('Confirm password: ')
            if pw != pw2:
                print('Error: Passwords do not match.', file=sys.stderr)
                return 1
        role, _ = set_user_password(username, pw, revoke_sessions=not bool(args.keep_sessions))
        print(
            f"[set-password] Updated PBKDF2-SHA256 password hash for '{username}' (role={role}) -> {get_tokens_path()}"
        )
        return 0
    except Exception as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


def cmd_init_tokens(args: argparse.Namespace) -> int:
    try:
        out_path = Path(args.out).expanduser().resolve()
        issued, skipped = init_missing_tokens(out_path)
        print(
            f'[init-tokens] issued={issued} skipped_existing={skipped} out={out_path} store={get_tokens_path()}'
        )
        return 0
    except Exception as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


def main() -> int:
    parser = argparse.ArgumentParser(description='Manage SelfLearner sync server users and credentials.')
    sub = parser.add_subparsers(dest='command', required=True)

    p_init = sub.add_parser('init', help='Ensure default admin user exists.')
    p_init.set_defaults(func=cmd_init)

    p_list = sub.add_parser('list', help='List all users and study counts.')
    p_list.set_defaults(func=cmd_list)

    p_add = sub.add_parser('add', help='Add a new user (server-side only).')
    p_add.add_argument('username', help='Username matching ^[a-z0-9_-]{1,32}$')
    p_add.set_defaults(func=cmd_add)

    p_reset = sub.add_parser('reset', help='Reset an existing user progress.')
    p_reset.add_argument('username', help='Existing username to reset')
    p_reset.set_defaults(func=cmd_reset)

    p_token = sub.add_parser('token', help='Issue (or rotate) a bearer sync token for a user.')
    p_token.add_argument('username', help='Existing username matching ^[a-z0-9_-]{1,32}$')
    p_token.add_argument('--rotate', action='store_true', help='Replace existing token hash')
    p_token.set_defaults(func=cmd_token)

    p_set_pw = sub.add_parser('set-password', help='Set or update login password (PBKDF2-SHA256) for a user.')
    p_set_pw.add_argument('username', help='Existing username matching ^[a-z0-9_-]{1,32}$')
    p_set_pw.add_argument(
        '--password-stdin',
        action='store_true',
        help='Read password from stdin (single line) instead of interactive prompt',
    )
    p_set_pw.add_argument(
        '--keep-sessions',
        action='store_true',
        help='Keep existing password-issued session tokens active',
    )
    p_set_pw.set_defaults(func=cmd_set_password)

    p_init_tokens = sub.add_parser('init-tokens', help='Generate tokens for users missing a hash.')
    p_init_tokens.add_argument('--out', required=True, help='Output file path (chmod 0600) for username: token lines')
    p_init_tokens.set_defaults(func=cmd_init_tokens)

    args = parser.parse_args()
    return args.func(args)


if __name__ == '__main__':
    raise SystemExit(main())
