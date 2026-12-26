# Changelog

## 0.9.0

- **Controls for each speaker, for your dashboard.** The House Chime device has a volume for each
  selected speaker, as a share of the volume for all speakers, and a switch for each announcement
  on each speaker: for example a bedroom at 50%, with packages switched off there. The same
  choices are in **Configure**, where an announcement has a new field, **Not on these speakers**.
- **Speakers at different volumes start together.** Until now each volume level waited for the
  one before it to finish.
- **A speaker that returns under a new entity ID keeps its settings.** When it is selected and its
  name matches exactly one speaker that is gone, it takes over that speaker's volume, bedtime rule
  and announcement choices. Until now these were lost. Saving the bedtime form while a speaker is
  offline no longer drops its rule.
- Changing a dashboard control, including a person's playback switch, no longer reloads House
  Chime, so it does not forget what it just played.
- Going back to 0.8.1 loses the speakers an announcement skips: it would play on all of them.
- An announcement stopped by the door is now stopped as a whole. The warning
  `door_guard_partial_dispatch` is gone.
- The README shows how to send House Chime's Repairs to your phone.

## 0.8.1

- **A Repair when Google is not linked.** If an announcement's button or toggle is shared with
  Google Assistant through Home Assistant Link (formerly Cloud) but no Google account is linked, a Google
  Home routine cannot operate it. The source looks healthy, so until now the first sign was a
  missed announcement. The Repair says how to reconnect, and clears once the account is linked.

## 0.8.0

Includes everything in 0.6.3. (0.7.0 was never released; its changes are here.)

- **Play an announcement only when certain people are home.** Each announcement has a new
  choice, **Only when one of these people is home**. Leave it empty to play as before. With
  someone chosen, the announcement stays quiet when none of them is home, also when nobody
  is, and records the reason `required_person_not_home`.
- **Going back to 0.6.3 or earlier needs a Home Assistant backup.** Those versions cannot
  read the settings this version saves (configuration version 6).
- **Event sources.** Package and Doorbell each take a source in
  **Announcements**: an event entity (optionally limited to event types such as
  `ring`), a button or helper button, or a binary sensor or toggle helper. House
  Chime listens to it directly, as it does for Approach's presence sensor, so no
  separate automation is needed. Creation at startup and a return from
  `unavailable` never count as an event; a never-pressed button's first press does.
- **One route per event.** While an event has a source, `ingest_event` refuses it
  with `event_source_configured:<entity>`, so a leftover automation cannot make it
  play twice. Events without a source work as before.
- **Repairs before an event is missed.** A Repair names the event whose source has
  been deleted or is unavailable, and another lists selected speakers that have
  been offline for 10 minutes. Both clear by themselves when the entity returns.
  Until now House Chime only found these problems when an event arrived, or not at
  all when nothing could arrive.
- **Status that survives a restart.** New **Package last received** and **Doorbell
  last received** sensors show when each event last reached House Chime. They, and
  the last played, failed and resolved events and the last failure reason, keep
  their values across a Home Assistant restart instead of showing `unknown`.
- **Review / Dry Run** shows each event's source, its state and any problem. Diagnostics
  show only the kind of source and whether it has a problem, never its name.
- Fix: an event, person or voice whose media was unset could not be saved in the
  options form (Home Assistant's media selector rejected the empty default), and a
  media field, like a source, could not be cleared. Fields are now pre-filled, not
  defaulted.
- Configuration version 6 adds an empty source to each event; existing setups are
  unchanged until a source is chosen.
- Document the Google Home package route (a helper button exposed to Google, run
  by a Script Editor voice command) and what it cannot detect, and scope the
  earlier advice against voice-command bridges to person events.

## 0.6.3

- **Two events close together no longer both play.** A doorbell that fired twice for one press
  played twice, and could leave speakers at the announcement volume. Announcements now play
  one at a time.
- A Music Assistant call that does not answer is recorded as failed after two minutes, and the
  volume is put back after a failed or unanswered call too. A source switch or a sound-file
  check that does not answer no longer holds up later announcements.
- Reloading the integration during an announcement no longer lets a second one start over it.
- An approach announcement that had to wait is dropped if the person has left.
- Diagnostics now export counts and reason codes only.
- Bedtime hours and the duplicate window now use Home Assistant's clock, not the
  process's.
- The check that a sound file exists follows Home Assistant's media folders, so a file in a
  folder other than `/media` or `<config>/media` is no longer reported missing. A path with
  encoded characters such as `%20` is still decoded.
- HACS now asks for Home Assistant 2026.2 or later, the oldest version the tests run on.
- Internal: the code paths that could only run without Home Assistant are gone.

## 0.6.2

The integration's code is unchanged from 0.6.1.

- Add the blueprint "Keep House Chime's speakers available": an alert when the
  speaker system behind House Chime is offline (also when it already is at
  startup), a reload of its integration when it is back but unreachable, and
  optional re-matching of House Chime's speakers by unique name. Tested as a real
  automation in Home Assistant's test harness.
- Rewrite the README as a front page, and make `docs/install.md` the one
  detailed setup guide, with a section on volume during an announcement. Remove
  two internal release checklists.
- CI passes again: the coverage floor is the measured 69% since the test audit
  of 2026-09-24, blueprint YAML is accepted, and each Home Assistant test is
  limited to two minutes.
- Licence contact is now an issue in this repository, not an email address.
- Document the dated Approach safe hold: automatic Approach remains disabled
  until Google / Nest or another supported source provides a dedicated,
  continuous person-present / person-left state, rather than a one-shot person
  detection event.
- Document that a Google Home Script Editor `assistant.command.OkGoogle` action
  on a speaker or display is an audible voice-command route, not a Home
  Assistant event bridge; leave an unrecognised person-event routine disabled.

## 0.6.1

- Clear the configured person-presence sensor whenever an operator disables
  Approach, making the safe hold explicit in both route state and configuration.

## 0.6.0

- Make automatic Approach direct-sensor-only: `house_chime.ingest_event` now
  rejects `front_door_approach` with `approach_direct_sensor_only`.
- Keep Package and Doorbell as the only automatic source-event ingress, so a
  one-shot person-detection event cannot be mistaken for continuous loitering.
- Clarify service, Repairs, options-flow, installation, release, and routing
  guidance for continuous person presence, safe-hold deployments, and legacy
  Approach automation migration.

## 0.5.0

- Add configurable delayed automatic Approach announcements, defaulting to 30
  seconds of continuous person-presence detection.
- Cancel a pending Approach when the person leaves, the front door opens, or a
  Doorbell event arrives, without queueing, replaying, or consuming duplicate
  history.
- Make the existing 180-second encounter quiet time explicit and editable on
  the same native Home Assistant options screen; both door-open and Doorbell
  events start it so the person sensor cannot immediately re-arm.
- Add `house_chime.ingest_event` as the policy-aware service for source
  automations and present `house_chime.play` as the explicit Play now bypass.
- Use targeted entity listeners, config-entry runtime data, native diagnostic
  device metadata, friendly reason labels, and actionable sensor/setup Repairs.
- Add Ruff, coverage, HACS, hassfest, and real Home Assistant lifecycle gates.
- Add Approach waiting, wait deadline, sensor health, and last-cancellation
  diagnostics.
- Migrate stored announcement configuration from schema v4 to v5 while
  preserving the existing door sensor and cooldown.

## 0.4.0

- Add door-aware suppression for Approach announcements while a configured
  binary sensor is open and during a configurable post-open cooldown.
- Migrate stored announcement configuration from schema v3 to v4 without
  changing existing people, event, media, speaker, quiet-hours, or volume data.
- Drop suppressed Approach attempts without queueing, replaying, or consuming
  duplicate-suppression history.
- Recheck the door guard before each Music Assistant volume group and report
  partial dispatch when a later group is cancelled.
- Add Approach suppression active and suppression-until diagnostic entities.
- Consolidate the options flow into Household, Announcements, Playback, and
  Rules & diagnostics.
- Move event enablement, voice, pre-sound, and duplicate-window controls into
  each event form.
- Include the previously unreleased shared and per-speaker volume controls.
