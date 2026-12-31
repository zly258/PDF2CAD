"""Source-proven architectural tick dimensions on mixed native/outline PDFs."""
import unittest

from pdf2cad.core.annotations import (
    _guard_voted_outline_tick_dimensions, _release_rejected_annotation_sources,
)


def tick(label, span, *, strokes=True, native=False, kind="LINEAR", arch=True, i=0):
    return {"kind": kind, "is_arch_tick": arch, "text": label,
            "defpoint1": (0, 0), "defpoint2": (span, 0),
            "dim_angle_deg": 0, "dist_pt": 9.99,
            "text_strokes": [("0", 7, [(1, 1), (2, 2)], False)] if strokes else [],
            "_pending_texts": [i] if native else [], "_pending_strokes": [i],
            "_pending_solids": []}


class TestVotedOutlineTickDimensions(unittest.TestCase):
    def test_mixed_page_releases_wrong_and_unreadable_original_geometry(self):
        good = [tick("100", 10, i=1), tick("200", 20, i=2), tick("300", 30, i=3)]
        wrong = tick("600", 10, i=4)
        unknown = tick("", 20, i=5)
        no_outline = tick("120", 12, strokes=False, i=6)
        native = tick("500", 10, native=True, i=7)
        angular = tick("99", 10, kind="ANGULAR", i=8)
        ordinary = tick("70", 10, arch=False, i=9)
        kept, rejected = _guard_voted_outline_tick_dimensions(
            good + [wrong, unknown, no_outline, native, angular, ordinary], 10)
        self.assertEqual(kept, good + [native, angular, ordinary])
        self.assertEqual(rejected, [wrong, unknown, no_outline])
        used = set(range(1, 10))
        _release_rejected_annotation_sources(kept, rejected, used, set(), {7})
        self.assertEqual(used, {1, 2, 3, 7, 8, 9})
        self.assertEqual(wrong["text"], "600")
        self.assertEqual(unknown["text"], "")

    def test_insufficient_distinct_or_majority_evidence_does_not_demote(self):
        dims = [tick("100", 10) for _ in range(8)] + [tick("300", 40), tick("", 5)]
        self.assertEqual(_guard_voted_outline_tick_dimensions(dims, 10), (dims, []))
        dims = [tick(str(n), n/10) for n in (100, 200, 300)] + [
            tick("100", 50), tick("400", 5), tick("500", 60)]
        self.assertEqual(_guard_voted_outline_tick_dimensions(dims, 10), (dims, []))


if __name__ == "__main__":
    unittest.main()
