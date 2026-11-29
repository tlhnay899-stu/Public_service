"""面向市民的服务大厅、账号、预约与评价页面。"""

import json
import re
import sqlite3
from datetime import datetime

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from app import booking_store
from app.database import get_db, write_transaction
from app.security import end_session, login_required, safe_next, start_session

bp = Blueprint("citizen", __name__)
BOOKING_STATUSES = ("待确认", "已确认", "已拒绝", "已取消", "已完成")

_BOOKING_QUERY = """
    SELECT b.*, ss.service_id, ss.visit_date, ss.start_time, ss.end_time,
           s.name AS service_name, s.location, s.fields AS configured_fields,
           r.rating AS review_rating, r.body AS review_body,
           r.is_visible AS review_visible
    FROM bookings AS b
    JOIN service_slots AS ss ON ss.id = b.slot_id
    JOIN services AS s ON s.id = ss.service_id
    LEFT JOIN reviews AS r ON r.booking_id = b.id
"""


def _public_service(service_id):
    row = get_db().execute(
        "SELECT * FROM services WHERE id = ? AND is_active = 1", (service_id,)
    ).fetchone()
    if row is None:
        abort(404)
    return row


def _public_notices():
    return (
        "published_at IS NOT NULL AND datetime(published_at) <= datetime(?)",
        booking_store.now().isoformat(timespec="seconds"),
    )


def _booking_for_user(number, user_id, db=None):
    if db is None:
        db = get_db()
    row = db.execute(
        _BOOKING_QUERY + " WHERE b.number = ? AND b.user_id = ?", (number, user_id)
    ).fetchone()
    if row is None:
        abort(404)
    return row


def _form_values(*names):
    return {name: request.form.get(name, "").strip() for name in names}


def _auth_destination():
    next_url = safe_next(request.values.get("next"))
    if next_url:
        return next_url
    if g.user["role"] == "admin":
        return url_for("admin.dashboard")
    return url_for("citizen.account")


@bp.get("/")
def home():
    db = get_db()
    categories = db.execute(
        """SELECT category AS name, COUNT(*) AS count FROM services
           WHERE is_active = 1 GROUP BY category ORDER BY category"""
    ).fetchall()
    service_count = sum(row["count"] for row in categories)
    featured = db.execute(
        """SELECT id, name, description, category, is_bookable FROM services
           WHERE is_active = 1 AND is_bookable = 1
           ORDER BY CASE WHEN id = 'registration' THEN 0 ELSE 1 END, name, id LIMIT 3"""
    ).fetchall()
    condition, now = _public_notices()
    announcements = db.execute(
        f"""SELECT id, title, published_at FROM notices WHERE {condition}
            ORDER BY published_at DESC, id DESC LIMIT 3""",
        (now,),
    ).fetchall()
    return render_template(
        "citizen/home.html", categories=categories, service_count=service_count,
        featured=featured, announcements=announcements,
    )


@bp.get("/services")
def services():
    keyword = request.args.get("q", "").strip()[:80]
    category = request.args.get("category", "").strip()
    method = request.args.get("method", "")
    if method not in ("book", "guide"):
        method = ""
    db = get_db()
    categories = db.execute(
        "SELECT DISTINCT category AS name FROM services WHERE is_active = 1 ORDER BY category"
    ).fetchall()
    wanted_bookable = {"book": 1, "guide": 0}.get(method)
    services = db.execute(
        """SELECT id, name, description, category, is_bookable FROM services
           WHERE is_active = 1 AND (? = '' OR category = ?)
           AND (? IS NULL OR is_bookable = ?) ORDER BY category, name, id""",
        (category, category, wanted_bookable, wanted_bookable),
    ).fetchall()
    keyword_folded = keyword.casefold()
    matches = [
        service for service in services
        if keyword_folded in " ".join(
            (service["name"], service["description"], service["category"])
        ).casefold()
    ]
    return render_template(
        "citizen/services.html", services=matches, categories=categories,
        q=keyword, category=category, method=method,
    )


@bp.get("/services/<service_id>")
def service_detail(service_id):
    service = _public_service(service_id)
    reviews = get_db().execute(
        """SELECT r.rating, r.body, r.created_at FROM reviews r
           JOIN bookings b ON r.booking_id = b.id
           JOIN service_slots ss ON b.slot_id = ss.id
           WHERE ss.service_id = ? AND r.is_visible = 1
           ORDER BY r.created_at DESC, r.id DESC LIMIT 10""",
        (service_id,),
    ).fetchall()
    return render_template(
        "citizen/service_detail.html", service=service,
        requirements=json.loads(service["requirements"]), steps=json.loads(service["steps"]),
        reviews=reviews,
    )


@bp.get("/notices")
def notices():
    keyword = request.args.get("q", "").strip()[:80]
    condition, now = _public_notices()
    notices = get_db().execute(
        f"""SELECT id, title, body, published_at FROM notices WHERE {condition}
            AND (instr(lower(title), lower(?)) > 0 OR instr(lower(body), lower(?)) > 0)
            ORDER BY published_at DESC, id DESC""",
        (now, keyword, keyword),
    ).fetchall()
    return render_template("citizen/notices.html", notices=notices, q=keyword)


@bp.get("/notices/<int:notice_id>")
def notice_detail(notice_id):
    condition, now = _public_notices()
    notice = get_db().execute(
        f"SELECT id, title, body, published_at FROM notices WHERE id = ? AND {condition}",
        (notice_id, now),
    ).fetchone()
    if notice is None:
        abort(404)
    return render_template("citizen/notice_detail.html", notice=notice)


@bp.route("/register", methods=("GET", "POST"))
def register():
    if g.user is not None:
        return redirect(_auth_destination())
    values = _form_values("username", "display_name")
    errors = {}
    next_url = safe_next(request.values.get("next"))
    if request.method == "POST":
        if not re.fullmatch(r"[A-Za-z0-9_]{3,24}", values["username"]):
            errors["username"] = "账号须由 3 到 24 个英文字母、数字或下划线组成。"
        if not 1 <= len(values["display_name"]) <= 24:
            errors["display_name"] = "显示名须为 1 到 24 个字符。"
        password = request.form.get("password", "")
        if not 8 <= len(password) <= 64:
            errors["password"] = "密码须为 8 到 64 个字符。"
        if password != request.form.get("confirm_password", ""):
            errors["confirm_password"] = "两次输入的密码不一致。"
        if not errors:
            password_hash = generate_password_hash(password)
            try:
                with write_transaction() as db:
                    db.execute(
                        """INSERT INTO users (username, display_name, password_hash, role)
                           VALUES (?, ?, ?, 'citizen')""",
                        (values["username"], values["display_name"], password_hash),
                    )
            except sqlite3.IntegrityError:
                errors["username"] = "该账号已被使用，请换一个。"
            else:
                flash("注册成功，请登录。", "success")
                return redirect(url_for("citizen.login", next=next_url))
    return render_template(
        "citizen/register.html", values=values, errors=errors, next_url=next_url,
    ), 422 if errors else 200


@bp.route("/login", methods=("GET", "POST"))
def login():
    if g.user is not None:
        return redirect(_auth_destination())
    values = _form_values("username")
    errors = {}
    next_url = safe_next(request.values.get("next"))
    if request.method == "POST":
        password = request.form.get("password", "")
        user = None
        if 3 <= len(values["username"]) <= 24 and 8 <= len(password) <= 64:
            user = get_db().execute(
                "SELECT * FROM users WHERE username = ?", (values["username"],)
            ).fetchone()
        if user is None or not user["is_active"] or not check_password_hash(user["password_hash"], password):
            errors["form"] = "账号或密码有误，或账号当前不可用。"
        else:
            start_session(user["id"])
            flash("登录成功。", "success")
            if next_url:
                return redirect(next_url)
            endpoint = "admin.dashboard" if user["role"] == "admin" else "citizen.account"
            return redirect(url_for(endpoint))
    return render_template(
        "citizen/login.html", values=values, errors=errors, next_url=next_url,
    ), 422 if errors else 200


@bp.post("/logout")
def logout():
    end_session()
    flash("已退出登录。", "success")
    return redirect(url_for("citizen.home"))


def _render_account(status="", display_name=None, profile_error=None):
    if status not in BOOKING_STATUSES:
        status = ""
    bookings = get_db().execute(
        _BOOKING_QUERY + """ WHERE b.user_id = ? AND (? = '' OR b.status = ?)
                             ORDER BY b.created_at DESC, b.id DESC""",
        (g.user["id"], status, status),
    ).fetchall()
    return render_template(
        "citizen/account.html", bookings=bookings, statuses=BOOKING_STATUSES,
        status=status, display_name=display_name, profile_error=profile_error,
    )


@bp.get("/account")
@login_required
def account():
    return _render_account(request.args.get("status", ""))


@bp.post("/account/profile")
@login_required
def profile():
    display_name = request.form.get("display_name", "").strip()
    if not 1 <= len(display_name) <= 24:
        return _render_account(
            display_name=display_name, profile_error="显示名须为 1 到 24 个字符。",
        ), 422
    with write_transaction() as db:
        db.execute("UPDATE users SET display_name = ? WHERE id = ?", (display_name, g.user["id"]))
    flash("个人信息已保存。", "success")
    return redirect(url_for("citizen.account"))


def _booking_error_field(error, configured_fields):
    fields = {
        "invalid_date": "visit_date", "date_out_of_range": "visit_date",
        "closed_day": "visit_date", "invalid_slot": "slot", "slot_full": "slot",
        "duplicate": "slot", "invalid_contact": "contact", "invalid_phone": "phone",
        "invalid_notes": "notes",
    }
    fields.update({f"invalid_{field['name']}": field["name"] for field in configured_fields})
    return fields.get(error.code, "form")


@bp.route("/bookings/new", methods=("GET", "POST"))
@login_required
def new_booking():
    if g.user["role"] != "citizen":
        abort(403)
    data = request.form if request.method == "POST" else request.args
    service_id = data.get("service_id", "").strip()
    if not service_id:
        flash("请先选择要预约的服务事项。", "info")
        return redirect(url_for("citizen.services", method="book"))
    service = _public_service(service_id)
    if not service["is_bookable"]:
        flash("此事项提供办理指南，暂不支持在线预约。", "info")
        return redirect(url_for("citizen.service_detail", service_id=service_id))

    configured_fields = json.loads(service["fields"])
    fields = ("visit_date", "slot", "contact", "phone", "notes", *(item["name"] for item in configured_fields))
    values = {name: data.get(name, "").strip() for name in fields}
    errors = {}
    citizen_id = g.user["id"]
    is_submission = request.method == "POST" and data.get("action") != "refresh_slots"
    if is_submission and data.get("slots_for", values["visit_date"]) != values["visit_date"]:
        errors["slot"] = "预约日期已更改，请重新选择时段。"
        values["slot"] = ""
    elif is_submission:
        try:
            number = booking_store.submit(
                user_id=citizen_id, service_id=service_id, visit_date=values["visit_date"],
                slot=values["slot"], contact=values["contact"], phone=values["phone"],
                fields={item["name"]: values[item["name"]] for item in configured_fields},
                notes=values["notes"],
            )
        except booking_store.BookingError as error:
            errors[_booking_error_field(error, configured_fields)] = str(error)
        else:
            flash("预约申请已提交，可在个人中心查看处理进度。", "success")
            return redirect(url_for("citizen.booking_detail", number=number))

    dates = []
    slots = []
    try:
        dates = booking_store.available_dates(service_id)
        if request.method == "GET" and not values["visit_date"] and dates:
            values["visit_date"] = dates[0]
        if values["visit_date"]:
            slots = booking_store.available_slots(service_id, values["visit_date"], user_id=citizen_id)
    except booking_store.BookingError as error:
        errors.setdefault(_booking_error_field(error, configured_fields), str(error))
    if request.method == "GET":
        values["contact"] = g.user["display_name"]
    if data.get("action") == "refresh_slots" or not any(slot["start"] == values["slot"] for slot in slots):
        values["slot"] = ""
    return render_template(
        "citizen/new_booking.html", service=service, configured_fields=configured_fields,
        values=values, errors=errors, dates=dates, slots=slots,
    ), 422 if errors else 200


def _render_booking(booking, review_values=None, review_errors=None):
    db = get_db()
    labels = {
        item["name"]: item["label"] for item in json.loads(booking["configured_fields"])
    }
    details = [
        (labels.get(row["field_name"], row["field_name"]), row["value"])
        for row in db.execute(
            "SELECT field_name, value FROM booking_values WHERE booking_id = ? ORDER BY field_name",
            (booking["id"],),
        ).fetchall()
    ]
    events = db.execute(
        """SELECT status, created_at FROM booking_events WHERE booking_id = ?
           ORDER BY created_at, id""",
        (booking["id"],),
    ).fetchall()
    start = datetime.fromisoformat(f"{booking['visit_date']}T{booking['start_time']}")
    can_cancel = booking["status"] in ("待确认", "已确认") and booking_store.now() < start
    return render_template(
        "citizen/booking_detail.html", booking=booking, details=details,
        events=events, can_cancel=can_cancel, review_values=review_values or {},
        review_errors=review_errors or {},
    )


@bp.get("/bookings/<number>")
@login_required
def booking_detail(number):
    return _render_booking(_booking_for_user(number, g.user["id"]))


@bp.post("/bookings/<number>/cancel")
@login_required
def cancel_booking(number):
    _booking_for_user(number, g.user["id"])
    try:
        booking_store.transition(number, g.user["id"], "cancel")
    except booking_store.BookingError as error:
        flash(str(error), "error")
    else:
        flash("预约已取消。", "success")
    return redirect(url_for("citizen.booking_detail", number=number))


@bp.post("/bookings/<number>/review")
@login_required
def submit_review(number):
    user_id = g.user["id"]
    booking = _booking_for_user(number, user_id)
    if booking["status"] != "已完成" or booking["review_rating"] is not None:
        flash("已完成且尚未评价的预约可以提交评价。", "error")
        return redirect(url_for("citizen.booking_detail", number=number))
    values = _form_values("rating", "body")
    errors = {}
    if values["rating"] not in ("1", "2", "3", "4", "5"):
        errors["rating"] = "请选择 1 到 5 分。"
    if not 1 <= len(values["body"]) <= 500:
        errors["body"] = "请填写 1 到 500 个字符的评价。"
    if errors:
        return _render_booking(booking, values, errors), 422
    with write_transaction() as db:
        result = db.execute(
            """INSERT INTO reviews (booking_id, rating, body)
               SELECT b.id, ?, ? FROM bookings b JOIN users u ON u.id = b.user_id
               WHERE b.id = ? AND b.user_id = ? AND b.status = '已完成' AND u.is_active = 1
               ON CONFLICT(booking_id) DO NOTHING""",
            (int(values["rating"]), values["body"], booking["id"], user_id),
        )
    if result.rowcount:
        flash("服务评价已提交。", "success")
    else:
        flash("这条预约当前无法提交评价。", "error")
    return redirect(url_for("citizen.booking_detail", number=number))

