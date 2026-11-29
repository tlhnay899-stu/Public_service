"""服务分类、查询和事项详情模块。"""

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class BookingField:
    name: str
    label: str
    required: bool
    options: tuple[str, ...] = ()


@dataclass(frozen=True)
class Schedule:
    weekdays: frozenset[int]
    times: tuple[str, ...]
    duration: int
    capacity: int
    fields: tuple[BookingField, ...]


@dataclass(frozen=True)
class Service:
    id: str
    name: str
    category: str
    description: str
    requirements: tuple[str, ...]
    steps: tuple[str, ...]
    location: str | None = None
    hours: str | None = None
    schedule: Schedule | None = None

    @property
    def bookable(self) -> bool:
        return self.schedule is not None


def _load_services() -> dict[str, Service]:
    """读取实验一原型的服务样例，并固定列表顺序。"""
    data_file = Path(__file__).with_name("services.json")
    records = json.loads(data_file.read_text(encoding="utf-8"))
    services = {}
    for row in records:
        row["requirements"] = tuple(row["requirements"])
        row["steps"] = tuple(row["steps"])
        schedule = row.get("schedule")
        if schedule is not None:
            row["schedule"] = Schedule(
                # 原型使用 JavaScript 星期编号，周日为 0。
                weekdays=frozenset((day - 1) % 7 for day in schedule["weekdays"]),
                times=tuple(schedule["times"]),
                duration=schedule["duration"],
                capacity=schedule["capacity"],
                fields=tuple(
                    BookingField(field["name"], field["label"], field["required"], tuple(field.get("options", ())))
                    for field in schedule["fields"]
                ),
            )
        item = Service(**row)
        services[item.id] = item
    return services


_SERVICES = _load_services()


def search_services(keyword: str = "", category: str = "", method: str = "") -> tuple[Service, ...]:
    """按原型顺序返回同时满足关键词、分类和办理方式的服务。"""
    keyword = keyword.strip().casefold()
    category = category.strip()
    bookable = {"book": True, "guide": False}.get(method)
    return tuple(
        item for item in _SERVICES.values()
        if (not category or item.category == category)
        and (bookable is None or item.bookable == bookable)
        and keyword in f"{item.name} {item.description} {item.category}".casefold()
    )


def get_service(service_id: str) -> Service | None:
    """按服务编号读取详情。空编号或未知编号返回 None。"""
    return _SERVICES.get(service_id)
