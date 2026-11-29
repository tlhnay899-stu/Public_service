"""管理端页面与维护操作。"""

import json
import re
from datetime import date, datetime
from secrets import token_hex

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from app.booking_store import BookingError, now, transition
from app.database import get_db, write_transaction
from app.security import admin_required


bp = Blueprint("admin", __name__, url_prefix="/admin")

PAGE_SIZE = 24
STATUSES = ("待确认", "已确认", "已拒绝", "已取消", "已完成")
WEEKDAYS = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")
RESERVED_FIELDS = {
    "service_id", "visit_date", "slot", "contact", "phone", "notes", "csrf_token", "action", "slots_for",
}

BOOKING_SELECT = """
    SELECT b.*, ss.service_id, ss.visit_date, ss.start_time, ss.end_time,
           s.name AS service_name, s.fields, u.username, u.display_name
    FROM bookings b
    JOIN service_slots ss ON ss.id = b.slot_id
    JOIN services s ON s.id = ss.service_id
    JOIN users u ON u.id = b.user_id
"""

REVIEW_SELECT = """
    SELECT r.*, b.number, s.name AS service_name, u.username, u.display_name
    FROM reviews r
    JOIN bookings b ON b.id = r.booking_id
    JOIN service_slots ss ON ss.id = b.slot_id
    JOIN services s ON s.id = ss.service_id
    JOIN users u ON u.id = b.user_id
"""


class Filters:
    """列表页的筛选参数与查询条件。列名由路由指定。"""

    def __init__(self):
        self.values = {}
        self.where = []
        self.params = []

    def get(self, key, limit=120):
        value = request.args.get(key, "").strip()[:limit]
        self.values[key] = value
        return value

    def search(self, *columns):
        term = self.get("q")
        if term:
            self.where.append("(" + " OR ".join(
                f"instr(lower({column}), lower(?)) > 0" for column in columns
            ) + ")")
            self.params.extend([term] * len(columns))

    def equals(self, key, column, choices=None):
        value = self.get(key)
        if value and (choices is None or value in choices):
            self.where.append(f"{column} = ?")
            self.params.append(value)
        elif value:
            self.values[key] = ""

    def option(self, key, choices):
        value = self.get(key)
        if value not in choices:
            self.values[key] = ""
            return ""
        return value

    def page(self, sql, order_by):
        page = max(1, min(request.args.get("page", 1, type=int), 100000))
        where = " WHERE " + " AND ".join(self.where) if self.where else ""
        records = get_db().execute(
            f"{sql}{where} ORDER BY {order_by} LIMIT ? OFFSET ?",
            [*self.params, PAGE_SIZE + 1, (page - 1) * PAGE_SIZE],
        ).fetchall()
        return records[:PAGE_SIZE], page, len(records) > PAGE_SIZE


@bp.before_request
@admin_required
def require_admin():
    """统一管理链接与写操作的角色检查。"""


def timestamp():
    return now().isoformat(timespec="seconds")


def categories():
    return get_db().execute("SELECT name FROM categories ORDER BY name").fetchall()


def record_or_404(sql, value, db=None):
    if db is None:
        db = get_db()
    record = db.execute(sql, (value,)).fetchone()
    if record is None:
        abort(404)
    return record


def page(template, filters, sql, order_by, **extra):
    records, current, has_more = filters.page(sql, order_by)
    return render_template(
        f"admin_portal/{template}.html", rows=records, filters=filters.values,
        page=current, has_more=has_more, **extra,
    )


def text_fields(form, rules, errors):
    values = {}
    for name, label, minimum, maximum in rules:
        value = form.get(name, "").strip()
        values[name] = value
        if len(value) < minimum:
            errors[name] = f"请填写{label}。"
        elif len(value) > maximum:
            errors[name] = f"{label}最多可填写 {maximum} 个字。"
    return values


def integer(value, minimum, maximum):
    if not re.fullmatch(r"[0-9]{1,4}", value):
        return None
    number = int(value)
    return number if minimum <= number <= maximum else None


@bp.get("/")
def dashboard():
    db = get_db()
    metrics = [
        ("上架服务", db.execute("SELECT COUNT(*) FROM services WHERE is_active=1").fetchone()[0], "admin.services"),
        ("待确认预约", db.execute("SELECT COUNT(*) FROM bookings WHERE status='待确认'").fetchone()[0], "admin.bookings"),
        ("注册市民", db.execute("SELECT COUNT(*) FROM users WHERE role='citizen'").fetchone()[0], "admin.users"),
        ("公开公告", db.execute("SELECT COUNT(*) FROM notices WHERE published_at IS NOT NULL").fetchone()[0], "admin.notices"),
    ]
    bookings = db.execute(BOOKING_SELECT + " ORDER BY b.id DESC LIMIT 6").fetchall()
    return render_template("admin_portal/dashboard.html", metrics=metrics, bookings=bookings)


@bp.get("/services")
def services():
    filters = Filters()
    filters.search("name", "description", "id")
    filters.equals("category", "category")
    filters.equals("is_active", "is_active", ("0", "1"))
    filters.equals("is_bookable", "is_bookable", ("0", "1"))
    return page("services", filters, "SELECT * FROM services", "is_active DESC, updated_at DESC, id", categories=categories())


def service_form_values(service):
    values = dict(service) if service else {
        "is_active": 1, "is_bookable": 0, "duration": 20, "capacity": 3,
        "weekdays": "[]", "times": "[]", "fields": "[]", "requirements": "[]", "steps": "[]",
    }
    for key in ("requirements", "steps"):
        values[key] = "\n".join(json.loads(values[key]))
    values["weekdays"] = [str(day) for day in json.loads(values["weekdays"])]
    values["times"] = ", ".join(json.loads(values["times"]))
    values["booking_fields"] = "\n".join(
        "|".join((
            field["name"], field["label"], "必填" if field.get("required") else "选填",
            ",".join(field.get("options", [])),
        ))
        for field in json.loads(values["fields"])
    )
    return values


def booking_fields(text):
    """将管理表单的逐行配置转成预约表单使用的选项。"""
    fields = []
    names = set()
    lines = [line for line in text.splitlines() if line.strip()]
    if len(lines) > 8:
        raise ValueError("每项服务最多设置 8 个附加字段。")
    for index, line in enumerate(lines, 1):
        parts = [part.strip() for part in line.split("|")]
        if len(parts) not in (3, 4):
            raise ValueError(f"附加字段第 {index} 行需要填写字段名、显示名和是否必填。")
        name, label, rule = parts[:3]
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,31}", name) or name in RESERVED_FIELDS or name in names:
            raise ValueError(f"附加字段第 {index} 行的字段名无效或重复。")
        if not 1 <= len(label) <= 30 or rule not in {"必填", "选填", "required", "optional"}:
            raise ValueError(f"附加字段第 {index} 行的显示名或填写规则有误。")
        options = [part.strip() for part in parts[3].split(",")] if len(parts) == 4 and parts[3] else []
        if len(options) > 30 or any(not 1 <= len(option) <= 40 for option in options) or len(set(options)) != len(options):
            raise ValueError(f"附加字段第 {index} 行的选项为空、重复或过长。")
        fields.append({
            "name": name, "label": label, "required": rule in {"必填", "required"}, "options": options,
        })
        names.add(name)
    return fields


def validate_service(form, errors):
    values = text_fields(form, (
        ("name", "服务名称", 1, 80),
        ("category", "服务分类", 1, 32),
        ("description", "事项介绍", 1, 1200),
        ("location", "办理地点", 0, 160),
        ("hours", "工作时间", 0, 120),
        ("requirements", "办理材料", 0, 1500),
        ("steps", "办理步骤", 0, 1500),
        ("times", "开放时段", 0, 300),
        ("booking_fields", "附加字段配置", 0, 2800),
    ), errors)
    bookable = form.get("is_bookable", "0")
    values["is_bookable"] = int(bookable == "1")
    if bookable not in {"0", "1"}:
        errors["is_bookable"] = "请选择有效的办理方式。"
    values["weekdays"] = form.getlist("weekdays")
    values["duration"] = form.get("duration", "").strip()
    values["capacity"] = form.get("capacity", "").strip()
    data = {key: values[key] for key in ("name", "category", "description", "location", "hours", "is_bookable")}
    data.update(weekdays=[], times=[], duration=20, capacity=3, fields=[])
    for key in ("requirements", "steps"):
        data[key] = [line.strip() for line in values[key].splitlines() if line.strip()]
    if not values["is_bookable"]:
        return values, data

    if not values["weekdays"] or any(day not in "0123456" or len(day) != 1 for day in values["weekdays"]):
        errors["weekdays"] = "至少选择一个开放星期。"
    else:
        data["weekdays"] = sorted({int(day) for day in values["weekdays"]})
    times = re.split(r"[\s,，、;；]+", values["times"]) if values["times"] else []
    if not times or len(times) > 32 or len(set(times)) != len(times) or any(
        not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", term) for term in times
    ):
        errors["times"] = "请填写 1 至 32 个不重复的开始时间，例如 08:30, 09:10。"
    else:
        data["times"] = sorted(times)
    duration = integer(values["duration"], 5, 480)
    capacity = integer(values["capacity"], 1, 500)
    if duration is None:
        errors["duration"] = "时段长度须为 5 至 480 分钟。"
    elif any(int(t[:2]) * 60 + int(t[3:]) + duration >= 24 * 60 for t in data["times"]):
        errors["times"] = "预约时段必须在当天内结束。"
    if capacity is None:
        errors["capacity"] = "时段名额须为 1 至 500 的整数。"
    data["duration"] = duration
    data["capacity"] = capacity
    if "booking_fields" not in errors:
        try:
            data["fields"] = booking_fields(values["booking_fields"])
        except ValueError as exc:
            errors["booking_fields"] = str(exc)
    return values, data


@bp.route("/services/new", methods=("GET", "POST"))
@bp.route("/services/<service_id>/edit", methods=("GET", "POST"))
def edit_service(service_id=None):
    existing = record_or_404("SELECT * FROM services WHERE id=?", service_id) if service_id else None
    errors = {}
    values = service_form_values(existing)
    if request.method == "POST":
        values, data = validate_service(request.form, errors)
        if not errors:
            service_id = service_id or f"service-{token_hex(6)}"
            for key in ("requirements", "steps", "weekdays", "times", "fields"):
                data[key] = json.dumps(data[key], ensure_ascii=False)
            data.update(id=service_id, updated_at=timestamp())
            with write_transaction() as db:
                db.execute("INSERT OR IGNORE INTO categories(name) VALUES (?)", (data["category"],))
                if existing:
                    db.execute("""
                        UPDATE services SET name=:name, category=:category, description=:description,
                        requirements=:requirements, steps=:steps, location=:location, hours=:hours,
                        is_bookable=:is_bookable, weekdays=:weekdays, times=:times, duration=:duration,
                        capacity=:capacity, fields=:fields, updated_at=:updated_at WHERE id=:id
                    """, data)
                else:
                    db.execute("""
                        INSERT INTO services(id, name, category, description, requirements, steps, location,
                            hours, is_active, is_bookable, weekdays, times, duration, capacity, fields, created_at, updated_at)
                        VALUES(:id,:name,:category,:description,:requirements,:steps,:location,
                            :hours,1,:is_bookable,:weekdays,:times,:duration,:capacity,:fields,:updated_at,:updated_at)
                    """, data)
            flash("已保存服务事项。" if existing else "已创建并上架服务事项。", "success")
            return redirect(url_for("admin.edit_service", service_id=service_id))
    return render_template(
        "admin_portal/service_form.html", existing=existing, values=values, errors=errors,
        categories=categories(), weekdays=WEEKDAYS,
    ), (400 if errors else 200)


@bp.post("/services/<service_id>/visibility")
def service_visibility(service_id):
    is_active = request.form.get("is_active")
    if is_active not in {"0", "1"}:
        abort(400)
    with write_transaction() as db:
        record_or_404("SELECT id FROM services WHERE id=?", service_id, db)
        db.execute("UPDATE services SET is_active=?, updated_at=? WHERE id=?", (is_active, timestamp(), service_id))
    flash("服务已上架。" if is_active == "1" else "服务已下架，已有预约仍可查询和处理。", "success")
    return redirect(url_for("admin.services"))


@bp.get("/notices")
def notices():
    filters = Filters()
    filters.search("title", "body")
    status = filters.option("status", ("published", "draft"))
    if status:
        filters.where.append("published_at IS NOT NULL" if status == "published" else "published_at IS NULL")
    return page("notices", filters, "SELECT * FROM notices", "updated_at DESC, id DESC")


@bp.route("/notices/new", methods=("GET", "POST"))
@bp.route("/notices/<int:notice_id>/edit", methods=("GET", "POST"))
def edit_notice(notice_id=None):
    existing = record_or_404("SELECT * FROM notices WHERE id=?", notice_id) if notice_id is not None else None
    errors = {}
    values = dict(existing) if existing else {}
    values["publication"] = "published" if values.get("published_at") else "draft"
    if request.method == "POST":
        values = text_fields(request.form, (("title", "标题", 1, 100), ("body", "正文", 1, 5000)), errors)
        publication = request.form.get("publication", "")
        values["publication"] = publication
        if publication not in {"published", "draft"}:
            errors["publication"] = "请选择发布状态。"
        if not errors:
            current_time = timestamp()
            with write_transaction() as db:
                if existing:
                    db.execute("""
                        UPDATE notices SET title=?, body=?, published_at=
                            CASE WHEN ?='published' THEN COALESCE(published_at, ?) ELSE NULL END,
                            updated_at=? WHERE id=?
                    """, (values["title"], values["body"], publication, current_time, current_time, notice_id))
                else:
                    published_at = current_time if publication == "published" else None
                    db.execute("""
                        INSERT INTO notices(title,body,published_at,created_at,updated_at) VALUES(?,?,?,?,?)
                    """, (values["title"], values["body"], published_at, current_time, current_time))
            flash("公告已发布。" if publication == "published" else "已保存公告草稿。", "success")
            return redirect(url_for("admin.notices"))
    return render_template("admin_portal/notice_form.html", existing=existing, values=values, errors=errors), (400 if errors else 200)


@bp.post("/notices/<int:notice_id>/publication")
def notice_publication(notice_id):
    publication = request.form.get("publication")
    if publication not in {"published", "draft"}:
        abort(400)
    current_time = timestamp()
    with write_transaction() as db:
        record_or_404("SELECT id FROM notices WHERE id=?", notice_id, db)
        db.execute("""
            UPDATE notices SET published_at=CASE WHEN ?='published' THEN COALESCE(published_at, ?) ELSE NULL END,
            updated_at=? WHERE id=?
        """, (publication, current_time, current_time, notice_id))
    flash("公告已发布。" if publication == "published" else "公告已撤下，可以继续编辑草稿。", "success")
    return redirect(url_for("admin.notices"))


@bp.get("/users")
def users():
    filters = Filters()
    filters.search("username", "display_name")
    filters.equals("role", "role", ("citizen", "admin"))
    filters.equals("is_active", "is_active", ("0", "1"))
    return page(
        "users", filters, "SELECT id, username, display_name, role, is_active, created_at FROM users", "id DESC",
    )


@bp.route("/users/<int:user_id>/edit", methods=("GET", "POST"))
def edit_user(user_id):
    sql = "SELECT id, username, display_name, role, is_active, created_at FROM users WHERE id=?"
    existing = record_or_404(sql, user_id)
    values = dict(existing)
    errors = {}
    if request.method == "POST":
        values = text_fields(request.form, (("display_name", "显示名", 1, 24),), errors)
        role = request.form.get("role", "")
        is_active = request.form.get("is_active", "")
        values.update(role=role, is_active=is_active == "1")
        if role not in {"citizen", "admin"}:
            errors["role"] = "请选择有效角色。"
        if is_active not in {"0", "1"}:
            errors["is_active"] = "请选择账号状态。"
        if not errors:
            with write_transaction() as db:
                current = record_or_404(sql, user_id, db)
                loses_admin = current["role"] == "admin" and current["is_active"] and (
                    role != "admin" or is_active == "0"
                )
                if user_id == g.user["id"] and (role != "admin" or is_active == "0"):
                    errors["role"] = "当前登录的管理员不能停用自己的账号或取消自己的管理权限。"
                elif loses_admin and db.execute(
                    "SELECT COUNT(*) FROM users WHERE role='admin' AND is_active=1"
                ).fetchone()[0] <= 1:
                    errors["role"] = "系统至少需要保留一个启用的管理员账号。"
                else:
                    db.execute("UPDATE users SET display_name=?, role=?, is_active=? WHERE id=?",
                               (values["display_name"], role, is_active, user_id))
            if not errors:
                flash("用户资料已保存。", "success")
                return redirect(url_for("admin.users"))
    return render_template("admin_portal/user_form.html", existing=existing, values=values, errors=errors), (400 if errors else 200)


@bp.get("/bookings")
def bookings():
    filters = Filters()
    filters.search("b.number", "u.username", "b.contact", "s.name")
    filters.equals("status", "b.status", STATUSES)
    day = filters.get("visit_date", limit=10)
    date_invalid = False
    if day:
        try:
            if date.fromisoformat(day).isoformat() != day:
                raise ValueError
        except ValueError:
            date_invalid = True
        else:
            filters.where.append("ss.visit_date = ?")
            filters.params.append(day)
    return page("bookings", filters, BOOKING_SELECT, "b.id DESC", statuses=STATUSES, date_invalid=date_invalid)


def label_values(booking):
    labels = {field["name"]: field["label"] for field in json.loads(booking["fields"])}
    values = get_db().execute(
        "SELECT field_name, value FROM booking_values WHERE booking_id=? ORDER BY field_name",
        (booking["id"],),
    )
    return [(labels.get(item["field_name"], item["field_name"]), item["value"]) for item in values]


def allowed_actions(booking):
    current = now()
    start = datetime.fromisoformat(f"{booking['visit_date']}T{booking['start_time']}")
    finish = datetime.fromisoformat(f"{booking['visit_date']}T{booking['end_time']}")
    if booking["status"] == "待确认":
        return [("confirm", "确认预约")] * (current < start) + [("reject", "驳回申请")]
    if booking["status"] == "已确认" and current >= finish:
        return [("complete", "标记为已完成")]
    return []


@bp.get("/bookings/<number>")
def booking_detail(number):
    booking = record_or_404(BOOKING_SELECT + " WHERE b.number=?", number)
    events = get_db().execute("""
        SELECT e.status, e.created_at, u.display_name
        FROM booking_events e JOIN users u ON u.id=e.actor_id
        WHERE e.booking_id=? ORDER BY e.id DESC
    """, (booking["id"],)).fetchall()
    return render_template(
        "admin_portal/booking_detail.html", booking=booking, values=label_values(booking),
        events=events, actions=allowed_actions(booking),
    )


@bp.post("/bookings/<number>/action")
def booking_action(number):
    record_or_404("SELECT id FROM bookings WHERE number=?", number)
    action = request.form.get("action", "")
    if action not in {"confirm", "reject", "complete"}:
        abort(400)
    try:
        transition(number, g.user["id"], action)
    except BookingError as exc:
        flash(str(exc), "error")
    else:
        flash("预约状态已更新。", "success")
    return redirect(url_for("admin.booking_detail", number=number))


@bp.get("/reviews")
def reviews():
    filters = Filters()
    filters.search("r.body", "u.username", "s.name", "b.number")
    filters.equals("rating", "r.rating", ("1", "2", "3", "4", "5"))
    filters.equals("is_visible", "r.is_visible", ("0", "1"))
    return page("reviews", filters, REVIEW_SELECT, "r.id DESC")


@bp.get("/reviews/<int:review_id>")
def review_detail(review_id):
    review = record_or_404(REVIEW_SELECT + " WHERE r.id=?", review_id)
    return render_template("admin_portal/review_detail.html", review=review)


@bp.post("/reviews/<int:review_id>/visibility")
def review_visibility(review_id):
    is_visible = request.form.get("is_visible")
    if is_visible not in {"0", "1"}:
        abort(400)
    with write_transaction() as db:
        record_or_404("SELECT id FROM reviews WHERE id=?", review_id, db)
        db.execute("UPDATE reviews SET is_visible=? WHERE id=?", (is_visible, review_id))
    flash("评价已恢复公开。" if is_visible == "1" else "评价已隐藏。", "success")
    return redirect(url_for("admin.review_detail", review_id=review_id))
