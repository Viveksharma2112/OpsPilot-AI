import base64
import hashlib
import hmac
import json
import secrets
import sqlite3
import time
from datetime import UTC, datetime
from pathlib import Path


class AuthError(Exception):
    pass


def _b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode()


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


class AuthService:
    def __init__(self, path: Path, secret: str, setup_token: str | None = None):
        if not secret or len(secret) < 32:
            raise RuntimeError("OPSPILOT_AUTH_SECRET must contain at least 32 characters")
        self.path = path
        self.secret = secret.encode()
        self.setup_token = setup_token
        self._init()

    def _connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    def _init(self):
        with self._connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS auth_users (
                id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, email TEXT UNIQUE, full_name TEXT NOT NULL DEFAULT '', password_hash TEXT NOT NULL,
                role TEXT NOT NULL, created_at TEXT NOT NULL, disabled INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS refresh_tokens (
                token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL, expires_at INTEGER NOT NULL,
                revoked_at INTEGER, replaced_by TEXT
            );
            CREATE TABLE IF NOT EXISTS auth_audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, action TEXT NOT NULL,
                target TEXT, metadata TEXT NOT NULL, occurred_at TEXT NOT NULL
            );
            """)
            columns = {row[1] for row in db.execute("PRAGMA table_info(auth_users)")}
            if "email" not in columns:
                db.execute("ALTER TABLE auth_users ADD COLUMN email TEXT")
            if "full_name" not in columns:
                db.execute("ALTER TABLE auth_users ADD COLUMN full_name TEXT NOT NULL DEFAULT ''")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_auth_users_email ON auth_users(email) WHERE email IS NOT NULL")

    @staticmethod
    def _password(password: str, salt: bytes | None = None) -> str:
        salt = salt or secrets.token_bytes(16)
        digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
        return f"scrypt${_b64(salt)}${_b64(digest)}"

    @classmethod
    def _verify_password(cls, password: str, encoded: str) -> bool:
        try:
            _, salt, expected = encoded.split("$")
            actual = cls._password(password, _unb64(salt)).split("$")[-1]
            return hmac.compare_digest(actual, expected)
        except (ValueError, TypeError):
            return False

    def _jwt(self, claims: dict, ttl: int) -> str:
        header = _b64(b'{"alg":"HS256","typ":"JWT"}')
        payload = dict(claims, jti=secrets.token_urlsafe(12), iat=int(time.time()), exp=int(time.time()) + ttl)
        body = _b64(json.dumps(payload, separators=(",", ":")).encode())
        signature = _b64(hmac.new(self.secret, f"{header}.{body}".encode(), hashlib.sha256).digest())
        return f"{header}.{body}.{signature}"

    def decode(self, token: str) -> dict:
        try:
            header, body, signature = token.split(".")
            expected = _b64(hmac.new(self.secret, f"{header}.{body}".encode(), hashlib.sha256).digest())
            if not hmac.compare_digest(signature, expected):
                raise AuthError("Invalid token")
            claims = json.loads(_unb64(body))
            if int(claims["exp"]) <= int(time.time()):
                raise AuthError("Token expired")
            return claims
        except (ValueError, KeyError, TypeError, json.JSONDecodeError):
            raise AuthError("Invalid token") from None

    def _audit(self, user_id: str | None, action: str, target: str | None = None, metadata=None):
        with self._connect() as db:
            db.execute("INSERT INTO auth_audit(user_id, action, target, metadata, occurred_at) VALUES (?, ?, ?, ?, ?)",
                       (user_id, action, target, json.dumps(metadata or {}, separators=(",", ":")),
                        datetime.now(UTC).isoformat()))

    def user_count(self) -> int:
        with self._connect() as db:
            return int(db.execute("SELECT count(*) FROM auth_users").fetchone()[0])

    def setup(self, username: str, password: str, role: str, setup_token: str):
        if self.user_count() or not self.setup_token or not hmac.compare_digest(setup_token, self.setup_token):
            raise AuthError("Initial admin setup is unavailable")
        user_id = secrets.token_hex(16)
        with self._connect() as db:
            db.execute("INSERT INTO auth_users(id, username, email, full_name, password_hash, role, created_at, disabled) VALUES (?, ?, ?, ?, ?, ?, ?, 0)",
                       (user_id, username, None, "", self._password(password), role, datetime.now(UTC).isoformat()))
        self._audit(user_id, "admin_setup", metadata={"role": role})
        return self.user(user_id)

    def user(self, user_id: str) -> dict:
        with self._connect() as db:
            row = db.execute("SELECT id, username, email, full_name, role, created_at FROM auth_users WHERE id=? AND disabled=0",
                             (user_id,)).fetchone()
        if not row:
            raise AuthError("User unavailable")
        return dict(row)

    def register(self, full_name: str, username: str, email: str, password: str):
        normalized_username = username.strip()
        normalized_email = email.strip().lower()
        if self.user_count() and normalized_username.lower() == "admin":
            raise AuthError("That username is reserved")
        user_id = secrets.token_hex(16)
        try:
            with self._connect() as db:
                db.execute("INSERT INTO auth_users(id, username, email, full_name, password_hash, role, created_at, disabled) VALUES (?, ?, ?, ?, ?, ?, ?, 0)",
                           (user_id, normalized_username, normalized_email, full_name.strip(), self._password(password), "Viewer", datetime.now(UTC).isoformat()))
        except sqlite3.IntegrityError:
            raise AuthError("Username or email is already registered") from None
        self._audit(user_id, "register", metadata={"role": "Viewer"})
        return self.user(user_id)

    def login(self, username: str, password: str):
        identifier = username.strip()
        with self._connect() as db:
            row = db.execute("SELECT * FROM auth_users WHERE (lower(username)=lower(?) OR lower(email)=lower(?)) AND disabled=0",
                             (identifier, identifier)).fetchone()
        if not row or not self._verify_password(password, row["password_hash"]):
            self._audit(None, "login_failed", metadata={"identifier": identifier})
            raise AuthError("Invalid credentials")
        user = self.user(row["id"])
        access = self._jwt({"sub": user["id"], "role": user["role"], "type": "access"}, 900)
        raw_refresh = secrets.token_urlsafe(48)
        with self._connect() as db:
            db.execute("INSERT INTO refresh_tokens VALUES (?, ?, ?, NULL, NULL)",
                       (hashlib.sha256(raw_refresh.encode()).hexdigest(), user["id"], int(time.time()) + 7 * 86400))
        self._audit(user["id"], "login")
        return user, access, raw_refresh

    def refresh(self, raw_refresh: str):
        token_hash = hashlib.sha256(raw_refresh.encode()).hexdigest()
        with self._connect() as db:
            row = db.execute("SELECT * FROM refresh_tokens WHERE token_hash=?", (token_hash,)).fetchone()
            if not row or row["revoked_at"] or row["expires_at"] <= int(time.time()):
                raise AuthError("Refresh token is invalid or expired")
            db.execute("UPDATE refresh_tokens SET revoked_at=? WHERE token_hash=?", (int(time.time()), token_hash))
        user = self.user(row["user_id"])
        new_refresh = secrets.token_urlsafe(48)
        with self._connect() as db:
            db.execute("INSERT INTO refresh_tokens VALUES (?, ?, ?, NULL, NULL)",
                       (hashlib.sha256(new_refresh.encode()).hexdigest(), user["id"], int(time.time()) + 7 * 86400))
        access = self._jwt({"sub": user["id"], "role": user["role"], "type": "access"}, 900)
        self._audit(user["id"], "refresh")
        return user, access, new_refresh

    def logout(self, raw_refresh: str | None, user_id: str | None):
        if raw_refresh:
            with self._connect() as db:
                db.execute("UPDATE refresh_tokens SET revoked_at=? WHERE token_hash=?",
                           (int(time.time()), hashlib.sha256(raw_refresh.encode()).hexdigest()))
        self._audit(user_id, "logout")


class PostgresAuthService(AuthService):
    """PostgreSQL-backed auth store used only when persistence is explicitly enabled."""

    def __init__(self, database_url: str, secret: str, setup_token: str | None = None):
        if not database_url:
            raise RuntimeError("DATABASE_URL is required for PostgreSQL authentication")
        try:
            import psycopg
            from psycopg.rows import dict_row
            self._psycopg = psycopg
            self._dict_row = dict_row
            self.database_url = database_url
            self.secret = secret.encode()
            self.setup_token = setup_token
            if not secret or len(secret) < 32:
                raise RuntimeError("OPSPILOT_AUTH_SECRET must contain at least 32 characters")
            self._init()
        except RuntimeError:
            raise
        except Exception:
            raise RuntimeError("PostgreSQL unavailable for authentication") from None

    def _connect(self):
        return self._psycopg.connect(self.database_url, row_factory=self._dict_row)

    def _init(self):
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS auth_users (
                    id VARCHAR(32) PRIMARY KEY, username VARCHAR(40) UNIQUE NOT NULL,
                    email VARCHAR(254) UNIQUE NOT NULL, full_name VARCHAR(120) NOT NULL,
                    password_hash TEXT NOT NULL, role VARCHAR(20) NOT NULL DEFAULT 'Viewer',
                    created_at TIMESTAMPTZ NOT NULL, disabled BOOLEAN NOT NULL DEFAULT FALSE
                );
                CREATE TABLE IF NOT EXISTS refresh_tokens (
                    token_hash VARCHAR(64) PRIMARY KEY, user_id VARCHAR(32) NOT NULL REFERENCES auth_users(id),
                    expires_at BIGINT NOT NULL, revoked_at BIGINT, replaced_by VARCHAR(64)
                );
                CREATE TABLE IF NOT EXISTS auth_audit (
                    id BIGSERIAL PRIMARY KEY, user_id VARCHAR(32), action VARCHAR(40) NOT NULL,
                    target VARCHAR(120), metadata JSONB NOT NULL DEFAULT '{}', occurred_at TIMESTAMPTZ NOT NULL
                );
            """)

    def _audit(self, user_id: str | None, action: str, target: str | None = None, metadata=None):
        with self._connect() as db:
            db.execute("INSERT INTO auth_audit(user_id, action, target, metadata, occurred_at) VALUES (%s, %s, %s, %s, %s)",
                       (user_id, action, target, json.dumps(metadata or {}), datetime.now(UTC)))

    def user_count(self) -> int:
        with self._connect() as db:
            return int(db.execute("SELECT count(*) AS count FROM auth_users").fetchone()["count"])

    def user(self, user_id: str) -> dict:
        with self._connect() as db:
            row = db.execute("SELECT id, username, email, full_name, role, created_at FROM auth_users WHERE id=%s AND disabled=FALSE", (user_id,)).fetchone()
        if not row:
            raise AuthError("User unavailable")
        return row

    def setup(self, username: str, password: str, role: str, setup_token: str):
        if self.user_count() or not self.setup_token or not hmac.compare_digest(setup_token, self.setup_token):
            raise AuthError("Initial admin setup is unavailable")
        user_id = secrets.token_hex(16)
        with self._connect() as db:
            db.execute("INSERT INTO auth_users(id, username, email, full_name, password_hash, role, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                       (user_id, username, f"{username}@local.invalid", "", self._password(password), role, datetime.now(UTC)))
        self._audit(user_id, "admin_setup", metadata={"role": role})
        return self.user(user_id)

    def register(self, full_name: str, username: str, email: str, password: str):
        user_id = secrets.token_hex(16)
        try:
            with self._connect() as db:
                db.execute("INSERT INTO auth_users(id, username, email, full_name, password_hash, role, created_at) VALUES (%s, %s, %s, %s, %s, 'Viewer', %s)",
                           (user_id, username.strip(), email.strip().lower(), full_name.strip(), self._password(password), datetime.now(UTC)))
        except Exception as exc:
            if getattr(exc, "sqlstate", None) == "23505":
                raise AuthError("Username or email is already registered") from None
            raise
        self._audit(user_id, "register", metadata={"role": "Viewer"})
        return self.user(user_id)

    def login(self, username: str, password: str):
        identifier = username.strip()
        with self._connect() as db:
            row = db.execute("SELECT * FROM auth_users WHERE (lower(username)=lower(%s) OR lower(email)=lower(%s)) AND disabled=FALSE", (identifier, identifier)).fetchone()
        if not row or not self._verify_password(password, row["password_hash"]):
            self._audit(None, "login_failed", metadata={"identifier": identifier})
            raise AuthError("Invalid credentials")
        user = self.user(row["id"])
        access = self._jwt({"sub": user["id"], "role": user["role"], "type": "access"}, 900)
        raw_refresh = secrets.token_urlsafe(48)
        with self._connect() as db:
            db.execute("INSERT INTO refresh_tokens(token_hash, user_id, expires_at) VALUES (%s, %s, %s)", (hashlib.sha256(raw_refresh.encode()).hexdigest(), user["id"], int(time.time()) + 7 * 86400))
        self._audit(user["id"], "login")
        return user, access, raw_refresh

    def refresh(self, raw_refresh: str):
        token_hash = hashlib.sha256(raw_refresh.encode()).hexdigest()
        with self._connect() as db:
            row = db.execute("SELECT * FROM refresh_tokens WHERE token_hash=%s", (token_hash,)).fetchone()
            if not row or row["revoked_at"] or row["expires_at"] <= int(time.time()):
                raise AuthError("Refresh token is invalid or expired")
            db.execute("UPDATE refresh_tokens SET revoked_at=%s WHERE token_hash=%s", (int(time.time()), token_hash))
        user = self.user(row["user_id"])
        new_refresh = secrets.token_urlsafe(48)
        with self._connect() as db:
            db.execute("INSERT INTO refresh_tokens(token_hash, user_id, expires_at) VALUES (%s, %s, %s)", (hashlib.sha256(new_refresh.encode()).hexdigest(), user["id"], int(time.time()) + 7 * 86400))
        access = self._jwt({"sub": user["id"], "role": user["role"], "type": "access"}, 900)
        self._audit(user["id"], "refresh")
        return user, access, new_refresh

    def logout(self, raw_refresh: str | None, user_id: str | None):
        if raw_refresh:
            with self._connect() as db:
                db.execute("UPDATE refresh_tokens SET revoked_at=%s WHERE token_hash=%s", (int(time.time()), hashlib.sha256(raw_refresh.encode()).hexdigest()))
        self._audit(user_id, "logout")
