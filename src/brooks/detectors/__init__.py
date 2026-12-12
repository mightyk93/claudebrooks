from brooks.detectors import failed_breakout, h2l2_breakout, opening_range, wedge

DETECTORS = {
    h2l2_breakout.NAME: h2l2_breakout.detect,
    wedge.NAME: wedge.detect,
    failed_breakout.NAME: failed_breakout.detect,
    opening_range.OR1: opening_range.detect_or1,
    opening_range.OR2: opening_range.detect_or2,
}

# params.yaml block per setup
PARAM_BLOCK = {
    h2l2_breakout.NAME: "s1_h2l2",
    wedge.NAME: "s2_wedge",
    failed_breakout.NAME: "s3_failed_bo",
    opening_range.OR1: "or1_open_reversal",
    opening_range.OR2: "or2_bo_pullback",
}
