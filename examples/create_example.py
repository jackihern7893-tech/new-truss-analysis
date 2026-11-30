import json

from truss.model import example_project

with open("examples/full_loaded_truss.json", "w", encoding="utf-8") as f:
    json.dump({
        "schema_version": 1,
        "title": "Determine force in member DG",
        "length_unit": "m",
        "force_unit": "kN",
        "precision": 6,
        "joints": [
            {"id":"A","x":0,"y":0}, {"id":"B","x":0,"y":1.5}, {"id":"C","x":2,"y":0},
            {"id":"D","x":4,"y":2.5}, {"id":"E","x":4,"y":0}, {"id":"F","x":6,"y":1.5},
            {"id":"G","x":6,"y":0}, {"id":"H","x":8,"y":0}
        ],
        "members": [
            {"id":"AB","joint1":"A","joint2":"B"}, {"id":"AC","joint1":"A","joint2":"C"},
            {"id":"BC","joint1":"B","joint2":"C"}, {"id":"BD","joint1":"B","joint2":"D"},
            {"id":"CD","joint1":"C","joint2":"D"}, {"id":"CE","joint1":"C","joint2":"E"},
            {"id":"DE","joint1":"D","joint2":"E"}, {"id":"DG","joint1":"D","joint2":"G"},
            {"id":"DF","joint1":"D","joint2":"F"}, {"id":"EF","joint1":"E","joint2":"F"},
            {"id":"EG","joint1":"E","joint2":"G"}, {"id":"FG","joint1":"F","joint2":"G"},
            {"id":"FH","joint1":"F","joint2":"H"}, {"id":"GH","joint1":"G","joint2":"H"}
        ],
        "supports": {
            "A":{"joint":"A","kind":"pin","angle_deg":0},
            "H":{"joint":"H","kind":"roller","angle_deg":90}
        },
        "cases":[{"name":"Benchmark","loads":[
            {"id":"LB","joint":"B","fx":0,"fy":-55},
            {"id":"LE","joint":"E","fx":0,"fy":-90},
            {"id":"LF","joint":"F","fx":0,"fy":-45}
        ]}]
    }, f, indent=2, ensure_ascii=False)
