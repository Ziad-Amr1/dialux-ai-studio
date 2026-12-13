"""Read-only DIALux process detection (Windows).

Uses PowerShell ``Get-Process``/``Get-Item`` via subprocess with a fixed command (no user input
is ever interpolated). Reports only what the OS exposes. Window titles/handles may be empty when the
caller runs on a different desktop than the user (observed in the first experiment) - this is
reported as ``window_visible=False``, never guessed.
"""

from __future__ import annotations

import json
import subprocess  # noqa: S404
from dataclasses import asdict, dataclass

_SCRIPT = (
    "Get-Process | Where-Object { $_.Name -match '^(DIALux|DIALux_x64)$' } | "
    "ForEach-Object { [pscustomobject]@{ name=$_.Name; pid=$_.Id; responding=$_.Responding; "
    "main_window_title=$_.MainWindowTitle; main_window_handle=[int64]$_.MainWindowHandle; "
    "session_id=$_.SessionId; path=$_.Path; "
    "start_time=$(if($_.StartTime){$_.StartTime.ToString('o')}else{$null}); "
    "file_version=$(if($_.Path){(Get-Item $_.Path).VersionInfo.FileVersion}else{$null}) } } | "
    "ConvertTo-Json -Compress -AsArray"
)


@dataclass(frozen=True)
class DialuxProcess:
    name: str
    pid: int
    responding: bool | None
    main_window_title: str
    main_window_handle: int
    session_id: int | None
    path: str | None
    start_time: str | None
    file_version: str | None

    @property
    def window_visible(self) -> bool:
        return self.main_window_handle != 0

    def to_dict(self) -> dict:
        d = asdict(self)
        d["window_visible"] = self.window_visible
        return d


def parse_processes(json_text: str) -> list[DialuxProcess]:
    text = json_text.strip()
    if not text:
        return []
    data = json.loads(text)
    if isinstance(data, dict):
        data = [data]
    return [
        DialuxProcess(
            name=d["name"],
            pid=int(d["pid"]),
            responding=d.get("responding"),
            main_window_title=d.get("main_window_title") or "",
            main_window_handle=int(d.get("main_window_handle") or 0),
            session_id=d.get("session_id"),
            path=d.get("path"),
            start_time=d.get("start_time"),
            file_version=d.get("file_version"),
        )
        for d in data
    ]


def detect_dialux(timeout_s: float = 20.0) -> list[DialuxProcess]:
    """Return running DIALux processes (empty list = none running). Raises on probe failure."""
    # pwsh 7 needed for -AsArray; fall back to Windows PowerShell with manual wrapping.
    for exe, script in (("pwsh", _SCRIPT), ("powershell", _SCRIPT.replace(" -AsArray", ""))):
        try:
            out = subprocess.run(  # noqa: S603
                [exe, "-NoProfile", "-NonInteractive", "-Command", script],
                capture_output=True,
                text=True,
                timeout=timeout_s,
                check=True,
            )
        except FileNotFoundError:
            continue
        return parse_processes(out.stdout)
    raise RuntimeError("no PowerShell executable found")
