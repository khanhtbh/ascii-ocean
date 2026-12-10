#!/usr/bin/env python3
"""Big ASCII sea creatures drifting through your terminal, with a school of fish passing by.
n: creature   s: style   c: colour   b: background   h: hide menu   q / Esc: quit

The jellyfish, manta and sea turtle are ported from ascii-animals / ascii-chrome-theme
(MIT, see LICENSE-ascii-animals); the whale and lionfish are drawn in the same way. The world is in square px: each
terminal cell is CW x CH px, split into 2x4 subpixels (one per braille dot) for supersampling.
"""
import math
import os
import random
import select
import sys
import termios
import time
import tty

TAU, M32 = math.tau, 0xFFFFFFFF
CW, CH, SUB = 8, 16, 4  # px per cell; subpixels are SUB x SUB px, 2 across and 4 down
STEP, MAX_STEPS = 1 / 60, 4
SNOW_AREA = 9000  # px² of water per speck of marine snow

# glyph: dense glyphs, like the video; lit: colour blocks with bright glyphs, like
# ascii-browser-theme; dots: dithered braille dots
STYLES = ("glyph", "lit", "dots")
COLOURS = {  # creature colours, name: (deep, bright)
    "pink": ((150, 40, 120), (255, 190, 235)),
    "teal": ((10, 110, 104), (150, 245, 228)),
    "blue": ((36, 104, 200), (156, 210, 255)),
    "violet": ((96, 52, 190), (214, 176, 255)),
    "amber": ((130, 84, 30), (250, 205, 120)),
    "coral": ((170, 50, 40), (255, 180, 150)),
    "slate": ((44, 70, 120), (176, 200, 235)),
}
BACKGROUNDS = {
    "paper": (246, 246, 243),
    "sand": (236, 226, 204),
    "black": (0, 0, 0),
    "night": (6, 8, 16),
    "ocean": (4, 28, 46),
}
SNOW_INK = ((96, 104, 120), (214, 222, 236))  # neutral, so the creature stands out
SCHOOL_INK = ((70, 92, 110), (200, 222, 236))  # silver fish
RAMP = "`'.:;tos%X$8@"
SPARKLES = ((255, 255, 255), (228, 246, 255), (200, 244, 255))
BIT = ((0x01, 0x08), (0x02, 0x10), (0x04, 0x20), (0x40, 0x80))  # braille dot of subpixel [y][x]
THRESH = [[(b + 0.5) / 16 for b in row] for row in ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))]


def hash3(x, y, z):
    """Port of the upstream Math.imul hash -> [0, 1); stable, so textures don't flicker."""
    h = (int(x) * 374761393 ^ int(y) * 668265263 ^ int(z) * 1442695041) & M32
    h = ((h ^ (h >> 13)) * 1274126177) & M32
    return (h ^ (h >> 16)) / 4294967296


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def frac(x):
    return x - math.floor(x)


def smoothstep(e0, e1, x):
    t = clamp((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, f):
    return tuple(clamp(int(x + (y - x) * f + 0.5), 0, 255) for x, y in zip(a, b))


def to_segment(px, py, ax, ay, bx, by):
    """Distance from (px, py) to segment a-b, and how far along it (0-1) the nearest point is."""
    sx, sy = bx - ax, by - ay
    t = clamp(((px - ax) * sx + (py - ay) * sy) / (sx * sx + sy * sy or 1), 0, 1)
    return math.hypot(px - ax - sx * t, py - ay - sy * t), t


class Grid:
    """Per-cell coverage, accumulated from subpixel samples; styles turn it into glyphs."""

    def __init__(self, cols, rows):
        n = cols * rows
        self.cols, self.rows = cols, rows
        self.cov, self.dots, self.lit, self.n = [0] * n, [0] * n, [0] * n, [0] * n  # bitmasks, counts
        self.sum, self.hint, self.key = [0.0] * n, [""] * n, [0] * n
        self.who, self.layer = [0] * n, 0  # which layer (snow, school, creature) last drew each cell

    def mark(self, x, y, v, hint):
        """A point feature (tentacle, frill, speck): always lights its braille dot."""
        gx, gy = int(x // SUB), int(y // SUB)
        c, r = gx >> 1, gy >> 2
        if 0 <= c < self.cols and 0 <= r < self.rows:
            i, b = r * self.cols + c, BIT[gy & 3][gx & 1]
            self.cov[i] |= b
            self.dots[i] |= b
            self.sum[i] += v
            self.n[i] += 1
            self.hint[i], self.key[i] = hint, (c * 73856093 ^ r * 19349663) & M32
            self.who[i] = self.layer

    def line(self, x0, y0, x1, y1, v):
        a = math.atan2(y1 - y0, x1 - x0) % math.pi
        glyph = "-" if a < math.pi / 8 or a >= 7 * math.pi / 8 else "\\" if a < 3 * math.pi / 8 else "|" if a < 5 * math.pi / 8 else "/"
        steps = max(1, math.ceil(math.hypot(x1 - x0, y1 - y0) / (SUB * 0.7)))
        for s in range(1, steps + 1):
            self.mark(x0 + (x1 - x0) * s / steps, y0 + (y1 - y0) * s / steps, v, glyph)

    def shape(self, x0, y0, heading, S, reach, sample, box=None):
        """Sample every subpixel within reach; sample(u, v) -> (value, glyphs, lit) or None.
        box = (u min, u max, |v| max) in body units lets whole cells that can't hit be skipped."""
        hc, hs = math.cos(heading) / S, math.sin(heading) / S
        R, cols, g = reach * S, self.cols, CW * 0.9 / S
        m = 0.5 * math.hypot(CW, CH) / S  # half a cell's diagonal
        bu0, bu1, bv = box or (-reach, reach, reach)
        bu0, bu1, bv = bu0 - m, bu1 + m, bv + m
        cov, dots, lit, n, tot, hint, key = self.cov, self.dots, self.lit, self.n, self.sum, self.hint, self.key
        who, layer = self.who, self.layer
        for r in range(max(0, int((y0 - R) // CH)), min(self.rows - 1, int((y0 + R) // CH)) + 1):
            for c in range(max(0, int((x0 - R) // CW)), min(cols - 1, int((x0 + R) // CW)) + 1):
                dx, dy = (c + 0.5) * CW - x0, (r + 0.5) * CH - y0
                u, v = dx * hc + dy * hs, dy * hc - dx * hs
                if u < bu0 or u > bu1 or abs(v) > bv:
                    continue
                i, got = r * cols + c, 0  # got: 0 none yet, 1 a soft hit, 2 a lit hit
                for sy in range(4):
                    gy = 4 * r + sy
                    dy, bits, th = (gy + 0.5) * SUB - y0, BIT[sy], THRESH[gy & 3]
                    for sx in (0, 1):
                        gx = 2 * c + sx
                        dx = (gx + 0.5) * SUB - x0
                        u, v = dx * hc + dy * hs, dy * hc - dx * hs
                        res = sample(u, v)
                        if res is None:
                            continue
                        val, glyphs, is_lit = res
                        cov[i] |= bits[sx]
                        if val > th[gx & 3]:  # ordered dither: brighter material lights more dots
                            dots[i] |= bits[sx]
                        tot[i] += val
                        n[i] += 1
                        lit[i] += is_lit
                        if got < 1 + is_lit:  # glyph texture anchored to the body, so it rides along
                            got, hint[i], who[i] = 1 + is_lit, glyphs, layer
                            key[i] = int(hash3(math.floor(u / g + 0.5), math.floor(v / g + 0.5), 1) * M32)


def angle_diff(a, b):
    """Shortest signed turn from a to b."""
    return (b - a + math.pi) % TAU - math.pi


class Swimmer:
    """Shared motion: a stroke gives thrust, the heading eases toward a course that changes every
    so often, plus a slow wander; the camera follows."""
    rate, scale, lead, colour = 0.42, 1.0, 0.0, "teal"  # stroke Hz, size, camera lead s, default colour
    center = 0.0  # body u (along the heading) kept at the middle of the screen
    reach = math.pi  # how far from straight up a course may point; pi = any direction

    def __init__(self):
        self.x = self.y = self.vx = self.vy = 0.0  # body, world px
        self.cx = self.cy = self.cvx = self.cvy = 0.0  # camera
        self.svx = self.svy = 0.0  # velocity averaged over a few seconds, for the camera's lead
        self.course = -math.pi / 2 + random.uniform(-self.reach, self.reach)
        self.target, self.next_turn = self.course, random.uniform(8, 16)
        self.heading, self.spin, self.phase, self.t = self.course, 0.0, 0.0, 0.0

    def new_course(self):
        """A fresh direction, clearly different from the current one."""
        while True:
            c = -math.pi / 2 + random.uniform(-self.reach, self.reach)
            if abs(angle_diff(self.course, c)) > 0.7:
                return c

    def stroke(self, S):
        """Update the pose for self.phase; return forward thrust, px/s²."""
        raise NotImplementedError

    def after(self, dt, S):
        pass

    def steer(self, t, dt):
        """Turn toward the course; return the share of a stroke that moves it across the screen.
        Every 12-24 s it sets off on a new course; the course turns at most 0.25 rad/s, and the
        heading follows it on a critically damped spring, so turns ease in and out."""
        if t > self.next_turn:
            self.target, self.next_turn = self.new_course(), t + random.uniform(12, 24)
        self.course += clamp(angle_diff(self.course, self.target) * 0.4, -0.25, 0.25) * dt
        want = self.course + 0.3 * math.sin(t * 0.11) + 0.15 * math.sin(t * 0.27 + 1.7)
        self.spin += (0.5 * angle_diff(self.heading, want) - 1.4 * self.spin) * dt
        self.heading += self.spin * dt
        return 1.0

    def step(self, dt, S):
        t = self.t = self.t + dt
        self.phase += dt * TAU * self.rate * (1 + 0.08 * math.sin(t * 0.07))  # a beat that drifts a little
        thrust = self.stroke(S) * self.steer(t, dt)  # the forward speed this stroke drives toward, px/s
        # Water: light drag along the body, so it glides; heavy drag across it, so it carves its
        # turns instead of skidding sideways.
        hc, hs = math.cos(self.heading), math.sin(self.heading)
        fwd, lat = self.vx * hc + self.vy * hs, self.vy * hc - self.vx * hs
        fwd += (thrust - fwd) * dt
        lat -= lat * min(1.0, 4.0 * dt)
        self.vx, self.vy = fwd * hc - lat * hs, fwd * hs + lat * hc
        self.x += self.vx * dt
        self.y += self.vy * dt
        # Camera on a soft spring, aimed ahead by the *averaged* velocity: leading by the raw
        # velocity would pull the camera forward on every stroke and hide the creature's surge.
        k = min(1.0, 0.4 * dt)
        self.svx += (self.vx - self.svx) * k
        self.svy += (self.vy - self.svy) * k
        self.cvx += ((self.x + self.svx * self.lead - self.cx) * 0.6 - 1.5 * self.cvx) * dt
        self.cvy += ((self.y + self.svy * self.lead - self.cy) * 0.6 - 1.5 * self.cvy) * dt
        self.cx += self.cvx * dt
        self.cy += self.cvy * dt
        self.after(dt, S)


class Side(Swimmer):
    """Seen side-on, as a diver sees it: back up, facing left or right and pitching a little. It
    turns round by yawing, foreshortening to a sliver as it faces the camera. course and target
    are pitches here (rad, - is nose up); yaw is 0 facing right, pi facing left."""
    reach = 0.3  # the most the course pitches nose up or down

    def __init__(self):
        super().__init__()
        self.course = self.target = self.pitch = random.uniform(-self.reach, self.reach)
        self.yaw = self.goal = random.choice((0.0, math.pi))
        self.yaw_v = 0.0
        self.heading = self.pitch if self.yaw == 0 else math.pi - self.pitch

    def steer(self, t, dt):
        if t > self.next_turn:  # a new pitch, and more often than not the other way round
            self.target, self.next_turn = random.uniform(-self.reach, self.reach), t + random.uniform(12, 24)
            if random.random() < 0.6:
                self.goal = math.pi - self.goal
        self.course += clamp((self.target - self.course) * 0.4, -0.25, 0.25) * dt
        want = self.course + self.reach * (0.4 * math.sin(t * 0.11) + 0.2 * math.sin(t * 0.27 + 1.7))
        self.spin += (0.5 * (want - self.pitch) - 1.4 * self.spin) * dt
        self.pitch += self.spin * dt
        self.yaw_v += (0.8 * (self.goal - self.yaw) - 1.8 * self.yaw_v) * dt  # critically damped
        self.yaw += self.yaw_v * dt
        cy, cp, sp = math.cos(self.yaw), math.cos(self.pitch), math.sin(self.pitch)
        self.heading = math.atan2(sp, cy * cp)  # where it is going, as seen on screen
        return math.hypot(cy * cp, sp)  # side-on it crosses the screen; mid-turn it mostly doesn't

    def pose(self):
        """(screen angle, scale along the body): negative scale mirrors it to face left."""
        k = math.cos(self.yaw)
        k = math.copysign(max(abs(k), 0.3), k)  # end-on it still reads as a body
        return self.pitch * k, k

    def at(self, X, Y, S, u, v):
        a, k = self.pose()
        u *= k
        return X + (u * math.cos(a) - v * math.sin(a)) * S, Y + (u * math.sin(a) + v * math.cos(a)) * S

    def shape(self, g, X, Y, S, reach, body, box):
        a, k = self.pose()
        u0, u1, bv = box
        g.shape(X, Y, a, S, reach, lambda u, v: body(u / k, v), (min(u0 * k, u1 * k), max(u0 * k, u1 * k), bv))


CONTRACT = 0.35  # jelly: contraction takes 35% of the beat, the rest is a long relax
U0 = -0.04  # where the bell's margin sits, body units


def roots(sq):
    """(u, v, segment length, segments) for each strand: 8 thin tentacles, then 4 oral arms."""
    b = 0.3 * (1 - 0.2 * sq)
    for n in range(8):
        yield U0 - 0.02, (n / 7 - 0.5) * 2 * b * 0.6, 1.2 * (0.75 + 0.35 * hash3(1, n, 4)) / 14, 14
    for n in range(4):
        yield U0, (n / 3 - 0.5) * 0.11, 0.85 * (0.8 + 0.3 * hash3(1, n, 7)) / 26, 26


class Jelly(Swimmer):
    """A bell that pulses and coasts, trailing tentacles and frilly oral arms."""
    center, colour = -0.1, "pink"  # centred just below the bell: the tentacles may run off-screen, the bell must not
    reach = 1.4  # seen side-on, so it never swims bell-down

    def __init__(self):
        super().__init__()
        self.squeeze = 0.0
        self.chains, self.S = None, 0.0  # per strand: [points, previous points], world px

    def stroke(self, S):
        # Ease in to a squeeze, then a long eased relax; thrust follows the contraction as a
        # soft hump, with a slight drift back while the bell refills.
        p = frac(self.phase / TAU)
        if p < CONTRACT:  # sin² humps: thrust starts and ends with zero slope, so no jolts
            self.squeeze = 0.5 - 0.5 * math.cos(math.pi * p / CONTRACT)
            return 0.55 * S * math.sin(math.pi * p / CONTRACT) ** 2
        q = (p - CONTRACT) / (1 - CONTRACT)
        self.squeeze = 0.5 + 0.5 * math.cos(math.pi * q)
        return -0.06 * S * math.sin(math.pi * q) ** 2

    def after(self, dt, S):
        # Strands: Verlet points with water drag, a weak pull back to trailing straight behind,
        # and a current that ripples down them; then re-spaced root-to-tip so they never stretch.
        t, hc, hs = self.t, math.cos(self.heading), math.sin(self.heading)

        def world(u, v):
            return self.x + (u * hc - v * hs) * S, self.y + (u * hs + v * hc) * S

        strands = list(roots(self.squeeze))
        if self.chains is None or self.S != S:
            self.S = S
            self.chains = []
            for u, v, L, n in strands:
                pts = [world(u - k * L, v) for k in range(n + 1)]
                self.chains.append([pts, pts[:]])
        damp, dt2 = math.exp(-2.0 * dt), dt * dt
        for s, ((u, v, L, n), (pts, old)) in enumerate(zip(strands, self.chains)):
            pts[0] = old[0] = world(u, v)
            seg = L * S
            for k in range(1, n + 1):
                f = k / n
                x, y = pts[k]
                rx, ry = world(u - k * L, v * (1 - 0.3 * f))
                pull = 3.0 * (1 - 0.75 * f)  # tips are floppier than roots
                wave = 0.35 * S * f * math.sin(t * 0.9 - k * 0.3 + s * 1.3)
                ax = (rx - x) * pull - hs * wave
                ay = (ry - y) * pull + hc * wave
                ox, oy = old[k]
                old[k] = (x, y)
                pts[k] = (x + (x - ox) * damp + ax * dt2, y + (y - oy) * damp + ay * dt2)
            for k in range(1, n + 1):
                (px, py), (x, y) = pts[k - 1], pts[k]
                d = math.hypot(x - px, y - py) or 1e-9
                pts[k] = (px + (x - px) / d * seg, py + (y - py) / d * seg)

    def draw(self, g, ox, oy, S):
        sq, t = self.squeeze, self.t
        a, b, u0 = 0.32 * (1 + 0.14 * sq), 0.3 * (1 - 0.12 * sq), U0
        for s, (pts, _) in enumerate(self.chains or ()):
            n = len(pts) - 1
            if s < 8:  # hair-thin tentacles
                for k in range(1, n + 1):
                    (x0, y0), (x1, y1) = pts[k - 1], pts[k]
                    g.line(x0 + ox, y0 + oy, x1 + ox, y1 + oy, 0.55 * (1 - 0.6 * k / n))
                continue
            for k in range(1, n + 1):  # oral arms: twisting ribbons, ruffled edges around a dim core
                f = k / n
                (x0, y0), (x, y) = pts[k - 1], pts[k]
                d = math.hypot(x - x0, y - y0) or 1e-9
                w = 0.055 * S * (1 - 0.5 * f) * math.cos(f * 9 + s * 1.3 + t * 0.6) / d
                nx, ny = (y0 - y) * w, (x - x0) * w
                x, y = x + ox, y + oy
                g.mark(x, y, 0.5 * (1 - 0.4 * f), ":" if k % 3 else "|")
                for side in (-1, 1):
                    g.mark(x + nx * side, y + ny * side, 0.8 * (1 - 0.4 * f), "{}~§"[(k + s + (side > 0)) % 4])

        # The bell, lit from within, in a faint halo that glows softly with each pulse.
        flash = sq * sq * (3 - 2 * sq)
        light = 0.8 + 0.08 * sq + 0.25 * flash
        h2 = (1.3 * (1 + 0.18 * flash)) ** 2
        halo = (0.12 + 0.15 * flash, ".", False)
        lobe, rim = (min(1, 0.85 * light), "o", True), (min(1, 0.95 * light), ":;", True)
        dot, rib = (min(1, light), ".'", True), (min(1, 0.85 * light), "|", True)

        def bell(u, v):
            du, dv = (u - u0) / a, v / b
            r2 = du * du + dv * dv
            margin = u0 - 0.04 * dv * dv
            if r2 > 1 or u < margin:  # scalloped lobes hanging just off the margin, else halo
                if abs(dv) <= 1 and margin - 0.04 <= u <= margin and u > margin - 0.04 * math.sin(frac((dv + 1) * 5.5) * math.pi):
                    return lobe
                return halo if r2 < h2 and u > u0 - 0.08 else None
            if r2 > 0.7744:  # 0.88²
                return rim
            if du > 0.3:  # a dusting of white dots over the crown
                gu, gv = math.floor(du * 11 + 0.5), math.floor(dv * 13 + 0.5)
                if (du * 11 - gu) ** 2 + (dv * 13 - gv) ** 2 < 0.1024 and hash3(gu, gv, 1) > 0.45:
                    return dot
            if r2 > 0.1225 and frac(math.atan2(dv, du) / math.pi * 6) < 0.1:  # radial ribs
                return rib
            m = clamp(du, 0, 1)
            return (min(1, (0.4 + 0.45 * m) * (0.75 + 0.25 * max(m, r2)) * light), " .", True)

        g.shape(self.x + ox, self.y + oy, self.heading, S, 0.6, bell)


class Manta(Swimmer):
    """Seen from below as it glides overhead, the way divers meet one: a broad diamond of wing
    that flies by undulation, the tips lifting a beat after the roots, a pale belly with its own
    pattern of dark spots, five pairs of gill slits, a wide mouth between unrolled cephalic fins,
    dusky wing margins and a whip of a tail."""
    rate, scale, lead, center, colour = 0.3, 1.25, 2.5, -0.1, "slate"

    def stroke(self, S):
        return S * (0.1 + 0.08 * (0.5 + 0.5 * math.sin(self.phase)) ** 2)  # each downstroke a gentle surge

    def draw(self, g, ox, oy, S):
        ph = self.phase
        head = self.heading + 0.03 * math.sin(ph)
        bank = clamp(self.spin * 0.3, -0.06, 0.06)  # it banks a little into its turns
        hc, hs = math.cos(head), math.sin(head)
        X, Y = self.x + ox, self.y + oy

        def at(u, v):
            return X + (u * hc - v * hs) * S, Y + (u * hs + v * hc) * S

        g.line(*at(-0.24, 0), *at(-0.62, 0.04 * math.sin(ph - 1.5)), 0.4)
        light = 0.85 + 0.15 * math.cos(ph)
        dark, slit, edge = (0.25, "%#", True), (0.2, "|", True), (min(1, 0.85 * light), ":;", True)

        def body(u, v):
            av = abs(v)
            if av > 0.5 or not -0.33 < u < 0.31:  # outside the wing's bounding box
                return None
            if ((u - 0.23) / 0.075) ** 2 + ((av - 0.075) / 0.02) ** 2 <= 1:  # cephalic fins, unrolled to feed
                return dark
            if 0.17 < u < 0.195 and av < 0.06:  # the wide mouth between them
                return dark
            q0 = min(1, av / 0.5)  # wing wave: the outer wing lifts later and higher, foreshortening it
            lift = (math.sin(ph - q0 * 1.6) * 0.22 + (bank if v > 0 else -bank)) * smoothstep(0.1, 1, q0)
            q = av / (1 - lift * lift / 0.22) / 0.5  # foreshortened smoothly, lifted up or down
            if q > 1:
                return None
            lead = 0.2 * (1 - q ** 1.5) - 0.06 * q  # leading edge curves back, trailing edge straighter
            trail = -0.26 * (1 - q) ** 0.9 - 0.06 * q
            du = u - lift * 0.08
            if du > lead or du < trail:
                return None
            if 0.05 < av < 0.11 and -0.03 < u < 0.13:  # five pairs of gill slits, shorter toward the tail
                i = round((0.11 - u) / 0.03)
                if i < 5 and abs(u - 0.11 + 0.03 * i) < 0.006 and av < 0.11 - 0.006 * i:
                    return slit
            if av < 0.14 and -0.2 < u < 0.04:  # belly spots, unique to each manta
                gu, gv = u / 0.035, v / 0.035
                cu, cv = math.floor(gu), math.floor(gv)
                if hash3(cu, cv, 5) > 0.8 and (gu - cu - 0.5) ** 2 + (gv - cv - 0.5) ** 2 < 0.06:
                    return dark
            if q > 0.8 or du - trail < 0.02:  # dusky margins and trailing edge
                return dark if q > 0.9 else (0.45, ":", True)
            if lead - du < 0.03:  # lit edge where the wing curls toward the light
                return edge
            return (min(1, (0.75 + 0.2 * max(0.0, -lift)) * light), ".:", True)

        g.shape(X, Y, head, S, 0.6, body, box=(-0.33, 0.31, 0.5))


def sweep(phase):
    """Turtle flipper angle (0 straight out, + swept back): a slow power stroke, then a quicker
    recovery, both eased so the flippers slow to a stop before reversing."""
    p = frac(phase / TAU)
    e = 0.5 - 0.5 * math.cos(math.pi * (p / 0.6 if p < 0.6 else (p - 0.6) / 0.4))
    return -0.35 + 1.45 * e if p < 0.6 else 1.1 - 1.45 * e


class Turtle(Swimmer):
    """Seen from above: a teardrop carapace of scutes, a scaled head, long front flippers rowing
    in slow power strokes, and small rear flippers that steer."""
    rate, scale, lead, colour = 0.3, 1.0, 2.5, "amber"

    def stroke(self, S):
        p = frac(self.phase / TAU)
        return S * (0.03 + 0.14 * (math.sin(p / 0.6 * math.pi) ** 2 if p < 0.6 else 0))  # power, then glide

    def draw(self, g, ox, oy, S):
        a = sweep(self.phase)
        tip_u, tip_v = 0.12 - math.sin(a) * 0.42, 0.16 + math.cos(a) * 0.42
        rears = []  # the rear flippers steer: the one on the inside of a turn swings out
        for side in (-1, 1):
            rear = 0.6 + 0.25 * math.sin(self.phase + 1) - clamp(side * self.spin * 2.5, -0.5, 0.5)
            rears.append((-0.2 - math.sin(rear) * 0.14, 0.1 + math.cos(rear) * 0.14))
        rear_u, rear_v = min(r[0] for r in rears), max(r[1] for r in rears)
        min_w = CW * 0.5 / S
        light = 0.9 + 0.1 * math.cos(self.phase)
        seam, rim, skin_dark = (0.15, "#%", True), (0.45, ":;", True), (0.3, "%#", True)
        scute, ring, scute_light = (0.65 * light, ".:", True), (0.75 * light, ":", True), (0.9 * light, ". ", True)
        skin = (0.6 * light, ".:", True)
        m = max(min_w, 0.077)  # flipper bounding boxes, for a cheap reject before the distance maths
        fb = (min(0.12, tip_u) - m, max(0.12, tip_u) + m, min(0.13, tip_v) - m, max(0.13, tip_v) + m)
        rb = (rear_u - m, -0.2 + 0.14 + m, 0.1 - 0.14 - m, rear_v + m)

        def body(u, v):
            if u * u + v * v > 0.3844:  # 0.62², nothing reaches further
                return None
            av = abs(v)
            if ((u - 0.34) / 0.085) ** 2 + (av / 0.065) ** 2 <= 1:  # head, a mosaic of scales
                return skin_dark if frac(u * 40) < 0.2 or frac(av * 40 + 0.5) < 0.2 else skin
            if ((u - 0.26) / 0.06) ** 2 + (av / 0.05) ** 2 <= 1:
                return skin
            cu = (u + 0.02) / 0.27  # carapace: a teardrop, broad in front
            if abs(cu) <= 1:
                half = 0.2 * math.sqrt(1 - cu * cu) * (1 if cu > 0 else 0.85 + 0.15 * (1 + cu))
                if av < half:
                    r = av / max(half, 1e-3)
                    if r > 0.86 or abs(cu) > 0.9:
                        return seam if frac((cu + 1) * 6 + r) < 0.12 else rim
                    cell = frac((cu + 0.9) / 1.8 * (5 if r < 0.32 else 4) + (0 if r < 0.32 else 0.15))
                    if abs(r - 0.32) < 0.05 or cell < 0.08:  # a centre row of five, four either side
                        return seam
                    mid = 1 - abs(cell - 0.5) * 2  # lighter toward the middle, with growth rings
                    return scute_light if mid > 0.55 else ring if frac(mid * 3) < 0.25 else scute
            if fb[0] < u < fb[1] and fb[2] < av < fb[3]:  # front flippers: long rowing blades
                d, t = to_segment(u, av, 0.12, 0.13, tip_u, tip_v)
                if d < max(min_w, 0.065 * (1 - t) ** 0.6 + 0.012):
                    return skin_dark if t > 0.75 or frac(t * 6) < 0.15 else skin
            if rb[0] < u < rb[1] and rb[2] < av < rb[3]:  # rear flippers: short paddles
                d, t = to_segment(u, av, -0.2, 0.1, *rears[v > 0])
                if d < max(min_w, 0.04 * (1 - t) + 0.012):
                    return skin
            return None

        g.shape(self.x + ox, self.y + oy, self.heading, S, 0.62, body, box=(-0.4, 0.43, 0.6))


class Whale(Side):
    """A humpback passing a diver, side-on: a long body dark above and pale below, knobs along
    the head, a throat of long grooves, a small dorsal fin on its hump, a very long white
    flipper that rows slowly, and a tail stock that flexes up and down behind a steady head,
    the flukes showing more of themselves as they tilt."""
    rate, scale, lead, colour = 0.16, 1.0, 3.0, "blue"

    def stroke(self, S):
        return S * (0.06 + 0.04 * (0.5 + 0.5 * math.sin(self.phase)))

    def draw(self, g, ox, oy, S):
        ph = self.phase
        light = 0.9 + 0.1 * math.cos(ph)
        bend = clamp(self.spin * 0.25, -0.04, 0.04)  # the body curves as it pitches
        tilt = abs(math.cos(ph - 2))  # flukes edge-on at the ends of the beat, tilted mid-stroke
        row = 0.95 + 0.25 * math.sin(ph + 1)  # the flipper sweeps back and forth, hanging down and back
        tip_u, tip_v = 0.2 - math.sin(row) * 0.34, 0.06 + math.cos(row) * 0.34
        fb = (min(0.2, tip_u) - 0.05, max(0.2, tip_u) + 0.05, 0.01, max(0.06, tip_v) + 0.05)
        fin, fin_tip = (min(1, 0.95 * light), ":.", True), (0.5, ":", True)
        fluke, fluke_edge = (0.45 * light, ".:", True), (0.8 * light, ":;", True)
        scar, knob, eye, rim = (0.9, ".'", True), (0.85, "o", True), (0.06, "@", True), (0.75 * light, ":;", True)
        groove, line = (0.35, "-", True), (0.1, "-", True)

        def body(u, v):
            k = max(0.0, 0.2 - u) / 0.62  # 0 ahead of mid-body, 1 at the root of the flukes
            vb = v - (0.05 * math.sin(ph - k * 2) + bend) * k * k
            if fb[0] < u < fb[1] and fb[2] < vb < fb[3]:  # flipper, knobbly along its leading edge
                d, t = to_segment(u, vb, 0.2, 0.06, tip_u, tip_v)
                if d < 0.036 * (1 - t) ** 0.5 + 0.008 + 0.006 * max(0.0, math.sin(t * 30)):
                    return fin_tip if t > 0.9 else fin
            if -0.42 < u < 0.5:
                if u > 0.08:
                    w = 0.12 * math.sqrt(max(0.0, 1 - ((u - 0.08) / 0.42) ** 2))
                else:
                    w = 0.02 + 0.1 * (1 - ((0.08 - u) / 0.5) ** 1.6)
                top, bottom = -0.85 * w - 0.035 * max(0.0, min((u + 0.16) / 0.07, (-0.06 - u) / 0.03)), 1.05 * w
                if top < vb < bottom:
                    e = (vb - top) / (bottom - top)  # 0 along the back, 1 along the belly
                    if (u - 0.29) ** 2 + ((vb + 0.005) / 0.8) ** 2 < 0.012 ** 2:
                        return eye
                    if u > 0.3 and abs(vb - 0.03 * (0.5 - u) / 0.2) < 0.006:  # the long arc of the mouth
                        return line
                    if u > 0.3 and e < 0.3:  # tubercles: knobs along the top of the head
                        gu, gv = math.floor(u * 60 + 0.5), math.floor(vb * 60 + 0.5)
                        if (u * 60 - gu) ** 2 + (vb * 60 - gv) ** 2 < 0.08 and hash3(gu, gv, 2) > 0.5:
                            return knob
                    if e > 0.6 and -0.02 < u < 0.47:  # throat grooves running back from the chin
                        return groove if frac(vb * 70) < 0.3 else (0.9 * light, ".:", True)
                    if e < 0.1:  # light from above catching the back
                        return rim
                    gu, gv = u / 0.05, vb / 0.05  # pale scars on a jittered grid
                    cu, cv = math.floor(gu), math.floor(gv)
                    if e < 0.55 and hash3(cu, cv, 3) > 0.75 and (gu - cu - 0.5) ** 2 + (gv - cv - 0.5) ** 2 < 0.05:
                        return scar
                    return (min(1, (0.3 + 0.55 * smoothstep(0.4, 0.75, e)) * light), " .", True)
            du = -0.42 - u
            if 0 <= du < 0.14 and abs(vb) < 0.008 + 0.06 * tilt * du / 0.14:  # flukes, foreshortened
                return fluke_edge if du > 0.11 else fluke
            return None

        self.shape(g, self.x + ox, self.y + oy, S, 0.65, body, (-0.58, 0.5, 0.45))


class Lionfish(Side):
    """Hovering side-on over the reef, as divers find one: a deep body in bold vertical bands, a
    crown of long venomous spines, two huge feathery pectoral fans that breathe open and shut
    with their rays rippling, tentacles over the eye, and a rounded striped tail that sculls."""
    rate, scale, lead, colour = 0.35, 1.1, 2.0, "coral"
    reach = 0.15  # it hangs nearly level

    def stroke(self, S):
        return S * (0.03 + 0.03 * (0.5 + 0.5 * math.sin(self.phase)))

    def draw(self, g, ox, oy, S):
        ph, t = self.phase, self.t
        X, Y = self.x + ox, self.y + oy
        fore = 0.75 + 0.25 * math.cos(ph)  # the tail turns edge-on as it sculls
        a0, a1, n = -0.5, -0.5 + 2.1 * (0.8 + 0.2 * math.sin(ph)), 10  # fans open and close
        band_l, band_d, eye = (0.9, ":.", True), (0.3, "%#", True), (0.04, "@", True)
        ray_l, ray_d = (0.85, ":", True), (0.35, ";", True)
        mem_l, mem_d = (0.28, ".", False), (0.16, "'", False)

        def fan(u, v):
            dx, dy = u - 0.06, v - 0.03  # rooted behind the gill, spreading back and down
            r2 = dx * dx + dy * dy
            if r2 > 0.1296:
                return None, 0
            r = math.sqrt(r2)
            x = (math.atan2(dy, -dx) - a0) / (a1 - a0)
            if not 0 <= x <= 1:
                return None, 0
            L = 0.36 * (0.65 + 0.35 * math.sin(math.pi * x))
            x = x * (n - 1) + 0.25 * math.sin(t * 1.1 + r * 9)  # rays ripple like feathers
            off = abs(x - math.floor(x + 0.5))
            if off < 0.13 and r < L:
                return (ray_l if frac(r / L * 5) < 0.55 else ray_d), 1
            if r < L * (1 - 0.45 * off):  # membrane scalloped in between
                return (mem_l if frac(r / L * 5) < 0.55 else mem_d), 0
            return None, 0

        def body(u, v):
            f, is_ray = fan(u, v)
            if is_ray:  # the near fan's rays lie over the body
                return f
            if -0.2 < u < 0.27:
                d = 0.1 * math.sqrt(max(0.0, 1 - ((u - 0.03) / 0.24) ** 2))
                if -1.1 * d < v < 0.9 * d:
                    if (u - 0.17) ** 2 + (v + 0.025) ** 2 < 0.018 ** 2:
                        return eye
                    return band_d if frac((u - 0.3 * v) * 16) < 0.45 else band_l
            if -0.2 < u < -0.08:  # soft dorsal and anal fins, ahead of the tail
                h = 0.05 * (1 - abs(u + 0.14) / 0.06)
                if -0.07 - h < v < 0.06 + h:
                    return ray_l if frac(u * 60) < 0.3 else mem_l
            du = (-0.2 - u) / fore
            if 0 < du < 0.16:  # tail: a rounded fan of banded rays
                r = math.hypot(du, v)
                if r < 0.16 and abs(v) < 0.025 + 0.9 * du:
                    if frac(math.atan2(v, du) * 7) < 0.25:
                        return ray_l if frac(r * 22) < 0.5 else ray_d
                    return mem_l
            return f

        self.shape(g, X, Y, S, 0.55, body, (-0.38, 0.3, 0.42))
        for i in range(13):  # the spines: long, raked back, each swaying on its own
            f = i / 12
            u = 0.14 - 0.24 * f
            top = -0.11 * math.sqrt(max(0.0, 1 - ((u - 0.03) / 0.24) ** 2))
            L = 0.1 + 0.12 * math.sin(math.pi * (0.15 + 0.85 * f))
            sway = 0.02 * math.sin(t * 1.4 + i * 0.9)
            g.line(*self.at(X, Y, S, u, top), *self.at(X, Y, S, u - 0.06 + sway, top - L), 0.75)
        g.line(*self.at(X, Y, S, 0.17, -0.045), *self.at(X, Y, S, 0.2, -0.11 + 0.01 * math.sin(t * 2)), 0.6)  # tentacle
        for s in (0.0, 0.025):  # pelvic fins, trailing down and back
            g.line(*self.at(X, Y, S, 0.08 + s, 0.07), *self.at(X, Y, S, -0.02 + s, 0.17 + 0.01 * math.sin(t + s * 40)), 0.6)


CREATURES = {"jellyfish": Jelly, "manta": Manta, "turtle": Turtle, "whale": Whale, "lionfish": Lionfish}


def size(W, H, c):
    return min(0.7 * H, 0.8 * W) * c.scale


def draw_snow(g, W, H, c):
    """Marine snow, sliding past at different depths as the creature swims."""
    t = c.t
    for i in range(round(W * H / SNOW_AREA)):
        depth = 0.3 + 0.7 * hash3(i, 6, 1)
        x = (hash3(i, 1, 1) * W - c.cx * depth * 0.5 + math.sin(t * 0.25 + i) * 6) % W
        y = (hash3(i, 2, 1) * H - c.cy * depth * 0.5 - t * (3 + 9 * hash3(i, 3, 1))) % H
        twinkle = 0.5 + 0.5 * math.sin(t * (0.8 + 1.6 * hash3(i, 4, 1)) + i)
        g.mark(x, y, depth * (0.25 + 0.35 * twinkle), "*" if hash3(i, 5, 1) > 0.92 else ".")


def draw_school(g, W, H, F, t, n=9, period=30.0, crossing=18.0):
    """Every `period` seconds a small school of fish drifts across, each fish swishing its tail."""
    cycle = math.floor(t / period)
    p = (t - cycle * period) / crossing
    if p > 1:
        return
    d = 1 if hash3(cycle, 1, 9) < 0.5 else -1
    tilt = (hash3(cycle, 3, 9) - 0.5) * 0.3
    v = (W + 10 * F) / crossing
    travel = p * crossing * v
    x0, y0 = (-5 * F + travel) if d > 0 else (W + 5 * F - travel), H * (0.15 + 0.7 * hash3(cycle, 2, 9))
    for i in range(n):
        # Each fish surges and drops back a little in the school and bobs gently; it faces the
        # way it is actually moving, and its tail beats faster while it surges.
        x = x0 + d * ((hash3(i, 4, 9) - 0.5) * 6 * F + 0.8 * F * math.sin(t * 0.7 + i))
        y = y0 + (hash3(i, 5, 9) - 0.5) * 4 * F + tilt * travel + 0.3 * F * math.sin(t * 1.3 + i * 1.7)
        dx = d * (v + 0.56 * F * math.cos(t * 0.7 + i))
        dy = tilt * v + 0.39 * F * math.cos(t * 1.3 + i * 1.7)
        sw = math.sin(t * 5 + 1.2 * math.sin(t * 0.7 + i) + i * 2.1)  # phase-modulated: beat 4.2-5.8 rad/s
        head = math.atan2(dy, dx) + 0.03 * sw  # the head yaws only slightly against the tail

        def fish(u, v, sw=sw):
            v -= sw * 0.12 * (max(0.0, -u) / 0.5) ** 2  # the tail swishes more than the head
            if -0.45 < u < 0.5:
                half = 0.15 * math.sqrt(max(0.0, 1 - ((u - 0.02) / 0.48) ** 2))
                if abs(v) < half:
                    return (0.95, ":", True) if abs(v) < 0.3 * half else (0.6, ".:", True)
            k = (-0.4 - u) / 0.3
            return (0.5, "~", True) if 0 <= k <= 1 and abs(v) < 0.03 + 0.16 * k else None

        g.shape(x, y, head, F, 0.8, fish)


def render(g, style, colour, background, t, label):
    bg = BACKGROUNDS[background]
    light = 0.3 * bg[0] + 0.59 * bg[1] + 0.11 * bg[2] > 128
    # Per layer: (deep, bright, ink, faint ink). Ink is whichever tone reads against the background.
    pens = [(d, b, d if light else b, mix(bg, d if light else b, 0.3)) for d, b in (SNOW_INK, SCHOOL_INK, COLOURS[colour])]
    cov, dots, lit, n, tot, hint, key, who = g.cov, g.dots, g.lit, g.n, g.sum, g.hint, g.key, g.who
    out, cols = ["\x1b[?2026h\x1b[1m"], g.cols
    for r in range(g.rows):
        out.append("\x1b[%d;1H" % (r + 1))
        cb = cf = None
        for i in range(r * cols, (r + 1) * cols):
            b, f, ch = bg, cf, " "
            if cov[i]:
                avg, k = tot[i] / n[i], key[i]
                deep, bright, ink, faint = pens[who[i]]
                if style == "glyph":  # more material = denser glyph, stronger ink
                    d = avg * (cov[i].bit_count() / 8) ** 0.35
                    if d > 0.05:
                        roll = hash3(k, math.floor(t * 2.4 + k % 997 / 97), 7)  # slow, staggered shimmer
                        ch = RAMP[clamp(int(d * len(RAMP)) + int(roll * 3) - 1, 0, len(RAMP) - 1)]
                        f = mix(faint, ink, d)
                elif style == "lit":  # deep block of the colour, bright glyph on top
                    c, s = mix(deep, bright, avg), hint[i]
                    if lit[i] >= 5:
                        b = tuple(int(x * 0.55) for x in c)
                        sparkle = hash3(k, math.floor(t * 2.4 + k % 997 / 97), 7) < 0.1
                        f = SPARKLES[k % 3] if sparkle else tuple(min(255, int(x * 1.05 + 50)) for x in c)
                        ch = s[(k >> 8) % len(s)]
                    elif lit[i]:  # soft anti-aliased edge
                        e = ":;" if cov[i].bit_count() >= 4 else ".',`"
                        ch, f = e[(k >> 8) % len(e)], mix(bg, c, 0.2 + 0.08 * cov[i].bit_count())
                    else:
                        ch, f = s[(k >> 8) % len(s)], mix(bg, c, 0.35 + 0.65 * avg)
                elif dots[i]:
                    ch, f = chr(0x2800 + dots[i]), mix(bg, ink, 0.35 + 0.65 * avg)
                if ch == " ":
                    f = cf
            if b != cb:
                out.append("\x1b[48;2;%d;%d;%dm" % b)
                cb = b
            if f != cf:
                out.append("\x1b[38;2;%d;%d;%dm" % f)
                cf = f
            out.append(ch)
    if label:
        out.append("\x1b[%d;3H\x1b[22m\x1b[48;2;%d;%d;%dm" % (g.rows, *bg))
        out.append("\x1b[38;2;%d;%d;%dm%s · %s · %s on %s   n creature  s style  c colour  b background  h hide  q quit" % (
            *mix(bg, pens[2][2], 0.5), label, style, colour, background))
    out.append("\x1b[?2026l")
    return "".join(out)


def frame(c, cols, rows, style, colour=None, background="paper", label=""):
    W, H = cols * CW, rows * CH
    g = Grid(cols, rows)
    draw_snow(g, W, H, c)
    g.layer = 1
    draw_school(g, W, H, min(0.7 * H, 0.8 * W) * 0.11, c.t)
    g.layer = 2
    S = size(W, H, c)
    k = c.center * S  # keep the creature's visual middle centred whichever way it faces
    c.draw(g, W * 0.5 - c.cx - k * math.cos(c.heading), H * 0.5 - c.cy - k * math.sin(c.heading), S)
    return render(g, style, colour or c.colour, background, c.t, label)


def main():
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    names, colours, backgrounds = list(CREATURES), list(COLOURS), list(BACKGROUNDS)
    ni, si, bi = 0, STYLES.index("dots"), backgrounds.index("night")
    creature = CREATURES[names[ni]]()
    ci = colours.index("violet")
    show = True  # the status line with the current settings and keys
    sys.stdout.write("\x1b[?1049h\x1b[?25l")
    try:
        tty.setcbreak(fd)
        last, acc = time.monotonic(), 0.0
        while True:
            now = time.monotonic()
            dt, last = min(0.1, now - last), now
            cols, rows = os.get_terminal_size()
            acc, steps = acc + dt, 0
            while acc >= STEP and steps < MAX_STEPS:  # fixed timestep: same motion at any frame rate
                creature.step(STEP, size(cols * CW, rows * CH, creature))
                acc, steps = acc - STEP, steps + 1
            if steps == MAX_STEPS:
                acc = 0.0
            sys.stdout.write(frame(creature, cols, rows, STYLES[si], colours[ci], backgrounds[bi], names[ni] if show else ""))
            sys.stdout.flush()
            if select.select([fd], [], [], max(0.0, STEP - (time.monotonic() - now)))[0]:
                key = os.read(fd, 32)
                if key in (b"q", b"\x1b"):
                    break
                if b"n" in key:
                    ni = (ni + key.count(b"n")) % len(names)
                    creature = CREATURES[names[ni]]()
                    ci = colours.index(creature.colour)  # each creature starts in its own colour
                si = (si + key.count(b"s")) % len(STYLES)
                ci = (ci + key.count(b"c")) % len(colours)
                bi = (bi + key.count(b"b")) % len(backgrounds)
                show ^= key.count(b"h") % 2 == 1
    except KeyboardInterrupt:
        pass
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
        sys.stdout.write("\x1b[0m\x1b[?25h\x1b[?1049l")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
