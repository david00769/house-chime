"""The media check asks Home Assistant where a file is, wherever the media folders are."""

from __future__ import annotations

from pathlib import Path

import pytest
from homeassistant.setup import async_setup_component

from custom_components.house_chime.media import async_media_exists

pytestmark = pytest.mark.asyncio


@pytest.mark.parametrize("folder", ["local", "music"])
async def test_a_file_in_a_configured_media_folder(hass, tmp_path: Path, folder: str) -> None:
    media = tmp_path / "elsewhere"
    media.mkdir()
    (media / "bell.mp3").write_bytes(b"x")
    hass.config.media_dirs = {folder: str(media)}
    assert await async_setup_component(hass, "media_source", {})
    prefix = f"media-source://media_source/{folder}/"

    assert await async_media_exists(hass, prefix + "bell.mp3") is True
    assert await async_media_exists(hass, prefix + "gone.mp3") is False


@pytest.mark.parametrize(("name", "exists"), [
    ("front%20door.mp3", True),
    ("%2e%2e/secret.mp3", False),
    ("..%2Fsecret.mp3", False),
    ("%2e%2e%2fsecret.mp3", False),
    ("%2Fetc%2Fhosts", False),
])
async def test_an_encoded_local_path_is_decoded_but_stays_in_its_folder(
    hass, tmp_path: Path, name: str, exists: bool
) -> None:
    media = tmp_path / "media"
    media.mkdir()
    (media / "front door.mp3").write_bytes(b"x")
    (tmp_path / "secret.mp3").write_bytes(b"x")
    hass.config.media_dirs = {"local": str(media)}
    assert await async_setup_component(hass, "media_source", {})

    found = await async_media_exists(hass, "media-source://media_source/local/" + name)

    assert found is exists
