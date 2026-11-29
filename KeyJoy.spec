# -*- mode: python ; coding: utf-8 -*-
# Build with:  powershell -File tools\build.ps1      (or: python -m PyInstaller KeyJoy.spec --clean)
from PyInstaller.utils.hooks import collect_all

datas = [('icon.ico', '.'), ('logo.png', '.')]
binaries = []
hiddenimports = [
    'engine', 'rules', 'vault', 'providers', 'theme_config', 'ui', 'driver',
    'pynput.keyboard._win32', 'pynput.mouse._win32',
]
for pkg in ('customtkinter', 'vgamepad'):
    d, b, h = collect_all(pkg)
    datas += d; binaries += b; hiddenimports += h

a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['numpy', 'matplotlib', 'pandas', 'scipy', 'pytest'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='KeyJoy',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,                 # UPX-packed PyInstaller builds are a classic antivirus false-positive trigger
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['icon.ico'],
    version='version_info.txt',
    uac_admin=True,            # manifest requireAdministrator: Windows asks for admin at launch (needed to install the ViGEmBus driver)
)
