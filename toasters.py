"""
Flying Toasters — a desk-ornament homage to the classic After Dark screensaver
================================================================================
Chrome toasters with flapping wings drift across a starfield, forever.

Same drop-in shape as boids.py / cell.py — settings()/setup()/draw().

Controls while testing on your Mac:
  - Click anywhere to scatter a fresh batch of toasters
  - Space bar to pause/resume
"""

import py5
import random
import math

# ---------------------------------------------------------------
# Tunable constants
# ---------------------------------------------------------------
CANVAS_SIZE = 720

NUM_TOASTERS = 6          # fewer = calmer, more = busier sky
NUM_STARS = 80

TOASTER_SCALE_MIN = 0.7   # size variation, small = further away
TOASTER_SCALE_MAX = 1.3

SPEED_MIN = 1.0
SPEED_MAX = 2.2

WING_FLAP_SPEED = 0.25    # higher = faster flapping
TRAVEL_ANGLE = -25        # degrees; -25 = up-and-to-the-right, classic screensaver drift

TOASTER_COLOR = (200, 205, 215)   # brushed chrome
TOASTER_SHADOW = (110, 115, 125)  # underside shading
SLOT_COLOR = (40, 40, 45)
WING_COLOR = (235, 238, 245)
STAR_COLOR = (255, 255, 255)


class Star:
    def __init__(self):
        self.x = random.uniform(0, CANVAS_SIZE)
        self.y = random.uniform(0, CANVAS_SIZE)
        self.size = random.uniform(1, 2.5)
        self.twinkle_offset = random.uniform(0, math.tau)

    def show(self, t):
        # gentle twinkle via a sine wave offset per-star so they don't blink in sync
        b = 150 + 105 * math.sin(t * 0.05 + self.twinkle_offset)
        py5.fill(255, 255, 255, b)
        py5.no_stroke()
        py5.circle(self.x, self.y, self.size)


class Toaster:
    def __init__(self):
        self.reset(random_start=True)

    def reset(self, random_start=False):
        self.scale = random.uniform(TOASTER_SCALE_MIN, TOASTER_SCALE_MAX)
        self.speed = random.uniform(SPEED_MIN, SPEED_MAX) * self.scale
        angle_rad = math.radians(TRAVEL_ANGLE)
        self.dx = math.cos(angle_rad) * self.speed
        self.dy = math.sin(angle_rad) * self.speed
        self.flap_phase = random.uniform(0, math.tau)

        if random_start:
            # scatter anywhere on screen for the initial batch
            self.x = random.uniform(0, CANVAS_SIZE)
            self.y = random.uniform(0, CANVAS_SIZE)
        else:
            # re-enter from the bottom-left, off-screen, once it exits top-right
            self.x = random.uniform(-150, -40)
            self.y = random.uniform(CANVAS_SIZE * 0.4, CANVAS_SIZE + 150)

    def update(self):
        self.x += self.dx
        self.y += self.dy
        self.flap_phase += WING_FLAP_SPEED

        # once fully off the top-right, loop back around
        if self.x > CANVAS_SIZE + 150 or self.y < -150:
            self.reset(random_start=False)

    def show(self):
        wing_lift = math.sin(self.flap_phase) * 18  # wing flap amplitude

        py5.push_matrix()
        py5.translate(self.x, self.y)
        py5.scale(self.scale)
        py5.no_stroke()

        # --- wings (drawn behind the body, one each side, flapping oppositely) ---
        py5.fill(*WING_COLOR)
        # left wing
        py5.push_matrix()
        py5.translate(-24, 0)
        py5.rotate(math.radians(wing_lift))
        py5.triangle(0, 0, -30, -10, -30, 10)
        py5.pop_matrix()
        # right wing (opposite phase, mirrored)
        py5.push_matrix()
        py5.translate(24, 0)
        py5.rotate(math.radians(-wing_lift))
        py5.triangle(0, 0, 30, -10, 30, 10)
        py5.pop_matrix()

        # --- toaster body ---
        py5.fill(*TOASTER_SHADOW)
        py5.rect(-20, -14, 40, 30, 6)   # shadow layer, slightly offset, gives depth
        py5.fill(*TOASTER_COLOR)
        py5.rect(-20, -16, 40, 30, 6)

        # slots on top
        py5.fill(*SLOT_COLOR)
        py5.rect(-12, -18, 8, 4, 2)
        py5.rect(2, -18, 8, 4, 2)

        # little chrome highlight
        py5.fill(255, 255, 255, 90)
        py5.rect(-16, -12, 6, 18, 3)

        py5.pop_matrix()


# ---------------------------------------------------------------
# Sketch state
# ---------------------------------------------------------------
toasters = []
stars = []
paused = False
t = 0


def settings():
    py5.size(CANVAS_SIZE, CANVAS_SIZE)
    # for the real ornament, swap the line above for:
    # py5.full_screen()


def setup():
    global toasters, stars
    py5.frame_rate(30)
    py5.rect_mode(py5.CORNER)
    toasters = [Toaster() for _ in range(NUM_TOASTERS)]
    stars = [Star() for _ in range(NUM_STARS)]


def draw():
    global t
    py5.background(5, 5, 15)  # deep near-black navy, stays invisible under the cube

    for s in stars:
        s.show(t)

    if not paused:
        t += 1
        for toaster in toasters:
            toaster.update()

    for toaster in toasters:
        toaster.show()


def mouse_pressed():
    global toasters
    toasters = [Toaster() for _ in range(NUM_TOASTERS)]


def key_pressed():
    global paused
    if py5.key == " ":
        paused = not paused


py5.run_sketch()