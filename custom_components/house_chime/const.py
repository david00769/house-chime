"""Constants for House Chime."""

DOMAIN = "house_chime"

CONF_ACTIVE_CONFIG = "active_config"
CONF_ENTITY_IDS = "entity_ids"
CONF_EVENT_ID = "event_id"
CONF_PLAYBACK_ROUTES = "playback_routes"
CONF_PERSON_ID = "person_id"
CONF_PLAYBACK_ENABLED = "playback_enabled"
CONF_SOURCE = "source"
CONF_SKIP_DUPLICATE_SUPPRESSION = "skip_duplicate_suppression"
CONF_TARGET_PLAYER_ENTITY_ID = "target_player_entity_id"
CONF_ZONE_ENTITY_IDS = "zone_entity_ids"
CONF_MEDIA_EXISTS = "media_exists"
CONF_EVENT_TYPE = "event_type"

DEFAULT_NAME = "House Chime"
PLATFORMS = ["sensor", "binary_sensor", "event", "number", "switch"]
SIGNAL_STATUS_UPDATED = f"{DOMAIN}_status_updated"
BUS_EVENT_STATUS_UPDATED = f"{DOMAIN}_status_updated"
BUS_EVENT_ANNOUNCEMENT = f"{DOMAIN}_event"

ANNOUNCEMENT_EVENT_RESOLVED = "resolved"
ANNOUNCEMENT_EVENT_PLAYED = "played"
ANNOUNCEMENT_EVENT_PLAY_FAILED = "play_failed"
ANNOUNCEMENT_EVENT_SUPPRESSED = "suppressed"

ANNOUNCEMENT_EVENT_TYPES = (
    ANNOUNCEMENT_EVENT_RESOLVED,
    ANNOUNCEMENT_EVENT_PLAYED,
    ANNOUNCEMENT_EVENT_PLAY_FAILED,
    ANNOUNCEMENT_EVENT_SUPPRESSED,
)

DEFAULT_NORMAL_VOLUME = 0.8
DEFAULT_QUIET_MULTIPLIER = 0.5
DEFAULT_DUPLICATE_WINDOW_SECONDS = 45

EVENT_FRONT_DOOR_APPROACH = "front_door_approach"
EVENT_FRONT_DOOR_PACKAGE = "front_door_package"
EVENT_FRONT_DOOR_DOORBELL = "front_door_doorbell"

DEFAULT_EVENTS = (
    EVENT_FRONT_DOOR_APPROACH,
    EVENT_FRONT_DOOR_PACKAGE,
    EVENT_FRONT_DOOR_DOORBELL,
)

EVENT_LABELS = {
    "front_door_approach": "Approach",
    "front_door_package": "Package",
    "front_door_doorbell": "Doorbell",
}

STATE_HOME = "home"
STATE_UNAVAILABLE = "unavailable"
STATE_UNKNOWN = "unknown"

DEFAULT_VOICES = (
    "eve",
    "leo",
    "pierce",
    "samantha",
)
