"""Self-contained HTML backtest report (charts via bt_render.js, shared with the cockpit Backtest tab)."""
from __future__ import annotations

import html
import json
from pathlib import Path

JS = Path(__file__).with_name("bt_render.js")


def render_html(rep: dict) -> str:
    m = rep["meta"]
    data = json.dumps(rep, default=str).replace("</", "<\\/")
    title = html.escape(f"Backtest {m['kind']} · rules v{m['rule_version']} · {m['config_hash']}")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>body{{margin:0;background:#07090F;color:#E8ECF5;font:14px/1.45 system-ui,-apple-system,Segoe UI,sans-serif}}
main{{max-width:1200px;margin:0 auto;padding:18px}}h1{{font-size:20px;margin:0 0 4px}}</style></head>
<body><main><h1>{title}</h1><div id="bt"></div></main>
<script>{JS.read_text()}</script>
<script>const s=document.createElement('style');s.textContent=BT_CSS;document.head.appendChild(s);
btRender(document.getElementById('bt'), {data});</script>
</body></html>
"""
