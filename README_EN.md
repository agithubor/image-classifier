# Image Sorter

A local image sorting / organizing tool: browse a source directory on the left, preview and rotate in the middle, drag images into multi-level target directories on the right, and manage a "common filenames" preset panel in the far-right column. Everything runs locally — your data never leaves your machine.

---

## ✨ Features

Four-column layout at a glance:

| Panel | Purpose |
| --- | --- |
| **Left · Source tree** | Pick a source directory, shown as an expandable/collapsible tree of folders and images (recursive subfolders); click an image to preview |
| **Middle · Preview** | Image preview with auto-fit scaling; arrow keys to navigate/rotate; Delete sends to Recycle Bin; Ctrl+S saves rotation |
| **Right · Target tree** | Pick a root directory, shown as a tree of its subfolders (expandable/collapsible); drag an image onto a folder node to classify it |
| **Far right · Common filenames** | Manage "common filename" presets per directory (one directory → many names); click a name to copy the text to the clipboard; add/remove supported |

### Highlights

- 🖱️ **Drag to classify**: hold and drag a middle image onto a right-side folder node, release to move/copy (toggle "move / copy" at the top)
- 🔄 **Recursive traversal**: images inside nested subfolders are also navigable in order (← / → auto-expands and highlights the current file)
- 📁 **Multi-level directories**: the right-side target tree supports first/second-level folders, expanded/collapsed on demand (lazy-loaded on "+")
- ✏️ **Safe rename**: when renaming, only the base name changes — the extension is always preserved; clicking the input selects all; pressing Enter copies the image with that name into the selected directory
- 📋 **Common filename panel**: presets are managed per directory; selecting a directory shows its presets; click a name to copy the text to the clipboard
- 💾 **Persistent settings**: automatically remembers the last source/target directories (`settings.json`) and restores them on next launch; common filenames are saved in `presets.json`
- 🗑️ **Recycle Bin delete**: Delete moves the current image to the Recycle Bin (recoverable)
- 🧊 **Rotation baked in**: after rotating, saving (Ctrl+S) writes back to the original file; dragging without saving also bakes the rotation into the destination file

---

## ⌨️ Shortcuts

| Key | Action |
| --- | --- |
| `←` / `→` | Previous / next image |
| `↑` | Rotate 90° clockwise (right) |
| `↓` | Rotate 90° counter-clockwise (left) |
| `Delete` | Delete current image to Recycle Bin |
| `Ctrl + S` | Save rotation (write back to original) |
| `Enter` | Copy to the selected right-side directory using the name in the "new filename" box |

> Tip: arrow keys are bound to the **preview window**. While typing in the "new filename" box, arrow keys move the cursor instead of triggering navigation/rotation.

---

## 🚀 How to run

### Option 1: Run the exe (recommended, zero dependencies)

A single-file `图片分类.exe` is provided, bundling the Python interpreter and all dependencies. **Copy it to any PC and double-click to run** — no Python or libraries required.

- On first launch it creates `presets.json` and `settings.json` next to the exe
- Only this one exe file is needed; config follows it automatically

### Option 2: Run from source

Requires Python 3.13+, dependencies isolated in a virtualenv (Pillow + send2trash):

```bash
# 1. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
#   source venv/bin/activate  # macOS / Linux

# 2. Install dependencies
pip install Pillow send2trash

# 3. Run
python 图片分类.py
```

Or just double-click `启动.bat`.

---

## 📂 Directory structure

```
图片分类/
├── 图片分类.py      # Main program (Tkinter + Pillow)
├── 图片分类.exe     # Bundled single-file executable (built with PyInstaller)
├── 启动.bat         # Source launcher script
├── README.md        # Documentation (Chinese)
├── README_EN.md     # Documentation (English)
├── presets.json     # [generated at runtime] common filename presets
└── settings.json    # [generated at runtime] last selected directories
```

`venv/`, `build/`, `dist/`, `__pycache__/`, `.spec` are build/dev artifacts, excluded via `.gitignore`.

---

## 💡 Example workflow

1. Select a **source directory** (left loads as an expandable tree)
2. Select a **target root directory** (right-side tree; click "+" to expand subfolders)
3. Click a second-level folder in the right tree → the far-right panel shows that folder's common filenames
4. Use "+ Add" to maintain common names (e.g. `cover`, `detail`)
5. Browse images in the middle, use `↑/↓` to fix orientation, `Delete` to clean up rejects
6. Drag an image onto a right-side folder node to classify it; or click a common name to copy the text, then press Enter to copy by name

---

## 🛠️ Build the exe from source

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name 图片分类 图片分类.py
# The exe is generated at dist/图片分类.exe
```

> Note: after bundling, the program locates `presets.json` / `settings.json` relative to the exe's own directory (`sys.executable`), so the exe works correctly no matter where you copy it.

---

## 📌 Notes

- The tool processes image files only (jpg / png / gif / webp / bmp / tif, etc.); the left tree does not show non-image files
- "Save rotation" overwrites the original file (common practice for orientation correction); adjust the code if you prefer a copy
- On very minimal Windows installs that report a missing `vcruntime140.dll`, install the "Microsoft Visual C++ Redistributable"
