"""Record a camera without an SD card to a (network) disk. No Home Assistant imports, so it can be tested alone.

Layout, names are UTC: <root>/YYYYMMDD/HHMMSS.mp4 and <root>/YYYYMMDD/motion.txt ("start seconds" per line).
The stream is copied, not transcoded. MARKER is created once on the disk during setup: when the disk is not mounted the
marker is missing and nothing is written, so recordings can never fill the system disk.
"""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime
import logging
import os
from pathlib import Path
import re
import shutil
import signal
import time

_LOGGER = logging.getLogger(__name__)
MARKER = ".aqara_e1_history"
SEGMENT = 60
DAY = re.compile(r"\d{8}")
CLIP = re.compile(r"\d{6}\.mp4")
STALL = 180  # no new data for this long: restart ffmpeg
MIN_FREE = 15 * 1024**3


def utc_ts(folder: str, name: str) -> int | None:
    try:
        return int(datetime.strptime(folder + name[:6], "%Y%m%d%H%M%S").replace(tzinfo=UTC).timestamp())
    except ValueError:
        return None


def folder_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, UTC).strftime("%Y%m%d")


def prepare(base: Path) -> None:
    """Called once by the config flow."""
    base.mkdir(exist_ok=True)
    (base / MARKER).touch()


def day_folders(root: Path) -> list[str]:
    try:
        return sorted(e.name for e in os.scandir(root) if DAY.fullmatch(e.name) and e.is_dir(follow_symlinks=False))
    except FileNotFoundError:
        return []


def list_clips(root: Path, folder: str) -> list[tuple[int, int, str]]:
    """(start, seconds, id) of finished clips. A clip ends where its file was last written."""
    out = []
    try:
        entries = [e for e in os.scandir(root / folder) if CLIP.fullmatch(e.name)]
    except FileNotFoundError:
        return []
    for e in entries:
        start, st = utc_ts(folder, e.name), e.stat()
        if start is not None and st.st_size > 10_000:
            out.append((start, max(1, min(SEGMENT + 5, round(st.st_mtime - start))), f"{folder}-{e.name[:6]}"))
    return sorted(out)


def list_motion(root: Path, folder: str) -> list[tuple[int, int]]:
    out = []
    try:
        lines = (root / folder / "motion.txt").read_text("ascii", "replace").splitlines()
    except FileNotFoundError:
        return []
    for line in lines:
        part = line.split()
        if len(part) == 2 and part[0].isdigit() and part[1].isdigit():
            out.append((int(part[0]), int(part[1])))
    return out


def add_motion(base: Path, root: Path, start: int, seconds: int) -> None:
    if (base / MARKER).exists():
        folder = root / folder_of(start)
        folder.mkdir(parents=True, exist_ok=True)
        with open(folder / "motion.txt", "a", encoding="ascii") as f:
            f.write(f"{start} {seconds}\n")


def _drop_day_if_done(root: Path, folder: str) -> None:
    """Remove an old day folder that has no clips left. Unknown files are kept, and with them the folder."""
    path = root / folder
    left = [e.name for e in os.scandir(path)]
    if not left or left == ["motion.txt"]:
        (path / "motion.txt").unlink(missing_ok=True)
        path.rmdir()


def cleanup(base: Path, root: Path, days: int, now: float, free: Callable[[], int] | None = None) -> int:
    """Delete clips older than `days`; when the disk gets full, also the oldest hours of all cameras on it."""
    if not (base / MARKER).exists():
        return 0
    free = free or (lambda: shutil.disk_usage(base).free)
    removed, limit, today = 0, now - days * 86400, folder_of(now)
    for folder in day_folders(root):
        if folder > folder_of(limit):
            break
        for start, _, clip in _all_clips(root, folder):
            if start < limit:
                (root / folder / clip).unlink(missing_ok=True)
                removed += 1
        if folder < folder_of(limit):
            _drop_day_if_done(root, folder)
    skip: set[Path] = set()  # nothing left to delete there
    while free() < MIN_FREE:
        oldest = min(
            (
                (clips[0][0], cam, folder)
                for cam in base.iterdir()
                if cam.is_dir()
                for folder in day_folders(cam)
                if cam / folder not in skip and (clips := _all_clips(cam, folder)[:1])
            ),
            default=None,
        )
        if oldest is None or oldest[0] > now - 3600:
            break
        _, cam, folder = oldest
        clips = _all_clips(cam, folder)[:60]
        for _, _, clip in clips:
            (cam / folder / clip).unlink(missing_ok=True)
        removed += len(clips)
        if folder < today:
            _drop_day_if_done(cam, folder)
        if not clips:
            skip.add(cam / folder)
    return removed


def cleanup_all(base: Path, days: int, now: float) -> None:
    """Also covers cameras that got an SD card or are gone."""
    if (base / MARKER).exists():
        for root in base.iterdir():
            if root.is_dir():
                cleanup(base, root, days, now)


def _all_clips(root: Path, folder: str) -> list[tuple[int, int, str]]:
    return sorted((ts, 0, e.name) for e in os.scandir(root / folder) if CLIP.fullmatch(e.name) and (ts := utc_ts(folder, e.name)) is not None)


class Recorder:
    """Keeps one ffmpeg running."""

    def __init__(self, stream: str, base: Path, root: Path, run: Callable) -> None:
        self.stream, self.base, self.root = stream, base, root
        self._run = run  # runs blocking functions in a thread
        self.state = "starting"
        self.recording = False
        self._proc: asyncio.subprocess.Process | None = None

    def _check(self) -> tuple[bool, tuple]:
        """Disk present? Create the folders ffmpeg needs next, and return a mark that changes while data arrives."""
        if not (self.base / MARKER).exists():
            return False, ()
        now = time.time()
        for ts in (now, now + 1800):
            (self.root / folder_of(ts)).mkdir(parents=True, exist_ok=True)
        for folder in reversed(day_folders(self.root)):
            clips = _all_clips(self.root, folder)
            if clips:
                return True, (folder, clips[-1][2], (self.root / folder / clips[-1][2]).stat().st_size)
        return True, ()

    def _command(self) -> list[str]:
        return [
            "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-rtsp_transport", "tcp", "-timeout", "15000000",
            "-i", self.stream, "-map", "0:v:0", "-map", "0:a:0?", "-c", "copy",
            "-f", "segment", "-segment_time", str(SEGMENT), "-segment_atclocktime", "1", "-reset_timestamps", "1",
            "-segment_format", "mp4", "-strftime", "1", str(self.root / "%Y%m%d" / "%H%M%S.mp4"),
        ]  # fmt: skip

    async def run(self) -> None:
        wait = 5
        try:
            while True:
                try:
                    present, _ = await self._run(self._check)
                    if not present:
                        self._set("no_disk")
                    else:
                        began = time.monotonic()
                        await self._record()
                        wait = 5 if time.monotonic() - began > 120 else min(wait * 2, 60)
                except OSError as err:
                    self._set("no_disk", str(err))
                self.recording = False
                await asyncio.sleep(wait)
        finally:
            self.recording = False
            await self._stop()

    async def _record(self) -> None:
        self._proc = proc = await asyncio.create_subprocess_exec(
            *self._command(), env={**os.environ, "TZ": "UTC"}, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE
        )
        tail: list[str] = []

        async def read() -> None:
            async for line in proc.stderr:
                tail[:] = [*tail[-2:], re.sub(r"//[^/@\s]*@", "//", line.decode("utf-8", "replace").strip())]

        reader = asyncio.create_task(read())
        last, since = None, time.monotonic()
        try:
            while True:
                try:
                    await asyncio.wait_for(asyncio.shield(proc.wait()), 20)
                    self._set("stream_error", " | ".join(tail))
                    return
                except TimeoutError:
                    pass
                present, mark = await self._run(self._check)
                if not present:
                    self._set("no_disk")
                    return
                if mark != last:
                    if last is not None:
                        self._set("recording")
                        self.recording = True
                    last, since = mark, time.monotonic()
                elif time.monotonic() - since > STALL:
                    self._set("stream_error", "no new data")
                    return
        finally:
            await self._stop()
            reader.cancel()

    async def _stop(self) -> None:
        proc, self._proc = self._proc, None
        if proc and proc.returncode is None:
            for sig, seconds in ((signal.SIGINT, 8), (signal.SIGKILL, 5)):  # SIGINT lets ffmpeg finish the file
                try:
                    proc.send_signal(sig)
                    await asyncio.wait_for(proc.wait(), seconds)
                    return
                except ProcessLookupError:
                    return
                except TimeoutError:
                    continue

    def _set(self, state: str, detail: str = "") -> None:
        if state != self.state:
            (_LOGGER.info if state == "recording" else _LOGGER.warning)("%s: %s %s", self.root.name, state, detail)
            self.state = state
