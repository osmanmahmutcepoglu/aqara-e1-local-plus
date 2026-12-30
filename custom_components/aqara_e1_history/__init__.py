"""Play the recordings of Aqara E1 cameras: from the SD card, or recorded here to a network disk when there is no card."""
from __future__ import annotations

import asyncio
from datetime import UTC, timedelta
from http import HTTPStatus
from ipaddress import ip_address
import json
import logging
from pathlib import Path
import re
import time

import aiohttp
from aiohttp import web
import voluptuous as vol

from homeassistant.components import mqtt, websocket_api
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import KEY_HASS, HomeAssistantView, StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util, slugify

from .camera import Camera
from .client import CameraError
from .const import CARD_URL, CARD_VERSION, CONF_ADMIN_ONLY, CONF_DAYS, CONF_FOLDER, DOMAIN, TOPIC_ANNOUNCE, TOPIC_MOTION
from .disk import cleanup_all

_LOGGER = logging.getLogger(__name__)
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
CLIP_ID = re.compile(r"[cd]-\d{8}-\d{6}")


async def async_setup(hass: HomeAssistant, config) -> bool:
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(Path(__file__).parent / "www" / "card.js"), False)]
    )
    add_extra_js_url(hass, f"{CARD_URL}?v={CARD_VERSION}")
    hass.http.register_view(ClipView)
    websocket_api.async_register_command(hass, ws_cameras)
    websocket_api.async_register_command(hass, ws_day)
    return True


class Hub:
    """All cameras of one entry."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass, self.entry = hass, entry
        self.base = Path(entry.data[CONF_FOLDER]) / DOMAIN
        self.cameras: dict[str, Camera] = {}
        self._topics: dict[str, str] = {}  # MQTT suffix -> camera id
        self._lock = asyncio.Lock()

    async def announced(self, msg) -> None:
        suffix = msg.topic.split("/")[1]
        async with self._lock:
            if not msg.payload:
                if camera := self.cameras.pop(self._topics.pop(suffix, ""), None):
                    await camera.stop()
                return
            try:
                data = json.loads(msg.payload)
                cid, host, port = slugify(data["id"]), ip_address(data["ip"]), int(data["port"])
                if not cid or not host.is_private or host.is_loopback or not 0 < port < 65536:
                    raise ValueError
            except (ValueError, KeyError, TypeError):
                _LOGGER.warning("Ignored announcement on %s", msg.topic)
                return
            self._topics[suffix] = cid
            if cid not in self.cameras:
                self.cameras[cid] = Camera(cid, self.base, self.hass.async_add_executor_job, self._spawn)
            camera = self.cameras[cid]
            await camera.announce(str(data.get("name") or cid), str(host), port, async_get_clientsession(self.hass))
            await camera.poll()

    def _spawn(self, coro):
        return self.hass.async_create_background_task(coro, f"{DOMAIN} recorder")

    @callback
    def motion(self, msg) -> None:
        camera = self.cameras.get(self._topics.get(msg.topic.split("/")[1], ""))
        if camera and msg.payload == "ON" and not msg.retain:
            camera.motion()

    def display_name(self, camera: Camera) -> str:
        devices = dr.async_get(self.hass).devices.values()
        device = next((d for d in devices if ("mqtt", camera.id) in d.identifiers), None)
        return (device and (device.name_by_user or device.name)) or camera.name

    async def run(self) -> None:
        tick = 0
        while True:
            try:
                cameras = list(self.cameras.values())
                for camera in cameras:
                    await camera.flush_motion()
                if tick % 6 == 0:
                    async with self._lock:
                        await asyncio.gather(*(c.poll() for c in self.cameras.values()))
                if tick % 60 == 1:
                    await self.hass.async_add_executor_job(cleanup_all, self.base, self.entry.data[CONF_DAYS], time.time())
            except OSError as err:
                _LOGGER.debug("Disk: %s", err)
            except Exception:
                _LOGGER.exception("Unexpected error")
            tick += 1
            await asyncio.sleep(10)

    async def stop(self) -> None:
        async with self._lock:
            await asyncio.gather(*(c.stop() for c in self.cameras.values()))


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if not await mqtt.async_wait_for_mqtt_client(hass):
        raise ConfigEntryNotReady("MQTT is not available")
    entry.runtime_data = hub = Hub(hass, entry)
    entry.async_on_unload(await mqtt.async_subscribe(hass, TOPIC_ANNOUNCE, hub.announced))
    entry.async_on_unload(await mqtt.async_subscribe(hass, TOPIC_MOTION, hub.motion))
    entry.async_create_background_task(hass, hub.run(), f"{DOMAIN} hub")

    async def stop(_event) -> None:
        await hub.stop()

    entry.async_on_unload(hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, stop))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    await entry.runtime_data.stop()
    return True


@callback
def _hub(hass: HomeAssistant, user) -> Hub | None:
    """The hub, if it is loaded and this user may see it."""
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        if user is not None and (user.is_admin or not entry.data[CONF_ADMIN_ONLY]):
            return entry.runtime_data
    return None


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/cameras"})
@callback
def ws_cameras(hass, connection, msg) -> None:
    hub = _hub(hass, connection.user)
    cameras = [{"id": c.id, "name": hub.display_name(c), "source": c.mode} for c in hub.cameras.values()] if hub else []
    connection.send_result(msg["id"], sorted(cameras, key=lambda c: c["name"]))


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/day", vol.Required("camera"): str, vol.Required("date"): cv.date}
)
@websocket_api.async_response
async def ws_day(hass, connection, msg) -> None:
    """Clips and motion of one local day. Folder and file names are UTC."""
    hub = _hub(hass, connection.user)
    if hub is None or (camera := hub.cameras.get(msg["camera"])) is None:
        connection.send_error(msg["id"], "not_found", "Unknown camera")
        return
    begin = dt_util.start_of_local_day(msg["date"])
    end = dt_util.start_of_local_day(msg["date"] + timedelta(days=1))
    first, last = begin.timestamp(), end.timestamp()
    folders = sorted({begin.astimezone(UTC).strftime("%Y%m%d"), (end - timedelta(seconds=1)).astimezone(UTC).strftime("%Y%m%d")})
    try:
        data = await camera.day(folders)
    except CameraError as err:
        connection.send_error(msg["id"], err.code, err.code)
        return
    oldest = data["folders"][0] if data["folders"] else None
    connection.send_result(
        msg["id"],
        {
            "begin": first,
            "end": last,
            "clips": [{"id": i, "start": s, "duration": d} for s, d, i in data["clips"] if first <= s < last],
            "motion": sorted([s, d] for s, d in data["motion"] if s + d > first and s < last),
            "oldest": f"{oldest[:4]}-{oldest[4:6]}-{oldest[6:]}" if oldest else None,
            "card": data["card"],
            "recording": data.get("recording"),
        },
    )


class ClipView(HomeAssistantView):
    """Pass a clip through, with Range support. The browser uses a signed URL."""

    url = f"/api/{DOMAIN}/{{camera_id}}/{{clip}}"
    name = f"api:{DOMAIN}:clip"

    async def get(self, request: web.Request, camera_id: str, clip: str) -> web.StreamResponse:
        hass = request.app[KEY_HASS]
        hub = _hub(hass, request.get("hass_user"))
        if hub is None or (camera := hub.cameras.get(camera_id)) is None or not CLIP_ID.fullmatch(clip):
            return web.Response(status=HTTPStatus.NOT_FOUND)
        place, folder, name = clip.split("-")
        if place == "d":
            path = camera.root / folder / f"{name}.mp4"
            if not await hass.async_add_executor_job(path.is_file):
                return web.Response(status=HTTPStatus.NOT_FOUND)
            return web.FileResponse(path, headers={"Cache-Control": "private, no-store", "Content-Type": "video/mp4"})
        client = camera.client
        headers = {"Range": request.headers["Range"]} if "Range" in request.headers else {}
        timeout = aiohttp.ClientTimeout(total=None, connect=5, sock_read=20)
        try:
            async with client.session.get(f"{client.base}/file/{folder}/{name}.mp4", headers=headers, timeout=timeout) as up:
                if up.status not in (200, 206):
                    return web.Response(status=up.status if up.status in (404, 416, 503) else HTTPStatus.BAD_GATEWAY)
                out = web.StreamResponse(status=up.status, headers={"Cache-Control": "private, no-store"})
                for key in ("Content-Type", "Content-Length", "Content-Range", "Accept-Ranges"):
                    if key in up.headers:
                        out.headers[key] = up.headers[key]
                await out.prepare(request)
                try:
                    async for chunk in up.content.iter_chunked(65536):
                        await out.write(chunk)
                    await out.write_eof()
                except (ConnectionError, aiohttp.ClientError, asyncio.TimeoutError):
                    pass  # the viewer moved on or the camera went away
                return out
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError):
            return web.Response(status=HTTPStatus.BAD_GATEWAY)
