from brooks.detectors import failed_breakout, h2l2_breakout, wedge

DETECTORS = {
    h2l2_breakout.NAME: h2l2_breakout.detect,
    wedge.NAME: wedge.detect,
    failed_breakout.NAME: failed_breakout.detect,
}
