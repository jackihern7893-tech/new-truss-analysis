"""2D truss project model and JSON schema."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Dict, List

SCHEMA_VERSION = 1

@dataclass
class Joint:
    id: str
    x: float
    y: float

@dataclass
class Member:
    id: str
    joint1: str
    joint2: str

@dataclass
class Support:
    joint: str
    kind: str = "free"
    angle_deg: float = 90.0

@dataclass
class Load:
    id: str
    joint: str
    fx: float = 0.0
    fy: float = 0.0

@dataclass
class LoadCase:
    name: str
    loads: List[Load] = field(default_factory=list)

@dataclass
class Project:
    title: str = "Untitled Truss"
    length_unit: str = "m"
    force_unit: str = "kN"
    precision: int = 6
    joints: List[Joint] = field(default_factory=list)
    members: List[Member] = field(default_factory=list)
    supports: Dict[str, Support] = field(default_factory=dict)
    cases: List[LoadCase] = field(default_factory=lambda: [LoadCase("Case 1")])
    schema_version: int = SCHEMA_VERSION


def example_project() -> Project:
    p = Project(title="Triangular benchmark", joints=[Joint("A",0,0),Joint("B",4,0),Joint("C",2,3)],
                members=[Member("AB","A","B"),Member("AC","A","C"),Member("BC","B","C")],
                supports={"A":Support("A","pin",0),"B":Support("B","roller",90)})
    p.cases=[LoadCase("Benchmark",[Load("P1","C",0,-12)])]
    return p


def full_example_project() -> Project:
    p = Project(
        title="Determine force in member DG",
        length_unit="m", force_unit="kN", precision=6,
        joints=[Joint("A",0,0), Joint("B",0,1.5), Joint("C",2,0), Joint("D",4,2.5),
                Joint("E",4,0), Joint("F",6,1.5), Joint("G",6,0), Joint("H",8,0)],
        members=[Member("AB","A","B"), Member("AC","A","C"), Member("BC","B","C"),
                 Member("BD","B","D"), Member("CD","C","D"), Member("CE","C","E"),
                 Member("DE","D","E"), Member("DG","D","G"), Member("DF","D","F"),
                 Member("EF","E","F"), Member("EG","E","G"), Member("FG","F","G"),
                 Member("FH","F","H"), Member("GH","G","H")],
        supports={"A":Support("A","pin",0), "H":Support("H","roller",90)},
        cases=[LoadCase("Benchmark",[Load("LB","B",0,-55),Load("LE","E",0,-90),Load("LF","F",0,-45)])]
    )
    return p


def blank_project() -> Project:
    return Project(title="Blank Truss")


def from_dict(d: dict) -> Project:
    if d.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"Unsupported JSON schema version: {d.get('schema_version')}")
    p=Project(title=str(d.get("title","Untitled Truss")), length_unit=d.get("length_unit","m"),
              force_unit=d.get("force_unit","kN"), precision=int(d.get("precision",6)),
              joints=[Joint(str(x["id"]),float(x["x"]),float(x["y"])) for x in d.get("joints",[])],
              members=[Member(str(x["id"]),str(x["joint1"]),str(x["joint2"])) for x in d.get("members",[])],
              supports={str(k):Support(str(v["joint"]),str(v.get("kind","free")),float(v.get("angle_deg",90))) for k,v in d.get("supports",{}).items()},
              cases=[LoadCase(str(c["name"]),[Load(str(l["id"]),str(l["joint"]),float(l.get("fx",0)),float(l.get("fy",0))) for l in c.get("loads",[])]) for c in d.get("cases",[])])
    p.schema_version=SCHEMA_VERSION
    return p


def to_dict(p: Project) -> dict:
    d=asdict(p); d["schema_version"]=SCHEMA_VERSION; return d


def dumps(p: Project) -> str:
    return json.dumps(to_dict(p),indent=2,ensure_ascii=False)


def loads(s: str) -> Project:
    return from_dict(json.loads(s))

_LENGTH_FACTORS={"m":1.0,"mm":0.001,"ft":0.3048,"in":0.0254}
_FORCE_FACTORS={"N":1.0,"kN":1000.0,"lbf":4.4482216152605,"kip":4448.2216152605}

def length_factor(unit: str) -> float:
    if unit not in _LENGTH_FACTORS: raise ValueError("Unsupported length unit")
    return _LENGTH_FACTORS[unit]

def force_factor(unit: str) -> float:
    if unit not in _FORCE_FACTORS: raise ValueError("Unsupported force unit")
    return _FORCE_FACTORS[unit]

def normalize_project(p: Project):
    lf=length_factor(p.length_unit); ff=force_factor(p.force_unit)
    q=Project(title=p.title,length_unit=p.length_unit,force_unit=p.force_unit,precision=p.precision,
              joints=[Joint(j.id,j.x*lf,j.y*lf) for j in p.joints],
              members=[Member(m.id,m.joint1,m.joint2) for m in p.members],
              supports={k:Support(v.joint,v.kind,v.angle_deg) for k,v in p.supports.items()},
              cases=[LoadCase(c.name,[Load(l.id,l.joint,l.fx*ff,l.fy*ff) for l in c.loads]) for c in p.cases],
              schema_version=SCHEMA_VERSION)
    q.length_unit="m"; q.force_unit="N"
    return q
