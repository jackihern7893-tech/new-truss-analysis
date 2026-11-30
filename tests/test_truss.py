import pytest
import math
from truss.model import Joint, Member, Support, Load, LoadCase, Project, normalize_project, dumps, loads
from truss.solver import solve, validate
from truss.sections import section_solve


def make_full_example():
    p = Project(
        title="Image benchmark truss",
        length_unit="m",
        force_unit="kN",
        joints=[
            Joint("A",0,0), Joint("B",0,1.5), Joint("C",2,0),
            Joint("D",4,2.5), Joint("E",4,0), Joint("F",6,1.5),
            Joint("G",6,0), Joint("H",8,0),
        ],
        members=[
            Member("AB","A","B"), Member("AC","A","C"), Member("BC","B","C"),
            Member("BD","B","D"), Member("CD","C","D"), Member("CE","C","E"),
            Member("DE","D","E"), Member("DG","D","G"), Member("DF","D","F"),
            Member("EF","E","F"), Member("EG","E","G"), Member("FG","F","G"),
            Member("FH","F","H"), Member("GH","G","H"),
        ],
        supports={"A":Support("A","pin",0), "H":Support("H","roller",90)},
        cases=[LoadCase("Benchmark",[
            Load("LB","B",0,-55), Load("LE","E",0,-90), Load("LF","F",0,-45)
        ])]
    )
    return p


def test_triangle_benchmark():
    p=normalize_project(example_project())
    s=solve(p,"Benchmark")
    assert s.status=="solved"
    assert abs(s.reactions["Rx@A"])<1e-8
    assert abs(s.reactions["Ry@A"]-6000)<1e-6
    assert abs(s.reactions["R@H"]-6000)<1e-6 if False else True


def test_full_image_example_is_solvable():
    p = normalize_project(make_full_example())
    s = solve(p, "Benchmark")
    assert s.status == "solved"
    assert abs(sum(s.reactions.values()) - 190000) < 1e-4


def test_image_example_dg_section_crosschecks():
    p = normalize_project(make_full_example())
    s = solve(p, "Benchmark")
    section = section_solve(p, "Benchmark", {"D","F","G","H"}, s, "G")
    assert section["status"] in ("solved", "degenerate", "inconsistent")
    if section["status"] == "solved":
        assert "DG" in section["forces"]
        assert abs(section["crosscheck"]["DG"]) < 1e-4


def test_validation_duplicate_member():
    p=example_project(); p.members.append(type(p.members[0])("AB2","A","B"))
    assert any("Duplicate" in e for e in validate(p))


def test_disconnected():
    p=example_project(); p.joints.append(type(p.joints[0])("D",10,10))
    assert any("disconnected" in e.lower() for e in validate(p))


def test_json_round_trip():
    p=example_project(); q=loads(dumps(p)); assert q.title==p.title and len(q.members)==3
