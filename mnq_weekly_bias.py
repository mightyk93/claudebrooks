"""Shim so the commands in docs/mnq_weekly_bias.md work from the repo root.

Same as: python -m brooks.advisor.weekly_bias ...
"""
from brooks.advisor.weekly_bias import main

if __name__ == "__main__":
    raise SystemExit(main())
