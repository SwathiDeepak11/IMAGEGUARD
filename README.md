# IMAGEGUARD AI
### Intelligent Image Forgery Detection and Localization System

An AI-assisted digital-image-forensics application: upload a photograph and IMAGEGUARD AI looks for
**copy-move forgery**, **image splicing** and **object removal / inpainting**, shows *where* it found
suspicious evidence (heat-map, binary mask, overlay, region list), says *which methods* contributed, and
produces a downloadable PDF report.

> **Academic project (CGIP mini-project).** Every score is an *algorithmic estimate*, not a probability,
> and an authentic-looking result **never** proves that an image is genuine. The application says this on
> every result page and in every PDF.

---

## 1. Quick start on Windows 10/11 (VS Code)

1. **Install the prerequisites once** (details with screenshots-free step lists: [`docs/SETUP_GUIDE.md`](docs/SETUP_GUIDE.md))
   * Python **3.11 or 3.12** from <https://www.python.org/downloads/windows/> - tick **"Add python.exe to PATH"**
   * Node.js **LTS** from <https://nodejs.org/>
   * (optional) Visual Studio Code from <https://code.visualstudio.com/>
2. **Extract** `IMAGEGUARD_AI_COMPLETE.zip` (right-click -> *Extract All...*) to a short path such as
   `C:\Projects\imageguard-ai`. You should see `START_PROJECT.bat` directly inside the extracted folder.
3. **Open the folder in VS Code**: *File -> Open Folder...* -> select `imageguard-ai`.
4. **Run the launcher** - either double-click `START_PROJECT.bat` in File Explorer, or in the VS Code
   terminal (*Terminal -> New Terminal*):
   ```powershell
   .\START_PROJECT.bat
   ```
   The script checks Python and Node, creates `.venv`, installs the Python and npm packages (first run:
   several minutes and an internet connection), creates the SQLite database, starts the backend
   (port **8000**) and the frontend (port **5173**), waits until both answer, and opens the browser.
5. **Use the application at <http://localhost:5173>**
6. **Stop it** with `STOP_PROJECT.bat` (or close the two console windows it opened).

Every error is printed in the console - nothing is hidden. If a package cannot be installed, fix the cause
(usually no internet / proxy) and run `START_PROJECT.bat` again; it resumes where it stopped.

### Run the tests
```powershell
.\RUN_TESTS.bat
```
(or `cd backend` then `..\.venv\Scripts\python -m pytest -q`).

### Manual start (without the .bat files)
```powershell
# one-time setup
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
cd frontend; npm install; cd ..

# terminal 1 - backend  (http://127.0.0.1:8000, interactive API docs at /docs)
cd backend
..\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# terminal 2 - frontend (http://localhost:5173)
cd frontend
npm run dev
```
> In PowerShell, if `npm` reports *"running scripts is disabled on this system"*, use `npm.cmd run dev`
> or `cmd /c "npm run dev"`.

Optional production-style run: `cd frontend && npm run build`, then start only the backend - it serves
`frontend/dist` itself at <http://127.0.0.1:8000>.

---

## 2. What it does

| Page | What you get |
|---|---|
| **Landing** | Hero, feature cards, how-it-works, technology stack, statistics calculated from *your* database only |
| **Dashboard** | Totals, authentic-looking / suspicious / inconclusive, average analysis time, type-distribution donut, monthly chart, recent investigations and activity - all SQL-computed, with empty states |
| **Analyze** | Drag-and-drop or browse, preview, name / dimensions / format / size, JPG-JPEG-PNG-WEBP up to 15 MB, remove/replace, choose Full / Copy-move / Splicing / Object-removal analysis. The scanning screen shows the **real backend stage** (upload -> preprocessing -> feature extraction -> detection -> heat-map -> report) |
| **Results** | Overall assessment, 0-100 estimated score, category, region count, keypoint matches, duration, metadata, technical explanation, limitations, per-method table, interactive viewer (Original / Heatmap / Mask / Overlay / Split / Side-by-side, threshold + opacity sliders computed from the real heat values, zoom, pan, region boxes), evidence gallery with downloads, PDF download |
| **History** | SQLite-backed list with thumbnails, search by filename, filter by type and result, sort, open report, delete (with confirmation), clear history (with confirmation). Survives restarts |
| **Demonstrations** | Three reproducible synthetic forgeries (copy-move, splicing, object removal via `cv2.inpaint`), each with its original and a *Run Detection* button that runs the real engine, a ground-truth reveal and an "analyze the untouched original" control |
| **Settings** | App info, supported formats and limits, live backend/database status, algorithm descriptions, 3 themes, clear database |
| **About** | Forgery types, algorithms, architecture, academic purpose, limitations |

### Detection engine (`backend/app/services`)

* **Copy-move** (`copy_move.py`) - ORB keypoints/descriptors -> brute-force Hamming self-matching ->
  spatial filter -> Lowe ratio test (0.75) -> RANSAC similarity transform (up to 3 transforms) -> **dense
  pixel verification** (so the mask comes from verified duplicated pixels, not from keypoint hulls).
  Both the source and the copy are highlighted: the method can show that two regions are identical, not
  which one is the original.
* **Splicing** (`splicing.py`) - five clues, each a robust z-score (median/MAD) of a block feature compared
  with blocks of *similar texture*: Error Level Analysis, Haar-wavelet noise level, gray-edge illuminant +
  chroma/luma ratio, edge-sharpness/Laplacian, Local-Binary-Pattern histograms.
* **Object removal** (`object_removal.py`) - six clues compared with the image's own noise floor: LBP
  texture entropy, centre-surround edge discontinuity, wavelet noise, 8x8 DCT high-frequency energy, SRM-KV
  residual, local smoothness; gated by surrounding texture. Skipped (and reported as skipped) when the
  image has no measurable sensor noise. *Reliable detection of object removal from one final image is an
  open problem - see Limitations.*
* **Fusion** (`stats_utils.fuse_top_two`) - heat = 0.5 x strongest clue + 0.5 x second-strongest clue, so a
  pixel reaches the default threshold (0.50) only when **two independent clues agree**.
  Mask = heat >= threshold, 3x3 opening, components below 0.15 % of the image removed.
  Every region lists the methods whose mean suspicion inside it is >= 0.30.
* **Scoring** (`pipeline.py`) - copy-move: inliers + duplicated area; splicing/removal: region strength,
  size and number of agreeing methods. `>= 55` *Suspicious indicators detected*, `30-54` *Inconclusive*,
  `< 30` *No significant evidence detected* (also *Inconclusive* for tiny images or failed methods).
* **Pre-processing** (`preprocessing.py`) - Pillow decode (EXIF orientation, alpha flattened, 16-bit scaled),
  aspect-preserving downscale to <= 1024 px, grayscale / Lab / YCrCb, [0,1] normalisation. A lightly
  denoised grayscale copy is used **only** for keypoint matching; noise/ELA/residual clues always use the
  untouched pixels. The uploaded original is never modified.
* **PyTorch** is optional (`residual_backend.py`): if installed, the high-pass convolution is repeated with
  torch and used only when it matches OpenCV. Nothing depends on it.

All thresholds live in `backend/app/config.py`.

### REST API (`/api`, interactive docs at `/docs`)

| Method | Path | Purpose |
|---|---|---|
| GET | `/health`, `/info` | health + versions, limits and algorithm descriptions |
| POST | `/upload` | validate (extension **and** real content), store, extract metadata -> `investigation_id` |
| POST | `/analyze/{id}` | start the analysis in the background (202) |
| GET | `/investigations/{id}/status` | real stage / progress |
| GET | `/results/{id}`, `/investigations/{id}` | full result |
| GET | `/investigations` | history (`search`, `analysis_type`, `assessment`, `sort`, `page`) |
| DELETE | `/investigations/{id}`, `/investigations?confirm=true` | delete one / clear all |
| GET / POST | `/investigations/{id}/report` | download / regenerate the PDF |
| GET | `/investigations/{id}/files/{name}`, `/original` | whitelisted visualisations and the stored upload |
| GET | `/stats/dashboard` | dashboard numbers |
| GET / POST | `/demos`, `/demos/generate`, `/demos/{id}/{kind}`, `/demos/{id}/analyze` | demonstrations |

### Security and reliability
Uploads are checked by extension, size (15 MB, read with a hard cap), magic bytes, extension/content
agreement, full decode, minimum size and pixel-bomb limit. Files are stored under generated ids
(`IG-XXXXXXXXXX`) with exclusive creation (no overwrite); the API never returns filesystem paths; served
file names are whitelisted per investigation; ids are regex-validated; uploaded content is never executed;
a failing detector yields a *partial* result with a warning instead of a crash; interrupted analyses are
marked failed after a restart.

---

## 3. Project structure
```
imageguard-ai/
  START_PROJECT.bat  STOP_PROJECT.bat  RUN_TESTS.bat  requirements.txt  README.md  .gitignore
  scripts/             run_backend.bat, run_frontend.bat (opened by START_PROJECT.bat)
  docs/SETUP_GUIDE.md  installing Python / Node / VS Code
  backend/
    app/
      main.py config.py database.py models.py schemas.py algorithms.py
      routes/          health, analysis, history, files, demo
      services/        validation, preprocessing, residual_backend, stats_utils,
                       copy_move, splicing, object_removal, heatmap, metadata,
                       pipeline, runner, repository, serializers, storage, jsonutil,
                       report_generator, demo_generator
    uploads/ results/ reports/ demo/     created/filled at run time
    tests/             71 tests (see below)
  frontend/
    package.json vite.config.js tailwind.config.js postcss.config.js index.html
    src/ App.jsx main.jsx  components/  pages/  services/  styles/
```
Runtime data lives in `backend/` (`imageguard.db`, `uploads/`, `results/`, `reports/`, `demo/`).
Set `IMAGEGUARD_DATA_DIR` to relocate it.

---

## 4. Verification status - read this before the presentation

Developed and checked in a Linux sandbox **without internet access**, so some layers could not be executed
there. Being precise about what was and was not run:

| Part | Status |
|---|---|
| Forensic engine, preprocessing, validation, metadata, heat-map, demo generator, pipeline, PDF reports | **Executed.** 57 automated tests pass (Python 3.12, OpenCV 5.0, NumPy 2.5, scikit-image 0.26, SciPy 1.18, Pillow 13, ReportLab 5.0). PDF output was rendered and inspected visually |
| Database layer (SQLAlchemy) and REST layer (FastAPI/Pydantic) | **Written and statically checked, tests written (14), but NOT executed there** - FastAPI, SQLAlchemy, Pydantic, uvicorn, httpx and pytest could not be installed offline. The real `serializers`, `pipeline`, `storage`, `validation` modules *were* run behind a stand-in HTTP server. **Your first `RUN_TESTS.bat` will execute these 14 tests for real - please run it and read the result.** |
| React frontend | Source bundled with esbuild and exercised end-to-end in headless Chromium (Playwright) against the stand-in server: landing, demo -> real scan progress -> results, viewer modes / threshold / zoom, upload flow, validation messages, history search/filter/delete/clear with confirmations, dashboard, settings, theme switch, 404, mobile width - **0 JavaScript errors**. `lucide-react`, `recharts`, `axios` were replaced by tiny stubs for that run, and the layout was reviewed with a Tailwind v4 approximation. **`npm install`, `vite build` and the real Tailwind v3 build were not run** |
| `.bat` scripts | Written carefully with CRLF line endings, but could not be executed on Linux |

If anything fails on your machine, the console shows the exact error; the most likely culprits are
package-version differences (Python side: `requirements.txt` uses compatible ranges; npm side:
`package.json`) and the `.bat` scripts.

---

## 5. Automated tests (`backend/tests`)
`test_validation` · `test_preprocessing` · `test_copy_move` · `test_splicing` · `test_object_removal` ·
`test_heatmap` · `test_metadata` · `test_demo_generator` · `test_pipeline` (stages, categories, controls,
resizing, odd images, partial failure) · `test_report` (PDF) · `test_database` (persistence across an engine
restart, search/filter/sort, dashboard numbers) · `test_api` (health, upload, analyze, results, report,
history, delete, validation errors, path traversal, demos).
All use generated synthetic images - no downloads. They run with `pytest` or
`python -m unittest discover -s tests -t .` from `backend/`.

## 6. Demonstration images
`backend/app/services/demo_generator.py` builds the three forgeries from the sample photographs bundled
inside scikit-image (public domain / CC0; a procedural scene is the fallback), a documented *camera
simulation* (sensor noise + JPEG) and deterministic manipulations; parameters are stored in
`backend/demo/manifest.json`. The splice donor deliberately has a different noise level and an older, heavier
JPEG history, and the removal is a clean Telea inpaint - i.e. the examples are **constructed to be
detectable** and show the principle behind each detector, not real-world accuracy. Regenerate with
`python -m app.services.demo_generator` (from `backend/`) or the *Regenerate* button.

Suggested 5-minute viva demo: *Landing* -> *Demonstrations* -> **Run Detection** on copy-move (show keypoint
matches + both regions highlighted) -> splicing (show which methods contributed, move the threshold slider,
use *Split* view) -> **Analyze original (control)** -> object removal -> *Results -> Download PDF* ->
*History* -> *About* (limitations).

## 7. Limitations (also shown in the application)
* Authentic-looking never means genuine; suspicious never means forged.
* Social-media re-compression, resizing, screenshots and heavy denoising remove most clues.
* Thresholds are heuristic, tuned on synthetic and sample images - **not validated on a benchmark**. On
  natural images, repeated patterns (copy-move), naturally smooth or clipped areas (object removal) and
  strong depth-of-field changes (splicing) can create false alarms.
* Object removal cannot be reliably detected from one final image with classical analysis; patch-based
  fills that copy real texture are largely invisible to these clues.
* Copy-move cannot say which of two identical regions is the original.
* Images are analysed at <= 1024 px, which discards fine noise evidence on large photos.

## 8. Troubleshooting
| Symptom | Fix |
|---|---|
| "Python was not found" | Install Python 3.11/3.12 with *Add to PATH*, open a **new** terminal |
| pip / npm install errors | Check internet/proxy; run `START_PROJECT.bat` again (it resumes). Delete `.venv` or `frontend\node_modules` to start clean |
| "Port 8000/5173 is already in use" | Run `STOP_PROJECT.bat` |
| Browser shows "Cannot reach the backend" | Look at the *IMAGEGUARD AI - Backend* window for the traceback |
| Fonts look different offline | Google Fonts are optional; system fonts are used as fallback |
| Antivirus blocks `.bat` | Run the manual commands from section 1 |
