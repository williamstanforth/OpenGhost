from math import sqrt

from py5 import *
import py5

# width and height of the sketch
WIDTH = 720
HEIGHT = 720

# --- calm "fish tank" feel -------------------------------------------------
# A handful of fish drifting slowly, gently avoiding one another. No predators.
SEPARATION_FACTOR = 0.45     # strong: keeps each fish's footprint clear of others
CENTER_FACTOR = 0.004        # very light pull toward nearby fish (loose schooling)
VELOCITY_FACTOR = 0.03       # very light heading match with nearby fish
SCHOOL_RANGE = 170           # how far a fish notices others for schooling
BOUND_FACTOR = 0.30          # easy turn away from the glass
WANDER = 0.02                # tiny random steering -> lazy, lifelike drift
DAMPING = 0.985              # gentle drag so fish coast and slow down
FACING_THRESHOLD = 0.08      # min horizontal speed before a fish flips which way it faces
EPSILON = 1e-6

# --- the fish ---------------------------------------------------------------
# Multi-line ASCII art, RIGHT-FACING only (the left-facing version is produced
# in code by mirror_rows()). Drawn in a MONOSPACE font so rows/spaces line up;
# spaces shape the silhouette and are skipped when drawing.
ROUND = ("  ^^^",
         " /===\\",
         "><==(O)>",
         " \\===/")                 # rounded reef fish

TALL  = ("   /\\",
         "  /==\\",
         "><(==O)>",
         "  \\==/",
         "   \\/")                   # tall, disc-shaped fish

LONG  = ("  ^^^^^^",
         "><======(O)>",
         "  vvvvvv")                 # long torpedo fish

BETTA = ("  \\\\",
         "   \\=\\",
         "><==(O)>",
         "   /=/",
         "  //")                     # flowing-finned fish

TINY  = ("  ^",
         "><(o>",
         "  v")                      # little darter

# A palette is a list of RGB bands painted head->tail across the fish, so the
# HEAD colour (palette[0]) leads the swim direction. Multi-band palettes give
# real-fish patterns; single-band palettes are solid-coloured.
WHITE = (245, 245, 245)
DARK  = (45, 45, 55)

# name, art rows, text size (px), palette (head->tail), max drift speed
FISH_TANK = (
    ("clownfish",   ROUND, 22, ((255, 130, 40), WHITE, DARK),            0.70),
    ("blue tang",   TALL,  24, ((45, 120, 235), DARK, (255, 215, 60)),   0.60),
    ("koi",         LONG,  22, (WHITE, (240, 120, 50), DARK),            0.65),
    ("yellow tang", ROUND, 20, ((255, 205, 50),),                       0.70),
    ("betta",       BETTA, 22, ((230, 70, 100), (255, 120, 150)),       0.55),
    ("neon tetra",  TINY,  15, ((120, 200, 255), (235, 60, 80)),        1.00),
)


MIRROR = str.maketrans("()<>[]{}/\\bdpq", ")(><][}{\\/dbqp")
def mirror_rows(rows):
    """Flip right-facing art to left-facing: reverse each row and swap paired glyphs."""
    w = max(len(r) for r in rows)
    return tuple(r.ljust(w)[::-1].translate(MIRROR) for r in rows)


class Boid:
    __slots__ = ("x", "y", "dx", "dy", "name", "rows", "ts", "palette", "speed", "radius", "facing")

    def __init__(self, x, y, dx, dy, name, rows, ts, palette, speed):
        self.x = x
        self.y = y
        self.dx = dx
        self.dy = dy
        self.name = name
        self.rows = rows
        self.ts = ts
        self.palette = palette
        self.speed = speed
        self.facing = 1 if dx >= 0 else -1   # persistent heading; flips only past a threshold
        # personal-space bubble sized to the fish's rendered footprint, so big
        # fish keep big gaps and nothing overlaps (Menlo advance ~0.6 em wide).
        w = max(len(r) for r in rows) * ts * 0.60
        h = len(rows) * ts * 1.15
        self.radius = 0.5 * max(w, h) + 6

    def update(self):
        self.x += self.dx
        self.y += self.dy
        # only flip facing on clear horizontal motion -> no rapid mirror "flashing"
        if self.dx > FACING_THRESHOLD:
            self.facing = 1
        elif self.dx < -FACING_THRESHOLD:
            self.facing = -1

    def show(self):
        # draw the fish as multi-line monospace ASCII art, facing its heading.
        # Each column is painted from one of the palette's colour bands.
        text_font(fish_font)                 # monospace -> rows & spaces align
        text_size(self.ts)
        text_align(LEFT, CENTER)

        facing_right = self.facing >= 0
        rows = self.rows if facing_right else mirror_rows(self.rows)

        palette = self.palette
        bands = len(palette)
        width_cols = max(len(r) for r in rows)
        char_w = text_width("0")             # uniform advance in a monospace font
        line_h = self.ts * 1.05

        left_x = self.x - (width_cols * char_w) / 2.0     # centre the whole sprite
        top_y = self.y - (len(rows) - 1) * line_h / 2.0

        for r, row in enumerate(rows):
            y = top_y + r * line_h
            for c, ch in enumerate(row):
                if ch == " ":
                    continue                 # spaces just shape the silhouette
                base = c * bands // width_cols
                # head colour (palette[0]) leads the swim direction
                band = (bands - 1 - base) if facing_right else base
                fill(*palette[band])
                text(ch, left_x + c * char_w, y)

    def keep_in_bounds(self):
        # turn away while the whole footprint is still inside the glass
        pad = self.radius
        if self.x < pad:
            self.dx += BOUND_FACTOR
        elif self.x > WIDTH - pad:
            self.dx -= BOUND_FACTOR

        if self.y < pad:
            self.dy += BOUND_FACTOR
        elif self.y > HEIGHT - pad:
            self.dy -= BOUND_FACTOR

    def limit_speed(self):
        speed = sqrt(self.dx * self.dx + self.dy * self.dy)
        if speed > self.speed:
            self.dx = (self.dx / speed) * self.speed
            self.dy = (self.dy / speed) * self.speed

    def apply_behaviors(self, boids):
        """Calm tank: keep clear of others, drift loosely together, wander."""
        sep_x = sep_y = 0.0
        center_x = center_y = 0.0
        avg_dx = avg_dy = 0.0
        neighbors = 0

        for other in boids:
            if other is self:
                continue
            dx = self.x - other.x
            dy = self.y - other.y
            dist = sqrt(dx * dx + dy * dy) + EPSILON

            # anti-overlap: push apart while personal bubbles intersect
            gap = self.radius + other.radius
            if dist < gap:
                push = (gap - dist) / gap        # 0 at touch, 1 when concentric
                sep_x += (dx / dist) * push
                sep_y += (dy / dist) * push

            # loose schooling with whoever is nearby
            if dist < SCHOOL_RANGE:
                center_x += other.x
                center_y += other.y
                avg_dx += other.dx
                avg_dy += other.dy
                neighbors += 1

        self.dx += sep_x * SEPARATION_FACTOR
        self.dy += sep_y * SEPARATION_FACTOR

        if neighbors > 0:
            center_x /= neighbors
            center_y /= neighbors
            avg_dx /= neighbors
            avg_dy /= neighbors
            self.dx += (center_x - self.x) * CENTER_FACTOR
            self.dy += (center_y - self.y) * CENTER_FACTOR
            self.dx += (avg_dx - self.dx) * VELOCITY_FACTOR
            self.dy += (avg_dy - self.dy) * VELOCITY_FACTOR

        # lazy wander + gentle drag -> slow, calm, drifting-tank feel
        self.dx += random(-WANDER, WANDER)
        self.dy += random(-WANDER, WANDER)
        self.dx *= DAMPING
        self.dy *= DAMPING


def settings():
    size(WIDTH, HEIGHT, py5.P2D)

boids: list[Boid] = []
fish_font = None
seaweed: list = []        # swaying strands rooted along the bottom
bubbles: list = []        # slow rising bubbles
tick = 0                  # frame counter driving sway/rise animation

# --- bioluminescent plankton clock -----------------------------------------
# A diegetic, in-the-water clock: faint bioluminescent plankton gather into
# glowing HH:MM dot-matrix digits, a colon blinks once per real second, and a
# loose column of plankton on the left drifts upward to mark the seconds.
PLANKTON_CELL = 5.0          # base diameter unit for one plankton dot
BLOCK_W       = 12.0         # cell-to-cell spacing on the digit grid (px)
CLOCK_X = WIDTH * 0.50       # horizontal centre of the HH:MM digits
CLOCK_Y = HEIGHT * 0.42      # top of the digit block (calmer upper-middle water)
PLANKTON_COL = (120, 225, 235)   # cool bioluminescent teal (sits with the glass)

# 3x5 dot-matrix glyphs for 0-9. Each glyph is 5 rows of 3 bits; "1" = a lit
# plankton cell. Precomputed as a module global -> no per-frame allocation.
GLYPHS_35 = {
    "0": ("111", "101", "101", "101", "111"),
    "1": ("010", "110", "010", "010", "111"),
    "2": ("111", "001", "111", "100", "111"),
    "3": ("111", "001", "111", "001", "111"),
    "4": ("101", "101", "111", "001", "001"),
    "5": ("111", "100", "111", "001", "111"),
    "6": ("111", "100", "111", "101", "111"),
    "7": ("111", "001", "010", "010", "010"),
    "8": ("111", "101", "111", "101", "111"),
    "9": ("111", "101", "111", "001", "111"),
}

def setup():
    global fish_font
    background(0)
    fish_font = create_font("Menlo", 32)     # monospace so multi-line art lines up

    # spread the fish out so they start with plenty of open water around them
    spots = (
        (WIDTH * 0.25, HEIGHT * 0.30), (WIDTH * 0.72, HEIGHT * 0.27),
        (WIDTH * 0.50, HEIGHT * 0.50), (WIDTH * 0.28, HEIGHT * 0.70),
        (WIDTH * 0.75, HEIGHT * 0.68), (WIDTH * 0.52, HEIGHT * 0.85),
    )

    boids.clear()
    for (name, rows, ts, palette, speed), (sx, sy) in zip(FISH_TANK, spots):
        x = sx + random(-30, 30)
        y = sy + random(-30, 30)
        dx = random(-0.4, 0.4)               # start slow -> ease into a calm drift
        dy = random(-0.4, 0.4)
        boids.append(Boid(x, y, dx, dy, name, rows, ts, palette, speed))

    # thin bendy seaweed rooted along the bottom, reaching ~1/3 up the tank
    seaweed.clear()
    for _ in range(9):
        seaweed.append({
            "x": random(WIDTH),
            "height": random(HEIGHT * 0.26, HEIGHT * 0.38),
            "segs": 16,
            "phase": random(TWO_PI),
            "amp": random(10, 22),           # how far the tip sways
            "speed": random(0.015, 0.03),    # sway rate
            "weight": random(2.0, 3.5),      # strand thickness
            "col": (random(25, 55), random(120, 190), random(70, 110)),  # greens
        })

    # a scattering of slow rising bubbles
    bubbles.clear()
    for _ in range(16):
        bubbles.append({
            "x": random(WIDTH),
            "y": random(HEIGHT),
            "r": random(2, 6),
            "speed": random(0.4, 1.2),       # upward drift
            "phase": random(TWO_PI),
            "wspeed": random(0.02, 0.06),    # horizontal wobble rate
            "wamp": random(0.5, 1.6),        # wobble width
        })

def draw_seaweed():
    """Thin bendy strands swaying from the tank floor."""
    no_fill()
    for s in seaweed:
        stroke(*s["col"])
        stroke_weight(s["weight"])
        n = s["segs"]
        pts = []
        for i in range(n + 1):
            t = i / n                         # 0 at the root, 1 at the tip
            y = HEIGHT - t * s["height"]
            # bend grows toward the tip (* t) for a rooted, seaweed-like sway
            sway = sin(tick * s["speed"] + s["phase"] + t * 3.0) * s["amp"] * t
            pts.append((s["x"] + sway, y))
        # connect the points as a smooth-enough bendy polyline
        for i in range(n):
            line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])


def draw_bubbles():
    """Faint bubbles drifting up, wobbling, and looping back to the floor."""
    no_fill()
    stroke_weight(2)                          # thin blue is the most reflection-fragile element
    stroke(200, 235, 255, 210)
    for b in bubbles:
        b["y"] -= b["speed"]
        if b["y"] < -10:                      # off the top -> respawn at the floor
            b["y"] = HEIGHT + random(10, 40)
            b["x"] = random(WIDTH)
        wob = sin(tick * b["wspeed"] + b["phase"]) * b["wamp"]
        circle(b["x"] + wob, b["y"], b["r"] * 2)


def _plankton_dot(px, py, r, g, b, glow, twk):
    """One plankton cell: soft outer halo + mid ring + bright core, twinkling.
    'twk' (0..1) modulates overall brightness; the three layers give the soft,
    organic bioluminescent look rather than a hard LED dot."""
    a = glow * twk
    fill(r, g, b, min(a * 0.40, 255))           # soft halo
    circle(px, py, PLANKTON_CELL * 1.9)
    fill(r, g, b, min(a * 0.68, 255))           # mid glow
    circle(px, py, PLANKTON_CELL * 1.15)
    fill(min(r + 55, 255), min(g + 55, 255), min(b + 55, 255), a)   # bright core
    circle(px, py, PLANKTON_CELL * 0.85)       # solid core: the part that survives reflection


def _draw_glyph(grid, ox, top_y):
    """Paint one 3x5 dot-matrix digit as plankton cells, top-left at (ox, top_y).
    Cells shimmer non-uniformly and dim slightly toward the digit edges so the
    shoal has a touch of depth instead of one flat teal."""
    r, g, b = PLANKTON_COL
    for gy in range(5):
        rowbits = grid[gy]
        for gx in range(3):
            if rowbits[gx] == "1":
                px = ox + gx * BLOCK_W
                py = top_y + gy * BLOCK_W
                # slow position-offset twinkle -> shoal-like, alpha never off
                # shallow twinkle: shimmers but never dips below the reflection floor
                twk = 0.80 + 0.20 * sin(tick * 0.05 + px * 0.05 + py * 0.03)
                # gentle depth: interior cells (gx==1) a hair brighter/cooler
                depth = 1.0 if gx == 1 else 0.95
                _plankton_dot(px, py, r, g, b, 250 * depth, twk)


def draw_clock():
    """Diegetic bioluminescent-plankton clock: glowing HH:MM digits, a colon
    that blinks once per real second, and a loose column of drifting plankton on
    the left that rises to mark the seconds. Reads as part of the water."""
    push_style()
    no_stroke()

    h = hour()
    m = minute()
    s = second()
    r, g, b = PLANKTON_COL

    # smooth, continuous sub-second phase (0..1 within the current second)
    sub = (millis() % 1000) / 1000.0

    # --- HH:MM as a plankton dot-matrix -----------------------------------
    digits = "%02d%02d" % (h, m)                 # e.g. "0742"
    # layout: 4 digits (3 cols each) + a colon col + 4 one-col gaps between them
    total_cols = 4 * 3 + 1 + 4
    start_x = CLOCK_X - (total_cols * BLOCK_W) / 2.0
    top_y = CLOCK_Y

    x = start_x
    for ch in digits[:2]:                         # hours
        _draw_glyph(GLYPHS_35[ch], x, top_y)
        x += 4 * BLOCK_W                          # 3 cols + 1 gap

    # colon: fades fully once per real second (phase-locked to the seconds).
    # cos(2*pi*sub) peaks at the tick of each second, giving a clean 1s pulse.
    colon_on = 0.55 + 0.45 * (0.5 + 0.5 * cos(sub * TWO_PI))   # pulses but never vanishes
    cx = x + BLOCK_W                              # centre of the 1-col colon slot
    _plankton_dot(cx, top_y + 1 * BLOCK_W, r, g, b, 250, colon_on)
    _plankton_dot(cx, top_y + 3 * BLOCK_W, r, g, b, 250, colon_on)
    x += 2 * BLOCK_W                              # colon col + 1 gap

    for ch in digits[2:]:                         # minutes
        _draw_glyph(GLYPHS_35[ch], x, top_y)
        x += 4 * BLOCK_W

    # --- seconds: a loose column of plankton drifting upward --------------
    # No rigid rail: each speck wobbles horizontally and the lit ones rise with
    # a gentle current, so it reads as drifting plankton, not a progress bar.
    ch_x = 26
    ch_top = HEIGHT * 0.30
    ch_bot = HEIGHT * 0.90
    span = ch_bot - ch_top
    frac = (s + sub) / 60.0                       # 0 at :00 -> ~1 just before :60
    n_marks = 26
    fill_level = frac * n_marks
    for i in range(n_marks):
        base_y = ch_bot - (i / (n_marks - 1)) * span     # floor -> surface
        # organic drift: horizontal sway + slight vertical bob per speck
        sway = sin(tick * 0.03 + i * 0.9) * 5.0
        bob = cos(tick * 0.04 + i * 1.3) * 2.5
        px = ch_x + sway
        py = base_y + bob
        if i < fill_level:
            twk = 0.75 + 0.25 * sin(tick * 0.06 + i * 0.5)
            _plankton_dot(px, py, r, g, b, 210, twk)
        # unlit specks dropped: too faint to survive the reflection + wasted overdraw

    pop_style()


def draw():
    global tick
    tick += 1
    no_cursor()
    background(0)
    #translate(py5.width, py5.height)
    #rotate(py5.PI)

    draw_seaweed()                            # behind the fish
    draw_bubbles()

    no_stroke()                               # fish glyphs are filled, not stroked
    for boid in boids:
        boid.apply_behaviors(boids)
        boid.limit_speed()
        boid.keep_in_bounds()
        boid.update()
        boid.show()

    #draw_clock()                             # in front: glowing plankton read clearly


run_sketch()
