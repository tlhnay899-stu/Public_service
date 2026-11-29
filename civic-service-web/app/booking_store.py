"""Persistent appointment workflow used by the citizen and administration pages."""

import json
import re
from datetime import date, datetime, time, timedelta

from flask import current_app

from app.database import get_db, write_transaction
from app.modules.bookings import BookingError

_FIRST_DAY = 1
_LAST_DAY = 14
_PENDING = "待确认"
_CONFIRMED = "已确认"
_ACTIVE = (_PENDING, _CONFIRMED)
_ACTIONS = {
    "confirm": ("admin", (_PENDING,), _CONFIRMED),
    "reject": ("admin", (_PENDING,), "已拒绝"),
    "cancel": ("citizen", _ACTIVE, "已取消"),
    "complete": ("admin", (_CONFIRMED,), "已完成"),
}


def now():
    """Return the local clock, optionally replaced for deterministic tests."""
    provider = current_app.config.get("NOW_PROVIDER") or datetime.now
    return provider()


def _bookable_service(db, service_id):
    service = db.execute(
        "SELECT * FROM services WHERE id = ? AND is_active = 1", (service_id,),
    ).fetchone()
    if service is None:
        raise BookingError("unknown_service", "服务不存在或已下架。")
    if not service["is_bookable"]:
        raise BookingError("not_bookable", "该服务暂不可预约。")
    return service


def _visit_date(value):
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            parsed = date.fromisoformat(value)
            if parsed.isoformat() == value:
                return parsed
        except ValueError:
            pass
    raise BookingError("invalid_date", "请选择有效的预约日期。")


def _schedule_on(db, service_id, value, today):
    service = _bookable_service(db, service_id)
    visit_date = _visit_date(value)
    if not _FIRST_DAY <= (visit_date - today).days <= _LAST_DAY:
        raise BookingError("date_out_of_range", "请选择明天起 14 天内的日期。")
    if visit_date.weekday() not in json.loads(service["weekdays"]):
        raise BookingError("closed_day", "该服务在所选日期不开放。")
    return service, visit_date


def _end(start, visit_date, duration):
    begins = datetime.combine(visit_date, time.fromisoformat(start))
    ends = begins + timedelta(minutes=duration)
    if ends.date() != visit_date:
        raise BookingError("invalid_slot", "该时段设置有误，请选择其他时段。")
    return ends.strftime("%H:%M")


def available_dates(service_id):
    service = _bookable_service(get_db(), service_id)
    weekdays = set(json.loads(service["weekdays"]))
    today = now().date()
    dates = (today + timedelta(days=offset) for offset in range(_FIRST_DAY, _LAST_DAY + 1))
    return [visit_date.isoformat() for visit_date in dates if visit_date.weekday() in weekdays]


def available_slots(service_id, visit_date, user_id=None):
    db = get_db()
    service, day = _schedule_on(db, service_id, visit_date, now().date())
    snapshots = {
        row["start_time"]: row
        for row in db.execute(
            """
            SELECT sl.start_time, sl.end_time, sl.capacity,
                   COUNT(CASE WHEN b.status IN (?, ?) THEN 1 END) AS occupied,
                   MAX(CASE WHEN b.user_id = ? THEN 1 ELSE 0 END) AS booked
            FROM service_slots sl
            LEFT JOIN bookings b ON b.slot_id = sl.id
            WHERE sl.service_id = ? AND sl.visit_date = ?
            GROUP BY sl.id
            """,
            (*_ACTIVE, user_id, service_id, day.isoformat()),
        )
    }
    slots = []
    for start in json.loads(service["times"]):
        snapshot = snapshots.get(start)
        if snapshot is None:
            slots.append({
                "start": start, "end": _end(start, day, service["duration"]),
                "remaining": service["capacity"], "booked": False,
            })
        else:
            slots.append({
                "start": start, "end": snapshot["end_time"],
                "remaining": snapshot["capacity"] - snapshot["occupied"],
                "booked": bool(snapshot["booked"]),
            })
    return slots


def _validate_fields(service, fields):
    values = []
    for field in json.loads(service["fields"]):
        name, label = field["name"], field["label"]
        value = fields.get(name, "").strip()
        options = field.get("options") or []
        if (field["required"] and not value) or (value and options and value not in options):
            raise BookingError(f"invalid_{name}", f"请填写有效的{label}。")
        if not options and len(value) > 80:
            raise BookingError(f"invalid_{name}", f"{label}最多 80 个字符。")
        if value:
            values.append((name, value))
    return values


def _get_or_create_slot(db, service, visit_date, slot):
    service_id = service["id"]
    row = db.execute(
        "SELECT id, capacity FROM service_slots WHERE service_id = ? AND visit_date = ? AND start_time = ?",
        (service_id, visit_date.isoformat(), slot),
    ).fetchone()
    if row is not None:
        return row["id"], row["capacity"]

    result = db.execute(
        """
        INSERT INTO service_slots (service_id, visit_date, start_time, end_time, capacity)
        VALUES (?, ?, ?, ?, ?)
        """,
        (service_id, visit_date.isoformat(), slot, _end(slot, visit_date, service["duration"]), service["capacity"]),
    )
    return result.lastrowid, service["capacity"]


def _record_event(db, booking_id, actor_id, status, timestamp):
    db.execute(
        "INSERT INTO booking_events (booking_id, actor_id, status, created_at) VALUES (?, ?, ?, ?)",
        (booking_id, actor_id, status, timestamp),
    )


def submit(user_id, service_id, visit_date, slot, contact, phone, fields, notes=""):
    """Validate and persist an appointment, returning its receipt number."""
    contact, phone, notes = contact.strip(), phone.strip(), notes.strip()
    if not 1 <= len(contact) <= 24:
        raise BookingError("invalid_contact", "联系人须为 1 至 24 个字符。")
    if re.fullmatch(r"1[0-9]{10}", phone) is None:
        raise BookingError("invalid_phone", "请填写以 1 开头的 11 位手机号。")
    if len(notes) > 120:
        raise BookingError("invalid_notes", "补充说明最多 120 个字符。")

    with write_transaction() as db:
        clock = now()
        user = db.execute(
            "SELECT role FROM users WHERE id = ? AND is_active = 1", (user_id,),
        ).fetchone()
        if user is None or user["role"] != "citizen":
            raise BookingError("user_required", "请使用市民账号登录后预约。")

        service, day = _schedule_on(db, service_id, visit_date, clock.date())
        if slot not in json.loads(service["times"]):
            raise BookingError("invalid_slot", "请选择开放的预约时段。")
        values = _validate_fields(service, fields)
        slot_id, capacity = _get_or_create_slot(db, service, day, slot)
        counts = db.execute(
            """
            SELECT COUNT(CASE WHEN status IN (?, ?) THEN 1 END) AS occupied,
                   COUNT(CASE WHEN user_id = ? THEN 1 END) AS duplicate
            FROM bookings WHERE slot_id = ?
            """,
            (*_ACTIVE, user_id, slot_id),
        ).fetchone()
        if counts["duplicate"]:
            raise BookingError("duplicate", "同一账号已预约该服务和时段。")
        if counts["occupied"] >= capacity:
            raise BookingError("slot_full", "该时段已约满，请选择其他时段。")

        booking_id = db.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM bookings").fetchone()[0]
        number = f"YM-{booking_id:04d}"
        timestamp = clock.isoformat(timespec="seconds")
        db.execute(
            """
            INSERT INTO bookings (id, number, user_id, slot_id, contact, phone, notes, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (booking_id, number, user_id, slot_id, contact, phone, notes, _PENDING, timestamp, timestamp),
        )
        db.executemany(
            "INSERT INTO booking_values (booking_id, field_name, value) VALUES (?, ?, ?)",
            ((booking_id, name, value) for name, value in values),
        )
        _record_event(db, booking_id, user_id, _PENDING, timestamp)
    return number


def transition(number, actor_id, action):
    """Apply an allowed action and record who changed the status."""
    spec = _ACTIONS.get(action)
    if spec is None:
        raise BookingError("invalid_transition", "不支持这个预约操作。")
    role, source_statuses, next_status = spec

    with write_transaction() as db:
        clock = now()
        actor = db.execute(
            "SELECT role FROM users WHERE id = ? AND is_active = 1", (actor_id,),
        ).fetchone()
        if actor is None or actor["role"] != role:
            raise BookingError("forbidden", "当前账号没有这项操作权限。")

        booking = db.execute(
            """
            SELECT b.id, b.user_id, b.status, sl.visit_date, sl.start_time, sl.end_time
            FROM bookings b JOIN service_slots sl ON sl.id = b.slot_id WHERE b.number = ?
            """,
            (number,),
        ).fetchone()
        if booking is None or (role == "citizen" and booking["user_id"] != actor_id):
            raise BookingError("not_found", "预约记录不存在。")
        if booking["status"] not in source_statuses:
            raise BookingError("invalid_transition", "预约状态已变化，请刷新后再操作。")

        if action in {"confirm", "cancel"} and clock >= datetime.fromisoformat(
            f"{booking['visit_date']}T{booking['start_time']}"
        ):
            raise BookingError("invalid_transition", "预约时段已开始，不能确认或取消。")
        if action == "complete" and clock < datetime.fromisoformat(
            f"{booking['visit_date']}T{booking['end_time']}"
        ):
            raise BookingError("invalid_transition", "预约时段结束后才可标记为已完成。")

        timestamp = clock.isoformat(timespec="seconds")
        db.execute(
            "UPDATE bookings SET status = ?, updated_at = ? WHERE id = ?",
            (next_status, timestamp, booking["id"]),
        )
        _record_event(db, booking["id"], actor_id, next_status, timestamp)
    return next_status
