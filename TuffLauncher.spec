# PyInstaller build recipe. Build with:  pyinstaller TuffLauncher.spec
#
# What comes out (in dist/):
#   macOS:   TuffLauncher.app
#   Windows: TuffLauncher.exe   (one file, nothing to install)
#   Linux:   TuffLauncher/      (a folder; the workflow turns it into an AppImage)
#
# PyInstaller can only build for the system it runs on, so the GitHub
# Actions workflow (.github/workflows/build.yml) runs this on all three.

import sys

VERSION = "0.1.0"
ICON = "ui/tufflogo.png"  # PyInstaller converts it to .icns/.ico (needs Pillow)

# pywebview picks its window backend while running, so PyInstaller can't
# see which one is used. Name it here so it gets bundled.
if sys.platform == "win32":
    hidden = ["webview.platforms.edgechromium", "webview.platforms.winforms", "clr"]
elif sys.platform == "darwin":
    hidden = ["webview.platforms.cocoa"]
else:
    hidden = ["webview.platforms.qt", "qtpy", "PyQt6.QtWebEngineWidgets",
              "PyQt6.QtWebEngineCore", "PyQt6.QtWebChannel"]

a = Analysis(
    ["main.py"],
    datas=[("ui", "ui")],  # the page; found at runtime through sys._MEIPASS
    hiddenimports=hidden,
    excludes=["tkinter"],
)
pyz = PYZ(a.pure)

if sys.platform == "win32":
    # A single .exe that unpacks itself when started.
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, name="TuffLauncher",
              console=False, icon=ICON)
else:
    exe = EXE(pyz, a.scripts, exclude_binaries=True, name="TuffLauncher",
              console=False, icon=ICON)
    coll = COLLECT(exe, a.binaries, a.datas, name="TuffLauncher")

    if sys.platform == "darwin":
        app = BUNDLE(
            coll,
            name="TuffLauncher.app",
            icon=ICON,
            bundle_identifier="com.theguyintheredsuit.tufflauncher",
            info_plist={
                "CFBundleShortVersionString": VERSION,
                "CFBundleVersion": VERSION,
                "NSHighResolutionCapable": True,
            },
        )
