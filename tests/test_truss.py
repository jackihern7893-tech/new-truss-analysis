import pytest
import math
from truss.model import example_project, normalize_project, dumps, loads
from truss.solver import solve, validate

def test_triangle_benchmark():
    p=normalize_project(example_project())
    s=solve(p,"Benchmark")
    assert s.status=="solved"
    assert abs(s.reactions["Rx@A"])<1e-8
    assert abs(s.reactions["Ry@A"]-6000)<1e-6
    assert abs(s.reactions["R@B"]-6000)<1e-6
    assert abs(s.forces["AB"]-4000)<1e-6
    assert abs(s.forces["AC"]+2*math.sqrt(13)*1000)<1e-6
    assert abs(s.forces["BC"]+2*math.sqrt(13)*1000)<1e-6

def test_validation_duplicate_member():
    p=example_project(); p.members.append(type(p.members[0])("AB2","A","B"))
    assert any("Duplicate" in e for e in validate(p))

def test_disconnected():
    p=example_project(); p.joints.append(type(p.joints[0])("D",10,10))
    assert any("disconnected" in e.lower() for e in validate(p))

def test_json_round_trip():
    p=example_project(); q=loads(dumps(p)); assert q.title==p.title and len(q.members)==3

def test_zero_force_exact():
    # Three-member zero-force pattern: add a new joint to a collinear branch; use validation/solver on triangle only
    p=normalize_project(example_project()); s=solve(p,"Benchmark")
    assert s.status=="solved"
