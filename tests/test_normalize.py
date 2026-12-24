from __future__ import annotations

import unittest

from helpers import SRC  # noqa: F401 — 确保 src 在 sys.path
from job_scope.normalize import (
    classify_role, clean_text, extract_skills, hit_type, is_anonymous_company, normalize_company, normalize_degree,
    parse_salary, salary_band, split_location,
)


class SalaryParsingTests(unittest.TestCase):
    def test_monthly_range_with_extra_months(self):
        s = parse_salary("20-35K·16薪")
        self.assertEqual(s["status"], "ok")
        self.assertEqual((s["min_k"], s["max_k"], s["mid_k"]), (20.0, 35.0, 27.5))
        self.assertEqual(s["months"], 16)
        self.assertEqual(s["annual_k"], 440.0)

    def test_plain_monthly_range(self):
        s = parse_salary("15-25K")
        self.assertEqual(s["status"], "ok")
        self.assertEqual(s["mid_k"], 20.0)
        self.assertIsNone(s["months"])
        self.assertIsNone(s["annual_k"])

    def test_mixed_chinese_units(self):
        s = parse_salary("8千-1.2万")
        self.assertEqual(s["status"], "ok")
        self.assertEqual((s["min_k"], s["max_k"]), (8.0, 12.0))

    def test_yuan_per_month(self):
        s = parse_salary("8000-12000元/月")
        self.assertEqual(s["status"], "ok")
        self.assertEqual((s["min_k"], s["max_k"]), (8.0, 12.0))

    def test_annual_wan_is_converted_to_monthly(self):
        s = parse_salary("20-30万/年")
        self.assertEqual(s["status"], "ok")
        self.assertAlmostEqual(s["min_k"], 16.67, places=2)
        self.assertEqual(s["max_k"], 25.0)
        self.assertAlmostEqual(s["mid_k"], 20.83, places=2)
        self.assertEqual(s["months"], 12)
        self.assertEqual(s["annual_k"], round(s["mid_k"] * 12, 2))

    def test_negotiable_and_daily_are_not_monthly(self):
        self.assertEqual(parse_salary("面议")["status"], "negotiable")
        self.assertIsNone(parse_salary("面议")["mid_k"])
        self.assertEqual(parse_salary("200-300元/天")["status"], "daily_hourly")
        self.assertIsNone(parse_salary("200-300元/天")["mid_k"])

    def test_missing_and_garbage(self):
        self.assertEqual(parse_salary("")["status"], "missing")
        self.assertEqual(parse_salary("薪资有竞争力")["status"], "unparsed")
        self.assertIsNone(parse_salary(None)["mid_k"])

    def test_salary_bands(self):
        self.assertEqual(salary_band(None), "未知")
        self.assertEqual(salary_band(14.9), "15K以下")
        self.assertEqual(salary_band(15), "15–25K")
        self.assertEqual(salary_band(25), "25–35K")
        self.assertEqual(salary_band(35), "35–50K")
        self.assertEqual(salary_band(50), "50K以上")


class TextAndLocationTests(unittest.TestCase):
    def test_chinese_punctuation_is_preserved(self):
        self.assertEqual(clean_text("负责后台开发，使用 Java、MySQL（高并发）。"), "负责后台开发，使用 Java、MySQL（高并发）。")

    def test_company_normalization(self):
        self.assertEqual(normalize_company(" 腾讯科技（成都）有限公司 "), "腾讯科技(成都)有限公司")
        self.assertEqual(normalize_company("OPPO 广东"), "oppo广东")

    def test_location_split(self):
        self.assertEqual(split_location("成都·高新区"), ("成都", "高新区"))
        self.assertEqual(split_location("成都市-武侯区"), ("成都", "武侯区"))
        self.assertEqual(split_location("上海·浦东新区"), ("上海", "浦东新区"))
        self.assertEqual(split_location("北京"), ("北京", ""))
        self.assertEqual(split_location(""), ("", ""))

    def test_skills_use_existing_then_description_fallback(self):
        self.assertEqual(extract_skills(["Java", "MySQL", "java"], "后端开发", ""), ["Java", "MySQL"])
        got = extract_skills([], "Python开发工程师", "熟悉 FastAPI、MySQL 与 Docker，了解大模型 RAG。")
        self.assertIn("Python", got)
        self.assertIn("MySQL", got)
        self.assertIn("Docker", got)


class RoleClassificationTests(unittest.TestCase):
    def test_expected_categories(self):
        cases = {
            "高级软件开发工程师": "软件开发（通用）",
            "Java开发工程师": "后端/服务端",
            "后台开发工程师（Go方向）": "后端/服务端",
            "前端开发工程师（Vue）": "前端/客户端",
            "移动端开发工程师": "前端/客户端",
            "全栈开发工程师": "全栈",
            "测试开发工程师": "测试/质量",
            "高级算法工程师": "AI/算法",
            "高级计算机视觉工程师": "AI/算法",
            "数据开发工程师": "数据开发",
            "腾讯云DataBuddy-数据工程平台研发专家": "数据开发",
            "嵌入式软件开发工程师": "嵌入式/系统",
            "运维开发工程师": "运维/安全",
        }
        for title, expected in cases.items():
            with self.subTest(title=title):
                self.assertEqual(classify_role(title, ""), expected)

    def test_non_dev_roles_are_not_software_dev(self):
        for title in ("软件产品经理", "销售工程师（商用显示-教育行业）", "成像光学工程师-投影仪", "测试工艺工程师", "整机项目经理"):
            with self.subTest(title=title):
                self.assertEqual(classify_role(title, ""), "非研发/其他")

    def test_core_hit_is_strict_title_contains_software_development(self):
        self.assertEqual(hit_type("软件开发工程师（腾讯云后台方向）"), "core")
        self.assertEqual(hit_type("Java开发工程师"), "related")
        self.assertEqual(hit_type("高级算法工程师"), "related")

    def test_multiplatform_keywords_and_degree_synonyms(self):
        self.assertEqual(classify_role("AI Agent 应用工程师", ""), "AI/算法")
        self.assertEqual(classify_role("AI 全栈开发工程师", ""), "全栈")
        self.assertEqual(classify_role("JAVA开发工程师（电商/交易结算/订单优先）", ""), "后端/服务端")
        self.assertEqual(classify_role("Java技术经理", ""), "后端/服务端")
        self.assertEqual(hit_type("Java开发工程师", "Java"), "core")
        self.assertEqual(hit_type("JavaScript开发工程师", "Java"), "related")
        self.assertEqual(hit_type("AI全栈开发工程师", "AI"), "core")
        self.assertEqual(hit_type("维护AIX系统", "AI"), "related")
        self.assertEqual(normalize_degree("统招本科"), "本科")
        self.assertEqual(normalize_degree("本科及以上"), "本科")
        self.assertEqual(normalize_degree("学历不限"), "学历不限")
        self.assertEqual(normalize_degree(""), "未注明")
        self.assertTrue(is_anonymous_company("匿名/猎头岗位（猎聘）"))
        self.assertFalse(is_anonymous_company("某公司"))


if __name__ == "__main__":
    unittest.main()
