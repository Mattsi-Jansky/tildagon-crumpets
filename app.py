import math
import random

import app
from events.input import BUTTON_TYPES, Buttons

TWO_PI = 2 * math.pi

# App directory on the badge, derived from this module's package name so the
# image paths work no matter what folder the app store installs it under
# (e.g. "/apps/<user>_<repo>/"), not just our local "/apps/hello_crumpets/".
_DIR = "/" + __name__.rsplit(".", 1)[0].replace(".", "/") + "/"

# Base crumpets, all equally likely.
BASE_IMAGES = [
    _DIR + "crumpet3.png",
    _DIR + "nutella.png",
    _DIR + "jam.png",
    _DIR + "butter_crumpet.png",
    _DIR + "cheese_butter.png",
]
IMAGE_SPECIAL = _DIR + "face_crumpet.png"
SPECIAL_CHANCE = 0.1    # 1 in 10 crumpets is the special one

MAX_SIZE = 144          # full image size in px
MIN_SIZE = MAX_SIZE // 5  # ~29 px

# Number of crumpets on screen, randomised each launch (up to double the
# previous fixed count of 6).
MIN_CRUMPETS = 8
MAX_CRUMPETS = 18

# Falling speed range, in px per millisecond.
MIN_SPEED = 0.03
MAX_SPEED = 0.13

# Spin: mutually-exclusive per crumpet. Fast is checked first (rarer).
FAST_SPIN_CHANCE = 1 / 20    # 1 in 20 spins fast
SLOW_SPIN_CHANCE = 1 / 5     # 1 in 5 spins slowly
SLOW_SPIN = (0.0005, 0.0018)  # radians per ms
FAST_SPIN = (0.006, 0.014)

# Flash: overlay a translucent bright colour that cycles hue quickly. True
# image recolouring isn't supported by ctx, so this is a tinted overlay.
FLASH_CHANCE = 1 / 25
FLASH_ALPHA = 0.55           # overlay opacity (crumpet texture still shows)
FLASH_HUE_PER_MS = 1 / 350.0  # full colour cycle roughly every 350 ms
# Overlay is an ellipse (as fractions of the crumpet half-size): a base radius
# of 0.82, widened 15% and heightened 5%.
FLASH_RX = 0.82 * 1.15
FLASH_RY = 0.82 * 1.05

# Half the display extent (screen spans -120..120 on each axis).
EDGE = 120

# Background colour modes, cycled by any button press (CANCEL still exits).
# "flash" is the default hue-cycling background; the rest are solid colours.
BG_MODES = ("flash", "black", "white", "red", "green", "blue")
BG_SOLID = {
    "black": (0.0, 0.0, 0.0),
    "white": (1.0, 1.0, 1.0),
    "red":   (1.0, 0.0, 0.0),
    "green": (0.0, 1.0, 0.0),
    "blue":  (0.0, 0.0, 1.0),
}
# Every button except CANCEL (which exits) advances the background mode.
CYCLE_BUTTONS = ("CONFIRM", "UP", "DOWN", "LEFT", "RIGHT")


def hsv_to_rgb(h, s, v):
    """h, s, v and the returned r, g, b are all in 0..1."""
    i = int(h * 6.0)
    f = (h * 6.0) - i
    p = v * (1.0 - s)
    q = v * (1.0 - s * f)
    t = v * (1.0 - s * (1.0 - f))
    i %= 6
    if i == 0:
        return v, t, p
    if i == 1:
        return q, v, p
    if i == 2:
        return p, v, t
    if i == 3:
        return p, q, v
    if i == 4:
        return t, p, v
    return v, p, q


class Crumpet:
    """A single falling crumpet sprite."""

    def __init__(self, stagger=True):
        self.respawn(stagger)

    def respawn(self, stagger=False):
        if random.random() < SPECIAL_CHANCE:
            self.image = IMAGE_SPECIAL
        else:
            self.image = random.choice(BASE_IMAGES)
        self.size = random.uniform(MIN_SIZE, MAX_SIZE)
        self.speed = random.uniform(MIN_SPEED, MAX_SPEED)
        half = self.size / 2
        # x is the centre, spread across the full width; sprites may hang off
        # the left/right edges so large ones don't cluster in the middle.
        self.x = random.uniform(-EDGE, EDGE)
        if stagger:
            # Initial spread anywhere from just above the top to the screen.
            self.y = random.uniform(-EDGE - half, EDGE)
        else:
            # Re-enter just above the top edge.
            self.y = -EDGE - half

        # Spin: fast (rare) beats slow beats none; random direction & start.
        roll = random.random()
        if roll < FAST_SPIN_CHANCE:
            rate = random.uniform(*FAST_SPIN)
        elif roll < FAST_SPIN_CHANCE + SLOW_SPIN_CHANCE:
            rate = random.uniform(*SLOW_SPIN)
        else:
            rate = 0.0
        self.spin = rate * random.choice((-1, 1))
        self.angle = random.uniform(0, TWO_PI) if rate else 0.0

        # Flash: cycle a bright overlay colour quickly.
        self.flashing = random.random() < FLASH_CHANCE
        self.flash_hue = random.random()

    def update(self, delta):
        self.y += self.speed * delta
        if self.spin:
            self.angle += self.spin * delta
        if self.flashing:
            self.flash_hue = (self.flash_hue + delta * FLASH_HUE_PER_MS) % 1.0
        if self.y - self.size / 2 > EDGE:   # fully below the bottom
            self.respawn(stagger=False)

    def draw(self, ctx):
        half = self.size / 2
        ctx.save()
        ctx.translate(self.x, self.y)
        if self.spin:
            ctx.rotate(self.angle)
        # If ctx.image can't decode the PNG this frame (transient low memory),
        # it fills the image rect with the current source colour. Make that
        # fallback transparent so a miss is invisible instead of an opaque
        # background-coloured block that covers crumpets behind it.
        ctx.rgba(0, 0, 0, 0)
        ctx.image(self.image, -half, -half, self.size, self.size)
        if self.flashing:
            r, g, b = hsv_to_rgb(self.flash_hue, 1.0, 1.0)
            # Ellipse hugging the crumpet: scale the space, then fill a unit circle.
            ctx.save()
            ctx.scale(half * FLASH_RX, half * FLASH_RY)
            ctx.rgba(r, g, b, FLASH_ALPHA).arc(0, 0, 1, 0, TWO_PI, True).fill()
            ctx.restore()
        ctx.restore()


class HelloCrumpets(app.App):
    """Bright colour-cycling background with crumpets raining down."""

    def __init__(self):
        self.button_states = Buttons(self)
        self.hue = 0.0
        self.bg_mode = 0
        count = random.randint(MIN_CRUMPETS, MAX_CRUMPETS)
        self.crumpets = [Crumpet() for _ in range(count)]
        super().__init__()

    def update(self, delta):
        if self.button_states.get(BUTTON_TYPES["CANCEL"]):
            self.button_states.clear()
            self.minimise()
            return

        # Any other button advances the background colour mode (one per press).
        for name in CYCLE_BUTTONS:
            if self.button_states.get(BUTTON_TYPES[name]):
                self.button_states.clear()
                self.bg_mode = (self.bg_mode + 1) % len(BG_MODES)
                break

        # Cycle the background hue (~one full rainbow every 4 seconds).
        self.hue = (self.hue + delta / 4000.0) % 1.0

        for c in self.crumpets:
            c.update(delta)

    def draw(self, ctx):
        mode = BG_MODES[self.bg_mode]
        if mode == "flash":
            r, g, b = hsv_to_rgb(self.hue, 1.0, 1.0)
        else:
            r, g, b = BG_SOLID[mode]
        ctx.rgb(r, g, b).rectangle(-EDGE, -EDGE, EDGE * 2, EDGE * 2).fill()

        for c in self.crumpets:
            c.draw(ctx)


__app_export__ = HelloCrumpets
