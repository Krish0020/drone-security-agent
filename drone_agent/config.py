"""All site settings in one place. Change a number here, not inside the rules."""
from datetime import time

ZONES = ["main_gate", "loading_bay", "guard_zone", "restricted_yard", "back_fence"]

# Nobody may be here at any time, not even guards.
RESTRICTED_ZONES = {"restricted_yard"}

# Nobody should be here during restricted hours.
# Guards are expected at the main gate and in the guard zone, so those are left out.
NIGHT_CONTROLLED_ZONES = {"loading_bay", "back_fence"}
RESTRICTED_START = time(22, 0)
RESTRICTED_END = time(6, 0)

# How many people are normal in one view.
MAX_EXPECTED_PEOPLE = 2
NIGHT_EXPECTED_PEOPLE = {"main_gate": 1}  # one guard at the gate during restricted hours

# Staying at the gate during restricted hours.
LOITER_ZONES = {"main_gate"}
LOITER_SECONDS = 60

# Behaviour that looks like hiding or breaking in.
SUSPICIOUS_ACTIVITIES = {"crouching", "climbing", "hiding"}

# Repeated movement near valuable goods.
GOODS_ZONES = {"loading_bay", "restricted_yard"}
REPEAT_VISITS = 3
REPEAT_WINDOW_SECONDS = 300
NEW_VISIT_GAP_SECONDS = 30  # unseen for longer than this = a new visit
VEHICLE_VISIT_GAP_SECONDS = 600  # vehicles stay longer, so they get a longer gap

# Below this, ask a human to take a second look.
LOW_CONFIDENCE = 0.6

# The same problem seen again within this time updates the old alert
# instead of making a new one. This protects guards from alert spam.
MERGE_SECONDS = 60

# A frame uses the nearest telemetry row, but only if it is this close in time.
TELEMETRY_TOLERANCE_SECONDS = 2

# Example site map in metres: (left, bottom, right, top). Used only for drawing.
SITE_SIZE = (100, 80)
ZONE_BOXES = {
    "main_gate": (0, 0, 24, 12),
    "loading_bay": (36, 4, 60, 20),
    "guard_zone": (8, 24, 32, 38),
    "restricted_yard": (56, 30, 90, 52),
    "back_fence": (4, 65, 96, 75),
}
