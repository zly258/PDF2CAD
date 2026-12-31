"""Regression for oblique font metrics observed in rotating CAD callouts."""
import math
import unittest
from unittest.mock import patch

from pdf2cad.core.text_extract import extract_sorted_pdf_texts

class ObliqueTextMetricsTests(unittest.TestCase):
    def test_project_source_text_advance_not_axis_aligned_bbox(self):
        angle = math.radians(29)
        c, s = math.cos(angle), math.sin(angle)
        height = 12.36
        chars = []
        for text, perp in [('16X', 0), ('4.5均布', 3.0)]:
            along = 0.0
            for ch in text:
                adv = .70 if '\u3400' <= ch <= '\u9fff' else .35
                width = adv * height
                x = 100 + along*c - perp*s
                y = 100 + along*s + perp*c
                # The PDF reader reports a *world-axis* rectangle for a
                # rotated glyph; its dimensions are not text advance/height.
                box_w = abs(width*c)+abs(height*s)
                box_h = abs(width*s)+abs(height*c)
                chars.append(dict(text=ch, cid=ord(ch), fontname='SimSun', font_identity=1,
                                  matrix=(height*c,height*s,-height*s,height*c,x,y),
                                  x0=x,y0=y,x1=x+box_w,y1=y+box_h,width=box_w,height=box_h,
                                  advance=adv, fontsize=1.0, vertical_font=False,
                                  non_stroking_color=(0,0,0)))
                along += width
        with patch('pdf2cad.core.text_extract._extract_page_chars_fast', return_value=chars):
            groups=extract_sorted_pdf_texts('unused.pdf', [])
        found={g['text'].replace(' ',''):g for g in groups}
        self.assertEqual(set(found), {'16X','4.5均布'})
        self.assertAlmostEqual(found['4.5均布']['font_h'],height,delta=.001)
        self.assertAlmostEqual(found['4.5均布']['angle'],29,delta=.001)
