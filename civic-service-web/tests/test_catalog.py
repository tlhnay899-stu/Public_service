import unittest

from app.modules.catalog import get_service, search_services


class CatalogTests(unittest.TestCase):
    def test_blank_filters_return_all_prototype_services(self):
        self.assertEqual(len(search_services("  ", "  ")), 19)

    def test_keyword_matches_name_description_and_category(self):
        self.assertEqual([s.id for s in search_services("  挂号  ")], ["registration"])
        self.assertEqual([s.id for s in search_services("实时到站")], ["bus"])
        self.assertEqual(len(search_services("健康医疗")), 3)

    def test_category_and_method_are_combined_with_keyword(self):
        matches = search_services("挂号", "健康医疗", "book")
        self.assertEqual([s.id for s in matches], ["registration"])
        self.assertEqual(search_services("挂号", "公共交通", "book"), ())
        self.assertEqual(search_services("挂号", "健康医疗", "guide"), ())
        self.assertEqual([s.id for s in search_services("公交", method="guide")], ["bus"])

    def test_unknown_keyword_or_category_returns_empty(self):
        self.assertEqual(search_services("无此事项"), ())
        self.assertEqual(search_services(category="无此分类"), ())

    def test_unknown_method_uses_all_methods(self):
        self.assertEqual(search_services(method="other"), search_services())

    def test_detail_includes_requirements_and_booking_flag(self):
        service = get_service("registration")
        self.assertEqual(service.name, "门诊预约挂号")
        self.assertEqual(service.category, "健康医疗")
        self.assertTrue(service.requirements)
        self.assertTrue(service.steps)
        self.assertTrue(service.bookable)
        self.assertFalse(get_service("bus").bookable)

    def test_blank_or_unknown_id_has_no_detail(self):
        for service_id in ("", "missing"):
            with self.subTest(service_id=service_id):
                self.assertIsNone(get_service(service_id))
