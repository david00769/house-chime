# Playback compatibility

House Chime plays every announcement through Music Assistant's
`music_assistant.play_announcement` action. Before it does, it checks that:

- each speaker is an available Music Assistant player that can make
  announcements;
- the audio file's signed link can be fetched;
- any [playback routes](install.md#playback-routes) for those speakers are still
  valid.

If any check fails, the announcement is not sent, and the reason is shown on the
House Chime device and in **Settings > Repairs**. Choosing speakers, replacing a
speaker that was renamed, and routes are covered in the
[setup guide](install.md#playback).

## Tested

- **Juke Audio through Music Assistant.** Choose the AirPlay players that Music
  Assistant shows for the Juke's inputs. The Juke's own zone and input controls
  are useful for the rest of the audio system, but cannot take an announcement.
  If the Juke's rooms must be switched to an input before they play, set up
  playback routes.

## Not yet tested

These may work, since House Chime only needs Music Assistant's announcement
support, but none has had a real playback test, including putting each speaker's
volume back afterwards:

- Sonos, AirPlay and HomePod, Google Cast, Snapcast and DLNA speakers through
  Music Assistant.

Speakers used without Music Assistant (Home Assistant's own
`media_player.play_media`, or Sonos or Cast actions) are not supported.

A speaker system is listed as supported only once it has been tested for real,
including volume restore. Reports from other systems are welcome as issues.
