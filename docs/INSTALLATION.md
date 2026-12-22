# Installing Cladia on Windows

[Overview](../README.md) · [User guide](USER_GUIDE.md)

Cladia runs on Windows 10 and 11; its analysis tools run in Linux through WSL 2.
The application and its library live on Windows.

## Installer

Download `Cladia-setup-<date>.exe` from the
[latest release](https://github.com/antonvazquezarias/Cladia/releases/latest) and run it.
Setup also prepares Cladia's own Linux with the basic tools (a few minutes, once), so they
are ready the first time you use them. Choose **Default** for that, or **Custom** to also select
MFannot (otherwise downloaded on first use), optional tools and GetOrganelle databases. Each optional tool shows its approximate
installed size. Shared Linux files, package caches and databases require extra
space; database sizes vary. Selected extras download during setup, with overall
tool progress and live status in the installer. Downloads run without a console
window. When a stage cannot report a percentage, an animated bar shows activity.
Detailed setup output is saved in `%LOCALAPPDATA%\Cladia\setup.log`. If a tool
fails, choose Retry, or Cancel to skip it and add it later in **Settings → Tools**.
The installer
sets up Cladia for your user only (no administrator rights, except for WSL if
it is missing: Windows asks), downloads Python and
its packages the first time (a console window shows it, a few minutes), and adds
Cladia to the Start menu (and the desktop if you tick it). If WSL setup requires a
restart, or the basic tools can't be downloaded, Cladia prepares everything you selected by
itself when you open it afterwards (see its Jobs list). To update, run a newer
installer: your library and saved versions are preserved.
Close Cladia and let its jobs finish before updating or uninstalling. Setup checks
for Python processes using Cladia's environment before replacing files; if one is
still running, close it and retry. Uninstall also refuses to remove a running app.
Cladia remembers the folder its installer was run from (for example a lab's shared folder);
when a newer `Cladia-setup-<date>.exe` appears there, it says so when it starts,
and Settings › General shows the installer in Explorer. Uninstalling removes the program, its
Python and its Linux, not your library (`%USERPROFILE%\Cladia`).

The tools (MAFFT, annotation, trees, mapping, BLAST, primers) share one WSL 2
distribution named **Cladia**, stored in `%LOCALAPPDATA%\Cladia\linux`.
MFannot keeps an independent Linux root filesystem inside it (from its authors'
image on Docker Hub), and optional tools
(Settings → Tools: Clustal Omega, GetOrganelle, Krait, MUSCLE, MACSE, RAxML-NG, MrBayes, tRNAscan-SE, ARAGORN, trimAl, ClipKIT) are downloaded from bioconda
into conda environments of their own when installed, so their dependencies stay
separate. Installing an optional tool needs an internet connection. The first
tool run prepares the necessary environment. Your own WSL distributions are
left alone. Uninstalling Cladia removes its managed Linux environments.

### If the tools can't start

Setup starts a small Linux to check that WSL really works, and its last page says so if it
doesn't. Cladia still opens and shows your sequences; only its tools need WSL.

**Virtualization is turned off.** Turn it on in the PC's BIOS/UEFI settings, where it is
called Intel VT-x, AMD-V or SVM Mode (on a managed PC, ask IT support). Then run the tool again.

**WSL isn't ready**, or a job reports `WSL_E_WSL_OPTIONAL_COMPONENT_REQUIRED`: open
PowerShell as administrator and run:

```powershell
wsl.exe --install --no-distribution
```

Restart Windows, open Cladia and retry the job. Cladia creates its own Linux
distribution the first time a job needs it.

## From source

Download or clone this repository and open its folder.

1. Double-click [setup.bat](../setup.bat). If there's no Python 3.11 or newer, it downloads
   Python 3.14.4 from python.org and installs it quietly for your user only (no
   administrator rights needed). Then it creates the Python environment, installs
   packages, and checks that WSL can start a Linux.
   If the check fails it offers to install or repair WSL (Windows asks for permission; then
   restart the PC and run setup.bat again). If that fails, install the latest
   `.msi` from [Microsoft’s WSL releases](https://github.com/microsoft/WSL/releases). Running it again only does
   what's still needed. The environment lives in `%LOCALAPPDATA%\Cladia\venv`,
   outside this folder, so replacing the program files with a new version keeps it.
2. Optional: double-click [check.bat](../check.bat). It makes (or checks) Cladia's Linux for
   the tools and for MFannot (a 1.7 GB download the first time), and runs MAFFT once.

## Starting Cladia and storing data

Start the app with [run.bat](../run.bat).
Cladia runs one copy at a time for its data folder: starting it again brings the
open window to the front instead of opening a second copy (use *New window* for a
second view of an item).
Everything Cladia holds lives in `%USERPROFILE%\Cladia`: `library` (one file per item
in the list) and `.cladia` (the list itself; job logs in `logs`; job folders: a
finished job's folder is removed once its results are in the list, failed ones when
Cladia next starts).
On the first launch after the rename, Cladia moves an existing library and its
settings folder to this location. It first checks that the earlier app is closed.
If a conflicting destination already exists, it leaves the original library in
place rather than overwriting it.

