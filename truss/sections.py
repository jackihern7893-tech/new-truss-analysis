from __future__ import annotations

import math
import numpy as np


def section_solve(project, case_name: str, side_joint_ids, solution, moment_center=None):
    """Solve a cut section using isolated-side planar equilibrium.

    Returns a dict with status, diagnostics, crossing members, unknown forces,
    and the three equations. Positive member force is tension.
    """
    side = set(side_joint_ids)
    joints = {j.id: j for j in project.joints}
    unknown_members = [m for m in project.members if (m.joint1 in side) != (m.joint2 in side)]
    if not unknown_members:
        return {"status": "invalid", "diagnostics": ["The selected partition has no crossing members."]}
    if len(unknown_members) > 3:
        return {"status": "degenerate", "diagnostics": ["A cut has more than three unknown member forces; select a different partition."], "members": unknown_members}

    if moment_center is None:
        moment_center = next(iter(side), None)
    if moment_center not in joints:
        return {"status": "invalid", "diagnostics": ["Invalid moment center joint."]}

    cx = joints[moment_center].x
    cy = joints[moment_center].y
    case = next((c for c in project.cases if c.name == case_name), None)
    if case is None:
        return {"status": "invalid", "diagnostics": ["The selected load case does not exist."]}

    A = np.zeros((3, len(unknown_members)))
    for ci, mem in enumerate(unknown_members):
        a = joints[mem.joint1]
        b = joints[mem.joint2]
        length = math.hypot(b.x - a.x, b.y - a.y)
        ux = (b.x - a.x) / length
        uy = (b.y - a.y) / length
        # At a joint on the isolated side, positive tension points away from that joint.
        for jid in (mem.joint1, mem.joint2):
            if jid not in side:
                continue
            j = joints[jid]
            sign = 1.0 if mem.joint1 == jid else -1.0
            fx = sign * ux
            fy = sign * uy
            A[0, ci] += fx
            A[1, ci] += fy
            A[2, ci] += (j.x - cx) * fy - (j.y - cy) * fx

    external = np.zeros(3)
    for load in case.loads:
        if load.joint not in side:
            continue
        j = joints[load.joint]
        external[0] += load.fx
        external[1] += load.fy
        external[2] += (j.x - cx) * load.fy - (j.y - cy) * load.fx

    for k, (jid, angle, name) in enumerate(solution.supports):
        if jid not in side:
            continue
        j = joints[jid]
        reaction = solution.reactions[name + "@" + jid]
        rx = reaction * math.cos(angle)
        ry = reaction * math.sin(angle)
        external[0] += rx
        external[1] += ry
        external[2] += (j.x - cx) * ry - (j.y - cy) * rx

    b = -external
    rank = np.linalg.matrix_rank(A)
    q, residuals, _, _ = np.linalg.lstsq(A, b, rcond=None)
    residual = float(np.linalg.norm(A @ q - b, ord=np.inf))
    scale = max(1.0, float(np.linalg.norm(external, ord=np.inf)))
    tol = max(1e-9, 1e-8 * scale)

    if rank != len(unknown_members):
        return {
            "status": "degenerate",
            "diagnostics": [f"Cut force matrix has rank {rank}; full column rank {len(unknown_members)} is required."],
            "members": unknown_members,
            "A": A,
            "b": b,
            "external": external,
            "moment_center": moment_center,
        }
    if residual > tol:
        return {
            "status": "inconsistent",
            "diagnostics": [f"Cut equations are inconsistent; residual = {residual:.3e}."],
            "members": unknown_members,
            "A": A,
            "b": b,
            "external": external,
            "moment_center": moment_center,
        }

    forces = {mem.id: float(q[i]) for i, mem in enumerate(unknown_members)}
    crosscheck = {
        mem.id: float(solution.forces[mem.id] - forces[mem.id])
        for mem in unknown_members
    }
    return {
        "status": "solved",
        "diagnostics": ["The cut equations are consistent and have full column rank."],
        "members": unknown_members,
        "forces": forces,
        "crosscheck": crosscheck,
        "A": A,
        "b": b,
        "external": external,
        "equations_residual": residual,
        "moment_center": moment_center,
    }
