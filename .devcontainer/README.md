# Devcontainer

A ready-to-use environment for the course assignments and for editing the site.
It runs in [GitHub Codespaces](https://github.com/features/codespaces) or locally
in VS Code with the Dev Containers extension.

## Start a Codespace

From the repository page: **Code > Codespaces > Create codespace on main**.
Locally: **Dev Containers: Reopen in Container** from the VS Code command palette.

## What is in it

| Component | Version | Notes |
|---|---|---|
| GRASS | 8.6.0 | `osgeo/grass-gis:8.6.0-ubuntu`, built with GDAL and PDAL |
| Quarto | 1.10.18 | renders the site |
| uv | 0.9.6 | creates and manages `.venv` |

`requirements.txt` and `tests/requirements.txt` are installed into `.venv` at
container creation. `PYTHONPATH` points at the GRASS Python packages, so
`import grass.script` and `import grass.jupyter` work in any notebook or
terminal without the `grass --config python_path` step the Colab notebooks need.

## Course data

The North Carolina sample dataset is not in the repository. Download it into
`~/grassdata` with:

```bash
bash .devcontainer/get-course-data.sh
grass ~/grassdata/nc_spm_08_grass7/PERMANENT
```

## Working on the site

```bash
quarto preview --port 4200
```

Port 4200 is forwarded and opens in the VS Code preview pane. A full render
goes to `docs/`:

```bash
quarto render
```

## Testing the assignments

```bash
GRASSDATA=~/grassdata tests/run_track1.sh         # GRASS assignment pages
GRASSDATA=~/grassdata python tests/run_notebooks.py   # notebooks
```

## Not covered

- **The wxGUI** is not usable here; this image has no display server. Work from
  the command line, from notebooks with `grass.jupyter`, or run the GUI in a
  local GRASS install.
- **ArcGIS Pro and ArcGIS** are licensed desktop software and are not in the
  container.
