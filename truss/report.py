"""Standalone HTML report generation."""
from __future__ import annotations

import html
import re
from truss.visual import svg_for_report

def safe_filename(title: str):
    base=re.sub(r'[^A-Za-z0-9_-]+','_',html.unescape(title)).strip('_')
    return (base or 'truss_report')+'.html'

def report_html(project, case, solution):
    title=html.escape(project.title); cname=html.escape(case.name)
    precision=project.precision
    def f(x):
        if abs(x)<10**(-precision): x=0.0
        return (f"{x:.{precision}g}")
    parts=[f"<!doctype html><html><head><meta charset='utf-8'><title>{title}</title><style>",
           "body{font-family:system-ui,sans-serif;max-width:1000px;margin:auto;padding:24px;color:#222}table{border-collapse:collapse;width:100%;margin:8px 0}th,td{border:1px solid #aaa;padding:6px;text-align:left}svg{max-width:100%;height:auto}.box{background:#f4f6f8;padding:12px;border-radius:6px}details{margin:8px 0}@media print{details{display:block}details>div{display:block}.no-print{display:none}}",
           "</style></head><body>",f"<h1>{title}</h1><p><b>Load case:</b> {cname}</p>",
           "<h2>Assumptions and sign conventions</h2><div class='box'>Planar pin-jointed, straight two-force members; ideal bilateral supports; undeformed geometry; axial-only forces. Educational statics tool. Positive member force is tension. +x is right, +y is up, and positive moments are counterclockwise.</div>",
           f"<p><b>Units:</b> {html.escape(project.length_unit)} for length, {html.escape(project.force_unit)} for force. Internal calculation in m/N. Report precision: {precision} significant digits.</p>",
           "<h2>Solved diagram</h2>"]
    parts.append(svg_for_report(project,solution.forces,solution.reactions))
    parts.append("<p>Blue = tension, red = compression, gray = zero. Arrow scales are schematic.</p>")
    parts.append("<h2>Model inputs</h2><table><tr><th>Joint</th><th>x</th><th>y</th></tr>")
    for j in project.joints: parts.append(f"<tr><td>{html.escape(j.id)}</td><td>{f(j.x)}</td><td>{f(j.y)}</td></tr>")
    parts.append("</table><table><tr><th>Member</th><th>Endpoints</th></tr>")
    for m in project.members: parts.append(f"<tr><td>{html.escape(m.id)}</td><td>{html.escape(m.joint1)}–{html.escape(m.joint2)}</td></tr>")
    parts.append("</table>")
    parts.append("<h2>Member forces</h2><table><tr><th>Member</th><th>Force</th><th>Type</th></tr>")
    for m in project.members:
        v=solution.forces[m.id]; typ="Tension" if v>10**(-precision) else "Compression" if v<-(10**(-precision)) else "Zero"
        parts.append(f"<tr><td>{html.escape(m.id)}</td><td>{f(v)} {html.escape(project.force_unit)}</td><td>{typ}</td></tr>")
    parts.append("</table><h2>Support reactions</h2><table><tr><th>Reaction</th><th>Value</th></tr>")
    for name,v in solution.reactions.items(): parts.append(f"<tr><td>{html.escape(name)}</td><td>{f(v)} {html.escape(project.force_unit)}</td></tr>")
    parts.append("</table>")
    parts.append("<h2>Worked equilibrium solution</h2><details open><summary>System assembly</summary><div><pre>")
    parts.append(html.escape("A q = -p\n"+solution.countcheck+"\nrank = %d; matrix rows = %d; columns = %d; condition number = %.6g"%(solution.rank,solution.rows,solution.cols,solution.condition)))
    parts.append("</pre></details></div>")
    parts.append("<h3>Joint equations</h3>")
    for jid,j in [(j.id,j) for j in project.joints]:
        rx,ry,res=solution.residuals[jid]
        parts.append(f"<details><summary>Joint {html.escape(jid)}</summary><div><b>ΣFx = 0</b> and <b>ΣFy = 0</b>; residual = ({f(rx)}, {f(ry)}) {html.escape(project.force_unit)}, magnitude {f(res)} {html.escape(project.force_unit)}.</div></details>")
    parts.append(f"<h2>Verification</h2><p>Status: solved</p><p>Maximum joint residual: {f(solution.max_joint_residual)} {html.escape(project.force_unit)}.</p>")
    parts.append("<h2>Legend</h2><p>+ tension, − compression, 0/near-zero. Roller reaction direction is explicitly as entered. Results are unique only for this full-rank system.</p>")
    parts.append("</body></html>")
    return ''.join(parts)
