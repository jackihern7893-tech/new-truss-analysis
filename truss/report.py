from __future__ import annotations
import html
import math
import re

from truss.visual import svg_for_report


def safe_filename(title: str):
    base=re.sub(r'[^A-Za-z0-9_-]+','_',html.unescape(title)).strip('_')
    return (base or 'truss_report')+'.html'


def report_html(project, case, solution, section=None):
    title=html.escape(project.title); cname=html.escape(case.name)
    precision=project.precision
    ff=1.0
    try:
        from truss.model import force_factor
        ff=force_factor(project.force_unit)
    except Exception:
        pass
    def f(x):
        if abs(x)<10**(-precision): x=0.0
        return f"{x:.{precision}g}"

    # support reactions and loads are in the solver's normalized N system
    rx=sum(v for k,v in solution.reactions.items() if k.startswith("Rx@"))/ff
    ay=sum(v for k,v in solution.reactions.items() if k.startswith("Ry@"))/ff
    roller=sum(v for k,v in solution.reactions.items() if k.startswith("R@"))/ff

    parts=[f"<!doctype html><html><head><meta charset='utf-8'><title>{title}</title><style>",
           "body{font-family:system-ui,sans-serif;max-width:1000px;margin:auto;padding:24px;color:#222}table{border-collapse:collapse;width:100%;margin:8px 0}th,td{border:1px solid #aaa;padding:6px;text-align:left}svg{max-width:100%;height:auto}.box{background:#f4f6f8;padding:12px;border-radius:6px}pre{overflow-x:auto;background:#f6f8fa;padding:12px;border-radius:6px}@media print{details>div{display:block}details{page-break-inside:auto}.no-print{display:none}}",
           "</style></head><body>",f"<h1>{title}</h1><p><b>Load case:</b> {cname}</p>",
           "<h2>Assumptions and sign conventions</h2><div class='box'>Planar pin-jointed, straight two-force members; ideal bilateral supports; undeformed geometry; axial-only forces. Positive member force is tension. +x is right, +y is up, positive moments are counterclockwise.</div>",
           f"<p><b>Units:</b> {html.escape(project.length_unit)} for length and {html.escape(project.force_unit)} for force. Calculations were performed in m/N and converted only for display.</p>",
           "<h2>Solved diagram</h2>"]

    display_forces={k:v/ff for k,v in solution.forces.items()}
    display_reactions={k:v/ff for k,v in solution.reactions.items()}
    parts.append(svg_for_report(project,display_forces,display_reactions))
    parts.append("<p>Blue = tension, red = compression, gray = zero. Arrow scales are schematic.</p>")

    parts.append("<h2>Model inputs</h2><table><tr><th>Joint</th><th>x</th><th>y</th></tr>")
    for j in project.joints: parts.append(f"<tr><td>{html.escape(j.id)}</td><td>{f(j.x)}</td><td>{f(j.y)}</td></tr>")
    parts.append("</table><table><tr><th>Member</th><th>Endpoints</th></tr>")
    for m in project.members: parts.append(f"<tr><td>{html.escape(m.id)}</td><td>{html.escape(m.joint1)}–{html.escape(m.joint2)}</td></tr>")
    parts.append("</table>")

    # Whole-truss equilibrium and substitutions.
    parts.append("<h2>1. Whole-truss free-body equilibrium</h2>")
    fx=sum(l.fx for l in case.loads)/ff
    fy=sum(l.fy for l in case.loads)/ff
    moment=0.0
    jm={j.id:j for j in project.joints}
    for l in case.loads:
        j=jm[l.joint]
        moment += j.x*l.fy/ff - j.y*l.fx/ff
    parts.append("<pre>")
    parts.append(html.escape(f"ΣFx = 0: {f(fx)} {project.force_unit} external x-load + support x reactions = 0\n"))
    parts.append(html.escape(f"ΣFy = 0: Ay + By/other roller reaction + ({f(fy)}) = 0\n"))
    parts.append(html.escape(f"ΣM about A = 0: moment of applied loads = {f(moment)} {project.force_unit}-{project.length_unit}\n"))
    parts.append(html.escape("The worked reactions below are obtained from the same full equilibrium equations used by the joint system.\n"))
    parts.append("</pre>")

    parts.append("<h2>2. Support reactions</h2><table><tr><th>Reaction</th><th>Value</th></tr>")
    for name,v in display_reactions.items(): parts.append(f"<tr><td>{html.escape(name)}</td><td>{f(v)} {html.escape(project.force_unit)}</td></tr>")
    parts.append("</table>")

    parts.append("<h2>3. Joint-equilibrium solution</h2><details open><summary>Matrix assembly</summary><div><pre>")
    parts.append(html.escape("A q = -p\n"+solution.countcheck+"\nrank = %d; matrix rows = %d; columns = %d; condition number = %.6g"%(solution.rank,solution.rows,solution.cols,solution.condition)))
    parts.append("</pre></div></details>")

    parts.append("<h3>Joint residuals</h3><table><tr><th>Joint</th><th>ΣFx residual</th><th>ΣFy residual</th><th>Magnitude</th></tr>")
    for jid,(jrx,jry,res) in solution.residuals.items():
        parts.append(f"<tr><td>{html.escape(jid)}</td><td>{f(jrx/ff)} {html.escape(project.force_unit)}</td><td>{f(jry/ff)} {html.escape(project.force_unit)}</td><td>{f(res/ff)} {html.escape(project.force_unit)}</td></tr>")
    parts.append("</table>")

    if section:
        parts.append("<h2>4. Method of sections</h2><details open><summary>Cut equilibrium</summary><div>")
        mids=", ".join(html.escape(m.id) for m in section.get("members",[]))
        parts.append(f"<p><b>Crossing member(s):</b> {mids}</p>")
        parts.append(f"<p><b>Moment center:</b> {html.escape(section.get('moment_center',''))}</p>")
        if section.get("status")=="solved":
            A=section["A"]; b=section["b"]
            names=[m.id for m in section["members"]]
            parts.append("<p>Assume every crossing member force is positive in tension. The isolated-side equations are:</p><pre>")
            equations=[]
            labels=["ΣFx","ΣFy","ΣM"]
            for r,label in enumerate(labels):
                terms=[]
                for c,name in enumerate(names):
                    coeff=A[r,c]/ff
                    terms.append(f"({f(coeff)}) {name}")
                rhs=b[r]/ff
                equations.append(f"{label} = 0: " + " + ".join(terms) + f" + ({f(rhs)}) = 0")
            parts.append(html.escape("\n".join(equations)))
            parts.append("</pre><table><tr><th>Cut member</th><th>Force</th><th>Type</th><th>Joint-solution difference</th></tr>")
            for name,value in section["forces"].items():
                value_display=value/ff
                typ="Tension" if value_display>10**(-precision) else "Compression" if value_display<-10**(-precision) else "Zero"
                diff=section["crosscheck"][name]/ff
                parts.append(f"<tr><td>{html.escape(name)}</td><td>{f(value_display)} {html.escape(project.force_unit)}</td><td>{typ}</td><td>{f(diff)} {html.escape(project.force_unit)}</td></tr>")
            parts.append("</table>")
        else:
            parts.append("<p><b>Status:</b> "+html.escape(section.get("status","invalid"))+"</p>")
            for diagnostic in section.get("diagnostics",[]): parts.append("<p>"+html.escape(diagnostic)+"</p>")
        parts.append("</div></details>")

    parts.append("<h2>5. Member forces</h2><table><tr><th>Member</th><th>Force</th><th>Type</th></tr>")
    for m in project.members:
        v=display_forces[m.id]; typ="Tension" if v>10**(-precision) else "Compression" if v<-(10**(-precision)) else "Zero"
        parts.append(f"<tr><td>{html.escape(m.id)}</td><td>{f(v)} {html.escape(project.force_unit)}</td><td>{typ}</td></tr>")
    parts.append("</table>")

    parts.append(f"<h2>Verification</h2><p>Status: solved</p><p>Maximum joint residual: {f(solution.max_joint_residual/ff)} {html.escape(project.force_unit)}.</p>")
    parts.append("<h2>Legend</h2><p>Positive force = tension; negative = compression. +x right, +y up, and positive moment is counterclockwise.</p>")
    parts.append("</body></html>")
    return ''.join(parts)
