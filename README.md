# 2D Truss Analysis

An educational Streamlit application for statically determinate planar trusses.

## Install and run

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Test

```bash
python -m pytest
```

Positive member force means tension. The global +x axis points right and +y points up. The triangle benchmark is a pin at A, vertical roller at B, and 12 kN downward load at C.
