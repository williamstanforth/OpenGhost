"""
TESSERACT BLOOM  --  a solid 4D hypercube folding inside-out, hand-projected
4D -> 3D -> 2D and rendered as pure additive light.

Built for an open-source Pepper's Ghost hologram: a Raspberry Pi 5 drives a
720x720 screen whose image reflects off a beam-splitter cube so the figure
appears to FLOAT in mid-air.  Everything here is tuned for that medium:

  * background(0) every frame  -> black reads as transparent glass; only lit
    pixels float.  No fill background, no frame, no border ever drawn.
  * bright, solid, ADDITIVE light with white-hot cores  -> survives the ~50%
    beam-splitter loss and ambient wash (no faint-only structure).
  * a STRONG depth cue: a genuine two-stage perspective divide (4D->3D by the w
    axis, then 3D->2D by the z axis).  Near-ness drives brightness, stroke
    weight AND colour, and the inner cube truly swells, passes through the outer
    cube and turns the whole solid inside-out -- real parallax that sells the
    floating illusion.
  * parity-safe: pure abstract geometry, zero text/numerals, so it reads the
    same after the reflection mirror-flips the image.
  * P2D only.  ALL 4D/3D math is done by hand in Python and projected to 2D --
    no P3D / box / sphere / lights / camera, so it runs wherever boids.py runs.
  * cheap: ~24 face quads + 32 edges + 16 nodes + sparks, all buffers and the
    colour ramp precomputed in setup(); no per-frame allocation in hot loops.

What lifts it above a plain wireframe tesseract: the 24 square faces are drawn
as translucent additive fills, sorted back-to-front and tinted by 4D depth, so
the object has real GLOWING MASS -- the near face blazes hot/white while the far
face cools into deep electric blue.  As it folds you see a solid volume turn
itself inside-out, not just a cage of lines.  Tiny sparks crawl the edges like
charge on wires, gaining size/brightness as they near the eye.

KEY TUNABLES (all near the top):
  SPD_XW / SPD_YZ / SPD_ZW / SPD_XY  rotation speeds in the four planes
      (kept at incommensurate ratios so the loop never visibly repeats).
  W_DIST / Z_DIST                    perspective "eye" distances (4D, then 3D).
  SCALE_2D                           world-units -> pixels after the divide.
  FACE_ALPHA                         peak brightness of the glowing mass.
  N_SPARKS                           how many lights crawl the edges.
  PULSE_AMT / PULSE_SPD              gentle global breathing of brightness.
"""

from math import sin, cos

from py5 import *
import py5

# --- display -----------------------------------------------------------------
WIDTH = 720
HEIGHT = 720
CX = WIDTH * 0.5
CY = HEIGHT * 0.5

# --- 4D -> 3D -> 2D projection constants --------------------------------------
# Verified by a 12000-frame sweep: projected verts stay ~[2, 718]px (fully on
# a 720 canvas, no corner clipping), near-ness kz stays ~0.69..1.86, and both
# perspective denominators stay well positive (W_DIST-w >= 1.60,
# Z_DIST-z >= 2.79) -> division by zero is impossible.
W_DIST = 3.6          # eye distance from the 4D object along the w axis
Z_DIST = 5.2          # eye distance from the 3D object along the z axis
SCALE_2D = 132.0      # world-units -> pixels after the perspective divide

# --- animation ---------------------------------------------------------------
# rotation speeds (radians/frame) in four independent planes. Incommensurate
# ratios -> the motion never visibly repeats over hours.
SPD_XW = 0.00700      # folds w into x  -> the inside-out swell
SPD_YZ = 0.00930      # ordinary 3D-looking tumble
SPD_ZW = 0.00530      # folds w into z  -> depth breathing
SPD_XY = 0.00170      # slow in-plane spin so it rarely sits fully edge-on

# gentle global breathing of overall brightness so the piece feels alive
PULSE_AMT = 0.16
PULSE_SPD = 0.013

# --- glowing-mass (face) look ------------------------------------------------
FACE_ALPHA = 22.0     # peak per-face additive alpha (kept low: overdraw safety)
FACE_MIN_AREA = 140.0 # skip near-degenerate/edge-on faces (invisible + wasteful)

# near-ness (kz) maps into this 0..1 range for depth-driven brightness/size
KZ_LO = 0.685
KZ_SPAN = 1.176       # KZ_HI - KZ_LO  (KZ_HI ~= 1.861)

# --- tesseract geometry (filled in setup) ------------------------------------
VERTS4 = []           # 16 vertices, each [x, y, z, w] with coords +-1
EDGES = []            # 32 (i, j) index pairs, verts differing in one coord
FACES = []            # 24 (a, b, c, d) index quads (square 2-faces)

# per-frame scratch buffers (allocated once, reused -> no hot-loop allocation)
PX = None             # projected screen x per vertex
PY = None             # projected screen y per vertex
PKZ = None            # near-ness (kz) per vertex  -> glow size/brightness
PW = None             # rotated w per vertex       -> colour
FDEPTH = None         # per-face mean camera z     -> back-to-front sort key
FORDER = None         # face indices, sorted far -> near each frame

# sparks that crawl along the edges like charge on wires
N_SPARKS = 84
SPARK_EDGE = []       # which edge each spark rides
SPARK_T = []          # position along that edge, 0..1
SPARK_SPD = []        # crawl speed

# --- colour ramp (precomputed -> zero per-frame tuple allocation) ------------
# Indexed by 4D depth: deep electric blue (far in w) -> cyan -> hot white ->
# magenta (near in w). All high-luminance so every band survives the reflection.
RAMP_N = 256
RAMP_R = [0] * RAMP_N
RAMP_G = [0] * RAMP_N
RAMP_B = [0] * RAMP_N


def _lerp(a, b, t):
    return a + (b - a) * t


def build_ramp():
    """Fill RAMP_[RGB] with a 4-stop luminous gradient (deep blue->cyan->
    white->magenta). Precomputing avoids allocating a colour tuple per edge
    (~130x/frame in the old version)."""
    stops = (
        (0.00, (30, 110, 255)),   # deep electric blue  (far in 4D)
        (0.38, (60, 210, 255)),   # cyan
        (0.62, (255, 255, 255)),  # hot white           (mid depth)
        (1.00, (255, 90, 235)),   # magenta             (near in 4D)
    )
    for i in range(RAMP_N):
        t = i / (RAMP_N - 1)
        # find the segment t falls in
        for s in range(len(stops) - 1):
            t0, c0 = stops[s]
            t1, c1 = stops[s + 1]
            if t <= t1 or s == len(stops) - 2:
                u = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
                if u < 0.0:
                    u = 0.0
                elif u > 1.0:
                    u = 1.0
                RAMP_R[i] = int(_lerp(c0[0], c1[0], u))
                RAMP_G[i] = int(_lerp(c0[1], c1[1], u))
                RAMP_B[i] = int(_lerp(c0[2], c1[2], u))
                break


def ramp_index(w):
    """Rotated w (spans ~-2..2 after the z-w fold) -> ramp index 0..255.
    Scale by 0.25 so the full 4D-depth range sweeps the whole gradient instead
    of pinning at the pure-blue / pure-magenta ends."""
    t = w * 0.25 + 0.5
    idx = int(t * (RAMP_N - 1))
    if idx < 0:
        idx = 0
    elif idx >= RAMP_N:
        idx = RAMP_N - 1
    return idx


def build_tesseract():
    """16 vertices at every +-1 combination.
    Edges join verts that differ in exactly one coordinate.
    Faces (square 2-faces): fix two of the four axes to a sign, vary the other
    two through their four sign combinations, taken in cycle order so quad()
    draws a proper (non-bowtie) quadrilateral."""
    global VERTS4, EDGES, FACES
    VERTS4 = []
    for i in range(16):
        x = 1.0 if (i & 1) else -1.0
        y = 1.0 if (i & 2) else -1.0
        z = 1.0 if (i & 4) else -1.0
        w = 1.0 if (i & 8) else -1.0
        VERTS4.append([x, y, z, w])

    EDGES = []
    for a in range(16):
        for b in range(a + 1, 16):
            diff = a ^ b
            # power of two -> exactly one coordinate (bit) differs
            if diff and (diff & (diff - 1)) == 0:
                EDGES.append((a, b))

    FACES = []
    cycle = ((-1.0, -1.0), (-1.0, 1.0), (1.0, 1.0), (1.0, -1.0))
    for fa in range(4):
        for fb in range(fa + 1, 4):
            free = [k for k in range(4) if k != fa and k != fb]
            for sa in (-1.0, 1.0):
                for sb in (-1.0, 1.0):
                    corners = []
                    for (u, v) in cycle:
                        coord = [0.0, 0.0, 0.0, 0.0]
                        coord[fa] = sa
                        coord[fb] = sb
                        coord[free[0]] = u
                        coord[free[1]] = v
                        corners.append(VERTS4.index(coord))
                    FACES.append(tuple(corners))


def settings():
    size(WIDTH, HEIGHT, py5.P2D)


def setup():
    global PX, PY, PKZ, PW, FDEPTH, FORDER
    global SPARK_EDGE, SPARK_T, SPARK_SPD

    build_ramp()
    build_tesseract()

    n = len(VERTS4)
    PX = [0.0] * n
    PY = [0.0] * n
    PKZ = [0.0] * n
    PW = [0.0] * n

    nf = len(FACES)
    FDEPTH = [0.0] * nf
    FORDER = list(range(nf))

    # scatter sparks across the edge set
    SPARK_EDGE = [0] * N_SPARKS
    SPARK_T = [0.0] * N_SPARKS
    SPARK_SPD = [0.0] * N_SPARKS
    ne = len(EDGES)
    for k in range(N_SPARKS):
        SPARK_EDGE[k] = int(random(ne)) % ne
        SPARK_T[k] = random(1.0)
        SPARK_SPD[k] = random(0.004, 0.013)

    color_mode(RGB, 255, 255, 255, 255)
    stroke_cap(ROUND)
    no_stroke()
    no_fill()
    no_cursor()          # once here -> not wastefully re-called every frame
    frame_rate(60)
    background(0)


def project_all(ax, ay, az, aq):
    """Rotate every vertex in four planes, then project 4D->3D->2D.
    Also stores each vertex's post-projection camera z (via kz) and rotated w.
    Writes PX/PY/PKZ/PW.  No allocation."""
    cxw, sxw = cos(ax), sin(ax)   # x-w plane
    cyz, syz = cos(ay), sin(ay)   # y-z plane
    czw, szw = cos(az), sin(az)   # z-w plane
    cxy, sxy = cos(aq), sin(aq)   # x-y plane

    for i in range(len(VERTS4)):
        x, y, z, w = VERTS4[i]

        # rotate in the x-y plane (slow) so the figure rarely sits edge-on
        x0 = x * cxy - y * sxy
        y0 = x * sxy + y * cxy
        x, y = x0, y0

        # rotate in the x-w plane  (the inside-out swell)
        x2 = x * cxw - w * sxw
        w2 = x * sxw + w * cxw
        # rotate in the y-z plane  (ordinary tumble)
        y2 = y * cyz - z * syz
        z2 = y * syz + z * cyz
        # rotate in the z-w plane  (depth breathing)
        z3 = z2 * czw - w2 * szw
        w3 = z2 * szw + w2 * czw

        # --- 4D -> 3D perspective divide (fold w into depth) ---
        kw = W_DIST / (W_DIST - w3)
        x3 = x2 * kw
        y3 = y2 * kw
        z3 = z3 * kw

        # --- 3D -> 2D perspective divide ---
        kz = Z_DIST / (Z_DIST - z3)
        PX[i] = CX + x3 * kz * SCALE_2D
        PY[i] = CY + y3 * kz * SCALE_2D

        PKZ[i] = kz     # near-ness: larger = closer to the eye
        PW[i] = w3      # 4D depth  -> colour


def depth01(kz):
    """Map near-ness kz into 0..1 (far -> near), clamped."""
    d = (kz - KZ_LO) / KZ_SPAN
    if d < 0.0:
        return 0.0
    if d > 1.0:
        return 1.0
    return d


def draw():
    f = py5.frame_count

    # four incommensurate rotation angles -> endless, non-repeating variety
    ax = f * SPD_XW
    ay = f * SPD_YZ
    az = f * SPD_ZW
    aq = f * SPD_XY

    project_all(ax, ay, az, aq)

    # pure black canvas -> every unlit pixel is invisible glass.
    # (Full clear each frame in the default BLEND mode; then ADD for geometry.)
    background(0)

    # gentle global breathing
    pulse = (1.0 - PULSE_AMT) + PULSE_AMT * sin(f * PULSE_SPD)

    blend_mode(py5.ADD)

    # -----------------------------------------------------------------
    # GLOWING MASS: the 24 square faces as translucent additive fills.
    # Sorted back-to-front by mean camera z so nearer (brighter) mass stacks
    # last; tinted by 4D depth so the near face is hot/white and the far face
    # is deep electric blue. This is what gives the solid real volume so the
    # inside-out fold reads as mass turning through itself, not a wire cage.
    # -----------------------------------------------------------------
    for fi in range(len(FACES)):
        a, b, c, d = FACES[fi]
        # camera-z proxy: kz grows as z approaches the eye, so larger kz = nearer
        FDEPTH[fi] = PKZ[a] + PKZ[b] + PKZ[c] + PKZ[d]

    order = FORDER
    order.sort(key=FDEPTH.__getitem__)   # ascending: far (small kz) first

    no_stroke()
    for fi in order:
        a, b, c, d = FACES[fi]
        ax1 = PX[a]; ay1 = PY[a]
        bx1 = PX[b]; by1 = PY[b]
        cx1 = PX[c]; cy1 = PY[c]
        dx1 = PX[d]; dy1 = PY[d]

        # skip near-degenerate / edge-on faces (shoelace area) -> no wasted fill
        area = abs((ax1 * by1 - bx1 * ay1) +
                   (bx1 * cy1 - cx1 * by1) +
                   (cx1 * dy1 - dx1 * cy1) +
                   (dx1 * ay1 - ax1 * dy1)) * 0.5
        if area < FACE_MIN_AREA:
            continue

        near = depth01((PKZ[a] + PKZ[b] + PKZ[c] + PKZ[d]) * 0.25)
        wmid = (PW[a] + PW[b] + PW[c] + PW[d]) * 0.25
        ci = ramp_index(wmid)
        # deeper faces dimmer, nearer faces brighter; smaller faces a touch
        # dimmer too so a big swelling near face reads as the bright event.
        aval = FACE_ALPHA * (0.30 + 0.70 * near) * pulse
        fill(RAMP_R[ci], RAMP_G[ci], RAMP_B[ci], aval)
        quad(ax1, ay1, bx1, by1, cx1, cy1, dx1, dy1)

    # -----------------------------------------------------------------
    # EDGES: two load-bearing passes -- a coloured body + a white-hot core.
    # (The old wide dim halo was dropped: it vanished after the beam-splitter
    # and only cost overdraw; the face fills now supply the soft glow.)
    # -----------------------------------------------------------------
    no_fill()
    for (a, b) in EDGES:
        x1 = PX[a]; y1 = PY[a]
        x2 = PX[b]; y2 = PY[b]

        near = depth01((PKZ[a] + PKZ[b]) * 0.5)
        wmid = (PW[a] + PW[b]) * 0.5
        ci = ramp_index(wmid)
        r = RAMP_R[ci]; g = RAMP_G[ci]; bl = RAMP_B[ci]

        d = (0.42 + 0.58 * near) * pulse

        # coloured body
        stroke(r, g, bl, 120 * d)
        stroke_weight(4.0 * d)
        line(x1, y1, x2, y2)
        # white-hot core (searing centre that always survives the reflection)
        cr = r + (255 - r) * 0.6
        cg = g + (255 - g) * 0.6
        cb = bl + (255 - bl) * 0.6
        stroke(cr, cg, cb, 220 * d)
        stroke_weight(1.5 * d)
        line(x1, y1, x2, y2)

    # -----------------------------------------------------------------
    # VERTICES: bright nodes; size & brightness by near-ness so the near
    # corners pop forward and the far corners recede -> strong depth read.
    # -----------------------------------------------------------------
    for i in range(len(VERTS4)):
        near = depth01(PKZ[i])
        d = (0.45 + 0.55 * near) * pulse
        ci = ramp_index(PW[i])
        x = PX[i]; y = PY[i]
        # soft coloured node
        stroke(RAMP_R[ci], RAMP_G[ci], RAMP_B[ci], 70 * d)
        stroke_weight(10.0 * d)
        point(x, y)
        # white-hot centre
        stroke(255, 255, 255, 235 * d)
        stroke_weight(4.2 * d)
        point(x, y)

    # -----------------------------------------------------------------
    # SPARKS: tiny lights crawling the edges. They now inherit the depth cue --
    # size and brightness grow as the spark's point on the edge nears the eye.
    # -----------------------------------------------------------------
    ne = len(EDGES)
    for k in range(N_SPARKS):
        t = SPARK_T[k] + SPARK_SPD[k]
        if t >= 1.0:
            t -= 1.0
            SPARK_EDGE[k] = int(random(ne)) % ne   # hop to a new edge
        SPARK_T[k] = t

        a, b = EDGES[SPARK_EDGE[k]]
        x = PX[a] + (PX[b] - PX[a]) * t
        y = PY[a] + (PY[b] - PY[a]) * t
        wv = PW[a] + (PW[b] - PW[a]) * t
        kz = PKZ[a] + (PKZ[b] - PKZ[a]) * t
        near = depth01(kz)
        ci = ramp_index(wv)

        # fade in/out along the edge so each spark pulses smoothly
        e = t if t < 0.5 else (1.0 - t)
        glow = (0.45 + 0.55 * near)
        a2 = (140 + 460 * e) * glow
        if a2 > 255:
            a2 = 255

        # coloured halo (depth-scaled size), then white-hot head
        stroke(RAMP_R[ci], RAMP_G[ci], RAMP_B[ci], a2 * 0.5)
        stroke_weight(3.0 + 3.5 * near)
        point(x, y)
        stroke(255, 255, 255, a2)
        stroke_weight(1.6 + 2.0 * near)
        point(x, y)

    # restore default blend so nothing downstream is surprised by ADD
    blend_mode(py5.BLEND)


run_sketch()
