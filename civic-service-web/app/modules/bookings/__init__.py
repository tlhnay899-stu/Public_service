"""预约申请和状态查询模块。"""

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from threading import Lock

from app.modules.catalog import Schedule, get_service


class BookingError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Slot:
    start: str
    end: str
    remaining: int


@dataclass(frozen=True)
class Booking:
    id: str
    user_id: str
    service_id: str
    visit_date: date
    slot: str
    contact: str
    phone: str
    fields: tuple[tuple[str, str], ...]
    notes: str
    status: str = "待确认"


class BookingService:
    """构造本轮的预约规则，记录保存在当前实例中。"""

    def __init__(self, today: Callable[[], date] = date.today):
        self._today = today
        self._records: list[Booking] = []
        self._lock = Lock()

    def _schedule_on(self, service_id: str, visit_date: date) -> Schedule:
        service = get_service(service_id)
        if service is None:
            raise BookingError("unknown_service", "服务不存在。")
        if service.schedule is None:
            raise BookingError("not_bookable", "该服务暂不可预约。")
        if not 1 <= (visit_date - self._today()).days <= 14:
            raise BookingError("date_out_of_range", "请选择明天起 14 天内的日期。")
        if visit_date.weekday() not in service.schedule.weekdays:
            raise BookingError("closed_day", "该服务在所选日期不开放。")
        return service.schedule

    def get_slots(self, service_id: str, visit_date: date) -> tuple[Slot, ...]:
        """查询当天各开放时段及剩余名额。"""
        schedule = self._schedule_on(service_id, visit_date)
        used = dict.fromkeys(schedule.times, 0)
        with self._lock:
            for record in self._records:
                if record.service_id == service_id and record.visit_date == visit_date:
                    used[record.slot] += 1

        slots = []
        for start in schedule.times:
            finish = datetime.combine(visit_date, time.fromisoformat(start)) + timedelta(minutes=schedule.duration)
            slots.append(Slot(start, finish.strftime("%H:%M"), schedule.capacity - used[start]))
        return tuple(slots)

    def submit(
        self, *, user_id: str, service_id: str, visit_date: date, slot: str,
        contact: str, phone: str, fields: Mapping[str, str], notes: str = "",
    ) -> Booking:
        """重新核验提交时的预约条件，成功后生成预约记录。"""
        if not user_id.strip():
            raise BookingError("user_required", "提交预约需要登录。")
        schedule = self._schedule_on(service_id, visit_date)
        if slot not in schedule.times:
            raise BookingError("invalid_slot", "请选择开放的预约时段。")

        contact, phone, notes = contact.strip(), phone.strip(), notes.strip()
        if not 1 <= len(contact) <= 24:
            raise BookingError("invalid_contact", "联系人须为 1 至 24 个字符。")
        if re.fullmatch(r"1[0-9]{10}", phone) is None:
            raise BookingError("invalid_phone", "请填写以 1 开头的 11 位手机号。")
        if len(notes) > 120:
            raise BookingError("invalid_notes", "补充说明最多 120 个字符。")
        details = self._validate_fields(schedule, fields)

        with self._lock:
            same_slot = [
                record for record in self._records
                if (record.service_id, record.visit_date, record.slot) == (service_id, visit_date, slot)
            ]
            if any(record.user_id == user_id for record in same_slot):
                raise BookingError("duplicate", "同一账号已预约该服务和时段。")
            if len(same_slot) >= schedule.capacity:
                raise BookingError("slot_full", "该时段已约满，请选择其他时段。")
            record = Booking(
                f"YM-{len(self._records) + 1:04d}", user_id, service_id, visit_date,
                slot, contact, phone, details, notes,
            )
            self._records.append(record)
            return record

    @staticmethod
    def _validate_fields(schedule: Schedule, fields: Mapping[str, str]) -> tuple[tuple[str, str], ...]:
        details = []
        for field in schedule.fields:
            value = fields.get(field.name, "").strip()
            if (field.required and not value) or (value and field.options and value not in field.options):
                raise BookingError(f"invalid_{field.name}", f"请填写有效的{field.label}。")
            if not field.options and len(value) > 80:
                raise BookingError(f"invalid_{field.name}", f"{field.label}最多 80 个字符。")
            if value:
                details.append((field.name, value))
        return tuple(details)

    def list_for_user(self, user_id: str) -> tuple[Booking, ...]:
        """按提交顺序取回指定用户的预约记录。"""
        with self._lock:
            return tuple(record for record in self._records if record.user_id == user_id)
