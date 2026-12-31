"""Regression for independently supported scale and short/incorrect source labels."""
import math
import os
import tempfile
import unittest

from pdf2cad.core.annotations import (
    _linear_definition_span_pt, _source_local_scales, _repair_or_reject_metric_sources,
)
from pdf2cad.core.dxf_writer import write_standard_dxf
from pdf2cad.core.encoding import parse_dimension_numeric_value

PT_MM = 25.4 / 72.0


def _dim(value, x, y, width, idx):
    return {
        'kind': 'LINEAR', 'layer': '0', 'aci': 7, 't1': (x, y), 't2': (x+width, y),
        'defpoint1': (x, y-5), 'defpoint2': (x+width, y-5), 'dim_angle_deg': 0.0,
        'text': str(value), 'text_pos_direct': (x+width/2, y+2, 3.0),
        'text_bbox': (x, y, x+width, y+3), 'angle_deg': 0.0,
        '_pending_texts': [idx], 'ext_lines': [((x,y-5),(x,y+1)), ((x+width,y-5),(x+width,y+1))],
        'dim_lines': [((x,y),(x+width,y))], 'text_height':3, 'arrow_len': 2,
        'text_mid':(x+width/2,y+2),'text_ins':(x+width/2,y+2),
        'arrow1_pts': [], 'arrow2_pts': [], 'extra_texts': [],
    }


class LastingMetricProof(unittest.TestCase):
    def test_local_requires_explicit_near_label_and_distinct_measurements(self):
        anchors = [{'text':'10'}, {'text':'20'}, {'text':'32'}, {'text':'SCALE 1:1','cx':100,'cy':50}, {'text':'SCALE 2:1','cx':600,'cy':50}]
        ds = [_dim(10,580,80,10/(PT_MM*.5),0), _dim(20,580,140,20/(PT_MM*.5),1)]
        # The actual projected span and source scale must both agree.
        self.assertEqual(_source_local_scales(ds[:1],anchors,(1000,500),PT_MM), {})
        proof = _source_local_scales(ds,anchors,(1000,500),PT_MM)
        self.assertEqual(set(proof), {id(d) for d in ds})
        self.assertAlmostEqual(proof[id(ds[0])], PT_MM*.5)
        wrong = _dim(32,580,200,20/(PT_MM*.5),2)
        self.assertNotIn(id(wrong),_source_local_scales(ds+[wrong],anchors,(1000,500),PT_MM))
        # Similar proximity to different scale labels is ambiguous.
        self.assertFalse(_source_local_scales(ds,anchors[:3] + [{'text':'1:1','cx':600,'cy':51},anchors[-1]],(1000,500),PT_MM))

    def test_definition_points_drive_check_and_only_unique_source_label_rebinds(self):
        good1, good2 = _dim(10,0,0,10/PT_MM,0),_dim(20,0,50,20/PT_MM,1)
        bad = _dim(78,0,100,60/PT_MM,2)
        old_text = {'text':'78','layer':'0','cx':30,'cy':125,'font_h':12,'angle':0,'x':20,'end_x':40,'y':125,'end_y':125}
        correct = {'text':'60','layer':'0','cx':60/PT_MM/2,'cy':105,'font_h':12,'angle':0,'x':80,'end_x':90,'y':105,'end_y':105}
        used={0,1,2}
        kept, dropped, count = _repair_or_reject_metric_sources([good1,good2,bad],[{}, {}, old_text,correct],PT_MM,used)
        self.assertEqual((len(kept),len(dropped),count),(3,0,1))
        self.assertEqual(bad['text'],'60')
        self.assertEqual(used,{0,1,3})  # original 78 returns as literal source TEXT
        wrong = _dim(99,0,100,60/PT_MM,2)
        kept, dropped, count = _repair_or_reject_metric_sources([good1,good2,wrong],[{}, {}, old_text,correct,dict(correct)],PT_MM,{0,1,2})
        self.assertEqual((len(kept),len(dropped),count),(2,1,0))
        same_point = _dim(0.5,0,200,0.5/PT_MM,2)
        same_point['defpoint2'] = same_point['defpoint1']
        self.assertEqual(_linear_definition_span_pt(same_point),0)

    def test_counted_diameter_does_not_become_an_invented_large_measurement(self):
        self.assertEqual(parse_dimension_numeric_value("Φ30"),30)
        self.assertEqual(parse_dimension_numeric_value("(Ø34,9)"),34.9)
        for t in ("2Φ30","3Φ422Φ35","8Φ32","2%%c45"):
            self.assertIsNone(parse_dimension_numeric_value(t))

    def test_native_scale_overrides_are_independently_readable(self):
        try:
            import ezdxf
        except ImportError:
            self.skipTest("ezdxf not installed")
        for version in ('AC1009','AC1015','AC1032'):
            with self.subTest(version=version), tempfile.TemporaryDirectory() as td:
                p=os.path.join(td,'out.dxf')
                a,b = _dim(20,0,0,40,0),_dim(10,0,20,10,1)
                a['dimlfac']=0.5
                b['dimlfac']=1.0
                write_standard_dxf(p,['0'],[],[],[],[],[],[],dimensions_out=[a,b],dxf_version=version,dimlfac=2.0)
                doc=ezdxf.readfile(p)
                dims=list(doc.modelspace().query('DIMENSION'))
                self.assertEqual(len(dims),2)
                self.assertEqual([d.get_measurement() for d in dims],[40,10])
                self.assertEqual([d.override().get('dimlfac') for d in dims],[0.5,1.0])
                self.assertFalse(doc.audit().errors)


if __name__ == '__main__':
    unittest.main()
