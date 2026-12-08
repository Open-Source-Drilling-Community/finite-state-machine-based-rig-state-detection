"""Bridge between the browser worker and the reviewed workbench pipeline."""

import json
from pathlib import Path

from rig_state_fsm.web import RAW_CHANNELS, RAW_UNITS, REPORTS, REQUIRED_CHANNELS, analyze


def settings():
    return json.dumps({
        "channels": RAW_CHANNELS, "units": RAW_UNITS, "required": sorted(REQUIRED_CHANNELS),
    })


def run(options, directory):
    result = analyze(json.loads(options), Path(directory))
    result["files"] = {key: REPORTS[key] for key in result["reports"]}
    return json.dumps(result, allow_nan=False)
