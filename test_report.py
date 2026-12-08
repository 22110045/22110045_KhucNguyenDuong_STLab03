"""Bộ xuất Test Report (Excel, HTML, CSV, XML, PNG) cho STLab03."""
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

REQ_CODE = {
    "TestReq01": "REQ-01",
    "TestReq02": "REQ-02",
    "TestReq03": "REQ-03",
    "TestReq04": "REQ-04",
    "TestReq05": "REQ-05",
    "TestReq06": "REQ-06",
    "TestReq07": "REQ-07",
    "TestReq08": "REQ-08",
    "TestReq09": "REQ-09",
    "TestReq10": "REQ-10",
    "TestReq11": "REQ-11",
    "TestReq12": "REQ-12",
}


def run_pytest(target_module, test_files, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    xml_path = out / "junit.xml"
    html_path = out / "pytest_report.html"
    cov_json = out / "coverage.json"

    cmd = [
        sys.executable, "-m", "pytest",
        *test_files,
        "-v",
        "--tb=short",
        f"--junitxml={xml_path}",
        f"--html={html_path}",
        "--self-contained-html",
        f"--cov={target_module}",
        "--cov-branch",
        f"--cov-report=json:{cov_json}",
        "-p", "no:cacheprovider",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    print(proc.stdout)
    if proc.stderr:
        print(proc.stderr)
    return xml_path, cov_json


def _extract_req(classname, name):
    for prefix, req in REQ_CODE.items():
        if prefix in classname:
            return req
    m = re.search(r"REQ[-_]?(\d{2})", f"{classname}_{name}", re.IGNORECASE)
    return f"REQ-{m.group(1)}" if m else "UNMAPPED"


def _extract_type(name):
    for t in ("positive", "negative", "edge"):
        if t in name.lower():
            return t
    return "other"


def read_results(xml_path):
    tree = ET.parse(xml_path)
    root = tree.getroot()
    rows = []
    for idx, tc in enumerate(root.iter("testcase"), start=1):
        classname = tc.attrib.get("classname", "")
        name = tc.attrib.get("name", "")
        duration = round(float(tc.attrib.get("time", 0.0)), 4)

        failure = tc.find("failure")
        error = tc.find("error")
        skipped = tc.find("skipped")

        if failure is not None:
            status = "FAIL"
            message = (failure.attrib.get("message", "") + "\n" + (failure.text or "")).strip()
        elif error is not None or skipped is not None:
            status = "BLOCKED"
            node = error if error is not None else skipped
            message = (node.attrib.get("message", "") + "\n" + (node.text or "")).strip()
        else:
            status = "PASS"
            message = ""

        rows.append({
            "test_id": f"TC-{idx:02d}",
            "requirement": _extract_req(classname, name),
            "type": _extract_type(name),
            "class_name": classname.split(".")[-1],
            "test_name": name,
            "status": status,
            "duration_s": duration,
            "message": message.splitlines()[0] if message else "",
        })
    return pd.DataFrame(rows)


def read_coverage(cov_json, target_module):
    data = json.loads(Path(cov_json).read_text(encoding="utf-8"))
    totals = data.get("totals", {})
    line_cov = round(float(totals.get("percent_covered", 0.0)), 1)
    num_branches = totals.get("num_branches", 0)
    covered_branches = totals.get("covered_branches", 0)
    branch_cov = round(100.0 * covered_branches / num_branches, 1) if num_branches else 100.0
    return line_cov, branch_cov


def build_report(title, target_module, test_files, requirements, out_dir):
    out = Path(out_dir)
    xml_path, cov_json = run_pytest(target_module, test_files, out)
    df_res = read_results(xml_path)
    line_cov, branch_cov = read_coverage(cov_json, target_module)

    total = len(df_res)
    n_pass = int((df_res["status"] == "PASS").sum())
    n_fail = int((df_res["status"] == "FAIL").sum())
    n_blocked = int((df_res["status"] == "BLOCKED").sum())
    pass_rate = round(100.0 * n_pass / total, 1) if total else 0.0

    # Traceability theo 12 requirements
    trace_rows = []
    covered_reqs = 0
    for req_id, req_desc in requirements.items():
        sub = df_res[df_res["requirement"] == req_id]
        p_cnt = int((sub["status"] == "PASS").sum())
        f_cnt = int((sub["status"] == "FAIL").sum())
        b_cnt = int((sub["status"] == "BLOCKED").sum())
        if len(sub) == 0:
            res_label = "NOT TESTED"
        elif f_cnt > 0 or b_cnt > 0:
            res_label = "FAIL"
            covered_reqs += 1
        else:
            res_label = "PASS"
            covered_reqs += 1

        trace_rows.append({
            "requirement": req_id,
            "description": req_desc,
            "total_tests": len(sub),
            "PASS": p_cnt,
            "FAIL": f_cnt,
            "BLOCKED": b_cnt,
            "result": res_label,
        })
    df_trace = pd.DataFrame(trace_rows)

    df_sum = pd.DataFrame([{
        "title": title,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "executed": total,
        "PASS": n_pass,
        "FAIL": n_fail,
        "BLOCKED": n_blocked,
        "pass_rate_%": pass_rate,
        "req_covered": f"{covered_reqs}/{len(requirements)}",
        "line_cov_%": line_cov,
        "branch_cov_%": branch_cov,
    }])

    # Lưu CSV & Excel
    df_res.to_csv(out / "test_results.csv", index=False, encoding="utf-8-sig")
    with pd.ExcelWriter(out / "test_report.xlsx", engine="openpyxl") as writer:
        df_sum.to_excel(writer, sheet_name="Summary", index=False)
        df_trace.to_excel(writer, sheet_name="Traceability", index=False)
        df_res.to_excel(writer, sheet_name="Test_Cases", index=False)

    # Vẽ biểu đồ chart.png
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    axes[0].bar(["PASS", "FAIL", "BLOCKED"], [n_pass, n_fail, n_blocked],
                color=["#16a34a", "#dc2626", "#f59e0b"])
    axes[0].set_title(f"{title} - Test Status ({n_pass}/{total} PASS)")
    axes[0].set_ylabel("Số lượng Test Case")

    req_colors = ["#16a34a" if r == "PASS" else ("#dc2626" if r == "FAIL" else "#94a3b8")
                  for r in df_trace["result"]]
    axes[1].bar(df_trace["requirement"], df_trace["total_tests"], color=req_colors)
    axes[1].set_title("Tests per Requirement (Xanh=PASS, Đỏ=FAIL)")
    axes[1].tick_params(axis="x", rotation=45)
    plt.tight_layout()
    plt.savefig(out / "chart.png", dpi=150)
    plt.close(fig)

    # Xuất dashboard.html tổng hợp
    html_content = f"""<!DOCTYPE html>
<html lang="vi"><head><meta charset="utf-8"><title>{title} - Dashboard</title>
<style>body{{font-family:Arial,sans-serif;margin:24px}}table{{border-collapse:collapse;width:100%;margin-bottom:20px}}
th,td{{border:1px solid #cbd5e1;padding:8px;text-align:left}}th{{background:#1e3a8a;color:#fff}}</style></head>
<body><h1>{title} - Test Report Dashboard</h1>
<h2>1. Summary</h2>{df_sum.to_html(index=False)}
<h2>2. Chart</h2><img src="chart.png" style="max-width:900px">
<h2>3. Requirement Traceability</h2>{df_trace.to_html(index=False)}
<h2>4. Detailed Test Results</h2>{df_res.to_html(index=False)}
</body></html>"""
    (out / "dashboard.html").write_text(html_content, encoding="utf-8")

    return df_res, df_sum, df_trace
