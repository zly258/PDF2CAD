"""Regressions for actual industrial PDF failures (small reproducible fixtures)."""
import math
import random
import tempfile
import unittest
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import (
    ArrayObject, DecodedStreamObject, DictionaryObject, FloatObject, NameObject,
    NumberObject,
)
import ezdxf

from pdf2cad.core.annotations import assemble_all_annotations
from pdf2cad.core.config import EngineConfig
from pdf2cad.core.converter import convert_any_to_dxf
from pdf2cad.core.contour import merge_collinear_lines
from pdf2cad.ocr.recognizer import UniversalTextRecognizer


def _dict(**items):
    return DictionaryObject({NameObject('/'+key): value for key,value in items.items()})


def _form(w, data, resources=None):
    obj = DecodedStreamObject()
    obj.set_data(data)
    obj.update(_dict(Type=NameObject('/XObject'), Subtype=NameObject('/Form'),
                     BBox=ArrayObject([NumberObject(0),NumberObject(0),NumberObject(300),NumberObject(300)])))
    if resources is not None:
        obj[NameObject('/Resources')]=resources
    return w._add_object(obj)


class TestNestedForms(unittest.TestCase):
    def test_same_resource_name_in_nested_forms_and_repeated_instances(self):
        with tempfile.TemporaryDirectory() as td:
            src, dst = Path(td)/'nested.pdf', Path(td)/'out.dxf'
            w=PdfWriter()
            page=w.add_blank_page(300,300)
            leaf=_form(w,b'10 10 m 50 10 l S 10 20 m 50 20 l S 10 30 m 50 30 l S')
            outer=_form(w,b'/Fm0 Do',_dict(XObject=_dict(Fm0=leaf)))
            page[NameObject('/Resources')]=_dict(XObject=_dict(Fm0=outer))
            content=DecodedStreamObject()
            content.set_data(b'q 1 0 0 1 0 60 cm /Fm0 Do Q q 1 0 0 1 0 120 cm /Fm0 Do Q')
            page[NameObject('/Contents')]=w._add_object(content)
            w.write(src)
            convert_any_to_dxf(str(src),str(dst),EngineConfig(shx_text_fidelity='exact',cid_ocr_fallback=False))
            doc=ezdxf.readfile(dst)
            self.assertEqual(len(doc.audit().errors),0)
            lines=list(doc.modelspace().query('LINE'))
            self.assertEqual(len(lines),6)
            ys=sorted(e.dxf.start.y for e in lines)
            self.assertAlmostEqual(ys[3]-ys[0],60*25.4/72,places=3)
            self.assertAlmostEqual(abs(lines[0].dxf.end.x-lines[0].dxf.start.x),40*25.4/72,places=3)

    def test_true_cycle_is_explicit(self):
        with tempfile.TemporaryDirectory() as td:
            src,dst=Path(td)/'cycle.pdf',Path(td)/'out.dxf'
            w=PdfWriter()
            page=w.add_blank_page(300,300)
            ref=_form(w,b'/Fm0 Do')
            ref.get_object()[NameObject('/Resources')]=_dict(XObject=_dict(Fm0=ref))
            page[NameObject('/Resources')]=_dict(XObject=_dict(Fm0=ref))
            content=DecodedStreamObject()
            content.set_data(b'/Fm0 Do')
            page[NameObject('/Contents')]=w._add_object(content)
            w.write(src)
            with self.assertRaisesRegex(ValueError,'cyclic Form'):
                convert_any_to_dxf(str(src),str(dst),EngineConfig(shx_text_fidelity='exact',cid_ocr_fallback=False))


class TestPaperScaleAndCollinearIndex(unittest.TestCase):
    def test_pin_like_number_not_native_dimension_without_metric_evidence(self):
        solids=[('0',7,[(20.,40.),(25.,39.),(25.,41.)],0),
                ('0',7,[(40.,40.),(35.,39.),(35.,41.)],1)]
        strokes=[{'layer':'0','aci':7,'pts':[(20.,40.),(40.,40.)],'closed':False,'has_bezier':False}]
        text=[{'text':'44','layer':'0','aci':7,'x':28.,'y':41.,'end_x':32.,'end_y':41.,
               'cx':30.,'cy':42.,'font_h':3.,'angle':0.,'stream_pos':1}]
        rec=UniversalTextRecognizer(EngineConfig(shx_text_fidelity='exact',cid_ocr_fallback=False))
        _, used_solids, used_texts, dims, *_ = assemble_all_annotations(solids,strokes,text,rec,page_size_pt=(300,300))
        self.assertEqual(dims,[])
        self.assertEqual(used_solids,set())
        self.assertEqual(used_texts,set())

    def test_large_translated_parallel_and_nearly_parallel_group(self):
        # Index threshold crossed, all exact coordinates must be preserved.
        # Two touching segments at a non-bucket-center angle and large offset
        # must merge; unrelated parallel lines must not.
        theta=.21
        ux,uy=math.cos(theta),math.sin(theta)
        nx,ny=-uy,ux
        def pt(t,n): return (1e7+t*ux+n*nx,-2e7+t*uy+n*ny)
        segs=[('0',7,pt(t,n),pt(t+100,n)) for n in range(150) for t in (0,100)]
        random.Random(7).shuffle(segs)
        merged=merge_collinear_lines(segs)
        self.assertEqual(len(merged),150)
        self.assertTrue(all(math.isclose(math.dist(e[2],e[3]),200,abs_tol=1e-6) for e in merged))
