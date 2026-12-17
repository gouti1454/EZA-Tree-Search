#!/usr/bin/env python3
import csv
import glob
import json
import os
import re
import sys
from collections import defaultdict

TREE_DIR = r"\\NAS-SERVER\SharedDocs\drive-trees"
PATTERN = os.path.join(TREE_DIR, "workstation-*-drive-tree.html")
ALL_TREE_HTML = os.path.join(TREE_DIR, "workstation-all-drives-tree.html")

BATCH_MODE = "--batch" in sys.argv
INCLUDE_ALL = "--all" in sys.argv
CROSS_DRIVE_ONLY = "--cross-drive" in sys.argv
EXACT_SIZE_ONLY = "--exact-size" in sys.argv

IGNORE_DIRS = {
    "windows", "program files", "program files (x86)", "programdata",
    "appdata", "$recycle.bin", "system volume information",
    "node_modules", ".git", "__pycache__", ".venv", "venv"
}
IGNORE_FILES = {"desktop.ini", "thumbs.db", ".ds_store", ".gitkeep"}


def clean_name(name):
    if len(name) >= 2 and name.startswith("'") and name.endswith("'"):
        return name[1:-1]
    return name


def clean_tree_node(node):
    if isinstance(node, list):
        return [clean_name(node[0]), [clean_tree_node(c) for c in node[1]]]
    return clean_name(node)


def extract_data(html_path):
    with open(html_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if s.startswith("var DATA = ["):
                payload = s[len("var DATA = "):]
                if payload.endswith(";"):
                    payload = payload[:-1]
                payload = payload.replace("<\\/", "</")
                return json.loads(payload)
    return None


def walk_for_dupes(node, current_path, results):
    if isinstance(node, list):
        for child in node[1]:
            if isinstance(child, list):
                dir_name = clean_name(child[0])
                if not INCLUDE_ALL and dir_name.lower() in IGNORE_DIRS:
                    continue
                walk_for_dupes(child, os.path.join(current_path, dir_name), results)
            else:
                file_name = clean_name(child)
                if not INCLUDE_ALL and file_name.lower() in IGNORE_FILES:
                    continue
                full_path = os.path.join(current_path, file_name)
                results[file_name.lower()].append((file_name, full_path))


def format_size(num_bytes):
    if num_bytes is None or num_bytes < 0:
        return "N/A"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if num_bytes < 1024.0:
            return f"{num_bytes:.1f} {unit}" if unit != "B" else f"{int(num_bytes)} B"
        num_bytes /= 1024.0
    return f"{num_bytes:.1f} PB"


def flatten_tree(root_name, drive_trees):
    names = [root_name]
    parents = [-1]
    is_dir = [1]

    stack = [(child, 0) for child in reversed(drive_trees)]
    while stack:
        node, p_idx = stack.pop()
        idx = len(names)
        if isinstance(node, list):
            names.append(node[0])
            parents.append(p_idx)
            is_dir.append(1)
            for child in reversed(node[1]):
                stack.append((child, idx))
        else:
            names.append(node)
            parents.append(p_idx)
            is_dir.append(0)

    return {"n": names, "p": parents, "d": is_dir}


def write_all_drives_html(drive_trees, total_entries):
    flat = flatten_tree("WORKSTATION (All Drives)", drive_trees)
    data_json = json.dumps(flat, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")

    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta http-equiv="X-UA-Compatible" content="IE=edge"><title>WORKSTATION - All Drives Tree</title>
<style>
  body {{ background:#0f1117; color:#e6edf3; font-family:monospace; font-size:13px; padding:16px; margin:0; }}
  .toolbar {{ position:sticky; top:0; z-index:10; background:#161b22; padding:10px 16px; border-bottom:1px solid #30363d; margin-bottom:12px; }}
  button, input {{ background:#21262d; color:#e6edf3; border:1px solid #30363d; padding:5px 10px; border-radius:4px; margin-right:6px; cursor:pointer; }}
  button:hover {{ background:#30363d; }}
  #app {{ padding:0 16px 24px 16px; }}
  .row {{ padding:2px 4px; cursor:pointer; white-space:nowrap; }}
  .row:hover {{ background:#1f2630; }}
  .dir {{ color:#58a6ff; font-weight:bold; }}
  .children {{ margin-left:18px; padding-left:8px; border-left:1px solid #262c36; }}
</style></head><body>
<div class="toolbar">
  <input id="q" type="text" placeholder="Filter all drives..." onkeyup="searchTree(this.value)" onchange="searchTree(this.value)">
  <button onclick="render(1)">Collapse All</button>
  <button onclick="render(2)">Depth 2</button>
  <button onclick="render(3)">Depth 3</button>
  <span id="info">({total_entries:,} total entries across {len(drive_trees)} drives)</span>
</div>
<div id="app"></div>
<script type="application/json" id="tree-data">{data_json}</script>
<script>
var raw = JSON.parse(document.getElementById("tree-data").textContent);
var N = raw.n, P = raw.p, D = raw.d;
var kids = new Array(N.length);
for (var i = 0; i < N.length; i++) {{
  if (D[i]) kids[i] = [];
}}
for (var i = 1; i < N.length; i++) {{
  kids[P[i]].push(i);
}}
var app = document.getElementById("app");

function makeNode(idx, depth, visible) {{
  var dir = D[idx] === 1;
  var name = N[idx];
  var wrap = document.createElement("div");
  var row = document.createElement("div");
  row.className = "row" + (dir ? " dir" : "");

  var childList = [];
  if (dir) {{
    var allKids = kids[idx];
    if (visible) {{
      for (var k = 0; k < allKids.length; k++) {{
        if (visible[allKids[k]]) childList.push(allKids[k]);
      }}
    }} else {{
      childList = allKids;
    }}
  }}

  row.textContent = (dir ? "▶ " : "  ") + name + (dir ? " (" + childList.length + ")" : "");
  wrap.appendChild(row);

  if (dir) {{
    var box = null, open = false;
    var toggle = function(state, d) {{
      if (state && !box) {{
        box = document.createElement("div");
        box.className = "children";
        for (var i = 0; i < childList.length; i++) {{
          box.appendChild(makeNode(childList[i], d > 0 ? d - 1 : 0, visible));
        }}
        wrap.appendChild(box);
      }}
      open = state;
      if (box) box.style.display = open ? "block" : "none";
      row.textContent = (open ? "▼ " : "▶ ") + name + " (" + childList.length + ")";
    }};
    row.onclick = function() {{ toggle(!open, 0); }};
    if (depth > 0) toggle(true, depth);
  }}
  return wrap;
}}

function render(d) {{
  app.innerHTML = "";
  app.appendChild(makeNode(0, d, null));
}}

function searchTree(val) {{
  var q = val.replace(/^\\s+|\\s+$/g, "").toLowerCase();
  var info = document.getElementById("info");
  if (!q) {{
    info.textContent = "(" + (N.length - 1).toLocaleString() + " total entries across " + kids[0].length + " drives)";
    return render(1);
  }}
  var visible = new Array(N.length);
  var matches = 0;
  for (var i = 1; i < N.length; i++) {{
    if (N[i].toLowerCase().indexOf(q) !== -1) {{
      matches++;
      visible[i] = 1;
      var cur = P[i];
      while (cur >= 0 && !visible[cur]) {{
        visible[cur] = 1;
        cur = P[cur];
      }}
    }}
  }}
  visible[0] = 1;
  app.innerHTML = "";
  if (matches === 0) {{
    info.textContent = "(0 matches)";
    return;
  }}
  var expandDepth = matches <= 300 ? 12 : 2;
  info.textContent = "(" + matches.toLocaleString() + " matches" + (matches > 300 ? " - refine search to auto-expand all" : "") + ")";
  app.appendChild(makeNode(0, expandDepth, visible));
}}

render(1);
</script></body></html>"""

    with open(ALL_TREE_HTML, "w", encoding="utf-8") as f:
        f.write(html)


def write_duplicates_html(duplicates, out_html, mode_label):
    compact = []
    for name, count, drives, exact, max_matched_bytes, has_nonzero_match, items in duplicates:
        compact.append([
            name,
            drives,
            1 if exact else 0,
            max_matched_bytes,
            1 if has_nonzero_match else 0,
            [[p, format_size(sz), sz if sz is not None else -1, set_id, set_cnt] for p, sz, set_id, set_cnt in items]
        ])

    data_json = json.dumps(compact, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")

    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta http-equiv="X-UA-Compatible" content="IE=edge"><title>WORKSTATION Duplicates ({mode_label})</title>
<style>
  body {{ background:#0f1117; color:#e6edf3; font-family:monospace; font-size:13px; margin:0; }}
  .toolbar {{ position:sticky; top:0; z-index:10; background:#161b22; padding:10px 16px; border-bottom:1px solid #30363d; display:flex; flex-wrap:wrap; gap:8px; align-items:center; }}
  button, input, select {{ background:#21262d; color:#e6edf3; border:1px solid #30363d; padding:5px 10px; border-radius:4px; cursor:pointer; font-family:monospace; font-size:12px; }}
  input[type="text"] {{ width:230px; cursor:text; }}
  button:hover {{ background:#30363d; }}
  button.active {{ background:#1f6feb; border-color:#58a6ff; color:#fff; }}
  .mode-pill {{ background:#1f2937; border:1px solid #388bfd; color:#79c0ff; padding:3px 8px; border-radius:4px; font-size:11px; }}
  .stats {{ color:#8b949e; margin-left:auto; }}
  #app {{ padding:12px 16px 32px 16px; }}
  .group {{ border-bottom:1px solid #21262d; padding:4px 0; }}
  .row {{ padding:3px 6px; cursor:pointer; white-space:nowrap; display:flex; align-items:center; gap:8px; }}
  .row:hover {{ background:#1f2630; }}
  .fname {{ color:#58a6ff; font-weight:bold; }}
  .badge {{ background:#21262d; border:1px solid #30363d; border-radius:10px; padding:1px 7px; font-size:11px; color:#c9d1d9; }}
  .badge.exact {{ background:#132e21; border-color:#2ea043; color:#3fb950; }}
  .badge.drive {{ color:#d2a8ff; }}
  .badge.warn {{ background:#2d2211; border-color:#9e6a03; color:#d29922; }}
  .children {{ margin-left:22px; padding-left:10px; border-left:1px solid #30363d; }}
  .set-header {{ margin:6px 0 3px 0; padding:3px 8px; background:#161b22; border-left:3px solid #2ea043; color:#3fb950; font-size:12px; font-weight:bold; }}
  .set-header.unmatched {{ border-left-color:#6e7681; color:#8b949e; font-weight:normal; }}
  .path-row {{ padding:2px 6px; display:flex; align-items:center; gap:10px; color:#c9d1d9; white-space:nowrap; }}
  .path-row:hover {{ background:#161b22; }}
  .sz {{ color:#8b949e; min-width:75px; text-align:right; }}
  .copy-btn {{ padding:1px 6px; font-size:11px; }}
  .pager {{ padding:12px 16px; display:flex; gap:8px; align-items:center; }}
  .map-table {{ width:100%; border-collapse:collapse; font-size:12px; }}
  .map-table th {{ position:sticky; top:48px; background:#161b22; color:#8b949e; text-align:left; padding:7px 8px; border-bottom:2px solid #30363d; }}
  .map-table td {{ padding:5px 8px; border-bottom:1px solid #21262d; vertical-align:middle; white-space:nowrap; }}
  .map-table tr.set-start td {{ border-top:2px solid #30363d; }}
  .map-table tr:hover td {{ background:#161b22; }}
  .folder-cell {{ color:#8b949e; max-width:340px; overflow:hidden; text-overflow:ellipsis; }}
</style></head><body>
<div class="toolbar">
  <span class="mode-pill">{mode_label}</span>
  <input id="q" type="text" placeholder="Search filename, .ext, or path..." onkeyup="applyFilters()" onchange="applyFilters()">
  <select id="driveFilter" onchange="applyFilters()">
    <option value="">All Drives</option>
    <option value="C:">Drive C:</option>
    <option value="D:">Drive D:</option>
    <option value="E:">Drive E:</option>
    <option value="F:">Drive F:</option>
    <option value="G:">Drive G:</option>
    <option value="H:">Drive H:</option>
  </select>
  <button id="btnCross" onclick="toggleFlag('cross')">Cross-Drive Only</button>
  <button id="btnExact" onclick="toggleFlag('exact')">Exact Size Match Only</button>
  <button id="btnZero" onclick="toggleFlag('hideZero')">Hide 0 B</button>
  <button id="btnView" onclick="cycleView()">View: By Filename</button>
  <button id="btnExp" onclick="expandPage(true)">Expand Page</button>
  <button id="btnCol" onclick="expandPage(false)">Collapse Page</button>
  <span class="stats" id="stats"></span>
</div>
<div id="app"></div>
<div class="pager" id="pager"></div>
<script type="application/json" id="dupe-data">{data_json}</script>
<script>
var DATA = JSON.parse(document.getElementById("dupe-data").textContent);
var filtered = DATA;
var page = 0;
var PAGE_SIZE = 150;
var flags = {{ cross: false, exact: false, hideZero: false }};
var viewMode = 0; // 0 = By Filename, 1 = Table Mapping, 2 = Folder Tree

function escHtml(s) {{
  return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}}

function toggleFlag(key) {{
  flags[key] = !flags[key];
  var idMap = {{ cross: "btnCross", exact: "btnExact", hideZero: "btnZero" }};
  document.getElementById(idMap[key]).className = flags[key] ? "active" : "";
  applyFilters();
}}

function cycleView() {{
  viewMode = (viewMode + 1) % 3;
  var labels = ["View: By Filename", "View: Table Mapping", "View: Folder Tree"];
  document.getElementById("btnView").textContent = labels[viewMode];
  document.getElementById("btnExp").style.display = viewMode === 0 ? "" : "none";
  document.getElementById("btnCol").style.display = viewMode === 0 ? "" : "none";
  renderPage();
}}

function copyText(txt, btn) {{
  if (navigator.clipboard && navigator.clipboard.writeText) {{
    navigator.clipboard.writeText(txt);
  }} else {{
    var ta = document.createElement("textarea");
    ta.value = txt;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    document.body.removeChild(ta);
  }}
  var orig = btn.textContent;
  btn.textContent = "Copied";
  setTimeout(function() {{ btn.textContent = orig; }}, 900);
}}

function visibleEntries(grp) {{
  var out = [];
  for (var j = 0; j < grp[5].length; j++) {{
    var e = grp[5][j];
    if (flags.exact && e[3] === 0) continue;
    if (flags.hideZero && e[2] === 0) continue;
    out.push(e);
  }}
  return out;
}}

function applyFilters() {{
  var q = document.getElementById("q").value.replace(/^\\s+|\\s+$/g, "").toLowerCase();
  var drv = document.getElementById("driveFilter").value;
  filtered = [];
  for (var i = 0; i < DATA.length; i++) {{
    var item = DATA[i];
    if (flags.exact && item[2] !== 1) continue;
    if (flags.hideZero && item[4] === 0 && item[2] === 1) continue;
    if (drv && item[1].indexOf(drv) === -1) continue;
    var entries = visibleEntries(item);
    if (entries.length < 2) continue;
    if (flags.cross) {{
      var seenDrv = {{}};
      var drvCount = 0;
      for (var d = 0; d < entries.length; d++) {{
        var dv = entries[d][0].substring(0, 2).toUpperCase();
        if (!seenDrv[dv]) {{ seenDrv[dv] = true; drvCount++; }}
      }}
      if (drvCount < 2) continue;
    }}
    if (q) {{
      var match = item[0].toLowerCase().indexOf(q) !== -1;
      if (!match) {{
        for (var j = 0; j < entries.length; j++) {{
          if (entries[j][0].toLowerCase().indexOf(q) !== -1) {{ match = true; break; }}
        }}
      }}
      if (!match) continue;
    }}
    filtered.push(item);
  }}
  page = 0;
  renderPage();
}}

function buildFolderTree(items) {{
  var root = {{ name: "Duplicate File Locations", dirs: {{}}, files: [] }};
  for (var i = 0; i < items.length; i++) {{
    var grp = items[i];
    var entries = visibleEntries(grp);
    for (var j = 0; j < entries.length; j++) {{
      var fullPath = entries[j][0];
      var szStr = entries[j][1];
      var setId = entries[j][3];
      var setCnt = entries[j][4];
      var parts = fullPath.split("\\\\");
      var curr = root;
      for (var k = 0; k < parts.length - 1; k++) {{
        var seg = parts[k] || "\\\\";
        if (k === 0 && seg.indexOf(":") !== -1) seg = seg + "\\\\";
        if (!curr.dirs[seg]) curr.dirs[seg] = {{ name: seg, dirs: {{}}, files: [] }};
        curr = curr.dirs[seg];
      }}
      curr.files.push({{ name: parts[parts.length - 1], path: fullPath, sz: szStr, copies: setCnt, exact: setId > 0 }});
    }}
  }}
  return root;
}}

function renderTreeNode(node, depth) {{
  var wrap = document.createElement("div");
  var dirKeys = Object.keys(node.dirs).sort();
  var totalKids = dirKeys.length + node.files.length;
  var row = document.createElement("div");
  row.className = "row";
  row.innerHTML = "<span class='fname'>▶ " + escHtml(node.name) + "</span> <span class='badge'>" + totalKids + "</span>";
  wrap.appendChild(row);

  var box = null, open = false;
  var toggle = function(state, d) {{
    if (state && !box) {{
      box = document.createElement("div");
      box.className = "children";
      for (var i = 0; i < dirKeys.length; i++) {{
        box.appendChild(renderTreeNode(node.dirs[dirKeys[i]], d > 0 ? d - 1 : 0));
      }}
      for (var j = 0; j < node.files.length; j++) {{
        var f = node.files[j];
        var frow = document.createElement("div");
        frow.className = "path-row";
        var btn = document.createElement("button");
        btn.className = "copy-btn";
        btn.textContent = "Copy";
        (function(p, b) {{ btn.onclick = function() {{ copyText(p, b); }}; }})(f.path, btn);
        frow.appendChild(btn);
        var info = document.createElement("span");
        info.innerHTML = "<span class='sz'>[" + escHtml(f.sz) + "]</span> " + escHtml(f.name) + " <span class='badge" + (f.exact ? " exact" : "") + "'>" + f.copies + "x</span>";
        frow.appendChild(info);
        box.appendChild(frow);
      }}
      wrap.appendChild(box);
    }}
    open = state;
    if (box) box.style.display = open ? "block" : "none";
    row.querySelector(".fname").textContent = (open ? "▼ " : "▶ ") + node.name;
  }};
  row.onclick = function() {{ toggle(!open, 0); }};
  if (depth > 0) toggle(true, depth);
  return wrap;
}}

function renderTable(slice, container) {{
  var tbl = document.createElement("table");
  tbl.className = "map-table";
  tbl.innerHTML = "<thead><tr><th>Filename</th><th>Match Set</th><th>Size</th><th>Drive</th><th>Parent Folder</th><th>Full Path</th></tr></thead>";
  var tbody = document.createElement("tbody");

  for (var i = 0; i < slice.length; i++) {{
    var grp = slice[i];
    var entries = visibleEntries(grp);
    var prevSetKey = null;

    for (var j = 0; j < entries.length; j++) {{
      var e = entries[j];
      var setKey = e[3] + "_" + e[2];
      var isNewSet = (setKey !== prevSetKey);
      prevSetKey = setKey;

      var tr = document.createElement("tr");
      if (isNewSet) tr.className = "set-start";

      var fullPath = e[0];
      var slashIdx = fullPath.lastIndexOf("\\\\");
      var parentDir = slashIdx > 0 ? fullPath.substring(0, slashIdx) : fullPath;
      var drv = fullPath.length >= 2 ? fullPath.substring(0, 2) : "";

      var tdName = document.createElement("td");
      tdName.innerHTML = isNewSet ? ("<span class='fname'>" + escHtml(grp[0]) + "</span>") : "";
      tr.appendChild(tdName);

      var tdSet = document.createElement("td");
      if (isNewSet) {{
        tdSet.innerHTML = e[3] > 0
          ? ("<span class='badge exact'>Set #" + e[3] + " · " + e[4] + "x</span>")
          : "<span class='badge warn'>Unique Size</span>";
      }}
      tr.appendChild(tdSet);

      var tdSz = document.createElement("td");
      tdSz.textContent = e[1];
      tr.appendChild(tdSz);

      var tdDrv = document.createElement("td");
      tdDrv.innerHTML = "<span class='badge drive'>" + escHtml(drv) + "</span>";
      tr.appendChild(tdDrv);

      var tdParent = document.createElement("td");
      tdParent.className = "folder-cell";
      tdParent.title = parentDir;
      tdParent.textContent = parentDir;
      tr.appendChild(tdParent);

      var tdPath = document.createElement("td");
      var btn = document.createElement("button");
      btn.className = "copy-btn";
      btn.textContent = "Copy";
      (function(p, b) {{ btn.onclick = function() {{ copyText(p, b); }}; }})(fullPath, btn);
      tdPath.appendChild(btn);
      var span = document.createElement("span");
      span.style.marginLeft = "8px";
      span.textContent = fullPath;
      tdPath.appendChild(span);
      tr.appendChild(tdPath);

      tbody.appendChild(tr);
    }}
  }}
  tbl.appendChild(tbody);
  container.appendChild(tbl);
}}

function renderPage() {{
  var app = document.getElementById("app");
  var pager = document.getElementById("pager");
  var stats = document.getElementById("stats");
  app.innerHTML = "";
  pager.innerHTML = "";

  var totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  if (page >= totalPages) page = totalPages - 1;
  var start = page * PAGE_SIZE;
  var slice = filtered.slice(start, start + PAGE_SIZE);

  stats.textContent = filtered.length.toLocaleString() + " duplicate filenames (Page " + (page + 1) + " of " + totalPages + ")";

  if (viewMode === 1) {{
    renderTable(slice, app);
  }} else if (viewMode === 2) {{
    var treeRoot = buildFolderTree(slice);
    app.appendChild(renderTreeNode(treeRoot, 2));
  }} else {{
    for (var i = 0; i < slice.length; i++) {{
      (function(grp) {{
        var entries = visibleEntries(grp);
        var wrap = document.createElement("div");
        wrap.className = "group";
        var row = document.createElement("div");
        row.className = "row";
        var badgeHtml = "<span class='badge'>" + entries.length + "x</span> <span class='badge drive'>" + escHtml(grp[1]) + "</span>";
        if (grp[2] === 1) badgeHtml += " <span class='badge exact'>Exact Size Match</span>";
        row.innerHTML = "<span class='arrow'>▶</span> <span class='fname'>" + escHtml(grp[0]) + "</span> " + badgeHtml;
        wrap.appendChild(row);

        var box = null, open = false;
        row.onclick = function() {{
          if (!box) {{
            box = document.createElement("div");
            box.className = "children";
            var prevSetKey = null;
            for (var j = 0; j < entries.length; j++) {{
              var entry = entries[j];
              var setKey = entry[3] + "_" + entry[2];
              if (setKey !== prevSetKey) {{
                prevSetKey = setKey;
                var hdr = document.createElement("div");
                if (entry[3] > 0) {{
                  hdr.className = "set-header";
                  hdr.textContent = "✓ Match Set #" + entry[3] + " — " + entry[1] + " (" + entry[4] + " matching copies)";
                }} else {{
                  hdr.className = "set-header unmatched";
                  hdr.textContent = "• No Size Match — " + entry[1] + " (1 copy)";
                }}
                box.appendChild(hdr);
              }}
              var prow = document.createElement("div");
              prow.className = "path-row";
              var btn = document.createElement("button");
              btn.className = "copy-btn";
              btn.textContent = "Copy";
              (function(p, b) {{ btn.onclick = function() {{ copyText(p, b); }}; }})(entry[0], btn);
              prow.appendChild(btn);
              var txt = document.createElement("span");
              txt.innerHTML = "<span class='sz'>[" + escHtml(entry[1]) + "]</span> " + escHtml(entry[0]);
              prow.appendChild(txt);
              box.appendChild(prow);
            }}
            wrap.appendChild(box);
          }}
          open = !open;
          box.style.display = open ? "block" : "none";
          row.querySelector(".arrow").textContent = open ? "▼" : "▶";
        }};
        app.appendChild(wrap);
      }})(slice[i]);
    }}
  }}

  if (totalPages > 1) {{
    var prev = document.createElement("button");
    prev.textContent = "← Previous";
    prev.disabled = page === 0;
    prev.onclick = function() {{ if (page > 0) {{ page--; renderPage(); window.scrollTo(0, 0); }} }};
    var next = document.createElement("button");
    next.textContent = "Next →";
    next.disabled = page >= totalPages - 1;
    next.onclick = function() {{ if (page < totalPages - 1) {{ page++; renderPage(); window.scrollTo(0, 0); }} }};
    pager.appendChild(prev);
    pager.appendChild(document.createTextNode(" Page " + (page + 1) + " of " + totalPages + " "));
    pager.appendChild(next);
  }}
}}

function expandPage(expand) {{
  var rows = document.querySelectorAll("#app .group > .row");
  for (var i = 0; i < rows.length; i++) {{
    var arrow = rows[i].querySelector(".arrow");
    if ((expand && arrow.textContent === "▶") || (!expand && arrow.textContent === "▼")) {{
      rows[i].click();
    }}
  }}
}}

renderPage();
</script></body></html>"""

    with open(out_html, "w", encoding="utf-8") as f:
        f.write(html)


def get_output_paths(include_all, cross_drive, exact_size):
    tags = []
    labels = []
    if include_all:
        tags.append("with-system")
        labels.append("Includes System/Cache")
    else:
        labels.append("User-Space")

    if cross_drive:
        tags.append("cross-drive")
        labels.append("Cross-Drive Only")

    if exact_size:
        tags.append("exact-size")
        labels.append("Exact Size Match")

    suffix = ("-" + "-".join(tags)) if tags else ""
    out_html = os.path.join(TREE_DIR, f"workstation-duplicates{suffix}-tree.html")
    out_csv = os.path.join(TREE_DIR, f"workstation-duplicate-names{suffix}.csv")
    out_pairs_csv = os.path.join(TREE_DIR, f"workstation-duplicate-pairs{suffix}.csv")
    return out_html, out_csv, out_pairs_csv, " | ".join(labels)


def relative_subpath(full_path):
    parts = full_path.split("\\")
    return "\\".join(parts[2:]).lower() if len(parts) > 2 else full_path.lower()


def save_filtered_report(all_duplicates, include_all, cross_drive, exact_size):
    out_html, out_csv, out_pairs_csv, mode_label = get_output_paths(include_all, cross_drive, exact_size)
    filtered = [
        item for item in all_duplicates
        if (not cross_drive or "," in item[2]) and (not exact_size or item[3])
    ]

    with open(out_csv, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["Filename", "Copy_Count", "Drives", "Exact_Size_Match", "Match_Set", "Size", "Parent_Folder", "Full_Path"])
        for name, count, drives, exact, _, _, items in filtered:
            for p, sz, set_id, set_cnt in items:
                if exact_size and set_id == 0:
                    continue
                set_label = f"Set #{set_id} ({set_cnt}x)" if set_id > 0 else "Unique Size"
                writer.writerow([name, count, drives, "Yes" if exact else "No", set_label, format_size(sz), os.path.dirname(p), p])

    with open(out_pairs_csv, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["Filename", "Size", "Size_Bytes", "Match_Set", "Copies_In_Set", "Drive_A", "Path_A", "Drive_B", "Path_B", "Same_Subfolder"])
        for name, _, _, exact, _, _, items in filtered:
            if not exact:
                continue
            by_set = defaultdict(list)
            for p, sz, set_id, set_cnt in items:
                if set_id > 0:
                    by_set[set_id].append((p, sz, set_cnt))
            for set_id, group in sorted(by_set.items()):
                anchor_p, sz, set_cnt = group[0]
                anchor_rel = relative_subpath(anchor_p)
                for other_p, _, _ in group[1:]:
                    same_sub = "Yes" if anchor_rel == relative_subpath(other_p) else "No"
                    writer.writerow([
                        name, format_size(sz), sz, f"Set #{set_id}", set_cnt,
                        anchor_p[:2], anchor_p, other_p[:2], other_p, same_sub
                    ])

    write_duplicates_html(filtered, out_html, mode_label)
    print(f"\n[{mode_label}] -> {len(filtered):,} duplicate filenames")
    print(f"  HTML:      {out_html}")
    print(f"  Names CSV: {out_csv}")
    print(f"  Pairs CSV: {out_pairs_csv}")


def count_nodes(node):
    if isinstance(node, list):
        return sum(count_nodes(c) for c in node[1])
    return 1


def main():
    files = sorted(
        f for f in glob.glob(PATTERN)
        if re.match(r"^workstation-[a-zA-Z]-drive-tree\.html$", os.path.basename(f), re.I)
    )
    if not files:
        print(f"No matching drive tree files found in {TREE_DIR}")
        sys.exit(1)

    drive_trees = []
    total_entries = 0
    by_name = defaultdict(list)

    for html_file in files:
        m = re.search(r"workstation-([a-zA-Z])-drive-tree\.html$", os.path.basename(html_file), re.I)
        drive_letter = m.group(1).upper() if m else "?"
        drive_root = f"{drive_letter}:\\"
        data = extract_data(html_file)
        if not data:
            print(f"Warning: Could not parse DATA from {html_file}")
            continue

        cleaned = clean_tree_node(data)
        cleaned[0] = f"{drive_root} ({os.path.basename(html_file)})"
        entries = count_nodes(cleaned)
        total_entries += entries
        drive_trees.append(cleaned)

        print(f"Loaded {drive_root} -> {entries:,} entries")
        walk_for_dupes(cleaned, drive_root, by_name)

    print(f"\nWriting combined all-drives HTML tree ({total_entries:,} entries)...")
    write_all_drives_html(drive_trees, total_entries)
    print(f"Saved: {ALL_TREE_HTML}")

    print("\nAnalyzing duplicates and grouping matching size sets...")
    all_duplicates = []
    for entries in by_name.values():
        if len(entries) > 1:
            paths = [p for _, p in entries]
            drives = sorted({p[:2] for p in paths if len(p) >= 2})

            by_size = defaultdict(list)
            for p in paths:
                try:
                    sz = os.path.getsize(p)
                except OSError:
                    sz = None
                by_size[sz].append(p)

            sorted_sizes = sorted(
                by_size.keys(),
                key=lambda s: (
                    0 if (s is not None and len(by_size[s]) > 1) else 1,
                    -(s if s is not None else -1)
                )
            )

            sized_items = []
            match_set_num = 0
            max_matched_bytes = -1
            has_nonzero_match = False

            for sz in sorted_sizes:
                group_paths = by_size[sz]
                group_paths.sort(key=lambda x: (tuple(reversed(x.lower().split("\\")[1:])), x.lower()))
                is_matched = (sz is not None and len(group_paths) > 1)
                if is_matched:
                    match_set_num += 1
                    set_id = match_set_num
                    if sz > max_matched_bytes:
                        max_matched_bytes = sz
                    if sz > 0:
                        has_nonzero_match = True
                else:
                    set_id = 0

                for p in group_paths:
                    sized_items.append((p, sz, set_id, len(group_paths)))

            exact_match = match_set_num > 0
            all_duplicates.append((
                entries[0][0],
                len(paths),
                ",".join(drives),
                exact_match,
                max_matched_bytes,
                has_nonzero_match,
                sized_items
            ))

    all_duplicates.sort(key=lambda x: (-int(x[5]), -int(x[3]), -x[1], x[0].lower()))

    if BATCH_MODE:
        save_filtered_report(all_duplicates, INCLUDE_ALL, False, False)
        save_filtered_report(all_duplicates, INCLUDE_ALL, True, False)
        save_filtered_report(all_duplicates, INCLUDE_ALL, True, True)
    else:
        save_filtered_report(all_duplicates, INCLUDE_ALL, CROSS_DRIVE_ONLY, EXACT_SIZE_ONLY)


if __name__ == "__main__":
    main()
