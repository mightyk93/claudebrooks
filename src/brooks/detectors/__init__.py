"""Strategy registry (rules v0.13: clean slate).

No trading strategy is active. RANDOM_BASELINE is a test strategy that proves the
pipeline and gives the no-edge baseline. Add a new strategy here with its params block.
Removed in v0.13 (branch claude/rules-v0.12): S1 H2/L2, S2 wedge, S3 failed breakout, OR1, OR2, S4.
"""
from brooks.detectors import orb30, orb30_combo, random_baseline
from brooks.detectors import (brooks_s1, brooks_s2, brooks_s3, brooks_or1, brooks_or2, brooks_s4, playbook_orb15_fixed, playbook_orb_fade, playbook_midday, playbook_orb15_atr, playbook_vwap_ema21, drat_a, drat_b, drat_c, ict_fvg_sb, ict_sb_ny_v2)  # v0.15 re-test

DETECTORS = {
    random_baseline.NAME: random_baseline.detect,
    orb30.NAME: orb30.detect,             # candidate (v0.13.3), not live
    orb30_combo.NAME: orb30_combo.detect, # v0.17 candidate: ORB30 + failed-breakout fade
    brooks_s1.NAME: brooks_s1.detect,
    brooks_s2.NAME: brooks_s2.detect,
    brooks_s3.NAME: brooks_s3.detect,
    brooks_or1.NAME: brooks_or1.detect,
    brooks_or2.NAME: brooks_or2.detect,
    brooks_s4.NAME: brooks_s4.detect,
    playbook_orb15_fixed.NAME: playbook_orb15_fixed.detect,
    playbook_orb_fade.NAME: playbook_orb_fade.detect,
    playbook_midday.NAME: playbook_midday.detect,
    playbook_orb15_atr.NAME: playbook_orb15_atr.detect,
    playbook_vwap_ema21.NAME: playbook_vwap_ema21.detect,
    drat_a.NAME: drat_a.detect,
    drat_b.NAME: drat_b.detect,
    drat_c.NAME: drat_c.detect,
    ict_fvg_sb.NAME: ict_fvg_sb.detect,
    ict_sb_ny_v2.NAME: ict_sb_ny_v2.detect,
}

# params.yaml block per strategy
PARAM_BLOCK = {
    random_baseline.NAME: random_baseline.BLOCK,
    orb30.NAME: orb30.BLOCK,
    orb30_combo.NAME: orb30_combo.BLOCK,
    brooks_s1.NAME: brooks_s1.BLOCK,
    brooks_s2.NAME: brooks_s2.BLOCK,
    brooks_s3.NAME: brooks_s3.BLOCK,
    brooks_or1.NAME: brooks_or1.BLOCK,
    brooks_or2.NAME: brooks_or2.BLOCK,
    brooks_s4.NAME: brooks_s4.BLOCK,
    playbook_orb15_fixed.NAME: playbook_orb15_fixed.BLOCK,
    playbook_orb_fade.NAME: playbook_orb_fade.BLOCK,
    playbook_midday.NAME: playbook_midday.BLOCK,
    playbook_orb15_atr.NAME: playbook_orb15_atr.BLOCK,
    playbook_vwap_ema21.NAME: playbook_vwap_ema21.BLOCK,
    drat_a.NAME: drat_a.BLOCK,
    drat_b.NAME: drat_b.BLOCK,
    drat_c.NAME: drat_c.BLOCK,
    ict_fvg_sb.NAME: ict_fvg_sb.BLOCK,
    ict_sb_ny_v2.NAME: ict_sb_ny_v2.BLOCK,
}

# test strategies: always run as the reference, never gated as candidates
BASELINES = {random_baseline.NAME}
