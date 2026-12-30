"""Constants."""
DOMAIN = "aqara_e1_history"
CONF_ADMIN_ONLY = "admin_only"
CONF_FOLDER = "folder"
CONF_DAYS = "days"
MEDIA = "/media"
TOPIC_ANNOUNCE = "aqara_e1/+/history"  # retained JSON from the bridge: id, name, ip, port
TOPIC_MOTION = "aqara_e1/+/motion/state"
STREAM = "rtsp://admin:123456@{host}:8554/ch1"  # fixed login of the stock firmware
MOTION_GAP = 20  # the camera repeats its report about every 15 s while something moves
MOTION_LENGTH = 12  # shown length of a single motion, as on the SD card
CARD_VERSION = "1.2.0"
CARD_URL = f"/{DOMAIN}/card.js"
