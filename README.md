# House Chime

House Chime is a Home Assistant integration that plays spoken announcements around
the house when something happens at the front door: the doorbell is pressed, a
package is delivered, or someone has been waiting at the door. You choose the
recording for each event, the speakers, the volume and the quiet hours. Each time,
House Chime decides whether to play, where, how loud and with whose voice, and
records why.

It plays through Music Assistant. The audio files are your own, uploaded to Home
Assistant's media library.

**Status: beta.** It is used every day in one house with Juke Audio speakers
through Music Assistant. Other speakers that Music Assistant can make
announcements on may work, but have not been tested (see
[Playback compatibility](docs/playback-compatibility.md)).

## What it does

- **Three events: Doorbell, Package and Approach.** Each has its own recording,
  an optional sound before it, and a duplicate window so that one visitor does
  not set off several announcements.
- **People and presence.** You tell House Chime who lives in the house, and each
  person gets a playback switch. When several people are home, it plays once if
  any of them has playback on, using the voice set for the highest-priority one.
  If everyone at home has playback off, it stays quiet on purpose and says so.
- **Volume and quiet hours.** A daytime volume, per-speaker volumes, and bedtime
  hours in which announcements are quieter or skip chosen speakers.
- **Choices per announcement.** Each one can leave out certain speakers, for example no
  packages in a bedroom, and can wait for certain people to be home.
- **Dashboard controls.** Every speaker has its own volume and a switch for each
  announcement, ready to put on a dashboard.
- **Approach, with care.** Approach announces someone who has *stayed* at the
  door, using a presence sensor that is on for as long as they are there. It
  waits a set time first, and cancels if they leave, the door opens or the
  doorbell is pressed. Leave it off until you have a suitable sensor (see
  [Front-door event routing](docs/front-door-event-routing.md)).
- **It tells you when it cannot play.** Before handing an announcement to Music
  Assistant it checks the speakers and the audio file. If something is wrong, it
  records the reason in diagnostic entities and raises a Home Assistant Repair,
  instead of reporting a success.
- **It tells you before an event is missed.** It raises a Repair when an
  event's source disappears or becomes unavailable, when a button or toggle shared with
  Google through Home Assistant Link (formerly Cloud) has no linked Google account to press it,
  and when a selected speaker has been offline for 10 minutes, without waiting for the next visitor.

## Requirements

- Home Assistant, with [HACS](https://hacs.xyz) to install House Chime. It needs
  2026.2 or later and is in daily use on 2026.12.
- [Music Assistant](https://www.music-assistant.io) and its Home Assistant
  integration, with the speakers you want to use.
- Audio files for the announcements, in Home Assistant's media library.

## Install

1. In HACS, open **Custom repositories** and add
   `https://github.com/david00769/house-chime` with the type **Integration**.
2. Install **House Chime**, then restart Home Assistant.
3. Go to **Settings > Devices & services > Add integration > House Chime**.

## Set up

Open **Settings > Devices & services > House Chime > Configure**. It has four
sections:

- **Household:** the people in the house, their presence, priority and fallback,
  and each person's playback preferences.
- **Announcements:** for Approach, Package and Doorbell, whether each is on, its
  recording, the sound before it, its duplicate window, and which people must be
  home and which speakers it leaves out. Package and Doorbell also take the **source**
  House Chime listens to.
- **Playback:** the speakers, the daytime volume, per-speaker volumes, and
  bedtime behaviour.
- **Rules & diagnostics:** Approach timing, the quiet time after the door opens
  or the doorbell is pressed, and a **Review / Dry Run** that shows what each
  event would do, without playing anything.

Upload the recordings first: open **Media**, upload them to **Local Media** (for
example into an `announcements` folder), then choose them under
**Announcements > Voice media**. House Chime gives Music Assistant a short-lived
signed link to each file, so the media folder does not need to be public.

The [setup guide](docs/install.md) covers each section in detail.

## Connect your doorbell and package events

House Chime does not detect anything itself. Your doorbell or camera
integration does. Choose that entity as the event's **source** in
**Configure > Announcements > Package** (or **Doorbell**), and House Chime
listens to it directly:

- an **event entity**, such as a doorbell's ring event (you can limit it to
  event types such as `ring`);
- a **button** or **helper button**, pressed when the event happens;
- a **binary sensor** or **toggle helper** that turns on when it happens.

Because House Chime owns the source, it can tell you when the source breaks: if
the entity is deleted or becomes unavailable, it raises a Home Assistant Repair
naming the event, instead of staying silent until the next delivery. The
**Package last received** and **Doorbell last received** sensors show when each
last arrived, and keep their value across restarts.

If you would rather pass the event on from your own automation, leave the source
empty and call `house_chime.ingest_event`:

```yaml
triggers:
  - trigger: event
    event_type: your_doorbell_pressed   # your doorbell integration's own trigger
conditions:
  - condition: house_chime.ready
actions:
  - action: house_chime.ingest_event
    data:
      event_id: front_door_doorbell
```

Use `front_door_package` for a package delivery. A Doorbell event also cancels
any Approach that is waiting, and starts the quiet time after a visitor. Each
event has one route: while it has a source, `ingest_event` refuses it with
`event_source_configured`, so the two cannot both play.

Approach works differently: you choose its presence sensor in **Rules &
diagnostics**, and House Chime watches that sensor itself. Do not also call House
Chime from an automation on the same sensor; `ingest_event` refuses Approach for
that reason. [Front-door event routing](docs/front-door-event-routing.md)
explains which sensors are suitable, and why a one-off "person detected" event
is not.

## Actions

| Action | What it is for |
| --- | --- |
| `house_chime.ingest_event` | Pass on a Doorbell or Package event from your own automation, for an event without a source. It follows every rule: duplicates, quiet hours and presence. |
| `house_chime.resolve` | A dry run: what an event would do now, without playing. |
| `house_chime.play` | Play an event now, as a deliberate test. A test button may pass `skip_duplicate_suppression: true`; real automations should not. |
| `house_chime.discover` | List the people and speakers House Chime can use. |
| `house_chime.set_speakers` | Replace the saved speaker list, for example from a script. Only available Music Assistant speakers are accepted. |
| `house_chime.set_person_playback` | Turn one person's playback on or off while they are home. |
| `house_chime.set_playback_routes` | For amplifiers whose rooms must be switched to the right input before they play; see the [setup guide](docs/install.md#playback-routes). |

House Chime also provides automation conditions (ready, event enabled, event can
resolve, quiet mode), an **Activity** event entity, and a `house_chime_event`
event for automations that follow an announcement.

## Keeping speakers available

If the amplifier or streamer behind House Chime's speakers drops off the
network, announcements fail without a sound, and nobody notices until the
doorbell rings. The blueprint
[`keep_speakers_available.yaml`](blueprints/automation/david00769/keep_speakers_available.yaml)
covers that:

- **Alert.** When the speaker system has been off the network, or unreachable by
  Home Assistant, for a set time (10 minutes by default), it creates a persistent
  notification and, optionally, sends a message through a notify action such as
  `notify.mobile_app_your_phone`. It also alerts if the system is already down
  when Home Assistant starts. When the system is back, the notification clears.
- **Recovery.** While the system is on the network, every 15 minutes and two
  minutes after it rejoins, the blueprint reloads the system's integration if
  Home Assistant still cannot reach it. Some integrations stay in "setup error"
  after an outage until they are reloaded.
- **Re-matching speakers (optional, off by default).** Music Assistant sometimes
  brings a speaker back under a new entity ID, which leaves House Chime pointing
  at a dead one. With this on, each unavailable House Chime speaker is replaced by
  the available Music Assistant speaker with exactly the same name. That happens
  only if one speaker has that name, and only if every unavailable speaker can be
  matched; otherwise nothing changes.

It needs two entities: one that is `home` or `on` while the speaker system is on
the network (a UniFi or router device tracker, or a ping sensor), and any entity
of the system's own integration, such as one of its zones. To install it, import
the blueprint from its GitHub URL in **Settings > Automations & scenes >
Blueprints**, then create an automation from it.

## Getting Repairs on your phone

House Chime reports problems as Home Assistant Repairs, which are easy to miss. This
automation also sends each new one to your phone, and takes the notification back when
the problem clears:

```yaml
alias: House Chime repairs
mode: queued
triggers:
  - trigger: event
    event_type: repairs_issue_registry_updated
    event_data:
      domain: house_chime
conditions:
  - condition: template
    value_template: "{{ trigger.event.data.action in ['create', 'remove'] }}"
actions:
  - action: notify.mobile_app_your_phone
    data:
      title: House Chime needs attention
      message: >-
        {{ 'clear_notification' if trigger.event.data.action == 'remove'
           else 'Open Settings > Repairs in Home Assistant to see what is wrong.' }}
      data:
        tag: "house-chime-{{ trigger.event.data.issue_id }}"
        url: /config/repairs
```

Each problem is normally sent once. A speaker that is still offline after a restart, or after
you save House Chime's settings, can be sent again 10 minutes later.

The Google Repair can come late: Home Assistant may not notice a lost link until it next
syncs with Google, at a restart or when the shared entities change.

## When an announcement does not play

1. Look at the **Last failure reason** entity on the House Chime device, and at
   **Settings > Repairs**. An unreachable audio file, a missing or unsuitable
   speaker, a speaker offline for 10 minutes, an event source that is gone or
   unavailable, a Google account that is not linked, and a missing Music Assistant are
   all reported there. If nothing
   played and there is no Repair, check **Package last received** or **Doorbell
   last received**: if it did not change, the event never reached House Chime.
2. If a speaker is missing, choose it again in **Configure > Playback >
   Speakers**. Music Assistant and Home Assistant can rename speakers after an
   update, a restore or rediscovery. The form suggests likely matches by name,
   but House Chime does not swap speakers by itself, because names are not
   always unique. The blueprint above can, where a name is unique.
3. Run **Review / Dry Run**, or `house_chime.resolve`, to see what the event
   would do now. A clean run clears that event's old Repairs.

**Selected target zones** shows the saved speaker list. The speakers an
announcement actually used, after quiet hours and the checks, are in the
last-resolution details on the same device.

After an announcement, House Chime puts each speaker's own volume back, so
music that was playing carries on at the level it had.

## More

- [Setup guide](docs/install.md): every setting, the dry run, playback routes,
  and Approach timing.
- [Front-door event routing](docs/front-door-event-routing.md): which source
  events to connect, and what Approach needs.
- [Playback compatibility](docs/playback-compatibility.md): what has been
  tested.
- [Example dashboard](docs/examples/lovelace-dashboard.yaml): readiness, people,
  dry runs and test buttons. The settings themselves stay under Devices &
  services.
- [Changelog](CHANGELOG.md).

## Development

```bash
uv sync --extra dev
uv run ruff check custom_components tests ha_tests scripts
uv run python scripts/check_hacs_structure.py
uv run pytest tests
```

The tests in `ha_tests` run against a real Home Assistant; the
[release runbook](docs/releasing.md) has the command. Issues and pull requests
are welcome. Please keep examples free of real names, addresses and entity IDs
from your own house.

## License

MIT up to commit `9f8020b`; david00769's later work is under the
[PolyForm Noncommercial License 1.0.0](LICENSES/PolyForm-Noncommercial-1.0.0.md),
free for personal, hobby, research, educational, charitable and government use.
Commercial use needs a license from [david00769](https://github.com/david00769);
ask by opening an issue in this repository. See [LICENSE](LICENSE).
