"""System actions on the machine running Jarvis.

Deliberately a whitelist of named actions, never a shell. The model can pick
`shutdown` or `volume up`; it cannot run arbitrary commands.

Every function returns a dict and raises nothing the caller has to catch —
problems come back as {"error": "..."} so the model can read them.
"""
from __future__ import annotations

import platform
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

from . import config

IS_WINDOWS = platform.system() == "Windows"
IS_MAC = platform.system() == "Darwin"
IS_LINUX = platform.system() == "Linux"


def _run(cmd: list[str], timeout: float = 20.0) -> tuple[int, str]:
    """Run a fixed command (no shell). Returns (code, output)."""
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout, shell=False, check=False
        )
    except FileNotFoundError:
        return 127, f"{cmd[0]} not found on this machine"
    except subprocess.TimeoutExpired:
        return 124, f"{cmd[0]} timed out"
    return proc.returncode, (proc.stdout or proc.stderr or "").strip()


def _ps(script: str, timeout: float = 20.0) -> tuple[int, str]:
    return _run(["powershell", "-NoProfile", "-Command", script], timeout=timeout)


# --- power ----------------------------------------------------------------
def power(action: str) -> dict[str, Any]:
    """shutdown | restart | sleep | cancel. Uses a delay so it can be undone."""
    if not config.ALLOW_POWER:
        return {"error": "power actions are disabled (JARVIS_ALLOW_POWER=0)"}
    action = (action or "").strip().lower()
    if action not in ("shutdown", "restart", "sleep", "cancel"):
        return {"error": "action must be shutdown, restart, sleep or cancel"}

    if action == "cancel":
        if IS_WINDOWS:
            code, out = _run(["shutdown", "/a"])
            return {"cancelled": code == 0, "detail": out}
        return {"error": "there is nothing scheduled to cancel on this platform"}

    delay = max(0, config.POWER_DELAY_SECONDS)
    if IS_WINDOWS:
        flag = {"shutdown": "/s", "restart": "/r"}.get(action)
        if action == "sleep":
            code, out = _run(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
            return {"action": "sleep", "ok": code == 0, "detail": out}
        code, out = _run(["shutdown", flag, "/t", str(delay), "/c",
                          "Jarvis: shutting down. Run 'shutdown /a' to cancel."])
        return {"action": action, "ok": code == 0, "seconds": delay, "detail": out,
                "cancel_with": "shutdown /a"}
    if IS_MAC:
        script = {"shutdown": "shut down", "restart": "restart", "sleep": "sleep"}[action]
        code, out = _run(["osascript", "-e", f'tell app "System Events" to {script}'])
        return {"action": action, "ok": code == 0, "detail": out}
    if IS_LINUX:
        cmd = {"shutdown": ["systemctl", "poweroff"],
               "restart": ["systemctl", "reboot"],
               "sleep": ["systemctl", "suspend"]}[action]
        code, out = _run(cmd)
        return {"action": action, "ok": code == 0, "detail": out,
                "hint": "needs permission (systemctl asks polkit)"}
    return {"error": "unsupported platform"}


# --- volume / brightness / lock ------------------------------------------
def volume(change: str) -> dict[str, Any]:
    change = (change or "").strip().lower()
    if change not in ("up", "down", "mute"):
        return {"error": "change must be up, down or mute"}
    if IS_WINDOWS:
        keys = {"up": "[char]175", "down": "[char]174", "mute": "[char]173"}[change]
        times = 5 if change in ("up", "down") else 1
        script = (
            "$o=New-Object -ComObject WScript.Shell; "
            f"1..{times} | ForEach-Object {{ $o.SendKeys({keys}) }}"
        )
        code, out = _ps(script)
        return {"change": change, "ok": code == 0, "detail": out}
    if IS_MAC:
        if change == "mute":
            code, out = _run(["osascript", "-e", "set volume output muted true"])
        else:
            sign = "+" if change == "up" else "-"
            code, out = _run(["osascript", "-e",
                              f"set volume output volume ((output volume of (get volume settings)) {sign} 10)"])
        return {"change": change, "ok": code == 0, "detail": out}
    if IS_LINUX:
        mixer = shutil.which("amixer")
        if not mixer:
            return {"error": "amixer not installed (apt install alsa-utils)"}
        arg = {"up": "5%+", "down": "5%-", "mute": "toggle"}[change]
        code, out = _run([mixer, "-D", "pulse", "sset", "Master", arg])
        return {"change": change, "ok": code == 0, "detail": out}
    return {"error": "unsupported platform"}


def brightness(level: int) -> dict[str, Any]:
    try:
        level = max(0, min(int(level), 100))
    except (TypeError, ValueError):
        return {"error": "level must be a number 0-100"}
    if IS_WINDOWS:
        script = (
            "(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods)"
            f".WmiSetBrightness(1,{level})"
        )
        code, out = _ps(script)
        return {"level": level, "ok": code == 0, "detail": out,
                "note": "works on laptop panels, not external monitors"}
    if IS_MAC:
        if not shutil.which("brightness"):
            return {"error": "install the 'brightness' tool: brew install brightness"}
        code, out = _run(["brightness", str(level / 100)])
        return {"level": level, "ok": code == 0, "detail": out}
    if IS_LINUX:
        tool = shutil.which("brightnessctl")
        if not tool:
            return {"error": "brightnessctl not installed (apt install brightnessctl)"}
        code, out = _run([tool, "set", f"{level}%"])
        return {"level": level, "ok": code == 0, "detail": out}
    return {"error": "unsupported platform"}


def lock() -> dict[str, Any]:
    if IS_WINDOWS:
        code, out = _run(["rundll32.exe", "user32.dll,LockWorkStation"])
        return {"locked": code == 0, "detail": out}
    if IS_MAC:
        code, out = _run(["pmset", "displaysleepnow"])
        return {"locked": code == 0, "detail": out}
    if IS_LINUX:
        for cmd in (["loginctl", "lock-session"],
                    ["xdg-screensaver", "lock"],
                    ["gnome-screensaver-command", "-l"]):
            if shutil.which(cmd[0]):
                code, out = _run(cmd)
                return {"locked": code == 0, "detail": out}
        return {"error": "no screen locker found"}
    return {"error": "unsupported platform"}


# --- screenshot -----------------------------------------------------------
def screenshot(name: str = "") -> dict[str, Any]:
    folder = Path(config.DATA_DIR) / "screenshots"
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    safe = "".join(c for c in (name or "") if c.isalnum() or c in "-_")[:40]
    target = folder / f"{stamp}{'-' + safe if safe else ''}.png"

    if IS_WINDOWS:
        script = (
            "Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
            "$b=[System.Windows.Forms.SystemInformation]::VirtualScreen; "
            "$bmp=New-Object System.Drawing.Bitmap $b.Width,$b.Height; "
            "$g=[System.Drawing.Graphics]::FromImage($bmp); "
            "$g.CopyFromScreen($b.Left,$b.Top,0,0,$bmp.Size); "
            f"$bmp.Save('{target}')"
        )
        code, out = _ps(script, timeout=30)
        return {"saved": str(target) if code == 0 else None, "detail": out}
    if IS_MAC:
        code, out = _run(["screencapture", "-x", str(target)], timeout=30)
        return {"saved": str(target) if code == 0 else None, "detail": out}
    if IS_LINUX:
        for cmd in (["gnome-screenshot", "-f", str(target)],
                    ["scrot", str(target)],
                    ["import", "-window", "root", str(target)]):
            if shutil.which(cmd[0]):
                code, out = _run(cmd, timeout=30)
                return {"saved": str(target) if code == 0 else None, "detail": out}
        return {"error": "no screenshot tool found (apt install scrot)"}
    return {"error": "unsupported platform"}


# --- status ---------------------------------------------------------------
def status() -> dict[str, Any]:
    info: dict[str, Any] = {
        "os": f"{platform.system()} {platform.release()}",
        "machine": platform.machine(),
        "python": platform.python_version(),
        "cpu_count": __import__("os").cpu_count(),
    }
    try:
        import psutil  # optional
    except ImportError:
        psutil = None

    if psutil is not None:
        info["cpu_percent"] = psutil.cpu_percent(interval=0.3)
        mem = psutil.virtual_memory()
        info["ram_used_gb"] = round(mem.used / 1e9, 1)
        info["ram_total_gb"] = round(mem.total / 1e9, 1)
        disk = psutil.disk_usage("/")
        info["disk_free_gb"] = round(disk.free / 1e9, 1)
        info["uptime_hours"] = round((datetime.now().timestamp() - psutil.boot_time()) / 3600, 1)
        battery = getattr(psutil, "sensors_battery", lambda: None)()
        if battery is not None:
            info["battery_percent"] = round(battery.percent)
            info["on_power"] = battery.power_plugged
    else:
        usage = shutil.disk_usage("/")
        info["disk_free_gb"] = round(usage.free / 1e9, 1)
        info["disk_total_gb"] = round(usage.total / 1e9, 1)
        info["note"] = "install psutil for cpu/ram/battery readings"
    return info
