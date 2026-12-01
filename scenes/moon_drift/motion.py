"""Pure motion helpers shared by all renders of the Moon Drift scene."""

from math import cos, sin, tau

from ascii_animation import Point

PERIOD_SECONDS = 6.0
MOON_WIDTH = 25.0
MOON_HEIGHT = MOON_WIDTH * 2 / 3


def moon_center(seconds: float) -> Point:
    """Return a periodic point in the scene's 80-by-30 design coordinates."""
    angle = tau * seconds / PERIOD_SECONDS
    return 40 + 19 * sin(angle), 15 + 3 * cos(angle)
