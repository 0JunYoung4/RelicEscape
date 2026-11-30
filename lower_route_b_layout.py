"""Shared B-section geometry in world coordinates."""

from map1_layout import MAP1
from rail import RailSegment


_LAYOUT = MAP1["route_b"]


C_PASSAGE = _LAYOUT["c_passage"]
C_PASSAGE_LEFT = _LAYOUT["c_passage_left"]
C_APPROACH_LEDGE = _LAYOUT["c_approach_ledge"]
SHIELD_LEDGE = _LAYOUT["shield_ledge"]
LEFT_WALL = _LAYOUT["left_wall"]
PILLBUG_LEDGE = _LAYOUT["pillbug_ledge"]
RIGHT_WALL = _LAYOUT["right_wall"]
A_ENTRY = _LAYOUT["a_entry"]
WIDTH = A_ENTRY[2]
BACKGROUND_BOTTOM = -330
BOTTOM, TOP = _LAYOUT["vertical_bounds"]
TERRAIN = (C_PASSAGE, C_APPROACH_LEDGE, SHIELD_LEDGE, LEFT_WALL, PILLBUG_LEDGE, RIGHT_WALL, A_ENTRY)

# The former thorn shelves keep their walk line and both rail openings.
STONE_SURFACE = _LAYOUT["stone_surface"]
SECRET_FLOOR_Y, SECRET_CEILING_Y = _LAYOUT["secret_levels"]
SECRET_ROCK_FACE_X = _LAYOUT["secret_rock_face_x"]
SECRET_RELIC_X = _LAYOUT["secret_relic_x"]
STONE_SHELVES = ((C_PASSAGE_LEFT, SECRET_CEILING_Y, 1408, STONE_SURFACE),
                 (1616, -350, 1842, STONE_SURFACE),
                 (2050, BOTTOM, WIDTH, STONE_SURFACE))
SECRET_FLOOR = (SECRET_ROCK_FACE_X, BOTTOM, STONE_SHELVES[-1][0], SECRET_FLOOR_Y)
SECRET_LEFT_WALL = (C_PASSAGE_LEFT, BOTTOM, SECRET_ROCK_FACE_X, SECRET_CEILING_Y)
SECRET_PASSAGE = (SECRET_ROCK_FACE_X, SECRET_FLOOR_Y, STONE_SHELVES[0][2], SECRET_CEILING_Y)
THORN_WALL_CROP = (106, 14, 605, 2158)
LOWER_RAIL_THORN_WALL = (1598, -250, 1860, TOP + 120)
THORN_WALLS = (
    ((3890, -265, 4130, 720), False),
    ((3940, 1020, 4080, 1620), True),
    (LOWER_RAIL_THORN_WALL, True),
)
# Horizontal extents in the trimmed sprite, in bands from the pointed end to the base.
THORN_WALL_PROFILE = (
    (117, 374), (108, 367), (36, 478), (0, 440), (19, 499), (6, 482), (8, 474), (84, 472),
    (7, 396), (90, 486), (11, 401), (76, 496), (18, 444), (62, 465), (23, 444), (87, 395),
)
# RailCarriage moves toward smaller distances on a left-facing hit.
RAIL_ONE = tuple(RailSegment(*piece) for piece in _LAYOUT["rail_one"])
RAIL_TWO = tuple(RailSegment(*piece) for piece in _LAYOUT["rail_two"])
SECRET_RAIL_DOCK = RAIL_TWO[4].point_at(.5)
SECRET_RAIL_DISTANCE = sum(segment.length for segment in RAIL_TWO[:4]) + RAIL_TWO[4].length / 2
