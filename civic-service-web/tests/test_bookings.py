import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from app.modules.bookings import BookingError, BookingService
from app.modules.catalog import search_services


class BookingTests(unittest.TestCase):
    def setUp(self):
        self.today = date(2026, 11, 29)
        self.first_day = self.today + timedelta(days=1)
        self.bookings = BookingService(today=lambda: self.today)
        self.request = dict(
            user_id="citizen-1", service_id="registration", visit_date=self.first_day,
            slot="08:30", contact="  小林  ", phone="13800000000",
            fields={"department": "全科门诊", "visitType": "初诊"},
        )

    def submit(self, **changes):
        return self.bookings.submit(**(self.request | changes))

    def assert_rejected(self, reason, **changes):
        with self.assertRaises(BookingError) as caught:
            self.submit(**changes)
        self.assertEqual(caught.exception.code, reason)

    def test_search_to_booking_receipt_and_personal_history(self):
        service, = search_services("挂号", "健康医疗", "book")
        available = self.bookings.get_slots(service.id, self.first_day)
        self.assertEqual(available[0].end, "08:50")
        record = self.submit(service_id=service.id, slot=available[0].start)
        self.assertEqual((record.id, record.status, record.contact), ("YM-0001", "待确认", "小林"))
        self.assertEqual(record.fields, (("department", "全科门诊"), ("visitType", "初诊")))
        self.assertEqual(self.bookings.list_for_user("citizen-1"), (record,))
        self.assertEqual(self.bookings.list_for_user("citizen-2"), ())

    def test_missing_identity_and_service_are_rejected(self):
        self.assert_rejected("user_required", user_id=" ")
        self.assert_rejected("unknown_service", service_id="missing")

    def test_guide_only_service_cannot_be_booked(self):
        self.assert_rejected("not_bookable", service_id="bus")

    def test_booking_window_accepts_day_1_and_day_14(self):
        # 周一 + 14 天仍为周一。使用同一日历基点独立验证上边界。
        self.today = date(2026, 11, 30)
        self.assertEqual(self.submit(visit_date=self.today + timedelta(days=1)).visit_date, date(2026, 12, 1))
        self.assertEqual(self.submit(visit_date=self.today + timedelta(days=14)).visit_date, date(2026, 12, 14))

    def test_booking_window_rejects_day_minus_1_day_0_and_day_15(self):
        for offset in (-1, 0, 15):
            with self.subTest(offset=offset):
                self.assert_rejected("date_out_of_range", visit_date=self.today + timedelta(days=offset))

    def test_closed_weekday_is_rejected(self):
        self.assert_rejected("closed_day", visit_date=date(2026, 12, 6))

    def test_first_and_last_registration_slots_are_accepted(self):
        self.assertEqual(self.submit(slot="08:30").slot, "08:30")
        self.assertEqual(self.submit(slot="15:00").slot, "15:00")

    def test_times_outside_or_between_available_slots_are_rejected(self):
        for slot in ("", "8:30", "08:29", "08:31", "12:00", "14:59", "15:01"):
            with self.subTest(slot=slot):
                self.assert_rejected("invalid_slot", slot=slot)

    def test_contact_length_boundaries(self):
        for length in (0, 25):
            with self.subTest(length=length):
                self.assert_rejected("invalid_contact", contact="林" * length)
        self.assertEqual(self.submit(contact="林").contact, "林")
        self.assertEqual(self.submit(contact="林" * 24, slot="09:10").contact, "林" * 24)

    def test_phone_length_and_ascii_digits(self):
        for phone in ("", "1380000000", "138000000000", "23800000000", "１3800000000", "1380000000A"):
            with self.subTest(phone=phone):
                self.assert_rejected("invalid_phone", phone=phone)
        self.assertEqual(self.submit().phone, "13800000000")

    def test_required_fields_and_allowed_options(self):
        for fields, reason in (
            ({"visitType": "初诊"}, "invalid_department"),
            ({"department": "未知科室", "visitType": "初诊"}, "invalid_department"),
            ({"department": "全科门诊"}, "invalid_visitType"),
            ({"department": "全科门诊", "visitType": "未知"}, "invalid_visitType"),
        ):
            with self.subTest(fields=fields):
                self.assert_rejected(reason, fields=fields)

    def test_notes_length_boundary(self):
        self.assert_rejected("invalid_notes", notes="字" * 121)
        self.assertEqual(self.submit(notes="字" * 120).notes, "字" * 120)

    def test_duplicate_does_not_create_another_record(self):
        first = self.submit()
        self.assert_rejected("duplicate", fields={"department": "口腔门诊", "visitType": "复诊"})
        next_record = self.submit(slot="09:10")
        self.assertEqual(next_record.id, "YM-0002")
        self.assertEqual(self.bookings.list_for_user("citizen-1"), (first, next_record))

    def test_capacity_updates_remaining_and_rejects_fourth_user(self):
        for i in range(1, 4):
            self.submit(user_id=f"citizen-{i}")
            slot = self.bookings.get_slots("registration", self.first_day)[0]
            self.assertEqual(slot.remaining, 3 - i)
        self.assert_rejected("slot_full", user_id="citizen-4")
        self.assertEqual(self.bookings.list_for_user("citizen-4"), ())

    def test_concurrent_submissions_cannot_overbook(self):
        def submit_as(index):
            try:
                return self.submit(user_id=f"citizen-{index}").id
            except BookingError as error:
                return error.code

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(submit_as, range(4)))
        self.assertCountEqual(results, ["YM-0001", "YM-0002", "YM-0003", "slot_full"])

    def test_rejected_input_does_not_consume_number_or_capacity(self):
        self.assert_rejected("invalid_phone", phone="bad")
        self.assertEqual(self.bookings.get_slots("registration", self.first_day)[0].remaining, 3)
        self.assertEqual(self.submit().id, "YM-0001")
