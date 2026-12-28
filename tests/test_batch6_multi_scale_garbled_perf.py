# -*- coding: utf-8 -*-
"""第四轮 B：多比例页主导比例、乱码（日其期/U+FFFD）、预检比例口径、OCR rec-only 性能。"""
import os
import unittest

from pdf2cad.core.annotations import assemble_all_annotations
from pdf2cad.core.config import EngineConfig
from pdf2cad.core.encoding import format_cad_text, sanitize_layer_name
from pdf2cad.core.preflight import (
    detect_metric_scale_labels,
    format_quality_report,
    preflight_pdf,
    select_dominant_scale_label,
)
from pdf2cad.ocr.recognizer import UniversalTextRecognizer

_CN_SAMPLES = os.path.expanduser(
    "~/workspace/open-source-intro-work/pdf2cad-samples-cn"
)


def _txt(text, x, y, font_h=10.0):
    return {
        "text": text, "x": x, "y": y, "end_x": x + font_h * len(text),
        "end_y": y, "cx": x + font_h, "cy": y + font_h / 2,
        "font_h": font_h, "angle": 0.0, "layer": "0", "aci": 7,
        "stream_pos": 0,
    }


class TestDominantScale(unittest.TestCase):
    def test_font_area_breaks_count_tie(self):
        # 僧寮剖面页实测：1:65×2 大字(17.5pt) vs 1:20×2/1:30×1 小字
        labels = detect_metric_scale_labels([
            _txt("1:65", 0, 0, 17.5), _txt("1:65", 100, 0, 17.5),
            _txt("1:20", 0, 50, 6.9), _txt("1:20", 50, 50, 6.9),
            _txt("1:30", 100, 50, 7.4),
        ])
        chosen, reason = select_dominant_scale_label(labels)
        self.assertEqual(chosen["label"], "1:65")
        self.assertIn("字高", reason)

    def test_count_tie_without_font_picks_main_view(self):
        labels = detect_metric_scale_labels(
            [{"text": "1:20"}, {"text": "1:20"}, {"text": "1:65"}, {"text": "1:65"}]
        )
        chosen, _ = select_dominant_scale_label(labels)
        self.assertEqual(chosen["label"], "1:65")

    def test_assemble_applies_dominant_multi_scale_with_warning(self):
        texts = [
            _txt("1:65", 0, 0, 17.5), _txt("1:65", 200, 0, 17.5),
            _txt("1:20", 0, 100, 6.9), _txt("1:20", 100, 100, 6.9),
            _txt("1:30", 200, 100, 7.4),
        ]
        rec = UniversalTextRecognizer(EngineConfig())
        info = {}
        *_, auto_scale = assemble_all_annotations(
            [], [], texts, rec, page_size_pt=(1684, 1191), scale_info_out=info
        )
        self.assertAlmostEqual(auto_scale, 65 * 25.4 / 72.0, places=4)
        self.assertEqual(info["scale_label_applied"], "1:65")
        self.assertEqual(info["scale_source"], "metric_scale_label_dominant_multi")
        self.assertTrue(info["scale_multi"])
        self.assertEqual(info["scale_confidence"], "low")
        self.assertTrue(any("多比例页" in w and "1:65" in w
                            for w in info["scale_warnings"]))

    def test_quality_report_prominent_multi(self):
        stats = {"quality": {
            "entities_total": 10, "dimensions": 0, "texts": 3,
            "scale_mm_per_pt": 22.93, "scale_source": "metric_scale_label_dominant_multi",
            "scale_confidence": "low", "scale_label_applied": "1:65",
            "scale_labels": [{"label": "1:65", "count": 2},
                             {"label": "1:20", "count": 2}],
            "dropped": {},
        }, "warnings": []}
        text = format_quality_report(stats)
        self.assertIn("⚠ 多比例页", text)
        self.assertIn("1:65", text)


class TestGarbledText(unittest.TestCase):
    def test_fffd_stripped_from_cad_text(self):
        self.assertEqual(format_cad_text("��顶格栅"), "顶格栅")
        self.assertEqual(format_cad_text("屋�顶"), "屋顶")
        self.assertNotIn("FFFD", format_cad_text("�"))
        self.assertEqual(sanitize_layer_name("图�层"), "图层")

    def test_overlap_dedupe(self):
        box_a = (7.0, 125.0, 17.0, 100.0)
        box_b = (85.0, 167.0, 15.0, 108.0)
        entries = [(box_a, "日其", 0.953), (box_b, "期", 0.999)]
        kept = UniversalTextRecognizer._dedupe_overlapping_entries(entries)
        self.assertEqual([e[1] for e in kept], ["期"])
        # 不重叠的分箱保留
        entries2 = [((0.0, 50.0, 0.0, 80.0), "进水", 0.98),
                    ((100.0, 150.0, 0.0, 80.0), "DN80", 0.97)]
        self.assertEqual(
            len(UniversalTextRecognizer._dedupe_overlapping_entries(entries2)), 2
        )


class _RecOnlyMockOCR:
    """记录调用形态：rec-only(kwargs) 返回整行，完整管线返回重叠分箱。"""

    def __init__(self, rec_txt="日期", rec_conf=0.999):
        self.calls = []
        self.rec_txt = rec_txt
        self.rec_conf = rec_conf

    def __call__(self, img, use_det=None, use_cls=None, use_rec=None):
        self.calls.append((use_det, use_cls))
        if use_det is False:
            return ([[self.rec_txt, self.rec_conf]], None)
        box_a = [[7.0, 17.0], [125.0, 17.0], [125.0, 100.0], [7.0, 100.0]]
        box_b = [[85.0, 15.0], [167.0, 15.0], [167.0, 108.0], [85.0, 108.0]]
        return ([[box_a, "日其", 0.953], [box_b, "期", 0.999]], None)


class TestRecOnlyOCR(unittest.TestCase):
    def _strokes(self):
        # 宽 17 高 10 的两字簇笔画（aspect=1.7）
        strokes = []
        for x0 in (0.0, 9.0):
            strokes += [
                [(x0, 10.0), (x0 + 8.0, 10.0)],
                [(x0 + 4.0, 0.0), (x0 + 4.0, 10.0)],
                [(x0, 0.0), (x0 + 8.0, 0.0)],
            ]
        return strokes

    def test_rec_only_avoids_det_split_duplicate(self):
        rec = UniversalTextRecognizer(EngineConfig())
        mock = _RecOnlyMockOCR()
        rec.get_rapid_ocr = lambda: mock
        info = rec.recognize_cluster_with_fidelity(self._strokes())
        self.assertEqual(info["text"], "日期")
        self.assertEqual(mock.calls, [(False, False)])  # 只调 rec-only，未跑 det

    def test_rec_only_low_conf_falls_back_to_det(self):
        rec = UniversalTextRecognizer(EngineConfig())
        mock = _RecOnlyMockOCR(rec_conf=0.50)
        rec.get_rapid_ocr = lambda: mock
        info = rec.recognize_cluster_with_fidelity(self._strokes())
        # 回退完整管线且重叠框去重（不再拼成日其期）
        self.assertEqual(mock.calls, [(False, False), (None, None)])
        self.assertNotEqual(info["text"], "日其期")


@unittest.skipUnless(os.path.isdir(_CN_SAMPLES), "国内样本不在本机")
class TestCnSamplesPreflightScale(unittest.TestCase):
    def test_lightweight_preflight_finds_cid_scale_labels(self):
        # 僧寮首层平面 1:70：CID 十六进制串，旧轻量预检 scale_labels 为空
        pf = preflight_pdf(
            os.path.join(_CN_SAMPLES, "03-longpansi-sengliao.pdf"), pages=[4]
        )
        self.assertEqual(len(pf), 1)
        labels = {v["label"] for v in pf[0]["scale_labels"]}
        self.assertIn("1:70", labels)

    def test_lightweight_preflight_multi_scale_warning(self):
        pf = preflight_pdf(
            os.path.join(_CN_SAMPLES, "03-longpansi-sengliao.pdf"), pages=[12]
        )
        labels = {v["label"] for v in pf[0]["scale_labels"]}
        self.assertEqual(labels, {"1:65", "1:20", "1:30"})
        self.assertTrue(any("多比例页" in w and "1:65" in w
                            for w in pf[0]["warnings"]))


if __name__ == "__main__":
    unittest.main()
