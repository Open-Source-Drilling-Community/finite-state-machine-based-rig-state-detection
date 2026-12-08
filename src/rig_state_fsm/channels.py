"""Raw EDR channel definitions shared by Stage 1 and the browser form."""

RAW_CHANNELS = {
    "DATE": "Date column",
    "TIME": "Time / timestamp column",
    "BIT_DEPTH": "Bit depth",
    "HOLE_DEPTH": "Hole depth / total depth",
    "BLOCK_POSITION": "Block height / block position",
    "HOOK_LOAD": "Hook load",
    "WOB_ORIGINAL": "Recorded WOB",
    "ROP_ORIGINAL": "Recorded ROP",
    "ROTARY_RPM": "Rotary RPM",
    "ROTARY_TORQUE": "Rotary torque",
    "PUMP_OUTPUT": "Pump output / flow rate in",
    "PUMP_PRESSURE": "Standpipe pressure / pump pressure",
    "DIFF_PRESSURE_ORIGINAL": "Recorded differential pressure",
    "BIT_RPM": "Bit RPM",
    "BIT_TORQUE": "Bit torque",
    "DEPTH_OF_CUT": "Depth of cut",
    "BIT_DIAMETER_IN": "Bit diameter",
    "MSE_TEALE_ORIGINAL": "Recorded classical / total MSE",
    "MSE_HYDRAULIC_ORIGINAL": "Recorded hydraulic / downhole MSE",
}

REQUIRED_CHANNELS = {
    "TIME", "BIT_DEPTH", "HOLE_DEPTH", "HOOK_LOAD",
    "ROTARY_RPM", "ROTARY_TORQUE", "PUMP_OUTPUT", "PUMP_PRESSURE",
}

RAW_UNITS = {
    "Depth unit": ("ft", "m"),
    "Hook load / WOB unit": ("klbf", "lbf", "tonne"),
    "Torque unit": ("kftlbf", "ftlbf", "knm"),
    "Flow unit": ("gpm", "lpm"),
    "Pressure unit": ("psi", "kpa", "bar"),
    "Recorded ROP unit": ("fthr", "mhr"),
    "Mapped bit diameter unit": ("in", "mm"),
    "Recorded MSE unit": ("psi", "kpa", "bar", "mpa"),
}
