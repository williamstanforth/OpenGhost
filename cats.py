"""
Siamese Cats — ANIME EDITION
=============================
Same living brain (stalk/wiggle/pounce/bat, loaf, groom, zoomies,
physics tail) — restyled as anime cel art:

  * Bold dark line art around every shape (two-pass outlined tail/legs)
  * Chibi proportions — oversized head, compact round body
  * Huge sparkling anime eyes (iris, pupil, two highlights)
  * The ω cat mouth, cheek blush marks
  * Emotion symbols: "!" when a cat spots the laser, hearts while
    batting it, "Zzz" drifting up from a loafing cat
  * Speed lines during zoomies

Tap / click = laser.  Space = pause.
"""

import py5
import random
import math

CANVAS_SIZE = 720
NUM_CATS = 3

# --- anime cel palette
BODY = (245, 235, 214)
SHADE = (216, 198, 172)      # hard cel shadow tone
POINT = (86, 64, 56)
POINT_SHADE = (62, 45, 40)
OUTLINE = (48, 34, 38)       # dark plum-brown line art
EYE = (110, 190, 255)
EYE_DEEP = (50, 110, 210)
INNER_EAR = (232, 168, 160)
BLUSH = (245, 160, 150)

LASER_LIFETIME = 300
OW = 2.5                      # outline weight


def ease(cur, target, k):
    return cur + (target - cur) * k


class Laser:
    def __init__(self):
        self.x = self.y = 0
        self.timer = 0

    def trigger(self, x, y):
        self.x, self.y = x, y
        self.timer = LASER_LIFETIME

    def active(self):
        return self.timer > 0

    def update_and_show(self):
        if not self.active():
            return
        self.timer -= 1
        self.x += random.uniform(-1.5, 1.5)
        self.y += random.uniform(-1.5, 1.5)
        fade = min(1.0, self.timer / 60)
        py5.no_stroke()
        py5.fill(255, 40, 40, 60 * fade)
        py5.circle(self.x, self.y, 26)
        py5.fill(255, 90, 90, 200 * fade)
        py5.circle(self.x, self.y, 10)
        py5.fill(255, 220, 220, 255 * fade)
        py5.circle(self.x, self.y, 4)


class Emote:
    """A floating anime emotion symbol that rises and fades."""

    def __init__(self, kind, x, y):
        self.kind = kind          # "!", "heart", "z"
        self.x = x + random.uniform(-4, 4)
        self.y = y
        self.life = 45

    def alive(self):
        return self.life > 0

    def update_and_show(self):
        self.life -= 1
        self.y -= 0.7
        a = min(1.0, self.life / 20) * 255
        py5.push_matrix()
        py5.translate(self.x, self.y)
        if self.kind == "!":
            py5.no_stroke()
            py5.fill(235, 60, 60, a)
            py5.rect(-3, -18, 6, 12, 3)
            py5.circle(0, 0, 6)
        elif self.kind == "heart":
            py5.no_stroke()
            py5.fill(240, 90, 130, a)
            py5.circle(-3, -3, 8)
            py5.circle(3, -3, 8)
            py5.triangle(-6.5, -1.5, 6.5, -1.5, 0, 7)
        elif self.kind == "z":
            py5.stroke(180, 190, 220, a)
            py5.stroke_weight(2)
            py5.line(-4, -4, 4, -4)
            py5.line(4, -4, -4, 4)
            py5.line(-4, 4, 4, 4)
            py5.no_stroke()
        py5.pop_matrix()


class Cat:
    def __init__(self):
        self.x = random.uniform(120, CANVAS_SIZE - 120)
        self.y = random.uniform(120, CANVAS_SIZE - 120)
        self.vx = self.vy = 0.0
        self.face = 1
        self.scale = random.uniform(0.85, 1.15)

        self.crouch = 0.0
        self.sit = 1.0
        self.loaf = 0.0
        self.bow = 0.0
        self.squash = 0.0
        self.head_pitch = 0.0

        self.state = "sit"
        self.prev_state = "sit"
        self.timer = random.randint(60, 240)
        self.tx, self.ty = self.x, self.y
        self.phase = random.uniform(0, math.tau)
        self.pause = 0
        self.pounce_t = 0
        self.pounce_from = (0, 0)
        self.blink = 0
        self.blink_timer = random.randint(90, 300)
        self.zzz_timer = 0

        self.tail = [[self.x - i * 5, self.y] for i in range(11)]

    # ------------------------------------------------------ behaviour
    def update(self, laser, emotes):
        gait_speed = 0.30 if self.state in ("walk", "stalk") else 0.55 if self.state == "zoom" else 0.10
        self.phase += gait_speed
        self._blink_tick()

        before = self.state
        if laser.active():
            self._hunt(laser)
        else:
            if self.state in ("stalk", "wiggle", "pounce", "bat"):
                self.state, self.timer = "sit", random.randint(150, 350)
            self._idle_life()

        # --- emotion triggers on state transitions
        head_y = self.y - 45 * self.scale
        if self.state == "stalk" and before not in ("stalk", "wiggle", "pounce", "bat"):
            emotes.append(Emote("!", self.x, head_y))
        if self.state == "bat" and random.random() < 0.06:
            emotes.append(Emote("heart", self.x + 20 * self.face, head_y + 10))
        if self.state == "loaf":
            self.zzz_timer -= 1
            if self.zzz_timer <= 0:
                emotes.append(Emote("z", self.x + 14 * self.face, head_y + 14))
                self.zzz_timer = random.randint(50, 90)

        self.prev_state = before
        self._physics()
        self._posture()
        self._tail_physics()

    def _blink_tick(self):
        self.blink_timer -= 1
        if self.blink_timer <= 0:
            self.blink = 8
            self.blink_timer = random.randint(90, 300)
        if self.blink > 0:
            self.blink -= 1

    def _hunt(self, laser):
        d = math.hypot(laser.x - self.x, laser.y - self.y)
        if self.state == "pounce":
            self._pounce_step()
            return
        if self.state == "bat":
            self.timer -= 1
            if d > 60:
                self.state = "stalk"
            return
        if self.state == "wiggle":
            self.timer -= 1
            if self.timer <= 0:
                self.state = "pounce"
                self.pounce_t = 0
                self.pounce_from = (self.x, self.y)
                self.tx, self.ty = laser.x, laser.y
            return
        self.state = "stalk"
        self.tx, self.ty = laser.x, laser.y
        if d < 45:
            self.state, self.timer = "bat", 30
        elif d < 150 and random.random() < 0.03:
            self.state, self.timer = "wiggle", random.randint(20, 34)

    def _pounce_step(self):
        self.pounce_t += 1 / 16
        t = self.pounce_t
        if t >= 1:
            self.state, self.timer = "bat", 40
            self.squash = 0.9
            return
        x0, y0 = self.pounce_from
        self.x = py5.lerp(x0, self.tx, t)
        self.y = py5.lerp(y0, self.ty, t) - math.sin(t * math.pi) * 55
        self.squash = -0.7
        if self.tx != x0:
            self.face = 1 if self.tx > x0 else -1

    def _idle_life(self):
        self.timer -= 1
        if self.state == "walk":
            self._steer(1.1)
            if math.hypot(self.tx - self.x, self.ty - self.y) < 10:
                self.timer = 0
        elif self.state == "zoom":
            self._steer(5.5)
            if math.hypot(self.tx - self.x, self.ty - self.y) < 20:
                self._new_target(70)
        if self.timer <= 0:
            self._pick_idle()

    def _pick_idle(self):
        roll = random.random()
        if roll < 0.30:
            self.state, self.timer = "sit", random.randint(180, 420)
        elif roll < 0.45:
            self.state, self.timer = "loaf", random.randint(240, 520)
        elif roll < 0.60:
            self.state, self.timer = "groom", random.randint(120, 240)
        elif roll < 0.70:
            self.state, self.timer = "stretch", random.randint(70, 110)
        elif roll < 0.78:
            self.state, self.timer = "look", random.randint(60, 140)
        elif roll < 0.96:
            self.state, self.timer = "walk", random.randint(220, 420)
            self._new_target(90)
        else:
            self.state, self.timer = "zoom", random.randint(90, 150)
            self._new_target(70)

    def _new_target(self, m):
        self.tx = random.uniform(m, CANVAS_SIZE - m)
        self.ty = random.uniform(m, CANVAS_SIZE - m)

    def _steer(self, speed):
        ang = math.atan2(self.ty - self.y, self.tx - self.x)
        self.vx = ease(self.vx, math.cos(ang) * speed, 0.08)
        self.vy = ease(self.vy, math.sin(ang) * speed, 0.08)

    def _physics(self):
        moving = self.state in ("walk", "zoom", "stalk")
        if self.state == "stalk":
            if self.pause > 0:
                self.pause -= 1
                self.vx = ease(self.vx, 0, 0.3)
                self.vy = ease(self.vy, 0, 0.3)
            else:
                self._steer(0.9)
                if random.random() < 0.02:
                    self.pause = random.randint(15, 45)
        elif not moving:
            self.vx = ease(self.vx, 0, 0.15)
            self.vy = ease(self.vy, 0, 0.15)
        if self.state != "pounce":
            self.x += self.vx * self.scale
            self.y += self.vy * self.scale
        self.x = max(60, min(CANVAS_SIZE - 60, self.x))
        self.y = max(60, min(CANVAS_SIZE - 60, self.y))
        if abs(self.vx) > 0.3:
            self.face = 1 if self.vx > 0 else -1

    def _posture(self):
        t_sit = 1.0 if self.state in ("sit", "look", "groom") else 0.0
        t_loaf = 1.0 if self.state == "loaf" else 0.0
        t_crouch = 1.0 if self.state in ("stalk", "wiggle") else 0.0
        t_bow = 1.0 if self.state == "stretch" else 0.0
        t_head = 0.55 if self.state == "groom" else 0.0
        k = 0.07
        self.sit = ease(self.sit, t_sit, k)
        self.loaf = ease(self.loaf, t_loaf, k)
        self.crouch = ease(self.crouch, t_crouch, k)
        self.bow = ease(self.bow, t_bow, 0.10)
        self.head_pitch = ease(self.head_pitch, t_head, 0.10)
        self.squash = ease(self.squash, 0.0, 0.12)

    def _tail_physics(self):
        s = self.scale
        rear_x = self.x - self.face * (24 - 9 * self.sit) * s
        rear_y = self.y + (2 - 8 * self.sit - 6 * self.loaf) * s
        self.tail[0][0] = rear_x
        self.tail[0][1] = rear_y
        excited = self.state in ("stalk", "wiggle", "bat", "zoom")
        amp = 3.5 if excited else 1.4
        spd = 1.0 if excited else 0.4
        n = len(self.tail)
        for i in range(1, n):
            px, py_ = self.tail[i - 1]
            wave = math.sin(self.phase * spd + i * 0.6) * amp
            ox = -self.face * 6 * s
            oy = (-0.6 * i + wave * (i / n)) * s
            self.tail[i][0] = ease(self.tail[i][0], px + ox, 0.35)
            self.tail[i][1] = ease(self.tail[i][1], py_ + oy, 0.35)

    # -------------------------------------------------------- drawing
    def _outlined(self, draw_fn):
        """Cel trick: draw once fat in outline colour, once in fill."""
        draw_fn(outline=True)
        draw_fn(outline=False)

    def _tail_draw(self):
        n = len(self.tail)
        c0 = py5.color(*BODY)
        c1 = py5.color(*POINT)
        py5.stroke_cap(py5.ROUND)
        # pass 1: outline
        py5.stroke(*OUTLINE)
        for i in range(1, n):
            t = i / (n - 1)
            py5.stroke_weight((9 - 6 * t) * self.scale + OW * 1.6)
            py5.line(self.tail[i - 1][0], self.tail[i - 1][1],
                     self.tail[i][0], self.tail[i][1])
        # pass 2: gradient fill
        for i in range(1, n):
            t = i / (n - 1)
            py5.stroke(py5.lerp_color(c0, c1, min(1.0, t * 1.5)))
            py5.stroke_weight((9 - 6 * t) * self.scale)
            py5.line(self.tail[i - 1][0], self.tail[i - 1][1],
                     self.tail[i][0], self.tail[i][1])
        py5.no_stroke()

    def _leg(self, hip_x, hip_y, ph, stride, ground, near):
        step = math.sin(ph) * stride
        lift = max(0.0, math.sin(ph + math.pi / 2)) * stride * 0.55
        paw_x, paw_y = hip_x + step, ground - lift
        py5.stroke_cap(py5.ROUND)
        # outline pass then colour pass
        for pass_outline in (True, False):
            if pass_outline:
                py5.stroke(*OUTLINE)
                w1, w2 = 8 + OW * 1.4, 8 + OW * 1.4
            else:
                py5.stroke(*(POINT if near else POINT_SHADE))
                w1, w2 = 8, 8
            py5.stroke_weight(w1)
            py5.line(hip_x, hip_y, paw_x, paw_y)
        py5.no_stroke()
        py5.fill(*(POINT if near else POINT_SHADE))
        py5.circle(paw_x, paw_y + 1, 9)

    def show(self):
        s = self.scale

        # speed lines when zooming — pure anime
        if self.state == "zoom":
            py5.stroke(255, 255, 255, 90)
            py5.stroke_weight(2)
            for i in range(4):
                off = i * 9 - 14
                py5.line(self.x - self.face * (34 + i * 12) * s, self.y + off,
                         self.x - self.face * (58 + i * 14) * s, self.y + off)
            py5.no_stroke()

        self._tail_draw()

        py5.push_matrix()
        py5.translate(self.x, self.y)
        py5.scale(self.face * s, s)
        sq = self.squash
        py5.scale(1 - 0.25 * sq, 1 + 0.35 * sq)

        sit, loaf, crouch, bow = self.sit, self.loaf, self.crouch, self.bow
        low = crouch * 9 + loaf * 8
        wig = math.sin(self.phase * 5) * 5 if self.state == "wiggle" else 0
        walking = self.state in ("walk", "zoom", "stalk")
        ground = 24 - low * 0.3
        stride = (9 if self.state == "zoom" else 6) * (1 if walking else 0)

        # ---- far legs
        if loaf < 0.5 and sit < 0.5:
            self._leg(-12, 8, self.phase + math.pi, stride, ground, near=False)
            self._leg(10, 8, self.phase + math.pi * 1.5, stride, ground, near=False)

        # ---- chibi body: one round mass, outlined, with a hard cel shadow
        sway = math.sin(self.phase) * (1.2 if walking else 0.2)
        py5.push_matrix()
        py5.translate(wig * 0.4, low * 0.4 + sway * 0.4)

        bw = 46 - 6 * crouch
        bh = (40 + 6 * sit - 8 * crouch - 6 * loaf)
        by = 4 - 4 * sit + low * 0.5 - 8 * bow * 0  # bow handled via head drop
        py5.stroke(*OUTLINE)
        py5.stroke_weight(OW)
        py5.fill(*BODY)
        py5.ellipse(-4, by, bw + 10 * loaf, bh)
        # cel shadow: hard-edged lower crescent
        py5.no_stroke()
        py5.fill(*SHADE)
        py5.arc(-4, by + 2, bw + 10 * loaf - 4, bh - 4,
                math.radians(20), math.radians(160), py5.CHORD)
        py5.pop_matrix()

        # ---- near legs
        if loaf < 0.5:
            if sit > 0.5:
                for lx in (4, 14):
                    py5.stroke(*OUTLINE)
                    py5.stroke_cap(py5.ROUND)
                    py5.stroke_weight(8 + OW * 1.4)
                    py5.line(lx, 6, lx, 20)
                    py5.stroke(*POINT)
                    py5.stroke_weight(8)
                    py5.line(lx, 6, lx, 20)
                py5.no_stroke()
                py5.fill(*POINT)
                py5.circle(4, 22, 9)
                py5.circle(14, 22, 9)
                if self.state == "groom":
                    lift = 12 + math.sin(self.phase * 4) * 4
                    py5.stroke(*OUTLINE)
                    py5.stroke_weight(8 + OW * 1.4)
                    py5.line(17, 10, 20, 10 - lift)
                    py5.stroke(*POINT)
                    py5.stroke_weight(8)
                    py5.line(17, 10, 20, 10 - lift)
                    py5.no_stroke()
            else:
                self._leg(-14, 8 - bow * 5, self.phase, stride, ground, near=True)
                self._leg(12, 8 + bow * 3, self.phase + math.pi * 0.5, stride, ground, near=True)

        # ---- chibi head (big!)
        head_bob = math.sin(self.phase + 0.8) * (1.5 if walking else 0.3)
        hx = 12 + 4 * bow
        hy = (-30 * sit - 18 * (1 - sit)) + low + bow * 12 + head_bob + 7 * loaf
        py5.push_matrix()
        py5.translate(hx, hy)
        py5.rotate(self.head_pitch +
                   (math.sin(self.phase * 0.9) * 0.22 if self.state == "look" else 0))

        # ears
        for side in (-1, 1):
            py5.stroke(*OUTLINE)
            py5.stroke_weight(OW)
            py5.fill(*POINT)
            py5.triangle(side * 5, -13, side * 17, -27, side * 15, -10)
            py5.no_stroke()
            py5.fill(*INNER_EAR)
            py5.triangle(side * 8, -14, side * 14.5, -22, side * 13.5, -12)

        # skull — big chibi round
        py5.stroke(*OUTLINE)
        py5.stroke_weight(OW)
        py5.fill(*BODY)
        py5.circle(0, -2, 38)
        py5.no_stroke()

        # soft-ish mask (two hard cel layers reads anime-correct)
        py5.fill(SHADE[0], SHADE[1], SHADE[2])
        py5.ellipse(8, 4, 20, 13)
        py5.fill(*POINT)
        py5.ellipse(10, 5, 13, 9)

        # blush marks
        py5.fill(*BLUSH)
        py5.ellipse(-9, 5, 7, 3.5)

        # ---- huge anime eyes
        if self.blink > 0 or loaf > 0.7:
            py5.stroke(*OUTLINE)
            py5.stroke_weight(2.5)
            py5.line(-8, -4, -1, -5)     # happy closed curves
            py5.line(5, -5, 12, -6)
            py5.no_stroke()
        else:
            hunt = self.state in ("stalk", "wiggle", "bat")
            pw = 6 if hunt else 3.5
            for ex in (-5, 8):
                py5.push_matrix()
                py5.translate(ex, -4)
                py5.stroke(*OUTLINE)
                py5.stroke_weight(1.8)
                py5.fill(*EYE)
                py5.ellipse(0, 0, 11, 13)               # big iris
                py5.no_stroke()
                py5.fill(*EYE_DEEP)
                py5.arc(0, 1, 10, 11, 0, math.pi, py5.CHORD)   # deep lower half
                py5.fill(20, 20, 35)
                py5.ellipse(0.5, 0.5, pw, 8)            # pupil
                py5.fill(255)
                py5.circle(-2.5, -3, 4)                 # big sparkle
                py5.circle(2.5, 2.5, 1.8)               # small sparkle
                py5.pop_matrix()

        # nose + the ω anime cat mouth
        py5.fill(*OUTLINE)
        py5.triangle(13, 3, 17, 3, 15, 5.5)
        py5.no_fill()
        py5.stroke(*OUTLINE)
        py5.stroke_weight(1.6)
        py5.arc(13.2, 7.5, 4.5, 3.5, 0, math.pi)
        py5.arc(17.2, 7.5, 4.5, 3.5, 0, math.pi)
        py5.no_stroke()

        # whiskers — clean anime strokes
        py5.stroke(*OUTLINE)
        py5.stroke_weight(1.2)
        py5.line(18, 2, 30, -1)
        py5.line(18, 5, 31, 5)
        py5.no_stroke()
        py5.pop_matrix()

        # ---- batting paw
        if self.state == "bat":
            swat = abs(math.sin(self.phase * 6)) * 16
            py5.stroke(*OUTLINE)
            py5.stroke_cap(py5.ROUND)
            py5.stroke_weight(8 + OW * 1.4)
            py5.line(18, 6, 26, 6 - swat)
            py5.stroke(*POINT)
            py5.stroke_weight(8)
            py5.line(18, 6, 26, 6 - swat)
            py5.no_stroke()
            py5.fill(*POINT)
            py5.circle(26, 5 - swat, 9)

        py5.pop_matrix()


cats = []
laser = None
emotes = []
paused = False


def settings():
    py5.size(CANVAS_SIZE, CANVAS_SIZE)
    # ornament: py5.full_screen()


def setup():
    global cats, laser
    py5.frame_rate(30)
    cats = [Cat() for _ in range(NUM_CATS)]
    laser = Laser()


def draw():
    global emotes
    py5.background(0)
    if not paused:
        for c in cats:
            c.update(laser, emotes)
    laser.update_and_show()
    for c in sorted(cats, key=lambda c: c.y):
        c.show()
    emotes = [e for e in emotes if e.alive()]
    for e in emotes:
        e.update_and_show()


def mouse_pressed():
    laser.trigger(py5.mouse_x, py5.mouse_y)


def key_pressed():
    global paused
    if py5.key == " ":
        paused = not paused


py5.run_sketch()