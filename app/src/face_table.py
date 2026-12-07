"""
Groups the STEP file's CAD faces into the scan sides.
Face numbers come from shape.Faces() on assets/neptune.step.

If Michael re-exports the STEP, these numbers can CHANGE.
Re-run view_sides.py to check the colors still line up.

"board_face" / "label" = the firmware's face number for SCAN (see PROTOCOL.md):
1 top, 2 front, 3 right, 4 back, 5 left. Those names are placeholders in the
firmware, and "front = -Y" is our assumption.
TODO confirm front / right / back / left on the gantry with Deven.
"""

FACE_TABLE = {
    "side1": {                              # +Y side
        "board_face": 4,
        "label": "4 · Back",
        "normal": (0, 1, 0),
        "main": [12, 29],                   # big flat faces to sweep
        "details": [33, 36, 37, 38, 39, 40],   # recessed band + small box sticking out
    },
    "side2": {                              # -Y side
        "board_face": 2,
        "label": "2 · Front",
        "normal": (0, -1, 0),
        "main": [13, 28],
        "details": [32, 41, 42, 73, 74, 75, 76],   # recessed band + panel + knob
    },
    "side3": {                              # +X end
        "board_face": 3,
        "label": "3 · Right",
        "normal": (1, 0, 0),
        "main": [21, 19],
        "details": [15],                    # recessed band
    },
    "side4": {                              # -X end
        "board_face": 5,
        "label": "5 · Left",
        "normal": (-1, 0, 0),
        "main": [23, 25],
        "details": [16],                    # recessed band
    },
    "side5": {                              # top
        "board_face": 1,
        "label": "1 · Top",
        "normal": (0, 0, 1),
        "main": [22],
        "details": [71, 72],                # post sticking up
    },
}