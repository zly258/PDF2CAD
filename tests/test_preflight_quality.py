# -*- coding: utf-8 -*-
"""预检、公制比例标注、质量报告与空格恢复测试。"""
import unittest

from pdf2cad.core.encoding import restore_english_spacing
from pdf2cad.core.preflight import detect_metric_scale_labels, format_quality_report


class TestScaleLabels(unittest.TestCase):
    def test_metric_labels(self):
        labels = detect_metric_scale_labels(
            [{"text": "1:144@A4"}, {"text": "比例 1:50"}, {"text": "ESCALA 2 : 1"}]
        )
        factors = {round(v["factor"], 3) for v in labels}
        self.assertIn(144.0, factors)
        self.assertIn(50.0, factors)
        self.assertIn(0.5, factors)

    def test_time_not_scale(self):
        self.assertEqual(detect_metric_scale_labels([{"text": "12:30"}]), [])

    def test_imperial_not_matched(self):
        self.assertEqual(detect_metric_scale_labels([{"text": "1/4\"=1'-0\""}]), [])


class TestSpacing(unittest.TestCase):
    def test_long_text(self):
        self.assertEqual(
            restore_english_spacing("THESEDRAWINGSAREFREEFORYOUTOSHARE"),
            "THESE DRAWINGS ARE FREE FOR YOU TO SHARE",
        )
        self.assertEqual(restore_english_spacing("1STFLOORPLAN"), "1ST FLOOR PLAN")

    def test_model_code_untouched(self):
        self.assertEqual(restore_english_spacing("Q235A"), "Q235A")
        self.assertEqual(restore_english_spacing("CONDENSED_LABEL"), "CONDENSED_LABEL")


class TestQualityReport(unittest.TestCase):
    def test_format(self):
        stats = {
            "preflight": [{
                "page": 1, "classification": "mixed_bitmap_dominant",
                "expectation": "位图为主", "strokes": 12, "chars": 131,
                "images": 1, "image_coverage": 0.62,
            }],
            "quality": {
                "entities_total": 36, "dimensions": 0, "texts": 22,
                "scale_mm_per_pt": 0.3528, "scale_source": "paper",
                "scale_confidence": "low", "dropped": {"cid_groups_skipped": 1},
            },
            "warnings": ["位图覆盖率约 62%"],
        }
        text = format_quality_report(stats)
        self.assertIn("mixed_bitmap_dominant", text)
        self.assertIn("警告", text)


if __name__ == "__main__":
    unittest.main()


class TestImprovement2(unittest.TestCase):
    def test_spacing_does_not_split_normal_words(self):
        self.assertEqual(restore_english_spacing("fabricator"), "fabricator")
        self.assertEqual(
            restore_english_spacing("the fabricator shall submit application"),
            "the fabricator shall submit application",
        )
        self.assertEqual(
            restore_english_spacing("THESEDRAWINGSAREFREEFORYOUTOSHARE"),
            "THESE DRAWINGS ARE FREE FOR YOU TO SHARE",
        )
        self.assertEqual(restore_english_spacing("1STFLOORPLAN"), "1ST FLOOR PLAN")
