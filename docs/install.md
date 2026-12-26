# Setup guide

This guide goes through House Chime's settings in the order you meet them. The
[README](../README.md) has the short version: what House Chime does, how to
install it, and how to connect a doorbell.

## Install

1. In HACS, open **Custom repositories** and add
   `https://github.com/david00769/house-chime` with the type **Integration**.
2. Install **House Chime** and restart Home Assistant.
3. Go to **Settings > Devices & services > Add integration > House Chime**.

After a restart, House Chime loads by itself. If it shows as not loaded, use
**Settings > Devices & services > House Chime > Reload**, then look at the Home
Assistant log and at **Settings > Repairs**. A reload should only ever be a
one-off recovery.

All settings are under **Settings > Devices & services > House Chime >
Configure**, in four sections: Household, Announcements, Playback, and Rules &
diagnostics.

## Household

Choose the Home Assistant people who live in the house, their priority, and the
fallback used when nobody is home.

Each person gets a playback switch on the House Chime device. Shared speakers
cannot make an announcement silent for one person in the room, so the switch
means "do not play because of this person". In practice:

- If several people are home and any of them has playback on, House Chime plays
  once, with the voice and pre-sound of the highest-priority person who has it
  on. A person with playback off does not silence the others.
- If everyone at home has playback off, House Chime stays quiet on purpose and
  records the reason `all_present_people_muted`, not a failure.
- If nobody is home, it uses the fallback you set, and can still play.
- To limit one announcement to certain people, open it under **Announcements** and
  choose them in **Only when one of these people is home**. It then plays only while
  at least one of them is home, whoever else is there, and stays quiet when nobody
  is. The reason recorded is `required_person_not_home`. The playback switches above
  still apply.

- To leave speakers out of one announcement, see
  [Different speakers for one announcement](#different-speakers-for-one-announcement).

**People home**, **Enabled listeners home** and **Muted listeners home** update
whenever one of these people, or a device tracker you added for them under
**Playback preferences**, changes state. To make them agree with the rest of your
house, choose the same people and trusted trackers that your other presence rules
use. House Chime reads presence only from those entities, never from a
dashboard.

## Announcements

For each of Approach, Package and Doorbell, set whether it is on, its recording
(the voice media), the optional sound before it, and its duplicate window: the
time in which a repeat of the same event is ignored. Package and Doorbell also
have a **source**, the entity House Chime listens to; see
[Connecting events](#connecting-events).

House Chime plays audio files that are already in Home Assistant's media
library; it does not record or generate audio. To add one:

1. Open **Media** in Home Assistant.
2. Upload an MP3 to **Local Media**, for example as
   `announcements/front-door.mp3`.
3. In **Configure > Announcements > Voice media**, choose it with the media
   picker.

If the media picker is not available in your version of Home Assistant, type the
path into the same form instead:

```text
media-source://media_source/local/announcements/front-door.mp3
```

When it plays, House Chime turns the file's path into a short-lived signed link
and checks that the link works before handing it to Music Assistant. You do not
need to make the media folder public. If the link cannot be signed or fetched,
the announcement fails with a clear reason and a Repair, instead of being
reported as played.

## Playback

Choose the speakers, the daytime volume, any per-speaker volumes, and the bedtime
hours in which announcements are quieter or skip chosen speakers. The form shows
the volume each speaker will actually get.

### Choosing speakers

The speakers must be Music Assistant players that can make announcements. The
speaker picker hides players that are unavailable and entities that cannot take
an announcement. With Juke Audio, choose the AirPlay players that Music Assistant
shows for the Juke's inputs, not the Juke's own zone or input controls.

If two speakers have the same name, the entity ID shown next to each tells them
apart.

Saved speakers are stored as entity IDs, and those can change: Music Assistant
or Home Assistant may create a speaker again under a new ID after an update, a
restore or rediscovery. When a saved speaker goes missing, House Chime raises a
Repair, and the Speakers form lists the missing ones with likely current matches.
These are only suggestions: House Chime changes nothing until you choose the
speaker and save. The blueprint described in the README can re-match speakers
automatically where a name is unique.

To replace the speaker list from a script instead of the form, call
`house_chime.set_speakers` with the entity IDs. It saves the list only if every
speaker in it is a current Music Assistant speaker that can make announcements;
otherwise the saved list is left as it was.

**Selected target zones** shows the saved speaker list. It is not the list an
announcement used: quiet hours, unavailable speakers and the checks can narrow
that. The last-resolution details on the House Chime device show what a
particular announcement did.

### Different speakers for one announcement

The House Chime device has two kinds of control for each selected speaker. Add them to any
dashboard, for example in an Entities card:

- **Volume**, named after the speaker, such as **Bedroom volume**: this speaker's share of the volume for all speakers. At 50%, a daytime
  volume of 80% becomes 40% there. Bedtime volume is reduced in the same way.
- **Announcement switches**, such as **Package on Bedroom**, one for each announcement that is
  enabled: switch it off to leave this speaker out of that announcement.

The same settings are under **Configure**, in **Playback** and in each announcement's **Not on
these speakers**. A new speaker plays every announcement until you switch one off.

- An announcement never moves to a speaker you switched off. If the others cannot play, it fails
  with `no_target_zones` and a Repair. If it is switched off on every speaker it stays quiet, with
  the reason `skips_every_speaker`.
- A speaker here is a Music Assistant player. If one player feeds several rooms, as an amplifier
  input can, those rooms are in or out together. Select the rooms' own players, where there are
  any, to treat them separately.
- Speakers start together, but separate players are not kept in step with each other as a
  Music Assistant group is.
- When a speaker returns under a new entity ID and you, or the blueprint, select it, it takes over
  the volume, bedtime rule and announcement choices of the speaker that is gone, provided the name
  matches exactly one. Its dashboard controls keep their entity IDs, unless you renamed them. If
  the name changed too, check its switches: it starts with every announcement on.

Music Assistant has its own announcement limits for each player (**Announcement volume**, with a
minimum and a maximum) and applies them after House Chime. With a maximum of 75%, a volume of 80%
plays at 75%, and a speaker at half of 80% plays at 40%.

### Volume during an announcement

House Chime asks Music Assistant to play the announcement at the volume you set,
and afterwards puts each speaker's own volume back, so music that was playing
carries on at the level it had. Music Assistant applies its own announcement
settings to the request, including an upper limit; in testing, announcements
asked for at 80% played at 75%, whatever the speaker's own volume. Those settings
are in Music Assistant, under each player.

Announcements play one at a time: an event that arrives while one is playing waits for it, and
a repeat of the same event is then dropped as a duplicate. If Music Assistant does not answer
within two minutes the announcement is recorded as failed and the volumes are put back; events
that were waiting behind it then play late. Looking for the sound file and switching a source
have the same two-minute limit. An approach announcement that had to wait is dropped if the
person has left by the time its turn comes.

### Playback routes

Some whole-house amplifiers take audio on a few inputs and let each room choose
which input it plays. Music Assistant plays to an input, so a room that is set to
a different input stays silent. Playback routes fix that: each route names a
speaker House Chime plays to, the input name, and the rooms (output zones) that
must be switched to that input first.

Set them with `house_chime.set_playback_routes`, for example:

```yaml
playback_routes:
  - target_player_entity_id: media_player.whole_house
    source: Whole House
    zone_entity_ids:
      - media_player.great_room_zone
      - media_player.living_room_zone
```

House Chime checks routes when they are saved: the speaker, the rooms and the
input must all exist and be available, and the rooms must be able to change
input. Each announcement applies only the routes for the speakers it plays on.
If a saved route has gone stale, the announcement fails before anything is sent
to Music Assistant, rather than playing to a room that cannot hear it.

## Rules & diagnostics

### Approach timing

Approach is for someone who has stayed at the door. It needs a presence
`binary_sensor` that is `on` for as long as a person is at the front door; see
[Front-door event routing](front-door-event-routing.md) before choosing one.

Under **Approach timing & suppression**, choose that sensor and set **Wait before
announcing**, from 0 to 300 seconds (30 by default). The wait starts when the
sensor turns on, and Approach plays only if the sensor stays on for the whole
wait. Further `on` updates do not restart it.

A waiting Approach is cancelled if the sensor turns off, becomes `unknown` or
`unavailable`, the front door opens, or a Doorbell event arrives. A cancelled
Approach is dropped: it is not queued or played later, and it does not use up
the duplicate window. A wait in progress is also dropped when House Chime
reloads or Home Assistant restarts, and a sensor that is already on at startup
does not set off an announcement.

House Chime watches this sensor itself. Do not also have an automation on the
same sensor call `house_chime.ingest_event` or `house_chime.play`: that would be
a second path for the same visitor, and `play` would skip the wait.
`house_chime.ingest_event` refuses Approach for this reason. A deliberate
`house_chime.play` of Approach still plays straight away, for testing.

### Quiet time after the door or the doorbell

On the same screen, choose the front door's `binary_sensor` and set **After-door
or Doorbell quiet time**, from 0 to 3600 seconds (180 by default). Approach does
not play while the door is open, nor for that long after it opens or the doorbell
is pressed. Doorbell and Package announcements are not affected. Leaving either
sensor unset turns off only the rule that uses it.

Each time the door opens, or the doorbell is pressed, the quiet time starts
again. With 0 seconds, Approach is held back only while the door is open. After a
restart, an open door starts a new quiet time and a closed door starts none. If
the door sensor is missing, `unknown` or `unavailable`, Approach is allowed and a
configuration warning is shown; a quiet time already running stays in force.

House Chime checks these rules once more just before it plays. An announcement
stopped there counts as held back on purpose.

The House Chime device shows **Approach waiting**, **Approach wait until**,
**Approach suppression active** and **Approach suppression until**, for
dashboards and troubleshooting.

### Review / Dry Run

**Review / Dry Run** shows, for each event, whether it is ready, its source and
the source's state, the door's current state, and any wait or quiet time with its
end, without playing anything.

## Testing without sound, and with it

Before playing anything, use:

- `house_chime.discover`, to list the people and speakers House Chime can use;
- `house_chime.resolve`, or **Review / Dry Run**, to see what an event would do.

For an audible test, call `house_chime.play`. A test button may pass
`skip_duplicate_suppression: true` so that repeated tests are not caught by the
duplicate window; it never skips the Approach door rules. Real automations should
use `house_chime.ingest_event` and leave that option off. Please do not test
during quiet hours unless you mean to.

A dashboard button that calls a service does not show the result, so if a test
seems to do nothing, look at these entities on the House Chime device:

- **Activity**: updates whenever House Chime handles an event. If it updates but
  the status entities do not, reload the integration and update House Chime.
- **Last failure reason**, **Last failed event** and **Last resolution valid**.
- **Package last received** and **Doorbell last received**: when each event last
  reached House Chime, from its source or `ingest_event`. These, and the last
  played, failed and resolved events, keep their values across a restart.

Then look at **Settings > Repairs**. The
[example dashboard](examples/lovelace-dashboard.yaml) gathers these in one place,
with dry-run and test buttons. Keep settings links off a household dashboard;
settings belong under Devices & services.

## Connecting events

Choose each event's source under **Configure > Announcements > Package** (or
**Doorbell**). House Chime listens to it directly and plays the event when:

| Source | Counts as the event when |
| --- | --- |
| Event entity (`event.*`) | It records a new event, of one of the chosen event types if you chose any (for a doorbell, usually `ring`). |
| Button or helper button (`button.*`, `input_button.*`) | It is pressed. Its first press ever counts too. |
| Binary sensor or toggle helper (`binary_sensor.*`, `input_boolean.*`) | It turns from off to on. |

It never counts an entity being created at startup, or coming back from
`unavailable` with the time of an old press. Duplicates, quiet hours and presence
apply exactly as for `ingest_event`. If the source is deleted or becomes
unavailable, House Chime raises a Repair naming the event (a button or event
entity that has never fired is `unknown`, which is fine). **Review / Dry Run**
shows each event's source and its state.

If you would rather use your own automation, leave the source empty, use your
doorbell or camera integration as the trigger, add House Chime's conditions if you
want them, and call `house_chime.ingest_event`:

```yaml
triggers:
  - trigger: event
    event_type: your_package_detected   # your camera integration's own trigger
conditions:
  - condition: house_chime.ready
  - condition: house_chime.event_enabled
    options:
      event_id: front_door_package
actions:
  - action: house_chime.ingest_event
    data:
      event_id: front_door_package
```

Use `front_door_doorbell` for the doorbell. A Doorbell event also cancels a
waiting Approach and starts the quiet time. For Approach there is no
automation; choose its sensor as described above.

Each event has one route. While an event has a source, `ingest_event` refuses it
with `event_source_configured`, so a leftover automation cannot make it play twice.
When you move an event to a source, turn its old automation off.

### Speakers that go offline

If a selected speaker has been unavailable for 10 minutes, House Chime raises a
Repair listing it, and clears it when the speaker is back. A speaker that drops
out for a moment does not raise one. The blueprint in the README, "Keeping
speakers available", can also alert you and try to recover.
