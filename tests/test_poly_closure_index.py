"""The endpoint grid is only a candidate filter, not a geometry approximation."""
import math
import random
import unittest

from pdf2cad.core.contour import _close_polys_with_matching_lines


def brute(polys, lines, tol):
    used=set()
    for j,(layer,aci,pts,closed) in enumerate(polys):
        if closed or len(pts)<3:
            continue
        for i,(line_layer,_,a,b) in enumerate(lines):
            if i in used or line_layer != layer:
                continue
            if min(math.dist(pts[0],a)+math.dist(pts[-1],b),
                   math.dist(pts[0],b)+math.dist(pts[-1],a))<=tol:
                used.add(i)
                polys[j]=(layer,aci,pts,True)
                break
    return polys,[v for i,v in enumerate(lines) if i not in used]


class TestPolyClosureIndex(unittest.TestCase):
    def test_grid_matches_ordered_full_scan_across_cells_and_layers(self):
        rng=random.Random(91)
        polys=[];lines=[]
        tol=.25
        for i in range(300):
            x,y=(rng.uniform(-100,100),rng.uniform(-100,100))
            a=(x,y);b=(x+12.,y+.1)
            layer='A' if i%2 else 'B'
            polys.append((layer,7,[a,(x+6.,y+3.),b],i%9==0))
            if i%3==0:
                # Include close, reversed, different-layer and competing lines.
                lines.extend([('OTHER',3,b,a),(layer,3,b,(x+.14,y)),
                              (layer,7,(x+.01,y),b)])
            elif i%3==1:
                lines.append((layer,7,(x+.4,y),b))
            else:
                lines.append((layer,7,(x+.05,y),(b[0]-.04,b[1])))
        # Positive/negative cell boundaries and reused endpoint lines.
        for x in (-.25,0,.25):
            p=[(x,0.),(x,2.),(x+2.,0.)]
            polys.extend([('T',7,p,False),('T',7,p,False)])
            lines.extend([('T',7,(x-.25,0.),p[-1]),('T',7,p[0],p[-1])])
        rng.shuffle(lines)
        expected=brute(list(polys),list(lines),tol)
        actual=_close_polys_with_matching_lines(list(polys),list(lines),tol)
        self.assertEqual(actual,expected)
