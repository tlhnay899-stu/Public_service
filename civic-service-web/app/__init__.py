"""便民服务大厅的 Flask 应用工厂。"""

from os import O_CREAT, O_EXCL, O_WRONLY, fdopen, open as os_open
from pathlib import Path
from secrets import token_hex

from flask import Flask, render_template

from config import Config
from . import database, security


def _instance_secret(path: Path) -> str:
    """首次启动生成会话密钥，后续进程复用同一密钥。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os_open(path, O_CREAT | O_EXCL | O_WRONLY, 0o600)
    except FileExistsError:
        return path.read_text(encoding="ascii").strip()
    with fdopen(fd, "w", encoding="ascii") as handle:
        secret = token_hex(32)
        handle.write(secret)
    return secret


def create_app(test_config=None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config["DATABASE"] = Path(app.instance_path) / "civic.sqlite3"
    app.config.from_prefixed_env()
    if test_config is not None:
        app.config.update(test_config)
    if not app.secret_key:
        app.secret_key = _instance_secret(Path(app.instance_path) / "session-key")

    database.init_app(app)
    with app.app_context():
        database.ensure_database()

    from . import admin_portal, citizen, cli
    security.init_app(app)
    cli.init_app(app)
    app.register_blueprint(citizen.bp)
    app.register_blueprint(admin_portal.bp)

    errors = {
        400: ("提交未完成", "请重新打开表单后再试。"),
        403: ("无法访问此页面", "当前账号没有执行此操作的权限。"),
        404: ("找不到这个页面", "请检查地址，或从服务大厅重新进入。"),
    }
    for status, (title, message) in errors.items():
        def render_error(error, *, http_status=status, heading=title, description=message):
            return render_template(
                "error.html", heading=heading, description=description, status=http_status,
            ), http_status
        app.register_error_handler(status, render_error)
    return app

