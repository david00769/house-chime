"""Media-source validation helpers."""

from __future__ import annotations

from typing import Any
from urllib.parse import unquote

from .models import AnnouncementResolution

LOCAL_MEDIA_PREFIX = "media-source://media_source/local/"


def configured_media_paths(resolution: AnnouncementResolution) -> list[str]:
    """Return configured media-source paths used by a resolution."""

    paths = []
    if resolution.media_path:
        paths.append(resolution.media_path)
    if resolution.trigger_sound_path:
        paths.append(resolution.trigger_sound_path)
    return paths


async def async_available_media_for_resolution(
    hass: Any,
    resolution: AnnouncementResolution,
) -> set[str]:
    """Return the subset of configured media paths that currently exists."""

    available: set[str] = set()
    for media_path in configured_media_paths(resolution):
        if await async_media_exists(hass, media_path):
            available.add(media_path)
    return available


async def async_media_exists(hass: Any, media_path: str) -> bool:
    """Check whether a configured HA media path exists.

    Home Assistant says where the media folders are. Resolving a path does not look for the
    file, so a file on this machine is looked for too, off the event loop.
    """

    from homeassistant.components import media_source

    if media_path.startswith(LOCAL_MEDIA_PREFIX):
        # Decoded before Home Assistant looks at it, so its check that a path stays inside
        # the media folder sees the real name.
        media_path = unquote(media_path)

    try:
        media = await media_source.async_resolve_media(hass, media_path, None)
    except Exception:
        return False
    if media.path is None:
        return True
    return await hass.async_add_executor_job(media.path.is_file)
