"""Plotly and SVG visual helpers."""
from __future__ import annotations

import html
import plotly.graph_objects as go

TENSION="#1f77b4"; COMPRESSION="#d62728"; ZERO="#7f7f7f"

def plot_truss(project, case=None, forces=None, reactions=None, width=780, height=520):
    fig=go.Figure()
    xs=[]; ys=[]
    for j in project.joints: xs.append(j.x); ys.append(j.y)
    # members
    for mem in project.members:
        a=next(j for j in project.joints if j.id==mem.joint1); b=next(j for j in project.joints if j.id==mem.joint2)
        val=forces.get(mem.id,0.0) if forces else 0.0
        label="T" if val>1e-8 else "C" if val<-1e-8 else "Z"
        color=TENSION if val>1e-8 else COMPRESSION if val<-1e-8 else ZERO
        fig.add_trace(go.Scatter(x=[a.x,b.x],y=[a.y,b.y],mode="lines",line=dict(color=color,width=5),hovertext=f"{mem.id}: {val:.6g}",name=f"{mem.id} ({label})"))
        fig.add_annotation(x=(a.x+b.x)/2,y=(a.y+b.y)/2,text=f"{mem.id}<br>{val:.6g}",showarrow=False,bgcolor="white")
    # joints
    fig.add_trace(go.Scatter(x=xs,y=ys,mode="markers+text",text=[j.id for j in project.joints],textposition="top center",marker=dict(size=12,color="#202020"),name="Joints"))
    if case:
        for load in case.loads:
            j=next((q for q in project.joints if q.id==load.joint),None)
            if j and (load.fx or load.fy):
                fig.add_annotation(x=j.x,y=j.y,ax=j.x-load.fx*0.02,ay=j.y-load.fy*0.02,xref="x",yref="y",axref="x",ayref="y",arrowhead=3,arrowsize=1.2,arrowcolor="#111111",text="")
    fig.update_layout(width=width,height=height,showlegend=True,xaxis=dict(scaleanchor="y",scaleratio=1,gridcolor="#ddd",title="x ("+project.length_unit+")"),yaxis=dict(gridcolor="#ddd",title="y ("+project.length_unit+")"),title=project.title)
    return fig

def svg_for_report(project, forces=None, reactions=None, width=760,height=520):
    """Standalone SVG with positive-tension encoding; no external assets."""
    xs=[j.x for j in project.joints]; ys=[j.y for j in project.joints]
    if not xs: return '<svg xmlns="http://www.w3.org/2000/svg"></svg>'
    xmin,xmax=min(xs),max(xs); ymin,ymax=min(ys),max(ys)
    padx=max((xmax-xmin)*0.12,0.5); pady=max((ymax-ymin)*0.12,0.5)
    xmin-=padx; xmax+=padx; ymin-=pady; ymax+=pady
    sx=lambda x: 55+(x-xmin)/(xmax-xmin)*(width-110)
    sy=lambda y: height-55-(y-ymin)/(ymax-ymin)*(height-110)
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img"><rect width="100%" height="100%" fill="white"/>']
    for mem in project.members:
        a=next(j for j in project.joints if j.id==mem.joint1); b=next(j for j in project.joints if j.id==mem.joint2)
        val=(forces or {}).get(mem.id,0); color=TENSION if val>1e-8 else COMPRESSION if val<-1e-8 else ZERO
        parts.append(f'<line x1="{sx(a.x):.2f}" y1="{sy(a.y):.2f}" x2="{sx(b.x):.2f}" y2="{sy(b.y):.2f}" stroke="{color}" stroke-width="5"/>')
        parts.append(f'<text x="{sx((a.x+b.x)/2):.2f}" y="{sy((a.y+b.y)/2)-5:.2f}" font-size="12" text-anchor="middle">{html.escape(mem.id)}: {val:.6g}</text>')
    for j in project.joints:
        parts.append(f'<circle cx="{sx(j.x):.2f}" cy="{sy(j.y):.2f}" r="7" fill="#202020"/><text x="{sx(j.x):.2f}" y="{sy(j.y)-10:.2f}" font-size="13" text-anchor="middle">{html.escape(j.id)}</text>')
    parts.append('</svg>')
    return ''.join(parts)
