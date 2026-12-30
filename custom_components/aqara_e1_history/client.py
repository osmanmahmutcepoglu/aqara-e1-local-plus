"""Client for recserve, the read-only recording server on the camera."""
from __future__ import annotations

import asyncio
import struct
import time

import aiohttp

MOTION = 1
CLIP = 0
TIMEOUT = aiohttp.ClientTimeout(total=12, connect=5)


class CameraError(Exception):
    """The camera did not answer as expected. `code` is shown by the card."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def parse_events(data: bytes) -> list[tuple[int, int, int]]:
    """data.db: 8-byte records (u32 start, u8 seconds, u8 0, u8 0, u8 type). Headers and garbage are skipped."""
    out = set()
    for start, seconds, z1, z2, kind in struct.iter_unpack("<IBBBB", data[: len(data) // 8 * 8]):
        if start > 1_600_000_000 and seconds and not z1 and not z2 and kind in (CLIP, MOTION):
            out.add((start, seconds, kind))
    return sorted(out)


class RecserveClient:
    """Small caching client. At most two requests run at the same time per camera."""

    def __init__(self, session: aiohttp.ClientSession, host: str, port: int) -> None:
        self.session = session
        self.base = f"http://{host}:{port}"
        self._cache: dict[str, tuple[float, bytes]] = {}
        self._lock = asyncio.Semaphore(2)

    async def get(self, path: str, ttl: float = 10) -> bytes:
        async with self._lock:
            hit = self._cache.get(path)
            if hit and time.monotonic() - hit[0] < ttl:
                return hit[1]
            try:
                async with self.session.get(self.base + path, timeout=TIMEOUT) as r:
                    if r.status == 404:
                        data = b""
                    elif r.status == 200:
                        data = await r.read()
                    else:
                        raise CameraError("busy" if r.status == 503 else "error")
            except (aiohttp.ClientError, TimeoutError, OSError) as err:
                raise CameraError("offline") from err
            if len(self._cache) > 40:
                self._cache.clear()
            self._cache[path] = (time.monotonic(), data)
            return data

    async def status(self) -> dict[str, str]:
        """{'card': 'ok'|'none'|'error', 'total_mb': ..., 'free_mb': ...}"""
        text = (await self.get("/status", 5)).decode("ascii", "replace")
        out = dict(line.split("=", 1) for line in text.splitlines() if "=" in line)
        if "card" not in out:
            raise CameraError("error")
        return out

    async def require_card(self) -> dict[str, str]:
        status = await self.status()
        if status["card"] != "ok":
            raise CameraError("no_card" if status["card"] == "none" else "card_error")
        return status

    async def days(self) -> list[str]:
        return (await self.get("/days", 30)).decode("ascii", "replace").split()

    async def clips(self, day: str) -> list[str]:
        return (await self.get(f"/clips/{day}")).decode("ascii", "replace").split()

    async def events(self) -> list[tuple[int, int, int]]:
        return parse_events(await self.get("/events"))
