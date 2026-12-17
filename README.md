# Linux `tree` & Directory Structure Commands (`eza` + HTML Tree & Duplicate Search)

A cross-platform toolkit and reference guide for building fast, Git-aware directory trees using **`eza`**, exporting standalone interactive HTML directory trees on **Linux (Bash)** and **Windows 11 (PowerShell)**, aggregating multi-drive snapshots to locate duplicate files, and optionally serving the generated HTML trees inside a hardened Docker container.

## Repository Structure

```text
EZA-Tree-Search/
├── LICENSE                            # MIT open-source license
├── README.md                          # Setup, usage, Docker viewer, and duplicate-finder docs
├── docker/
│   ├── Dockerfile                     # Non-root Alpine Nginx image for viewing tree HTML files
│   ├── docker-compose.yml             # Hardened read-only container configuration
│   └── nginx.conf                     # Strict offline CSP & directory listing config
├── docs/
│   └── eza-tree-guide.html            # Standalone HTML walkthrough & command reference
├── linux/
│   └── tree2html.py                   # Converts piped `eza --tree` output into collapsible HTML (Linux)
└── windows/
    ├── tree2html.py                   # UTF-8 BOM-safe `eza --tree` to HTML converter (Windows)
    └── build_master_trees.py          # Merges per-drive HTML trees & generates HTML/CSV duplicate reports
```

---

## Features

* **Cross-Platform `htree` Command:** Pipe `eza --tree` directly into a lightweight, dark-themed HTML file with live search filtering and depth controls (`Collapse All`, `Depth 2`, `Depth 3`).
* **Legacy & Modern Viewer Compatible:** Stores tree data inside `<script type="application/json">` with ES5-compatible JavaScript and `X-UA-Compatible` so large trees render without stack errors in modern browsers or embedded previewers (such as Notepad++ HTML Preview).
* **Offline Multi-Drive Indexing:** Scan each drive once into `workstation-<drive>-drive-tree.html` snapshots and search hundreds of thousands of entries without re-crawling slow external or network drives.
* **Interactive Duplicate File Finder:**
  * Skips OS/developer noise (`Windows`, `Program Files`, `AppData`, `node_modules`, `.git`, `__pycache__`, `.venv`) by default (override with `--all`).
  * Checks actual byte sizes on disk (`os.path.getsize`) and groups identical-size copies into numbered **Match Sets** (`Set #1`, `Set #2`, etc.).
  * Supports **By Filename**, **Table Mapping**, and **Folder Tree** views, live toolbar filters (`Cross-Drive Only`, `Exact Size Match Only`, `Hide 0 B`), 150-group pagination, one-click path copying, and `.csv` exports (`*-duplicate-names*.csv` and `*-duplicate-pairs*.csv`).
* **Optional Hardened Docker Viewer:** Serve generated `.html` tree files in an isolated, non-root, read-only Nginx container with a strict offline Content-Security-Policy instead of exposing host folders directly.

---

## Quick Start: Linux (Ubuntu / Bash)

### 1. Install `eza` & Ensure UTF-8 Locale

```bash
sudo apt update && sudo apt install -y eza

# Ensure UTF-8 encoding is active so box-drawing characters (├──, └──) render properly
export LANG=C.UTF-8
export LC_ALL=C.UTF-8
```

### 2. Install `tree2html.py` & Add `htree` Function

```bash
sudo cp linux/tree2html.py /bin/tree2html.py
sudo chmod +x /bin/tree2html.py

cat << 'EOF' >> ~/.bashrc

# Ensure UTF-8 box-drawing support
export LANG=C.UTF-8

# eza aliases
alias ls='eza --group-directories-first'
alias ll='eza -l --header --git --group-directories-first'
alias la='eza -la --header --git --group-directories-first'
alias tree='eza --tree --git-ignore --group-directories-first'
alias t2='eza --tree --level=2 --git-ignore --group-directories-first'
alias t3='eza --tree --level=3 --git-ignore --group-directories-first'

# Generate collapsible HTML directory tree
htree() {
  local target="."
  local out="tree-output.html"
  if [[ $# -eq 1 && "$1" == *.html ]]; then
    out="$1"
  else
    target="${1:-.}"
    out="${2:-tree-output.html}"
  fi
  mkdir -p "$(dirname "$out")"
  eza --tree --git-ignore --group-directories-first "$target" | /bin/tree2html.py "$out"
}
EOF

source ~/.bashrc
```

### 3. Export a Directory Tree

```bash
# Export any existing directory (such as the current folder) to ./trees/project-tree.html
mkdir -p ./trees
htree . ./trees/project-tree.html
```

### Troubleshooting (Linux)

* **`PermissionError: [Errno 13] Permission denied`:** If you cloned or copied files using `sudo`, reclaim ownership of your working directory before running `htree`:

  ```bash
  sudo chown -R "$USER:$USER" .
  ```
* **`FileNotFoundError: [Errno 2] No such file or directory`:** Ensure the source directory exists and create the output parent folder first with `mkdir -p` (or use the updated `htree` wrapper above, which runs `mkdir -p "$(dirname "$out")"` automatically).
* **`???` instead of tree branches (`├──`, `└──`):** Your shell or SSH session is using a non-UTF-8 locale (`C` or `POSIX`). Run `export LANG=C.UTF-8 LC_ALL=C.UTF-8` and confirm your SSH terminal client is set to UTF-8.

---

## Quick Start: Windows 11 (PowerShell)

### 1. Install `eza` & Copy Scripts

```powershell
winget install -e --id eza-community.eza
New-Item -ItemType Directory -Force -Path "$HOME\bin" | Out-Null
Copy-Item .\windows\tree2html.py "$HOME\bin\tree2html.py"
Copy-Item .\windows\build_master_trees.py "$HOME\bin\build_master_trees.py"
```

### 2. Add `htree` to PowerShell `$PROFILE`

```powershell
if ((Get-ExecutionPolicy -Scope CurrentUser) -eq "Restricted") {
    Set-ExecutionPolicy -Scope CurrentUser RemoteSigned -Force
}

$profileBlock = @'

function htree {
    param(
        [string]$Target = ".",
        [string]$Out = "tree-output.html"
    )
    if ($PSBoundParameters.Count -eq 1 -and $Target -like "*.html") {
        $Out = $Target
        $Target = "."
    }
    $outDir = Split-Path -Parent $Out
    if ($outDir -and -not (Test-Path $outDir)) {
        New-Item -ItemType Directory -Force -Path $outDir | Out-Null
    }
    $prevOut = $OutputEncoding
    $prevConsole = [Console]::OutputEncoding
    $utf8NoBom = [System.Text.UTF8Encoding]::new($false)
    $OutputEncoding = $utf8NoBom
    [Console]::OutputEncoding = $utf8NoBom
    try {
        eza --tree --git-ignore --group-directories-first $Target | python "$HOME\bin\tree2html.py" $Out
    } finally {
        $OutputEncoding = $prevOut
        [Console]::OutputEncoding = $prevConsole
    }
}
'@

$profileDir = Split-Path -Parent $PROFILE
New-Item -ItemType Directory -Path $profileDir -Force | Out-Null
[System.IO.File]::WriteAllText($PROFILE, $profileBlock, [System.Text.UTF8Encoding]::new($false))
. $PROFILE
```

---

## Multi-Drive Duplicate Search (`windows/build_master_trees.py`)

Set `TREE_DIR` at the top of `windows/build_master_trees.py` (default: `\\NAS-SERVER\SharedDocs\drive-trees`), export per-drive HTML snapshots, and run `build_master_trees.py`:

```powershell
$treeDir = "\\NAS-SERVER\SharedDocs\drive-trees"
New-Item -ItemType Directory -Force -Path $treeDir | Out-Null

# 1. Export per-drive snapshots
foreach ($drv in @("C", "D", "E", "F")) {
    if (Test-Path "${drv}:\") {
        htree "${drv}:\" "$treeDir\workstation-$($drv.ToLower())-drive-tree.html"
    }
}

# 2. Generate all 3 duplicate report variants + combined all-drives tree in one pass
python "$HOME\bin\build_master_trees.py" --batch
```

### CLI Options & Output Files

Every run also builds the combined `workstation-all-drives-tree.html` file in `TREE_DIR`.

| Flag | Generated HTML & CSV Reports |
| :--- | :--- |
| `--batch` | Generates all 3 standard user-space report variants below in a single run |
| *(default)* | `workstation-duplicates-tree.html`, `workstation-duplicate-names.csv`, `workstation-duplicate-pairs.csv` |
| `--cross-drive` | `workstation-duplicates-cross-drive-tree.html`, `workstation-duplicate-names-cross-drive.csv`, `workstation-duplicate-pairs-cross-drive.csv` |
| `--cross-drive --exact-size` | `workstation-duplicates-cross-drive-exact-size-tree.html`, `workstation-duplicate-names-cross-drive-exact-size.csv`, `workstation-duplicate-pairs-cross-drive-exact-size.csv` |
| `--exact-size` | `workstation-duplicates-exact-size-tree.html`, `workstation-duplicate-names-exact-size.csv`, `workstation-duplicate-pairs-exact-size.csv` |
| `--all` | Adds `-with-system` suffix (includes OS/cache folders; can be combined with `--batch` or any filter flag) |

---

## Optional: Isolated Docker HTML Viewer

Instead of opening HTML files directly from a shared drive or exposing host directories, you can serve your generated `.html` trees inside an isolated Docker container.

### Security Protections Built In

* **Non-root execution:** Uses `nginxinc/nginx-unprivileged:alpine` (`UID 101`) with all Linux capabilities dropped (`--cap-drop=ALL`) and `no-new-privileges`.
* **Read-only isolation:** Mounts your HTML directory as `:ro` on top of a read-only container root filesystem (`--read-only`).
* **Localhost-only binding:** Binds to `127.0.0.1:8080` by default so reports are not exposed across your LAN unless you explicitly configure a reverse proxy or VPN interface.
* **Strict offline CSP & HTML-only filtering:** Blocks all external network requests (`default-src 'none'`) and denies HTTP access to raw `.csv` or non-HTML files in the mounted folder.

### Option A: Run with Docker Compose

```bash
# Point TREE_OUTPUT_DIR to the folder containing your generated .html files
TREE_OUTPUT_DIR=/path/to/drive-trees docker compose -f docker/docker-compose.yml up -d --build

# Open http://127.0.0.1:8080/ in your browser to view the directory listing
```

### Option B: Run with Standalone `docker build` & `docker run`

```bash
docker build -f docker/Dockerfile -t eza-tree-viewer .

docker run -d \
  --name eza-tree-viewer \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --tmpfs /tmp \
  --tmpfs /var/cache/nginx \
  -p 127.0.0.1:8080:8080 \
  -v /path/to/drive-trees:/usr/share/nginx/html:ro \
  eza-tree-viewer
```

---

## License & Disclaimer

This project is free and open-source software released under the [MIT License](LICENSE).

**Disclaimer:** These scripts and guides are provided "as is", without warranty of any kind. The author (`gouti1454`) is not responsible or liable for any errors, misconfigurations, data loss, or accidental file deletion resulting from the use or misuse of these scripts. Always verify file paths before deleting duplicate files.
