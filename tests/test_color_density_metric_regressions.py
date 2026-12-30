"""Real-drawing regressions: named color spaces, RGB DXF, dense candidates."""
import tempfile
import unittest
from pathlib import Path

import ezdxf
from ezdxf.disassemble import recursive_decompose
from pypdf import PdfWriter
from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, NameObject, NumberObject, TextStringObject

from pdf2cad.core.annotations import _cluster_shx_strokes_fast, assemble_all_annotations
from pdf2cad.core.config import EngineConfig
from pdf2cad.core.contour import overkill_deduplicate_entities, deduplicate_and_merge_circles_arcs
from pdf2cad.core.converter import convert_any_to_dxf
from pdf2cad.core.encoding import pdf_rgb_to_color_token, color_token_truecolor
from pdf2cad.ocr.recognizer import UniversalTextRecognizer
from tests.test_industry_regressions import _dict, _form


class TestNativeTrueColor(unittest.TestCase):
    def test_named_rgb_cmyk_scope_and_legacy_dxf(self):
        with tempfile.TemporaryDirectory() as tmp:
            w = PdfWriter()
            page = w.add_blank_page(300, 300)
            profile = DecodedStreamObject()
            profile.set_data(b'')
            profile[NameObject('/N')] = NumberObject(3)
            profile[NameObject('/Alternate')] = NameObject('/DeviceRGB')
            rgb_space = ArrayObject([NameObject('/ICCBased'), w._add_object(profile)])
            child = _form(w, b'/CS0 CS 0 .5 .9 .2 SCN 10 90 m 180 90 l S',
                          _dict(ColorSpace=_dict(CS0=NameObject('/DeviceCMYK'))))
            page[NameObject('/Resources')] = _dict(
                ColorSpace=_dict(CS0=rgb_space), XObject=_dict(Fm=child),
                Properties=_dict(MC=_dict(Title=TextStringObject("Wiring 1"))))
            raw = DecodedStreamObject()
            raw.set_data(b'/Layer /MC BDC /CS0 CS 0 .463 .635 SCN 10 20 m 180 20 l S '
                         b'q .2 .4 .6 RG 10 40 m 180 40 l S Q '
                         b'10 60 m 180 60 l S /Fm Do 10 120 m 180 120 l S '
                         b'/CS0 cs .7 .3 .5 scn 25 150 80 20 re f 0 G 0 g 10 210 m 180 210 l S '
                         b'1 g 25 240 70 20 re f EMC')
            page[NameObject('/Contents')] = w._add_object(raw)
            path = Path(tmp)/'input.pdf'
            w.write(path)
            for version in ('AC1032','AC1015','AC1009'):
                dst = Path(tmp)/f'{version}.dxf'
                convert_any_to_dxf(str(path), str(dst), EngineConfig(
                    shx_text_fidelity='exact',cid_ocr_fallback=False,standard_layers=False,dxf_version=version))
                doc = ezdxf.readfile(dst)
                audit = doc.audit()
                self.assertEqual((len(audit.errors),len(audit.fixes)),(0,0))
                lines = sorted(doc.modelspace().query('LINE'),key=lambda e:e.dxf.start.y)
                self.assertEqual(len(lines),6)
                self.assertTrue(all(e.dxf.layer == "Wiring_1" for e in lines))
                if version == 'AC1032':
                    self.assertEqual([e.dxf.get('true_color',None) for e in lines],
                                     [0x0076A2,0x336699,0x0076A2,0xCC6614,0x0076A2,None])
                    colors = {e.dxf.true_color for e in recursive_decompose(doc.modelspace()) if e.dxf.hasattr('true_color')}
                    self.assertIn(0xFFFFFF,colors)
                    self.assertIn(0xB24C80,colors)
                else:
                    self.assertTrue(all(not e.dxf.hasattr('true_color') for e in doc.modelspace()))

    def test_different_rgb_is_not_deduplicated_as_same_geometry(self):
        a = pdf_rgb_to_color_token((.2,.3,.7))
        b = pdf_rgb_to_color_token((.2,.3,.8))
        self.assertNotEqual(a,b)
        self.assertIsNotNone(color_token_truecolor(a))
        lines = [('L',a,(0.,0.),(10.,0.)),('L',b,(0.,0.),(10.,0.)),('L',a,(0.,0.),(10.,0.))]
        got,_,_,_ = overkill_deduplicate_entities(lines,[],[],tol=.01)
        self.assertEqual({x[1] for x in got},{a,b})
        self.assertEqual(len(got),2)
        circles,_ = deduplicate_and_merge_circles_arcs([('L',a,0.,0.,5.),('L',b,0.,0.,5.)],[])
        self.assertEqual(len(circles),2)


class TestDenseStrokeCandidates(unittest.TestCase):
    def test_duplicate_bboxes_preserve_every_original_stroke(self):
        strokes=[]
        for i in range(250):
            # Exact duplicate bounding boxes, but distinct underlying source IDs.
            strokes.append((i,10.,20.,14.,25.,{'layer':'TXT','pts':[(10.,20.),(14.,25.)]}))
        strokes.append((250,14.5,20.,17.,25.,{'layer':'TXT','pts':[(14.5,20.),(17.,25.)]}))
        strokes.append((251,90.,20.,94.,25.,{'layer':'TXT','pts':[(90.,20.),(94.,25.)]}))
        clusters=_cluster_shx_strokes_fast(strokes,5.)
        self.assertEqual(sorted(len(c[4]) for c in clusters),[1,251])
        self.assertEqual(sorted(s[0] for c in clusters for s in c[4]),list(range(252)))


class TestSchematicGuard(unittest.TestCase):
    def test_electrical_schematic_label_and_component_evidence_retains_paper_scale(self):
        solids=[('0',7,[(20.,40.),(25.,39.),(25.,41.)],0),
                ('0',7,[(40.,40.),(35.,39.),(35.,41.)],1)]
        strokes=[{'layer':'0','aci':7,'pts':[(20.,40.),(40.,40.)],'closed':False,'has_bezier':False}]
        raw=['7','Electrical SCHEMATIC','R1 R2 R3 C1 C2 C3 U1 L1','GND VCC USB1_DP']
        text=[{'text':t,'layer':'0','aci':7,'x':28.,'y':41.+j*40.,'end_x':32.,'end_y':41.+j*40.,
               'cx':30.,'cy':42.+j*40.,'font_h':3.,'angle':0.,'stream_pos':1} for j,t in enumerate(raw)]
        rec=UniversalTextRecognizer(EngineConfig(shx_text_fidelity='exact',cid_ocr_fallback=False))
        info={}
        _, used_solids, used_texts, dims, *_=assemble_all_annotations(solids,strokes,text,rec,page_size_pt=(300,300),scale_info_out=info)
        self.assertEqual(dims,[])
        self.assertEqual(used_solids,set()); self.assertEqual(used_texts,set())
        self.assertAlmostEqual(info['auto_scale'],25.4/72,places=6)
        self.assertTrue(info['scale_warnings'])
