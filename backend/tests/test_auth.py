from app.services.auth import AuthError, AuthService


def test_auth_login_refresh_rotation_and_revocation(tmp_path):
    auth = AuthService(tmp_path / "auth.sqlite3", "x" * 40, "setup-token-123456")
    user = auth.setup("admin", "correct horse battery", "Admin", "setup-token-123456")
    assert user["role"] == "Admin"
    logged_in, access, refresh = auth.login("admin", "correct horse battery")
    assert logged_in["id"] == user["id"]
    assert auth.decode(access)["sub"] == user["id"]
    _, rotated_access, rotated_refresh = auth.refresh(refresh)
    assert rotated_access != access
    assert rotated_refresh != refresh
    try:
        auth.refresh(refresh)
        assert False, "revoked refresh token was accepted"
    except AuthError:
        pass


def test_auth_rejects_invalid_password_and_expired_token(tmp_path):
    auth = AuthService(tmp_path / "auth.sqlite3", "y" * 40, "setup-token-123456")
    auth.setup("viewer", "correct horse battery", "Viewer", "setup-token-123456")
    try:
        auth.login("viewer", "wrong password")
        assert False, "invalid password was accepted"
    except AuthError:
        pass
    expired = auth._jwt({"sub": "missing", "type": "access"}, -1)
    try:
        auth.decode(expired)
        assert False, "expired token was accepted"
    except AuthError:
        pass
