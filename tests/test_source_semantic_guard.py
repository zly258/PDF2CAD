"""Source semantic regression guards from real printed mechanical drawings."""
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from pdf2cad.core.encoding import restore_english_spacing, parse_dimension_numeric_value
from pdf2cad.core.annotations import (
    _choose_angular_text, _release_rejected_annotation_sources, assemble_all_annotations,
    _conflicting_repeated_outline_spans,
)
from pdf2cad.core.config import EngineConfig
from pdf2cad.ocr.recognizer import UniversalTextRecognizer
from tests.test_arch_dim_rebuild import _stroke, _tick_triangle, _pdf_text


class TestSourceSemanticGuard(unittest.TestCase):
    def test_tolerance_placeholders_keep_decimal(self):
        for text in ('X.XX ±0.05', '0.XXX', 'x.xx', 'X.XX'):
            self.assertEqual(restore_english_spacing(text), text)
        self.assertEqual(restore_english_spacing('NOTE.Material'), 'NOTE. Material')

    def test_decimal_comma_is_not_thousands_guess(self):
        self.assertAlmostEqual(parse_dimension_numeric_value('117,53'), 117.53)
        self.assertAlmostEqual(parse_dimension_numeric_value('Φ5,2±0,1'), 5.2)
        self.assertIsNone(parse_dimension_numeric_value('1,234'))

    def test_explicit_degree_text_wins_over_linear_text(self):
        data = [(0, _pdf_text('80', 7.1, 7.1, 'DIM', 1)),
                (1, _pdf_text('90° ±0.5°', 7.5, 7.5, 'DIM', 2)),
                (2, _pdf_text('30°', 7.1, 7.1, 'DIM', 3))]
        result = _choose_angular_text(data, (0,0), 10., 0,90,(5.,5.),2., 1,3,'DIM')
        self.assertEqual(result[0],1)
        self.assertIsNone(_choose_angular_text(data[:1],(0,0),10.,0,90,(5.,5.),2.,1,3,'DIM'))

    def test_rejected_candidate_releases_its_sources_not_shared(self):
        kept=[{'_pending_strokes':[2,3], '_pending_solids':[8], '_pending_texts':[9]}]
        dropped=[{'_pending_strokes':[1,2], '_pending_solids':[5,8], '_pending_texts':[6,9]}]
        stroke,solid,text={1,2,3,4},{5,8},{6,9}
        _release_rejected_annotation_sources(kept,dropped,stroke,solid,text)
        self.assertEqual(stroke,{2,3,4}); self.assertEqual(solid,{8}); self.assertEqual(text,{9})

    def test_declared_mechanical_scale_does_not_promote_blank_ticks(self):
        rec=UniversalTextRecognizer(EngineConfig(shx_text_fidelity='exact'))
        strokes=[_stroke([(100.,240.),(100.,200.),(180.,200.),(180.,240.)]),
                 _stroke(_tick_triangle(100.,200.),closed=True),
                 _stroke(_tick_triangle(180.,200.),closed=True)]
        label=_pdf_text('1:2',900.,900.,'0',stream_pos=80)
        for value, n in [(None,0),('48',0),('56.45',1)]:
            texts=[label]+([_pdf_text(value,140.,206.,'0',stream_pos=1)] if value else [])
            used_strokes,_,used_texts,dims, *_=assemble_all_annotations([],strokes,texts,rec)
            self.assertEqual(len(dims),n)
            if n==0:
                self.assertFalse(used_strokes)
                self.assertFalse(used_texts)
            else:
                self.assertEqual(dims[0]['text'],value)

    def test_repeated_equal_span_conflicting_outline_numbers_cannot_vote_scale(self):
        def dim(v, span, original=False):
            return {'kind':'LINEAR','text':str(v),'defpoint1':(0.,0.),
                    'defpoint2':(span,0.),'dim_angle_deg':0.,
                    '_pending_texts':[1] if original else []}
        d=[dim(x,1.4+(i%2)*.03) for i,x in enumerate([1,2,2,7,3,9])]
        self.assertEqual(_conflicting_repeated_outline_spans(d),{id(x) for x in d})
        self.assertFalse(_conflicting_repeated_outline_spans([dim(2,1.4) for _ in range(8)]))
        self.assertFalse(_conflicting_repeated_outline_spans([dim(i,i*10.) for i in range(1,9)]))
        self.assertFalse(_conflicting_repeated_outline_spans([dim(i,1.4,True) for i in range(1,9)]))

    def test_unlabelled_outline_on_named_dimension_layer_is_not_native_measurement(self):
        p1=[(10.,50.),(19.,51.5),(19.,48.5)]
        p2=[(90.,50.),(81.,51.5),(81.,48.5)]
        solids=[('DIM',2,p1,0),('DIM',2,p2,1)]
        strokes=[_stroke([(10.,50.),(90.,50.)],'DIM',2),
                 _stroke([(10.,50.),(10.,30.)],'DIM',2),
                 _stroke([(90.,50.),(90.,30.)],'DIM',2)]
        rec=UniversalTextRecognizer(EngineConfig(shx_text_fidelity='exact',cid_ocr_fallback=False))
        info={}
        used_strokes,used_solids,used_texts,dims,*_=assemble_all_annotations(
            solids,strokes,[],rec,page_size_pt=(300,300),scale_info_out=info)
        self.assertFalse(dims)
        self.assertFalse(used_strokes)
        self.assertFalse(used_solids)
        self.assertFalse(used_texts)
        self.assertEqual(info['scale_source'],'paper')
        self.assertTrue(any('纯轮廓候选标注' in w for w in info['scale_warnings']))

    def test_rejected_solid_arrow_pair_releases_pre_reserved_outlines(self):
        points1=[(10.,50.),(19.,51.5),(19.,48.5)]
        points2=[(90.,50.),(81.,51.5),(81.,48.5)]
        solids=[('DIM',2,points1,0),('DIM',2,points2,1)]
        strokes=[_stroke(points1,'DIM',2,True),_stroke(points2,'DIM',2,True)]
        label=_pdf_text('1:2',900.,900.,'0',stream_pos=80)
        rec=UniversalTextRecognizer(EngineConfig(shx_text_fidelity='exact'))
        used_strokes,used_solids,_,dims,*_=assemble_all_annotations(solids,strokes,[label],rec)
        self.assertEqual(dims,[])
        self.assertFalse({0,1} & used_strokes)
        self.assertFalse(used_solids)

    def test_batch_ordered_metric_dimension_requires_unique_text_and_exact_source_line(self):
        points1=[(10.,50.),(19.,51.5),(19.,48.5)]
        points2=[(90.,50.),(81.,51.5),(81.,48.5)]
        solids=[('DIM',2,points1,200),('DIM',2,points2,201)]
        source_line=_stroke([(10.,50.),(90.,50.)],'DIM',2)
        scale=_pdf_text('1:2',900.,900.,'0',stream_pos=0)
        rec=UniversalTextRecognizer(EngineConfig(shx_text_fidelity='exact'))
        def run(strokes, labels):
            return assemble_all_annotations(solids,strokes,[scale]+labels,rec)
        valid=_pdf_text('56,44',50.,52.,'DIM',stream_pos=0)
        used_strokes,used_solids,used_texts,dims,*_=run([source_line],[valid])
        self.assertEqual(len(dims),1)
        self.assertEqual(dims[0]['text'],'56,44')
        self.assertIn(0,used_strokes)
        self.assertEqual(used_solids,{0,1})
        self.assertIn(1,used_texts)
        for strokes, labels in (
            ([],[valid]),
            ([source_line],[_pdf_text('55,44',50.,52.,'DIM',0)]),
            ([source_line],[_pdf_text('56,44',50.,52.,'DIM',0,90.)]),
            ([source_line],[valid,_pdf_text('56,44',50.,48.,'DIM',0)]),
        ):
            su,so,tu,ds,*_=run(strokes,labels)
            self.assertEqual(ds,[])
            self.assertFalse(so)
            self.assertFalse(tu)
            self.assertFalse(su)

    def test_ocr_runtime_scheduling_is_configurable(self):
        import os
        with patch.dict(os.environ, {"PDF2CAD_OCR_THREADS": "0"}):
            self.assertEqual(UniversalTextRecognizer._ocr_runtime_kwargs(), {})
        with patch.dict(os.environ, {"PDF2CAD_OCR_THREADS": "1"}):
            self.assertEqual(UniversalTextRecognizer._ocr_runtime_kwargs(),
                             {"intra_op_num_threads": 1, "inter_op_num_threads": 1})
        with patch.dict(os.environ, {"PDF2CAD_OCR_THREADS": "invalid"}):
            opts = UniversalTextRecognizer._ocr_runtime_kwargs()
            self.assertGreaterEqual(opts["intra_op_num_threads"],1)
            self.assertLessEqual(opts["intra_op_num_threads"],2)
            self.assertEqual(opts["inter_op_num_threads"],1)

    def test_bitmap_with_title_does_not_write_partial_dxf(self):
        try:
            from reportlab.pdfgen import canvas
            from reportlab.lib.utils import ImageReader
            from PIL import Image
        except ImportError:
            self.skipTest("reportlab/Pillow are optional fixture dependencies")
        from pdf2cad.core.converter import convert_any_to_dxf, convert_pdf_pages_to_dxfs
        with tempfile.TemporaryDirectory() as td:
            pdf=Path(td)/'raster-title.pdf';out=Path(td)/'out.dxf'
            c=canvas.Canvas(str(pdf),pagesize=(300,200))
            img=Image.new('RGB',(300,200),'white')
            c.drawImage(ImageReader(img),0,0,width=300,height=200)
            c.drawString(10,10,'Drawing title only');c.save()
            for execute in (lambda: convert_any_to_dxf(str(pdf),str(out)),
                            lambda: convert_pdf_pages_to_dxfs(str(pdf),[(0,str(out))])):
                with self.assertRaisesRegex(ValueError,'仅有位图及可搜索文字'):
                    execute()
                self.assertFalse(out.exists())
if __name__=='__main__':unittest.main()
