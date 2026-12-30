"""One camera: plays from the SD card when there is one, records to the disk when there is none. No Home Assistant imports."""
from __future__ import annotations

import asyncio
from collections.abc import Callable
import logging
from pathlib import Path
import shutil
import time

from .client import CLIP, MOTION, CameraError, RecserveClient
from .const import MOTION_GAP, MOTION_LENGTH, STREAM
from .disk import MARKER, Recorder, add_motion, day_folders, list_clips, list_motion, utc_ts

_LOGGER = logging.getLogger(__name__)
CARD, DISK = "card", "disk"


class Camera:
    def __init__(self, cid: str, base: Path, run: Callable, spawn: Callable) -> None:
        self.id, self.base, self.root = cid, base, base / cid
        self._run, self._spawn = run, spawn
        self.name, self.address = cid, None
        self.client: RecserveClient | None = None
        self.mode: str | None = None  # None until the camera answered for the first time
        self._next: str | None = None
        self._recorder: Recorder | None = None
        self._task: asyncio.Task | None = None
        self._motion: list[float] | None = None  # first and last report

    async def announce(self, name: str, host: str, port: int, session) -> None:
        self.name = name
        if self.address == (host, port):
            return
        self.address, self.client = (host, port), RecserveClient(session, host, port)
        if self._task:  # same camera with a new address
            await self._stop_recorder()
            self._start_recorder()

    async def poll(self) -> None:
        """Follow the SD card. An unreachable camera changes nothing; a change must be seen twice."""
        try:
            want = CARD if (await self.client.status())["card"] == "ok" else DISK
        except CameraError:
            return
        if want == self.mode:
            self._next = None
        elif self.mode is None or self._next == want:
            _LOGGER.info("%s: history from the %s", self.id, want)
            self.mode, self._next = want, None
            await self._stop_recorder()
            if want == DISK:
                self._start_recorder()
        else:
            self._next = want

    def _start_recorder(self) -> None:
        self._recorder = Recorder(STREAM.format(host=self.address[0]), self.base, self.root, self._run)
        self._task = self._spawn(self._recorder.run())

    async def _stop_recorder(self) -> None:
        task, self._task, self._recorder = self._task, None, None
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def stop(self) -> None:
        await self._stop_recorder()
        await self.flush_motion(True)

    def motion(self) -> None:
        if self.mode == DISK:
            now = time.time()
            self._motion = [self._motion[0] if self._motion else now, now]

    async def flush_motion(self, force: bool = False) -> None:
        if self._motion and (force or time.time() - self._motion[1] > MOTION_GAP):
            (first, last), self._motion = self._motion, None
            try:
                await self._run(add_motion, self.base, self.root, int(first), int(last - first) + MOTION_LENGTH)
            except OSError:
                pass  # the recorder reports a missing disk

    async def _card_day(self, folders: list[str]) -> dict:
        card = await self.client.require_card()
        have = await self.client.days()
        index = await self.client.events()
        length = {start: seconds for start, seconds, kind in index if kind == CLIP}
        clips = []
        for folder in folders:
            if folder in have:
                for name in await self.client.clips(folder):
                    if (ts := utc_ts(folder, name)) is not None:
                        clips.append((ts, length.get(ts, 60), f"c-{folder}-{name}"))
        return {
            "clips": clips,
            "motion": [(s, d) for s, d, kind in index if kind == MOTION],
            "folders": have,
            "card": {k: card.get(k) for k in ("total_mb", "free_mb")},
        }

    def _disk_day(self, folders: list[str], recording: bool) -> dict:
        if not (self.base / MARKER).exists():
            raise CameraError("no_disk")
        clips = [(s, d, f"d-{i}") for f in folders for s, d, i in list_clips(self.root, f)]
        if recording and clips and clips[-1][0] > time.time() - 180:
            clips.pop()  # still being written
        usage = shutil.disk_usage(self.base)
        return {
            "clips": clips,
            "motion": [m for f in folders for m in list_motion(self.root, f)],
            "folders": day_folders(self.root),
            "card": {"total_mb": usage.total >> 20, "free_mb": usage.free >> 20},
            "recording": recording,
        }

    async def day(self, folders: list[str]) -> dict:
        """Both places are shown together, so nothing disappears when a card is added or removed."""
        if self.mode is None:
            await self.poll()
        parts, error = {}, None
        for place in (CARD, DISK):
            if place == CARD and self.mode != CARD:
                continue
            try:
                if place == CARD:
                    parts[place] = await self._card_day(folders)
                else:
                    recording = bool(self._recorder and self._recorder.recording)
                    parts[place] = await self._run(self._disk_day, folders, recording)
            except (CameraError, OSError) as err:
                code = err if isinstance(err, CameraError) else CameraError("no_disk")
                if place == self.mode:
                    error = code
        disk = parts.get(DISK, {"clips": [], "motion": [], "folders": []})
        if self.mode is None and not disk["folders"]:
            raise CameraError("offline")
        if error and not disk["folders"]:
            raise error
        main = parts.get(self.mode or DISK) or disk
        clips = list(main["clips"])
        if main is not disk:
            covered = sorted((s, s + d) for s, d, _ in clips)
            clips += [c for c in disk["clips"] if not any(a < c[0] + c[1] and c[0] < b for a, b in covered)]
        motion = main["motion"] + (disk["motion"] if main is not disk else [])
        if self._motion:
            motion = [*motion, (int(self._motion[0]), int(self._motion[1] - self._motion[0]) + MOTION_LENGTH)]
        return {
            "clips": sorted(clips),
            "motion": motion,
            "folders": sorted({*main["folders"], *disk["folders"]}),
            "card": main.get("card", {}),
            "recording": main.get("recording"),
        }
