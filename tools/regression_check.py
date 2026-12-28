# -*- coding: utf-8 -*-
"""PDF2CAD 回归检查：固定样本集一键跑指标对比，漂移超阈值报警。

用法：
  python tools/regression_check.py --samples <样本目录> --baseline tools/regression_baseline.json
  python tools/regression_check.py --samples <样本目录> --baseline <基线> --update-baseline
  python tools/regression_check.py --samples <样本目录> --out <DXF输出目录>

样本约定（文件名 -> 页码）：04-farmhouse 取第 6 页平面图，其余第 1 页；
07-harlem-meer 为扫描图，预期明确拒绝。
指标：实体总数/分类、DIMENSION、TEXT、auto_scale、警告数、审计错误。
漂移阈值：实体总数相对变化 >10%、DIMENSION/TEXT 变化 >20% 或比例变化 >1% 时报警（退出码 1）。
"""
import argparse
import json
import os
import sys
import tempfile
import time
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

SAMPLE_PAGES = {"04-farmhouse": "6"}
EXPECT_FAIL = {"07-harlem-meer"}


def run_samples(samples_dir, out_dir):
    import ezdxf

    import pdf2cad

    results = {}
    for fn in sorted(os.listdir(samples_dir)):
        if not fn.lower().endswith(".pdf"):
            continue
        name = fn[:-4]
        cfg = pdf2cad.EngineConfig()
        if name in SAMPLE_PAGES:
            cfg.pages = SAMPLE_PAGES[name]
        out = os.path.join(out_dir, name + ".dxf")
        t0 = time.time()
        rec = {"sample": name}
        try:
            stats = pdf2cad.convert_any_to_dxf(os.path.join(samples_dir, fn), out, config=cfg)
            rec["ok"] = True
            rec["auto_scale"] = stats.get("auto_scale_mm_per_pt")
            rec["warnings"] = len(stats.get("warnings") or [])
            rec["quality"] = stats.get("quality")
            doc = ezdxf.readfile(out)
            cnt = Counter(e.dxftype() for e in doc.modelspace())
            rec["entities"] = dict(cnt)
            rec["total"] = sum(cnt.values())
            rec["audit_errors"] = len(doc.audit().errors)
        except Exception as exc:  # noqa: BLE001
            rec["ok"] = False
            rec["error"] = f"{type(exc).__name__}: {exc}"[:300]
        rec["seconds"] = round(time.time() - t0, 2)
        results[name] = rec
        print(json.dumps(rec, ensure_ascii=False))
    return results


def compare(results, baseline):
    alerts = []
    for name, base in baseline.items():
        cur = results.get(name)
        if cur is None:
            alerts.append(f"{name}: 样本缺失")
            continue
        if base.get("ok") != cur.get("ok"):
            if name in EXPECT_FAIL and not cur.get("ok"):
                continue
            alerts.append(f"{name}: 成功状态变化 {base.get('ok')} -> {cur.get('ok')}")
            continue
        if not cur.get("ok"):
            continue
        for key, thresh in (("total", 0.10),):
            b, c = base.get(key) or 0, cur.get(key) or 0
            if b and abs(c - b) / b > thresh:
                alerts.append(f"{name}: {key} 漂移 {b} -> {c}（>{thresh:.0%}）")
        for ent in ("DIMENSION", "TEXT"):
            b = (base.get("entities") or {}).get(ent, 0)
            c = (cur.get("entities") or {}).get(ent, 0)
            if b and abs(c - b) / b > 0.20:
                alerts.append(f"{name}: {ent} 漂移 {b} -> {c}（>20%）")
        bs, cs = base.get("auto_scale"), cur.get("auto_scale")
        if bs and cs and abs(cs - bs) / bs > 0.01:
            alerts.append(f"{name}: 比例漂移 {bs} -> {cs}")
        if cur.get("audit_errors"):
            alerts.append(f"{name}: ezdxf 审计错误 {cur['audit_errors']}")
    return alerts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", required=True)
    ap.add_argument("--baseline", default=os.path.join(os.path.dirname(__file__), "regression_baseline.json"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--update-baseline", action="store_true")
    args = ap.parse_args()
    out_dir = args.out or tempfile.mkdtemp(prefix="pdf2cad-regression-")
    os.makedirs(out_dir, exist_ok=True)
    results = run_samples(args.samples, out_dir)
    if args.update_baseline:
        with open(args.baseline, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=1)
        print(f"基线已更新：{args.baseline}")
        return 0
    with open(args.baseline, encoding="utf-8") as f:
        baseline = json.load(f)
    alerts = compare(results, baseline)
    if alerts:
        print("回归报警：")
        for a in alerts:
            print(" -", a)
        return 1
    print("回归检查通过：指标在阈值内。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
