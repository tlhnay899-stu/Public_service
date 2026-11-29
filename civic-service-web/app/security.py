"""会话、角色权限和表单提交校验。"""

from functools import wraps
from hmac import compare_digest
from secrets import token_urlsafe
from urllib.parse import unquote, urlsplit

from flask import abort, g, redirect, request, session, url_for

from .database import get_db


def csrf_token():
    token = session.get("_csrf")
    if not token:
        token = token_urlsafe(32)
        session["_csrf"] = token
    return token


def start_session(user_id):
    session.clear()
    session["user_id"] = user_id
    csrf_token()


def end_session():
    session.clear()


def safe_next(value):
    if not value:
        return None
    decoded = unquote(value)
    if not decoded.startswith("/") or decoded.startswith("//") or "\\" in decoded:
        return None
    if any(ord(char) < 32 or ord(char) == 127 for char in decoded):
        return None
    parsed = urlsplit(decoded)
    return value if not parsed.scheme and not parsed.netloc else None


def _login_redirect():
    args = {}
    if request.method == "GET":
        args["next"] = request.full_path if request.query_string else request.path
    return redirect(url_for("citizen.login", **args))


def login_required(view):
    @wraps(view)
    def protected(*args, **kwargs):
        if g.user is None:
            return _login_redirect()
        return view(*args, **kwargs)
    return protected


def admin_required(view):
    @wraps(view)
    def protected(*args, **kwargs):
        if g.user is None:
            return _login_redirect()
        if g.user["role"] != "admin":
            abort(403)
        return view(*args, **kwargs)
    return protected


def init_app(app):
    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def prepare_user():
        g.user = None
        user_id = session.get("user_id")
        if user_id is not None:
            g.user = get_db().execute(
                "SELECT id, username, display_name, role, is_active FROM users WHERE id = ? AND is_active = 1",
                (user_id,),
            ).fetchone()
            if g.user is None:
                end_session()

        if request.method == "POST":
            expected = session.get("_csrf", "")
            submitted = request.form.get("csrf_token", "")
            if not expected or not submitted.isascii() or not compare_digest(expected, submitted):
                abort(400)

