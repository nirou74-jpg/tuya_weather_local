"""Constants pour tuya_weather_local."""

DOMAIN = "tuya_weather_local"

# Config entry keys
CONF_DEVICE_ID = "device_id"
CONF_IP        = "ip_address"
CONF_LOCAL_KEY = "local_key"
CONF_VERSION   = "protocol_version"

# Intervalle de polling (secondes)
SCAN_INTERVAL = 60

# DPS station principale
DPS_TEMP_STATION = 1
DPS_HUM_STATION  = 2

# DPS sous-capteurs (temp, hum) par slot index 1-9
DPS_SUB = {
    1: (103, 104),
    2: (108, 109),
    3: (113, 114),
    4: (118, 119),
    5: (123, 124),
    6: (128, 129),
    7: (133, 134),
    8: (138, 139),
    9: (143, 144),
}

# DPS offsets
DPS_OFFSET_TEMP = 102   # string "v1,v2,...,v10" en 1/10 °C
DPS_OFFSET_HUM  = 106   # string "v1,v2,...,v10" en %

# DPS slots actifs
DPS_ACTIVE_SLOTS = 105  # string "111000000" (1=actif, 0=inactif, 9 chars)

# Versions protocole supportées
PROTOCOL_VERSIONS = ["3.5", "3.4", "3.3", "3.1"]
