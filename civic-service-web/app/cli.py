"""Administrative bootstrap commands."""

import re
import sqlite3

import click
from flask.cli import with_appcontext
from werkzeug.security import generate_password_hash

from app.database import init_db, write_transaction


@click.command("init-db")
@with_appcontext
def init_db_command():
    """Create the database schema and initial reference data."""
    init_db()
    click.echo("数据库已就绪。")


@click.command("create-admin")
@click.argument("username")
@click.option("--display-name", help="管理员显示名称。")
@with_appcontext
def create_admin_command(username, display_name):
    """Create an administrator with a locally entered password."""
    username = username.strip()
    display_name = username if display_name is None else display_name.strip()
    if re.fullmatch(r"[A-Za-z0-9_]{3,24}", username) is None:
        raise click.ClickException("账号名须为 3 至 24 位英文字母、数字或下划线。")
    if not 1 <= len(display_name) <= 24:
        raise click.ClickException("显示名称须为 1 至 24 个字符。")
    password = click.prompt("管理员密码", hide_input=True, confirmation_prompt=True)
    if not 8 <= len(password) <= 64:
        raise click.ClickException("密码须为 8 至 64 个字符。")

    password_hash = generate_password_hash(password)
    init_db()
    try:
        with write_transaction() as db:
            db.execute(
                "INSERT INTO users (username, password_hash, display_name, role) VALUES (?, ?, ?, 'admin')",
                (username, password_hash, display_name),
            )
    except sqlite3.IntegrityError as exc:
        raise click.ClickException("该账号名已被使用。") from exc
    click.echo(f"管理员 {username} 已创建。")


def init_app(app):
    app.cli.add_command(init_db_command)
    app.cli.add_command(create_admin_command)

