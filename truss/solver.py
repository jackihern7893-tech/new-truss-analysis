"""Independent method-of-joints solver for planar pin-jointed trusses."""
from __future__ import annotations

import math
import numpy as np

class TrussValidationError(ValueError): pass

class Solution:
    def __init__(self, status="unsolved", diagnostics=None, **kwargs):
        self.status=status
        self.diagnostics=diagnostics or []
        for k,v in kwargs.items(): setattr(self,k,v)

def validate(project):
    errors=[]
    js={j.id:j for j in project.joints}
    if len(js)!=len(project.joints): errors.append("Joint IDs must be unique")
    ms=set()
    for m in project.members:
        if m.joint1 not in js or m.joint2 not in js: errors.append(f"Member {m.id} references a missing joint")
        if m.joint1==m.joint2: errors.append(f"Member {m.id} is a zero-length self-edge")
        elif m.joint1 in js and m.joint2 in js:
            edge=tuple(sorted((m.joint1,m.joint2)))
            if edge in ms: errors.append(f"Duplicate member edge {m.joint1}-{m.joint2}")
            ms.add(edge)
            a,b=js[m.joint1],js[m.joint2]
            length=math.hypot(b.x-a.x,b.y-a.y)
            if length<=1e-10: errors.append(f"Member {m.id} has near-zero length")
    if len(js)==0: errors.append("The truss has no joints")
    # Finite values and support references
    for j in project.joints:
        if not math.isfinite(j.x) or not math.isfinite(j.y): errors.append(f"Joint {j.id} has non-finite coordinates")
    for k,s in project.supports.items():
        if s.joint not in js: errors.append(f"Support at missing joint {s.joint}")
        if s.kind not in ("pin","roller","free"): errors.append(f"Unsupported restraint type {s.kind}")
        if s.kind=="roller" and not math.isfinite(s.angle_deg): errors.append("Roller angle must be finite")
    # disconnected components
    if js:
        adj={j:set() for j in js}
        for m in project.members:
            if m.joint1 in js and m.joint2 in js:
                adj[m.joint1].add(m.joint2); adj[m.joint2].add(m.joint1)
        seen=set(); stack=[next(iter(js))]
        while stack:
            u=stack.pop()
            if u in seen: continue
            seen.add(u); stack.extend(adj[u]-seen)
        if len(seen)!=len(js): errors.append("Geometry is disconnected")
    for c in project.cases:
        for l in c.loads:
            if l.joint not in js: errors.append(f"Load {l.id} references missing joint {l.joint}")
            if not math.isfinite(l.fx) or not math.isfinite(l.fy): errors.append(f"Load {l.id} has non-finite components")
    return errors

def solve(project, case_name: str):
    errors=validate(project)
    if errors:
        return Solution("unsupported", errors)
    case=next((c for c in project.cases if c.name==case_name),None)
    if case is None: return Solution("unsupported",["Selected load case does not exist"])
    joints={j.id:j for j in project.joints}; n=len(project.joints); m=len(project.members)
    supports=[]
    for k,s in project.supports.items():
        if s.kind=="pin":
            supports.append((s.joint,0.0,"Rx")); supports.append((s.joint,math.pi/2,"Ry"))
        elif s.kind=="roller":
            a=math.radians(s.angle_deg); supports.append((s.joint,a,"R"))
    r=len(supports); rows=2*n; cols=m+r
    A=np.zeros((rows,cols)); b=np.zeros(rows)
    joint_index={jid:i for i,jid in enumerate(joints)}
    p={j:np.array([0.0,0.0]) for j in joints}
    for load in case.loads:
        p[load.joint]+=np.array([load.fx,load.fy])
    # member columns
    for ci,mem in enumerate(project.members):
        a=joints[mem.joint1]; z=joints[mem.joint2]
        L=math.hypot(z.x-a.x,z.y-a.y)
        u=np.array([(z.x-a.x)/L,(z.y-a.y)/L])
        ia=joint_index[mem.joint1]; iz=joint_index[mem.joint2]
        A[2*ia,ci]+=u[0]; A[2*ia+1,ci]+=u[1]
        A[2*iz,ci]-=u[0]; A[2*iz+1,ci]-=u[1]
    # restraint columns: n(e_e) in both x/y rows
    for ci,(jid,angle,name) in enumerate(supports,start=m):
        i=joint_index[jid]; A[2*i,ci]=math.cos(angle); A[2*i+1,ci]=math.sin(angle)
    for jid,i in joint_index.items():
        b[2*i]=-p[jid][0]; b[2*i+1]=-p[jid][1]
    rank=np.linalg.matrix_rank(A,tol=max(rows,cols)*np.finfo(float).eps*np.linalg.svd(A)[1].max())
    s=np.linalg.svd(A,compute_uv=False)
    cond=float(s[0]/s[-1]) if s[-1]>np.finfo(float).eps else float("inf")
    countcheck="m+r = %d+%d = %d; 2j = %d"%(m,r,m+r,rows)
    mapping=[]
    for ci,mem in enumerate(project.members): mapping.append((ci,mem.id,"member force (tension positive)"))
    for ci,(jid,ang,name) in enumerate(supports,start=m): mapping.append((ci,f"{name}@{jid}","support reaction along %.6g deg"%math.degrees(ang)))
    diag=[countcheck]
    if rank!=rows or rank!=cols:
        residual= np.linalg.norm(A@np.linalg.lstsq(A,b,rcond=None)[0]-b,np.inf) if cols else 0
        if rank<cols:
            diag.append("rank-deficient: redundant member/restrraint count or mechanism (rank %d of %d columns)"%(rank,cols))
        if rank<rows:
            diag.append("rank-deficient equilibrium constraints (rank %d of %d rows)"%(rank,rows))
        if residual>1e-8:
            diag.append("Loads are inconsistent with equilibrium constraints")
        else:
            diag.append("Deficient system is load-compatible but forces/reactions are nonunique")
        return Solution("unsupported",diag,A=A,b=b,rank=rank,cols=cols,rows=rows,condition=cond,countcheck=countcheck,mapping=mapping)
    if not np.isfinite(cond) or cond>1e12:
        return Solution("unsupported",diag+["Ill-conditioned full-rank system; condition number %.3e"%cond],A=A,b=b,rank=rank,cols=cols,rows=rows,condition=cond,countcheck=countcheck,mapping=mapping)
    q=np.linalg.solve(A,b)
    forces={mem.id:float(q[i]) for i,mem in enumerate(project.members)}
    reactions={name+"@"+jid:float(q[m+k]) for k,(jid,ang,name) in enumerate(supports)}
    # residual by joint
    residuals={}
    maxres=0.0
    for jid,j in joint_index.items():
        rx=0.0; ry=0.0
        for ci,mem in enumerate(project.members):
            a=joints[mem.joint1]; z=joints[mem.joint2]
            if jid not in (mem.joint1,mem.joint2): continue
            L=math.hypot(z.x-a.x,z.y-a.y)
            u=np.array([(z.x-a.x)/L,(z.y-a.y)/L])
            sign=1 if mem.joint1==jid else -1
            rx+=forces[mem.id]*sign*u[0]; ry+=forces[mem.id]*sign*u[1]
        for load in case.loads:
            if load.joint==jid: rx+=load.fx; ry+=load.fy
        for k,(sj,ang,name) in enumerate(supports):
            if sj==jid:
                rr=q[m+k]; rx+=rr*math.cos(ang); ry+=rr*math.sin(ang)
        residuals[jid]=(float(rx),float(ry),math.hypot(rx,ry)); maxres=max(maxres,residuals[jid][2])
    force_scale=max([abs(x) for x in forces.values()] or [1.0]); load_scale=max([abs(l.fx)+abs(l.fy) for l in case.loads]+[1.0])
    tol=max(1e-9,1e-8*max(force_scale,load_scale))
    if maxres>tol:
        return Solution("unsupported",["Joint equilibrium residual exceeds tolerance: %.3e"%maxres]+diag)
    return Solution("solved",["Full-rank direct solution; global equilibrium verified"]+diag,A=A,b=b,rank=rank,cols=cols,rows=rows,condition=cond,
                   forces=forces,reactions=reactions,residuals=residuals,max_joint_residual=maxres,countcheck=countcheck,mapping=mapping,project=project,case=case,
                   supports=supports,forces_scale=force_scale)
