#!/usr/bin/env python3
import json
import re
import sys

if hasattr(sys.stdin, "reconfigure"):
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")

lines = [line.lstrip("\ufeff").rstrip("\r\n") for line in sys.stdin if line.strip()]
pattern = re.compile(r"^((?:│   |    )*)(├── |└── )(.*)$")

root = [lines[0] if lines else ".", []]
stack = [(0, root)]
count = 0

for line in lines[1:]:
    m = pattern.match(line)
    if not m:
        continue
    prefix, _, name = m.groups()
    depth = len(prefix) // 4 + 1
    count += 1
    while stack and stack[-1][0] >= depth:
        stack.pop()
    parent_depth, parent = stack[-1]
    if isinstance(parent, str):
        _, gp = stack[-2]
        gp[1][-1] = [parent, []]
        parent = gp[1][-1]
        stack[-1] = (parent_depth, parent)
    parent[1].append(name)
    stack.append((depth, name))

data_json = json.dumps(root, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")

html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta http-equiv="X-UA-Compatible" content="IE=edge"><title>Tree Output</title>
<style>
  body {{ background:#0f1117; color:#e6edf3; font-family:monospace; font-size:13px; padding:16px; margin:0; }}
  .toolbar {{ position:sticky; top:0; z-index:10; background:#161b22; padding:10px 16px; border-bottom:1px solid #30363d; margin-bottom:12px; }}
  button, input {{ background:#21262d; color:#e6edf3; border:1px solid #30363d; padding:4px 10px; border-radius:4px; margin-right:6px; cursor:pointer; }}
  button:hover {{ background:#30363d; }}
  #app {{ padding:0 16px 24px 16px; }}
  .row {{ padding:2px 4px; cursor:pointer; white-space:nowrap; }}
  .row:hover {{ background:#1f2630; }}
  .dir {{ color:#58a6ff; font-weight:bold; }}
  .children {{ margin-left:18px; padding-left:8px; border-left:1px solid #262c36; }}
</style></head><body>
<div class="toolbar">
  <input id="q" type="text" placeholder="Filter..." onkeyup="searchTree(this.value)" onchange="searchTree(this.value)">
  <button onclick="render(1)">Collapse All</button>
  <button onclick="render(2)">Depth 2</button>
  <button onclick="render(3)">Depth 3</button>
  <span>({count:,} entries)</span>
</div>
<div id="app"></div>
<script type="application/json" id="tree-data">{data_json}</script>
<script>
var DATA = JSON.parse(document.getElementById("tree-data").textContent);
var app = document.getElementById("app");
function makeNode(node, depth, q) {{
  var isDir = Object.prototype.toString.call(node) === "[object Array]";
  var name = isDir ? node[0] : node;
  var wrap = document.createElement("div");
  var row = document.createElement("div");
  row.className = "row" + (isDir ? " dir" : "");
  row.textContent = (isDir ? "▶ " : "  ") + name + (isDir ? " (" + node[1].length + ")" : "");
  wrap.appendChild(row);
  if (isDir) {{
    var box = null, open = false;
    var toggle = function(state, d) {{
      if (state && !box) {{
        box = document.createElement("div");
        box.className = "children";
        for (var i = 0; i < node[1].length; i++) {{
          box.appendChild(makeNode(node[1][i], d > 0 ? d - 1 : 0, q));
        }}
        wrap.appendChild(box);
      }}
      open = state;
      if (box) box.style.display = open ? "block" : "none";
      row.textContent = (open ? "▼ " : "▶ ") + name + " (" + node[1].length + ")";
    }};
    row.onclick = function() {{ toggle(!open, 0); }};
    if (depth > 0) toggle(true, depth);
  }}
  return wrap;
}}
function render(d) {{ app.innerHTML = ""; app.appendChild(makeNode(DATA, d, "")); }}
function filter(node, q) {{
  var isDir = Object.prototype.toString.call(node) === "[object Array]";
  var name = isDir ? node[0] : node;
  if (!isDir) return name.toLowerCase().indexOf(q) !== -1 ? node : null;
  var kids = [];
  for (var i = 0; i < node[1].length; i++) {{
    var res = filter(node[1][i], q);
    if (res !== null) kids.push(res);
  }}
  return (name.toLowerCase().indexOf(q) !== -1 || kids.length > 0) ? [name, kids] : null;
}}
function searchTree(val) {{
  var q = val.replace(/^\\s+|\\s+$/g, "").toLowerCase();
  if (!q) return render(1);
  var res = filter(DATA, q);
  app.innerHTML = "";
  if (res) app.appendChild(makeNode(res, 15, q));
}}
render(1);
</script></body></html>"""

out_file = sys.argv[1] if len(sys.argv) > 1 else "tree-output.html"
with open(out_file, "w", encoding="utf-8") as f:
    f.write(html)
print(f"Saved {out_file} ({count} entries)")
