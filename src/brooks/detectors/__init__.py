"""Strategy registry (rules v0.13: clean slate).

No trading strategy is active. RANDOM_BASELINE is a test strategy that proves the
pipeline and gives the no-edge baseline. Add a new strategy here with its params block.
Removed in v0.13 (branch claude/rules-v0.12): S1 H2/L2, S2 wedge, S3 failed breakout, OR1, OR2, S4.
"""
from brooks.detectors import orb30, random_baseline

DETECTORS = {
    random_baseline.NAME: random_baseline.detect,
    orb30.NAME: orb30.detect,             # candidate (v0.13.3), not live
}

# params.yaml block per strategy
PARAM_BLOCK = {
    random_baseline.NAME: random_baseline.BLOCK,
    orb30.NAME: orb30.BLOCK,
}

# test strategies: always run as the reference, never gated as candidates
BASELINES = {random_baseline.NAME}
