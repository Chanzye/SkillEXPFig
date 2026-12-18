"""Regression tests for physical clearance and source fidelity."""
from pathlib import Path
import sys
import tempfile
import unittest

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from figkit import (PaperStyle, draw_budget_frontier, draw_exchange_flow,
                    draw_marimekko, draw_radial_intervals, scan_visual_hazards)
from figkit.audit import aggregate_ratio, audit_records
from figkit.collision import outline_pairs, resolve_labels
from figkit.evidence import Evidence, frontier_rows, verify_data
from figkit.review import verify_portfolio


class Safety(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(plt.close, "all")
        self.d = Path(tmp.name)
        self.svg = self.d / "chart.svg"
        self.source = self.d / "data.csv"
        self.csv = "id,x,y\na,1,2\nb,3,4\n"
        self.source.write_text(self.csv)
        self.st = PaperStyle.modern(width_in=6.3)
        self.points = [dict(id="a", x=1, y=2), dict(id="b", x=3, y=4)]

    def plot(self):
        self.res = draw_budget_frontier(self.points, self.st)
        self.ax = self.res.axes["main"]
        self.ev = Evidence(self.source, ("x", "y"), lambda fig: frontier_rows(self.ax), "All systems")

    def verify(self, **kw):
        return verify_portfolio([self.svg], report_path=self.d / "check.json",
                                gallery_path=self.d / "gallery.html", **kw)

    def test_ratio_and_records(self):
        for a,b in (([], []), ([1,2], [1]), ([1],[np.inf]), ([2,1],[-1,4]), ([np.nan],[1])):
            with self.assertRaises(ValueError):
                aggregate_ratio(a,b)
        self.assertEqual(aggregate_ratio([1,4], [2,8]), .5)
        a = audit_records([dict(g=1,v=v) for v in ("", None, "inf", "0", "x")], "g", ["v"])
        self.assertEqual(a["groups"]["1"]["metrics"]["v"]["missing"], 4)

    def test_flow_and_rate(self):
        for change in [dict(retained=1.1), dict(lost=-1), dict(total=12), dict(failed_twice=True)]:
            with self.assertRaises(ValueError):
                draw_exchange_flow([dict(retained=2,lost=1,gained=1,failed_twice=0) | change], self.st)
        with self.assertRaises(ValueError):
            draw_marimekko([dict(n=3,label="A")], self.st)

    def test_intervals(self):
        for lo,hi in ((0,2),(2,1),(1,100),(np.nan,1)):
            item = dict(label="A",low=lo,estimate=1,high=hi,strong=True)
            with self.assertRaises(ValueError):
                draw_radial_intervals([dict(label="G",items=[item])], self.st)

    def test_tied_rank_and_missing_side(self):
        from figkit import draw_bump_ribbon
        chart = draw_bump_ribbon([dict(label="A"),dict(label="B")],
            [dict(name=k,values=v) for k,v in zip("abc", [[5,1],[5,3],[2,3]])],self.st)
        self.assertEqual(chart.meta["ranks"], [[1,3],[1,1],[3,1]])
        g = dict(label="A",items=[dict(label="i",low=-1,estimate=1,high=2)])
        with self.assertRaisesRegex(ValueError, "sides"):
            draw_radial_intervals([g, dict(g,side="left")],self.st)

    def test_no_rounding_into_tie(self):
        self.points[1].update(x=1+1e-11,y=2-1e-11)
        self.plot()
        self.assertEqual(self.res.meta["frontier_points"], [(1.,2.)])

    def test_wrong_ids_and_missing_values(self):
        self.plot()
        for body in ("a,1,2\n", "a,1,2\na,1,2\n", "a,1,2\nb,3,inf\n", "a,3,4\nb,1,2\n", "b,2,3\nc,1,1\n"):
            self.source.write_text("id,x,y\n"+body)
            with self.assertRaises(ValueError):
                self.ev.check(self.res.fig,self.d)

    def test_artist_change_blocks_export(self):
        self.plot()
        self.ax.collections[-1].set_offsets([[3,3.99]])
        with self.assertRaisesRegex(ValueError, "b.y"):
            self.res.export(self.svg.with_suffix(""),evidence=self.ev)
        self.assertFalse(self.svg.exists())

    def test_filtered_claim(self):
        self.plot()
        self.source.write_text(self.csv+"c,2,5\n")
        self.ev.shown = ("a","b")
        with self.assertRaises(ValueError):
            self.ev.check(self.res.fig,self.d)
        self.ev.claims = {"best":dict(kind="best",metric="y",direction="max")}
        with self.assertRaisesRegex(ValueError,"Subset"):
            self.ev.check(self.res.fig,self.d)
        self.source.write_text(self.csv+"c,2,1\n")
        self.res.export(self.d/"chart",evidence=self.ev,formats=("svg",))
        self.assertEqual(verify_data(self.svg),"matched")

    def test_required_checks(self):
        self.plot()
        self.res.export(self.d/"chart",formats=("svg",))
        self.assertFalse(self.verify()["ok"])
        self.assertTrue(self.verify(require_data=False)["ok"])
        self.res.export(self.d/"chart",evidence=self.ev,formats=("svg","pdf"))
        report = self.verify()
        self.assertTrue(report["ok"], report["errors"])
        for suffix in (".geometry_report.json", ".geometry.json", ".data.json", ".pdf", ".svg"):
            file = self.svg.with_suffix(suffix)
            original = file.read_bytes()
            file.write_bytes(original + (b" " if suffix in (".pdf",".svg") else b"x"))
            self.assertFalse(self.verify(allow_hazards=True)["ok"],suffix)
            file.write_bytes(original)
        self.source.write_text(self.csv.replace(",4",",5"))
        self.assertFalse(self.verify()["ok"])
        self.source.write_text(self.csv)
        self.svg.with_suffix(".geometry_report.json").unlink()
        self.assertFalse(self.verify()["ok"])

    def test_upstream_and_print_width(self):
        self.plot()
        source = self.d / "source.txt"
        source.write_text("original")
        self.ev.inputs = (source,)
        self.res.export(self.d/"chart",evidence=self.ev,formats=("svg",))
        self.assertTrue(self.verify()["ok"])
        self.assertFalse(self.verify(width_in=3.0)["ok"])
        source.write_text("changed")
        self.assertFalse(self.verify()["ok"])
        self.res.export(self.d/"chart",evidence=self.ev,formats=("svg",),geometry_check=False)
        self.assertFalse(self.verify()["ok"])

    def test_small_dense_collection(self):
        fig,ax = plt.subplots(figsize=(6,3))
        ax.scatter(list(range(50))+[25], [1]*51, s=3)
        boxes={}
        flags = scan_visual_hazards(fig,boxes=boxes)
        self.assertEqual(len(boxes["marks"]),51)
        self.assertIn("marker_pileup", {f["kind"] for f in flags})

    def test_label_and_inset(self):
        fig,ax = plt.subplots()
        child=ax.inset_axes([.2,.2,.6,.6])
        child.scatter([1],[1],s=8)
        label=child.text(1,1,"A",va="center",ha="left")
        label._pmf_fixed=True
        self.assertIn("text_marker_overlap",{f["kind"] for f in scan_visual_hazards(fig)})
        self.assertFalse(resolve_labels(fig,fig.get_figwidth()))
        label._pmf_fixed=False
        self.assertTrue(resolve_labels(fig,fig.get_figwidth()))
        self.assertNotIn("text_marker_overlap",{f["kind"] for f in scan_visual_hazards(fig)})

    def test_no_shift(self):
        fig,ax=plt.subplots()
        ax.set(xlim=(0,10),ylim=(0,10))
        for marker,x in [("s",5),("o",5.01)]:
            ax.scatter(x,5,marker=marker,s=24,linewidth=.5)
        coords = [m.get_offsets().copy() for m in ax.collections]
        self.assertTrue(outline_pairs(fig,fig.get_figwidth()))
        for m,xy in zip(ax.collections,coords):
            np.testing.assert_array_equal(m.get_offsets(),xy)


if __name__ == "__main__":
    unittest.main(verbosity=2)

