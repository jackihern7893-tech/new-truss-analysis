import json
import copy
import hashlib
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from truss.model import example_project, blank_project, dumps, loads, normalize_project, length_factor, force_factor, SCHEMA_VERSION
from truss.solver import solve
from truss.visual import plot_truss
from truss.report import report_html, safe_filename

st.set_page_config(page_title="2D Truss Analysis",layout="wide")
if "project" not in st.session_state: st.session_state.project=example_project()
if "selected_case" not in st.session_state: st.session_state.selected_case=st.session_state.project.cases[0].name
if "solution" not in st.session_state: st.session_state.solution=None
if "model_hash" not in st.session_state: st.session_state.model_hash=None

st.title("Interactive 2D Truss Analysis")
project=st.session_state.project

with st.sidebar:
    st.header("Project")
    project.title=st.text_input("Project title",project.title)
    project.length_unit=st.selectbox("Length unit",["m","mm","ft","in"],index=["m","mm","ft","in"].index(project.length_unit))
    project.force_unit=st.selectbox("Force unit",["N","kN","lbf","kip"],index=["N","kN","lbf","kip"].index(project.force_unit))
    project.precision=st.number_input("Report precision",2,12,project.precision)
    uploaded=st.file_uploader("Open JSON project",type=["json"])
    if uploaded:
        try:
            project=loads(uploaded.getvalue().decode("utf-8")); st.session_state.project=project; st.success("Project opened")
        except Exception as e: st.error(str(e))
    if st.button("Load triangular example"):
        st.session_state.project=example_project(); project=st.session_state.project
    if st.button("Start blank"):
        st.session_state.project=blank_project(); project=st.session_state.project
    st.download_button("Download JSON",dumps(project),file_name="truss_project.json",mime="application/json")

build,analyze,report=st.tabs(["Build","Analyze","Report"])

with build:
    st.subheader("Model editor")
    c1,c2,c3=st.columns(3)
    with c1:
        st.markdown("**Joints**")
        for j in project.joints:
            cols=st.columns([1,2,2,1])
            cols[0].write(j.id)
            j.x=cols[1].number_input(f"x {j.id}",value=float(j.x),key="jx"+j.id)
            j.y=cols[2].number_input(f"y {j.id}",value=float(j.y),key="jy"+j.id)
            if cols[3].button("×",key="dj"+j.id):
                dependent=[m.id for m in project.members if j.id in (m.joint1,m.joint2)]
                if dependent:
                    st.warning("Cannot delete joint with dependent members: "+", ".join(dependent)+"; delete them first")
                elif any(s.joint==j.id for s in project.supports.values()) or any(l.joint==j.id for c in project.cases for l in c.loads):
                    st.warning("Delete affected supports and loads before deleting this joint")
                else:
                    project.joints=[x for x in project.joints if x.id!=j.id]
                    st.rerun()
        with st.expander("Add joint"):
            jid=st.text_input("Joint ID",key="newjid")
            x=st.number_input("x",key="newjx"); y=st.number_input("y",key="newjy")
            if st.button("Add node"):
                if jid and jid not in {q.id for q in project.joints}:
                    project.joints.append(type(project.joints[0])(jid,x,y)) if project.joints else st.session_state.project.joints.append(__import__('truss.model',fromlist=['Joint']).Joint(jid,x,y))
                    st.rerun()
                else: st.error("Joint ID is required and unique")
    with c2:
        st.markdown("**Members**")
        if project.joints:
            ids=[j.id for j in project.joints]
            mid=st.text_input("Member ID")
            ca=st.selectbox("Endpoint 1",ids,key="ma")
            cb=st.selectbox("Endpoint 2",ids,key="mb")
            if st.button("Add member"):
                edge=tuple(sorted((ca,cb)))
                if ca==cb: st.error("A member cannot join a joint to itself")
                elif any(tuple(sorted((m.joint1,m.joint2)))==edge for m in project.members): st.error("Duplicate undirected member")
                elif mid and mid not in {m.id for m in project.members}:
                    project.members.append(__import__('truss.model',fromlist=['Member']).Member(mid,ca,cb)); st.rerun()
                else: st.error("Member ID is required and unique")
        if project.members:
            for m in project.members:
                cols=st.columns([1,4,1])
                cols[0].write(m.id); cols[1].write(f"{m.joint1} – {m.joint2}")
                if cols[2].button("×",key="dm"+m.id): project.members=[x for x in project.members if x.id!=m.id]; st.rerun()
    with c3:
        st.markdown("**Supports**")
        if project.joints:
            sj=st.selectbox("Support joint",[j.id for j in project.joints],key="sj")
            kind=st.selectbox("Type",["free","pin","roller"])
            angle=st.number_input("Roller reaction angle CCW from +x (deg)",0.0,360.0,90.0)
            if st.button("Set support"):
                if kind=="free": project.supports.pop(sj,None)
                else: project.supports[sj]=__import__('truss.model',fromlist=['Support']).Support(sj,kind,angle)
                st.rerun()
        if project.supports:
            for jid,s in list(project.supports.items()):
                cols=st.columns([3,1]); cols[0].write(f"{jid}: {s.kind}"+(f", {s.angle_deg:g}°" if s.kind=="roller" else ""))
                if cols[1].button("×",key="ds"+jid): project.supports.pop(jid,None); st.rerun()

    st.markdown("**Loads by case**")
    cn=st.text_input("New case name")
    if st.button("Add load case") and cn and cn not in {c.name for c in project.cases}: project.cases.append(__import__('truss.model',fromlist=['LoadCase']).LoadCase(cn)); st.rerun()
    if project.cases:
        case_names=[c.name for c in project.cases]
        active=st.selectbox("Selected load case",case_names,index=case_names.index(st.session_state.selected_case) if st.session_state.selected_case in case_names else 0)
        st.session_state.selected_case=active
        case=next(c for c in project.cases if c.name==active)
        if project.joints:
            lj=st.selectbox("Load joint",[j.id for j in project.joints],key="lj")
            fx=st.number_input("Fx ("+project.force_unit+")",key="lfx"); fy=st.number_input("Fy ("+project.force_unit+")",key="lfy")
            lid=st.text_input("Load ID",key="lid")
            if st.button("Add load"):
                if lid and lid not in {l.id for l in case.loads}: case.loads.append(__import__('truss.model',fromlist=['Load']).Load(lid,lj,fx,fy)); st.rerun()
                else: st.error("Load ID is required and unique within the case")
        for load in case.loads:
            cols=st.columns([2,2,2,2,1]); cols[0].write(load.id); cols[1].write(load.joint); cols[2].write(f"Fx={load.fx:g} {project.force_unit}"); cols[3].write(f"Fy={load.fy:g} {project.force_unit}")
            if cols[4].button("×",key="dl"+load.id): case.loads=[l for l in case.loads if l.id!=load.id]; st.rerun()

    st.markdown("**Scaled diagram (y positive upward)**")
    st.plotly_chart(plot_truss(project, next((c for c in project.cases if c.name==st.session_state.selected_case),None)),use_container_width=True)

with analyze:
    st.subheader("Equilibrium analysis")
    st.caption("Pin = independent x/y reactions. Roller = one reaction in the entered reaction direction. + member force = tension.")
    if st.button("Solve selected case",type="primary"):
        normalized=normalize_project(project)
        st.session_state.solution=solve(normalized,st.session_state.selected_case)
        st.session_state.model_hash=hashlib.sha256(dumps(project).encode()).hexdigest()
    sol=st.session_state.solution
    if sol:
        if sol.status=="solved":
            st.success("Solved: full-rank, unique solution")
            st.write(sol.countcheck); st.write(f"Rank {sol.rank}/{sol.rows} rows, {sol.cols} columns; condition number {sol.condition:.3e}")
            st.metric("Maximum joint residual",f"{sol.max_joint_residual:.3e} N")
            st.plotly_chart(plot_truss(project,next(c for c in project.cases if c.name==st.session_state.selected_case),sol.forces,sol.reactions),use_container_width=True)
            st.subheader("Member forces")
            rows=[]
            for m in project.members:
                v=sol.forces[m.id]; typ="Tension" if v>1e-8 else "Compression" if v<-1e-8 else "Zero"
                rows.append({"Member":m.id,"Force":v,"Unit":project.force_unit,"Type":typ})
            st.dataframe(pd.DataFrame(rows),use_container_width=True)
            st.subheader("Reactions")
            st.dataframe(pd.DataFrame([{"Reaction":k,"Value":v,"Unit":project.force_unit} for k,v in sol.reactions.items()]),use_container_width=True)
            st.subheader("Selected joint")
            jid=st.selectbox("Joint",[j.id for j in project.joints],key="viewjoint")
            rx,ry,res=sol.residuals[jid]
            st.write(f"ΣFx residual = {rx:.3e} N; ΣFy residual = {ry:.3e} N; magnitude = {res:.3e} N")
        else:
            st.error("Analysis blocked")
            for d in sol.diagnostics: st.write("• "+d)
            st.write(getattr(sol,"countcheck",""))
    else:
        st.info("The model is unsolved. Select Analyze and solve a load case.")

with report:
    st.subheader("Standalone HTML report")
    sol=st.session_state.solution
    current_hash=hashlib.sha256(dumps(project).encode()).hexdigest()
    stale=sol is None or st.session_state.model_hash!=current_hash
    if stale:
        st.warning("Export blocked: results are unsolved or stale. Solve again after model changes.")
    else:
        normalized=normalize_project(project)
        case=next(c for c in normalized.cases if c.name==st.session_state.selected_case)
        display=next(c for c in project.cases if c.name==st.session_state.selected_case)
        if sol.status=="solved":
            display_solution=copy.deepcopy(sol)
            html=report_html(project,display,display_solution)
            st.download_button("Download standalone HTML",html,file_name=safe_filename(project.title),mime="text/html")
        else: st.error("Solved status required for export")
