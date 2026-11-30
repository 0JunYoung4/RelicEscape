"""Match the rigid spiral plate to the existing claw attack's body size.

Measured plate widths in source pixels (excluding limbs and protruding moss):
claw frame 0: x205..335; retract frame 0: x198..323;
roar K1: x176..283. Keep one uniform scale throughout each animation.
"""

RETRACT_BODY_SCALE = 130 / 125
ROAR_BODY_SCALE = 130 / 107
