"""Constants of Cozify Energy."""

DOMAIN = "cozify_energy"
NAME = "Cozify Energy"

# Where the readings come from (the entry's data)
SOURCE = "source"
SOURCE_HAN = "cozify_han"           # a Cozify HAN: its entities are found in the entity registry
SOURCE_HUB = "cozify_hub"           # a meter behind a Cozify HUB: the same
SOURCE_ENTITIES = "entities"        # any meter: power sensors picked by the user
METER_ENTRY = "meter_entry"         # the Cozify HAN's config entry id
METER_DEVICE = "meter_device"       # the device registry id of the meter behind a Cozify HUB
POWER = "power"                     # L1, L2, L3 import power, or one total
EXPORT = "export"                   # the same for export (optional)
REACTIVE = "reactive"               # the same for reactive power (optional)
TOTAL_POWER = "total_power"         # the total power of the house (optional: the phases are added up)
ENERGY = "energy"                   # the import energy counter (optional)
PRICE = "price"                     # the total electricity price per kWh (optional)
TAKEOVER = "takeover_from"          # the Cozify HAN entry whose appliance learning this entry takes over

HAN_DOMAIN = "cozify_han"
HUB_DOMAIN = "cozify_hub"

# How often recorded history is resampled when it is replayed through the learning (seconds)
HISTORY_STEP = "history_step"
DEFAULT_HISTORY_STEP = 10
