# driver.py — makes sure the ViGEmBus driver (the one thing KeyJoy needs that is not a Python
# package) is present, and installs it from the .msi that ships inside the `vgamepad` package.
# That .msi is bundled into KeyJoy.exe by KeyJoy.spec, so nothing is downloaded at runtime.
#
# Installing a kernel driver needs administrator rights. KeyJoy.exe is built with a
# "requireAdministrator" manifest, so by the time this runs the user has already approved the
# Windows UAC prompt once at launch - there is no hidden or silent privilege escalation here.
from __future__ import annotations

import ctypes
import os
import platform
import subprocess
import sys
import time

import vgamepad as vg

# msiexec exit codes that mean "the driver is installed" (3010 / 1641 = installed, reboot needed).
_MSI_OK = {0}
_MSI_REBOOT = {3010, 1641}
_CREATE_NO_WINDOW = 0x08000000


def is_available() -> bool:
    """True if a virtual pad can actually be created, i.e. the ViGEmBus driver is working."""
    try:
        pad = vg.VX360Gamepad()
    except Exception:
        return False
    del pad
    return True


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def msi_path() -> str | None:
    """Path of the bundled ViGEmBus installer, or None if it can't be found."""
    arch = "x64" if platform.machine().endswith("64") else "x86"
    package_dirs = []
    frozen_base = getattr(sys, "_MEIPASS", None)
    if frozen_base:
        package_dirs.append(os.path.join(frozen_base, "vgamepad"))
    package_dirs.append(os.path.dirname(os.path.abspath(vg.__file__)))
    for pkg in package_dirs:
        path = os.path.join(pkg, "win", "vigem", "install", arch, f"ViGEmBusSetup_{arch}.msi")
        if os.path.isfile(path):
            return path
    return None


def install(timeout: int = 240) -> tuple[bool, str]:
    """Installs ViGEmBus if it is missing. Returns (driver_ready, message for the user)."""
    if is_available():
        return True, "ViGEmBus driver is already installed"
    if not is_admin():
        return False, ("Installing the driver needs administrator rights. "
                       "Close KeyJoy and start it with 'Run as administrator'.")
    msi = msi_path()
    if msi is None:
        return False, "The bundled ViGEmBus installer was not found. Reinstall KeyJoy or install ViGEmBus manually."
    try:
        result = subprocess.run(
            ["msiexec", "/i", msi, "/qn", "/norestart"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=_CREATE_NO_WINDOW, timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return False, "The driver installer took too long and was stopped."
    except OSError as exc:
        return False, f"Could not start the driver installer: {exc}"

    code = result.returncode
    if code in _MSI_OK or code in _MSI_REBOOT:
        # The driver can take a few seconds to come up after msiexec returns.
        for _ in range(15):
            if is_available():
                return True, "ViGEmBus driver installed"
            time.sleep(1)
        return False, "The driver was installed but is not active yet. Restart Windows, then start KeyJoy again."
    return False, f"The driver installer failed (Windows Installer code {code})."
