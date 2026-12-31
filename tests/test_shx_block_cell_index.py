"""The SHX candidate grid is a filter, not a new geometry tolerance."""
import unittest

from pdf2cad.core.blocks import deduplicate_and_instantiate_block_references


def block(i, points, prefix="SHX_TXT"):
    return {"block_name": f"{prefix}_{i}", "layer": "TEXT",
            "polylines": [("TEXT", 7, points, False)],
            "lines": [], "ins_pt": (i, 0), "texts": []}


class TestShxBlockCellIndex(unittest.TestCase):
    def test_near_cell_boundary_reversal_and_oldest_definition(self):
        a = block(0, [(0, 0), (1.0032, 2.0032)])
        b = block(1, [(0, 0), (1.0048, 2.0032)])
        # C agrees with both, across a boundary and in reversed order;
        # first canonical must still win, not nearest grid bin.
        c = block(2, [(1.004, 2.0032), (0, 0)])
        d = block(3, [(0, 0), (1.006, 2.0032)])
        out, n = deduplicate_and_instantiate_block_references([a,b,c,d])
        self.assertEqual(n, 3)
        self.assertEqual([x["block_name"] for x in out],
                         ["SHX_TXT_1","SHX_TXT_2","SHX_TXT_1","SHX_TXT_3"])
        self.assertEqual([x["is_canonical_def"] for x in out], [True,True,False,True])

    def test_negative_cells_and_line_only_blocks(self):
        a = block(0, [])
        a['polylines'] = []
        a['lines'] = [('TEXT',7,(-1.0043,-2.003),(-2,-3))]
        b = block(1, [])
        b['polylines'] = []
        b['lines'] = [('TEXT',7,(-2,-3),(-1.0038,-2.003))]
        out,n = deduplicate_and_instantiate_block_references([a,b])
        self.assertEqual(n,1)
        self.assertEqual(out[0]['block_name'],out[1]['block_name'])

    def test_normal_symbol_tolerance_unchanged(self):
        a = block(0, [(0,0),(1,2)], prefix="GRID_AXIS")
        b = block(1, [(0,0),(1.3,2.3)], prefix="GRID_AXIS")
        out,n=deduplicate_and_instantiate_block_references([a,b])
        self.assertEqual(n,1)
        self.assertEqual(out[0]['block_name'],out[1]['block_name'])


if __name__ == '__main__':
    unittest.main()
