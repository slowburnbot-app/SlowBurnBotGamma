# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

# Collect all Textual submodules + CSS/theme data files
_textual_datas, _textual_binaries, _textual_hiddenimports = collect_all("textual")

# Collect rich (dynamic unicode data submodules)
_rich_datas, _rich_binaries, _rich_hiddenimports = collect_all("rich")

a = Analysis(
    ["burnBot.py"],
    pathex=[],
    binaries=_textual_binaries + _rich_binaries,
    datas=_textual_datas + _rich_datas,
    hiddenimports=[
        *_textual_hiddenimports,
        *_rich_hiddenimports,
        "keyrings.alt",
        "keyrings.alt.file",
        "selenium.webdriver.chrome.webdriver",
        "selenium.webdriver.chrome.service",
        "selenium.webdriver.chrome.options",
        "selenium.webdriver.common.service",
        "selenium.webdriver.common.utils",
        "selenium.webdriver.remote.remote_connection",
        "selenium.webdriver.support.ui",
        "selenium.webdriver.support.expected_conditions",
        "selenium.webdriver.support.wait",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pyautogui", "pygetwindow"],
    noarchive=False,
    optimize=0,
)

# The Linux image runs only the Linux Selenium Manager program: leave out the Windows and
# macOS programs (about 12 MB).
_OTHER_OS_PREFIXES = ("selenium/webdriver/common/windows/", "selenium/webdriver/common/macos/")
a.binaries = [e for e in a.binaries if not e[0].replace("\\", "/").startswith(_OTHER_OS_PREFIXES)]
a.datas = [e for e in a.datas if not e[0].replace("\\", "/").startswith(_OTHER_OS_PREFIXES)]

pyz = PYZ(a.pure)

# Onedir build: the Docker image holds the folder, so no start unpacks the bundle into /tmp.
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="slowburnbot",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="slowburnbot",
)
