"""Chinese PDF text resource identity and engineering title overprint regressions."""
import unittest
from unittest.mock import patch

from pdf2cad.core.cid_font_fallback import detect_untrusted_cid_fonts, is_garbled_cid_text
from pdf2cad.core.text_extract import extract_sorted_pdf_texts
from pdf2cad.core.annotations import _dense_chinese_site_plan, _site_plan_value_mm



def _ch(text, cid, x, y, *, font=40, color=(0, 0, 0)):
    return dict(text=text, cid=cid, font_identity=font, fontname='SimSun',
                matrix=(1, 0, 0, 1, x, y), x0=x, y0=y-1, x1=x+8.4,
                y1=y+7.4, width=8.4, height=8.4, non_stroking_color=color)



class ChineseFontResourcesTests(unittest.TestCase):
    def test_independent_font_resources_same_basefont_not_cid_collision(self):
        name = 'BAAAAA+ChineseExample'
        chars = [dict(fontname=name, font_identity=i, text=t, cid=cid)
                 for i, base in [(11, 10), (22, 10000)]
                 for t, cid in [('外', base), ('观', base+1), ('面', base+2)]]
        groups = [dict(fontname=name, font_identity=i, text='外观面') for i in (11, 22)]
        assert not detect_untrusted_cid_fonts(chars, groups)
        # True multi-CID collapse inside one actual font must remain rejected.
        chars += [dict(fontname=name, font_identity=22, text='外', cid=10011),
                  dict(fontname=name, font_identity=22, text='外', cid=10012)]
        marked = detect_untrusted_cid_fonts(chars, groups)
        assert (name, 22) in marked and (name, 11) not in marked


    def test_same_glyph_near_overprint_does_not_destroy_title_label(self):
        chars = [_ch('日', 7189, 480.32, 33.72), _ch('日', 7189, 480.32, 33.96),
                 _ch('期', 7503, 488.72, 33.72), _ch('期', 7503, 488.72, 33.96)]
        with patch('pdf2cad.core.text_extract._extract_page_chars_fast', return_value=chars):
            groups = extract_sorted_pdf_texts('unused.pdf', [])
        assert len(groups) == 1 and groups[0]['text'] == '日期'
        assert not groups[0]['cid_untrusted']


    def test_distinct_positions_remain_distinct_chinese_glyphs(self):
        chars = [_ch('日', 7189, 10, 20), _ch('日', 7189, 18.4, 20)]
        with patch('pdf2cad.core.text_extract._extract_page_chars_fast', return_value=chars):
            groups = extract_sorted_pdf_texts('unused.pdf', [])
        assert ''.join(x['text'] for x in groups) == '日日'

    def test_mixed_chinese_axis_identifiers_are_not_contiguous_duplicates(self):
        assert not is_garbled_cid_text('双X双Y双Z 3D 打印机', 'BAAAAA+ChineseExample')
        assert not is_garbled_cid_text('A孔B孔C孔D孔E孔F孔', 'BAAAAA+ChineseExample')
        assert is_garbled_cid_text('外外外外', 'BAAAAA+ChineseExample')

    def test_site_plan_guard_requires_title_context_and_dense_geometry(self):
        assert _dense_chinese_site_plan('总平面图 建筑用地 绿化', 2500, 'exact')
        assert not _dense_chinese_site_plan('设备底座 机械加工图', 2500, 'exact')
        assert not _dense_chinese_site_plan('总平面图 建筑用地', 100, 'exact')
        assert not _dense_chinese_site_plan('总平面图 建筑用地', 2500, 'ocr')

    def test_site_plan_suffix_metres_is_not_thread_identifier(self):
        assert _site_plan_value_mm('12.50M') == 12500.0
        assert _site_plan_value_mm('25 m') == 25000.0
        assert _site_plan_value_mm('120') == 120.0
        assert _site_plan_value_mm('M8') is None
