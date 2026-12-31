import unittest

from pdf2cad.core.annotations import _reject_calibrated_outline_mismatches


class TestCalibratedOutlineDimensionGate(unittest.TestCase):
    def test_uses_definition_points_not_arrow_distance_or_guessed_label(self):
        def dim(text, x, kind="LINEAR", span=20):
            return {"text": text, "kind": kind, "defpoint1": (0, 0),
                    "defpoint2": (x, 0), "dim_angle_deg": 0, "dist_pt": span}
        good = dim("240", 20)
        mismatched = dim("060", 80, span=5)
        bad = dim("200", 14)
        unknown = dim("", 12)
        radial = dim("1500", 125, "DIAMETER")
        kept, rejected = _reject_calibrated_outline_mismatches(
            [good, mismatched, bad, unknown, radial], 12)
        self.assertEqual(kept, [good, unknown, radial])
        self.assertEqual(rejected, [mismatched, bad])
        self.assertEqual(mismatched["text"], "060")
