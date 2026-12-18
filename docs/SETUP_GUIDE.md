# Setup guide - Windows 10 / 11

IMAGEGUARD AI needs **Python 3.11 or 3.12** and **Node.js (LTS)**. No GPU, no database server and no cloud account
are required. Roughly 1.5 GB of disk space is used after installation (Python packages + node_modules).

## 1. Install Python
1. Open <https://www.python.org/downloads/windows/> and download a **3.12.x** (or 3.11.x) *Windows installer (64-bit)*.
2. Run it. On the first screen **tick "Add python.exe to PATH"**, then choose *Install Now*.
3. Open a **new** Command Prompt or PowerShell and check:
   ```
   python --version
   ```
   It should print `Python 3.12.x` (or 3.11.x). The Windows `py` launcher (`py -3.12 --version`) also works.
4. If Windows opens the Microsoft Store when you type `python`, turn off *Settings -> Apps -> Advanced app settings ->
   App execution aliases -> python.exe / python3.exe*, or re-run the installer and tick *Add to PATH*.

## 2. Install Node.js
1. Open <https://nodejs.org/> and download the **LTS** Windows installer (v18, v20 or newer).
2. Install with the default options (keep *Add to PATH* ticked).
3. Open a **new** terminal and check:
   ```
   node --version
   npm --version
   ```

## 3. (Optional) Install Visual Studio Code
Download from <https://code.visualstudio.com/>. Useful extensions: *Python*, *ESLint*, *Tailwind CSS IntelliSense*.
Open the project with *File -> Open Folder...* and run commands in *Terminal -> New Terminal*.

## 4. Run the project
Double-click `START_PROJECT.bat` (or run `.\START_PROJECT.bat` in the VS Code terminal). The first run downloads the
Python and npm packages, so you need an internet connection and some patience (about 3-10 minutes).
The browser opens at <http://localhost:5173>. Use `STOP_PROJECT.bat` to stop everything.

## 5. Common problems
* **`'python' is not recognized`** - Python is not on PATH. Re-run the installer, tick *Add python.exe to PATH*, open a new terminal.
* **`npm : File ...npm.ps1 cannot be loaded because running scripts is disabled`** (PowerShell) - run
  `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or use `npm.cmd` / Command Prompt. `START_PROJECT.bat` is not affected.
* **pip cannot download packages / SSL errors** - you are probably behind a proxy or a school network. Set
  `HTTPS_PROXY` (and `HTTP_PROXY`) to your proxy address, or try a different network, then run `START_PROJECT.bat` again.
* **A package fails to build** - make sure you use Python 3.11 or 3.12 (64-bit). Very new or 32-bit Python versions may lack pre-built wheels.
* **Port already in use** - run `STOP_PROJECT.bat`.
* **Start over** - stop the project, delete the `.venv` folder and `frontend\node_modules`, run `START_PROJECT.bat`.
