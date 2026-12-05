"""Constants for Waveshare UPS HAT (B) Remote."""

from .payload import LOW_BATTERY_PERCENTAGE, STALE_SECONDS

DOMAIN = "waveshare_ups_hat_b_remote"

CONF_DEVICE_ID = "device_id"
CONF_STATE_TOPIC = "state_topic"

DEFAULT_NAME = "Shop Box UPS"
DEFAULT_DEVICE_ID = "shop-box"
DEFAULT_STATE_TOPIC = "ups-hat-b/shop-box/state"
MODEL = "UPS HAT (B)"
