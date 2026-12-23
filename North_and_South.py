#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
North_and_South: BORDER WAR — SINGLE-FILE (HD) EDITION

An original strategy / action game in the spirit of the 16-bit classics, in a single file.
Contents: the game engine (North_and_South.py), the modern interface
(North_and_South_modern.py) and the high-resolution graphics (North_and_South_hd.py).

 - turn-based campaign on a fictional frontier (16 provinces, railway, gold)
 - real-time battles: infantry, cavalry, artillery; wagon chase mini-game
 - modern UI: zoom, drag to move, odds of winning, recruitment cards, saving
 - HD map and anti-aliased figures; all graphics, sound and music generated from code

Running (no other file needed):
    pip install pygame-ce
    python North_and_South.py
"""
import array
import io
import json
import math
import random
import sys
import threading
from pathlib import Path

import pygame


# ##############################################################################
# PART 1 — GAME ENGINE (original edition)
# ##############################################################################

W, H = 320, 200
MAP_H = 168
TITLE = "North & South: Border War"

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GOLD = (250, 210, 70)
YELLOW = (255, 240, 90)
RED = (220, 60, 50)
SKIN = (232, 184, 140)
BOOT = (36, 24, 16)
BELT = (44, 32, 20)
WOOD = (110, 72, 36)
STEEL = (196, 202, 210)
HORSE = (124, 78, 42)
HORSED = (78, 46, 24)

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]

FACTIONS = [
    dict(name="Blue Alliance", short="BLUE", hat=(26, 34, 96), coat=(50, 80, 186), coatd=(30, 50, 124),
         pants=(120, 150, 210), trim=(232, 200, 90), land=((112, 160, 104), (100, 148, 124)),
         ui=(90, 130, 230)),
    dict(name="Grey League", short="GREY", hat=(92, 92, 98), coat=(152, 152, 158), coatd=(106, 106, 114),
         pants=(186, 172, 128), trim=(206, 62, 50), land=((184, 170, 112), (168, 154, 104)),
         ui=(180, 180, 186)),
]

# name, x, y, initial owner, railway station, capital, terrain
PROVS = [
    ("Frosthold", 58, 24, 0, False, True, "plain"),
    ("Silver Cape", 128, 20, 0, True, False, "plain"),
    ("Ravenstone", 196, 24, 0, False, False, "hills"),
    ("Windmill", 252, 34, 0, False, False, "plain"),
    ("Pine Ridge", 26, 62, 0, False, False, "forest"),
    ("Lead Hill", 92, 62, 0, True, False, "hills"),
    ("Ironfield", 158, 60, 0, True, False, "plain"),
    ("Mistshore", 222, 68, 0, False, False, "forest"),
    ("Sun Valley", 36, 106, 1, False, False, "plain"),
    ("Cottonfield", 102, 108, 1, True, False, "plain"),
    ("Copper Hill", 166, 104, 1, True, False, "hills"),
    ("Salt Marsh", 232, 108, 1, False, False, "swamp"),
    ("Marshville", 28, 146, 1, False, False, "swamp"),
    ("Southport", 92, 146, 1, True, False, "plain"),
    ("Stone Quarry", 152, 144, 1, False, False, "hills"),
    ("Dusthold", 210, 142, 1, False, True, "plain"),
]
RAILS = [(0, 1), (1, 6), (6, 10), (10, 15), (5, 6), (5, 9), (9, 13), (9, 10)]

CAPS = (16, 8, 4)                      # infantry, cavalry, cannon / army
RECRUIT = [("Infantry", 0, 3, 8), ("Cavalry", 1, 2, 10), ("Artillery", 2, 1, 12)]
UNIT_VALUE = (1.0, 1.6, 2.6)


def clamp(v, a, b):
    return a if v < a else b if v > b else v


def lerp(a, b, t):
    return a + (b - a) * t


def lerpc(c1, c2, t):
    return (int(lerp(c1[0], c2[0], t)), int(lerp(c1[1], c2[1], t)), int(lerp(c1[2], c2[2], t)))


def shade(c, d):
    return (clamp(c[0] + d, 0, 255), clamp(c[1] + d, 0, 255), clamp(c[2] + d, 0, 255))


# ---------------------------------------------------------------- noise
def _h(ix, iy, seed):
    n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def vnoise(x, y, seed=0):
    ix, iy = math.floor(x), math.floor(y)
    fx, fy = x - ix, y - iy
    sx, sy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = _h(ix, iy, seed), _h(ix + 1, iy, seed)
    c, d = _h(ix, iy + 1, seed), _h(ix + 1, iy + 1, seed)
    return lerp(lerp(a, b, sx), lerp(c, d, sx), sy)


# ---------------------------------------------------------------- text / UI
def opaque_surface(size):
    """Opaque surface without an alpha channel (XRGB), regardless of the display format.

    A plain pygame.Surface(size) inherits the window's pixel format. On macOS this is ARGB, so after
    drawing translucent images onto it the surface's alpha would be 0 and the finished image invisible."""
    return pygame.Surface(size, 0, 32, (0xFF0000, 0xFF00, 0xFF, 0))


_fonts = {}


def font(size):
    f = _fonts.get(size)
    if f is None:
        f = _fonts[size] = pygame.font.Font(None, size)
    return f


def text(surf, s, x, y, col=WHITE, size=16, shadow=BLACK, align="left"):
    f = font(size)
    img = f.render(s, False, col)
    if align == "center":
        x -= img.get_width() // 2
    elif align == "right":
        x -= img.get_width()
    if shadow:
        surf.blit(f.render(s, False, shadow), (x + 1, y + 1))
    surf.blit(img, (x, y))
    return img.get_width()


def outlined_title(surf, s, cx, y, size, top, bottom):
    f = font(size)
    white = f.render(s, False, WHITE).convert_alpha()
    w, h = white.get_size()
    grad = pygame.Surface((w, h), pygame.SRCALPHA)
    for yy in range(h):
        t = yy / max(1, h - 1)
        t = round(t * 5) / 5  # banded, "copper"-style gradient
        grad.fill(lerpc(top, bottom, t) + (255,), (0, yy, w, 1))
    grad.blit(white, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    dark = f.render(s, False, (20, 12, 8))
    x = cx - w // 2
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (2, 2), (1, 2), (2, 1)):
        surf.blit(dark, (x + dx, y + dy))
    surf.blit(grad, (x, y))


DIGITS = {
    "0": ("111", "101", "101", "101", "111"), "1": ("010", "110", "010", "010", "111"),
    "2": ("111", "001", "111", "100", "111"), "3": ("111", "001", "111", "001", "111"),
    "4": ("101", "101", "111", "001", "001"), "5": ("111", "100", "111", "001", "111"),
    "6": ("111", "100", "111", "101", "111"), "7": ("111", "001", "010", "010", "010"),
    "8": ("111", "101", "111", "101", "111"), "9": ("111", "101", "111", "001", "111"),
}


def tiny_number(surf, n, x, y, col=WHITE, bg=BLACK):
    s = str(n)
    w = len(s) * 4 + 1
    pygame.draw.rect(surf, bg, (x - 1, y - 1, w + 1, 7))
    for i, ch in enumerate(s):
        for yy, row in enumerate(DIGITS[ch]):
            for xx, c in enumerate(row):
                if c == "1":
                    surf.set_at((x + i * 4 + xx, y + yy), col)
    return w


def bevel(surf, rect, base=(150, 150, 158), pressed=False, light=None, dark=None):
    r = pygame.Rect(rect)
    surf.fill(base, r)
    light = light or shade(base, 70)
    dark = dark or shade(base, -80)
    a, b = (dark, light) if pressed else (light, dark)
    pygame.draw.line(surf, a, r.topleft, (r.right - 1, r.top))
    pygame.draw.line(surf, a, r.topleft, (r.left, r.bottom - 1))
    pygame.draw.line(surf, b, (r.left, r.bottom - 1), (r.right - 1, r.bottom - 1))
    pygame.draw.line(surf, b, (r.right - 1, r.top), (r.right - 1, r.bottom - 1))


def copper(surf, rect, stops, band=2):
    r = pygame.Rect(rect)
    for y in range(r.top, r.bottom, band):
        t = (y - r.top) / max(1, r.height - 1)
        for i in range(len(stops) - 1):
            t0, c0 = stops[i]
            t1, c1 = stops[i + 1]
            if t0 <= t <= t1:
                col = lerpc(c0, c1, (t - t0) / max(1e-6, t1 - t0))
                break
        else:
            col = stops[-1][1]
        surf.fill(col, (r.left, y, r.width, band))


class Button:
    def __init__(self, rect, label, cb, size=16, enabled=None):
        self.rect = pygame.Rect(rect)
        self.label, self.cb, self.size = label, cb, size
        self.enabled = enabled or (lambda: True)

    def draw(self, surf, mouse):
        en = self.enabled()
        hov = en and self.rect.collidepoint(mouse)
        base = (184, 150, 96) if hov else (150, 120, 80) if en else (100, 92, 84)
        bevel(surf, self.rect, base, pressed=hov and pygame.mouse.get_pressed()[0])
        text(surf, self.label, self.rect.centerx, self.rect.centery - font(self.size).get_height() // 2 + 1,
             WHITE if en else (170, 160, 150), self.size, (40, 26, 10), "center")


class Dialog:
    def __init__(self, title, lines, buttons, width=220):
        self.title, self.lines = title, lines
        h = 24 + len(lines) * 11 + 26
        self.rect = pygame.Rect(0, 0, width, h)
        self.rect.center = (W // 2, MAP_H // 2)
        n = len(buttons)
        bw = (width - 12 - (n - 1) * 4) // n
        self.buttons = []
        for i, (label, cb) in enumerate(buttons):
            r = (self.rect.left + 6 + i * (bw + 4), self.rect.bottom - 22, bw, 16)
            self.buttons.append(Button(r, label, cb, 14))

    def handle(self, e):
        """(True, cb) if the dialog should be closed."""
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for b in self.buttons:
                if b.rect.collidepoint(e.pos) and b.enabled():
                    return True, b.cb
        if e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                return True, self.buttons[0].cb
            if e.key == pygame.K_ESCAPE:
                return True, self.buttons[-1].cb
        return False, None

    def draw(self, surf, mouse):
        sh = pygame.Surface((W, H), pygame.SRCALPHA)
        sh.fill((0, 0, 0, 90))
        surf.blit(sh, (0, 0))
        bevel(surf, self.rect, (122, 96, 64))
        inner = self.rect.inflate(-6, -6)
        pygame.draw.rect(surf, (60, 40, 22), inner, 1)
        bevel(surf, (self.rect.left + 3, self.rect.top + 3, self.rect.width - 6, 14), (60, 44, 90))
        text(surf, self.title, self.rect.centerx, self.rect.top + 5, GOLD, 16, BLACK, "center")
        for i, ln in enumerate(self.lines):
            text(surf, ln, self.rect.centerx, self.rect.top + 22 + i * 11, (250, 240, 220), 14, (40, 26, 10),
                 "center")
        for b in self.buttons:
            b.draw(surf, mouse)


# ---------------------------------------------------------------- sound
class Audio:
    def __init__(self):
        self.ok = False
        self.sounds = {}
        self.music = None
        self.music_on = True
        self.music_ch = None
        self.want_music = False
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(22050, -16, 1, 512)
            info = pygame.mixer.get_init()
            if info:
                self.rate, self.chans = info[0], info[2]
                pygame.mixer.set_num_channels(28)
                self.ok = True
        except Exception:
            self.ok = False
        if self.ok:
            self._build()
            threading.Thread(target=self._build_music, daemon=True).start()

    def _sound(self, data):
        arr = array.array("h")
        for v in data:
            iv = int(clamp(v, -1.0, 1.0) * 30000)
            arr.append(iv)
            if self.chans == 2:
                arr.append(iv)
        return pygame.mixer.Sound(buffer=arr.tobytes())

    def _noise(self, dur, lp, decay, extra=None, seed=1):
        rnd = random.Random(seed)
        r = self.rate
        y = 0.0
        out = []
        for i in range(int(r * dur)):
            t = i / r
            y += (rnd.uniform(-1, 1) - y) * lp
            v = y * math.exp(-t * decay) * min(1.0, t / 0.002)
            if extra:
                v += extra(t)
            out.append(v)
        return out

    def _notes(self, notes, wave="tri", vol=0.5, gap=0.02):
        r = self.rate
        out = []
        for midi, dur in notes:
            f = 440 * 2 ** ((midi - 69) / 12)
            n = int(r * dur)
            for i in range(n):
                t = i / r
                ph = (t * f * (1 + 0.004 * math.sin(t * 30))) % 1.0
                if wave == "tri":
                    s = 4 * abs(ph - 0.5) - 1
                else:
                    s = 1.0 if ph < 0.3 else -1.0
                env = min(1.0, t / 0.01) * (1.0 if t < dur - gap else max(0.0, (dur - t) / gap))
                out.append(s * vol * env)
        return out

    def _build(self):
        S = self._sound
        self.sounds["shot"] = S(self._noise(0.22, 0.55, 20, lambda t: 0.35 * math.sin(6.283 * 95 * t) * math.exp(-t * 30), 3))
        self.sounds["boom"] = S(self._noise(1.0, 0.07, 4.5, lambda t: 0.7 * math.sin(6.283 * (52 - t * 20) * t) * math.exp(-t * 5), 5))
        self.sounds["clash"] = S([(0.3 * (math.sin(6.283 * 1870 * t) + math.sin(6.283 * 2630 * t) + 0.6 * math.sin(6.283 * 3420 * t)) * math.exp(-t * 26))
                                  for t in (i / self.rate for i in range(int(self.rate * 0.25)))])
        self.sounds["click"] = S([(0.25 if (i // 9) % 2 else -0.25) for i in range(int(self.rate * 0.03))])
        self.sounds["thud"] = S([0.8 * math.sin(6.283 * (110 - 200 * t) * t) * math.exp(-t * 16)
                                 for t in (i / self.rate for i in range(int(self.rate * 0.25)))])
        self.sounds["coin"] = S(self._notes([(84, 0.06), (91, 0.16)], "sq", 0.25))
        self.sounds["fanfare"] = S(self._notes([(67, 0.14), (72, 0.14), (76, 0.14), (79, 0.4), (76, 0.14), (79, 0.7)], "tri", 0.55))
        self.sounds["defeat"] = S(self._notes([(67, 0.32), (66, 0.32), (65, 0.32), (64, 0.9)], "sq", 0.25))
        self.sounds["bugle"] = S(self._notes([(67, 0.12), (72, 0.12), (76, 0.3), (72, 0.12), (76, 0.12), (79, 0.5)], "tri", 0.5))
        self.sounds["jump"] = S(self._notes([(72, 0.04), (79, 0.06)], "sq", 0.18))

    def _build_music(self):
        try:
            r = self.rate
            bpm = 128
            beat = 60.0 / bpm
            mel = [(72, .5), (76, .5), (79, 1), (76, .5), (72, .5), (74, 1),
                   (76, .5), (77, .5), (79, .5), (76, .5), (74, 2),
                   (72, .5), (76, .5), (79, 1), (81, .5), (79, .5), (76, 1),
                   (74, .5), (76, .5), (74, .5), (71, .5), (72, 2),
                   (81, 1), (79, .5), (77, .5), (76, 1), (72, 1),
                   (77, .5), (76, .5), (74, .5), (72, .5), (74, 2),
                   (79, 1), (76, .5), (72, .5), (69, 1), (72, 1),
                   (74, .5), (76, .5), (74, .5), (71, .5), (72, 2)]
            roots = [48, 48, 48, 43, 48, 45, 43, 48, 41, 48, 41, 43, 48, 45, 43, 48]
            total = sum(d for _, d in mel)
            n = int(total * beat * r)
            buf = [0.0] * n

            def add(start, dur, midi, vol, duty, tri=False):
                f = 440 * 2 ** ((midi - 69) / 12)
                s0 = int(start * beat * r)
                ln = int(dur * beat * r * 0.9)
                per = r / f
                for i in range(ln):
                    j = s0 + i
                    if j >= n:
                        break
                    ph = (i / per) % 1.0
                    v = (4 * abs(ph - 0.5) - 1) if tri else (1.0 if ph < duty else -1.0)
                    env = min(1.0, i / 60) * (1 - i / ln) ** 0.6
                    buf[j] += v * vol * env

            pos = 0.0
            for midi, d in mel:
                add(pos, d, midi, 0.16, 0.25)
                add(pos, d, midi - 12, 0.05, 0.5, True)
                pos += d
            for b in range(int(total)):
                root = roots[(b // 2) % len(roots)]
                add(b, 0.9, root if b % 2 == 0 else root + 7, 0.2, 0.5, True)
            rnd = random.Random(9)
            for b in range(int(total)):
                s0 = int(b * beat * r)
                if b % 2 == 1:
                    for i in range(int(0.09 * r)):
                        if s0 + i < n:
                            buf[s0 + i] += rnd.uniform(-1, 1) * 0.09 * math.exp(-i / r * 35)
                else:
                    for i in range(int(0.1 * r)):
                        if s0 + i < n:
                            t = i / r
                            buf[s0 + i] += 0.25 * math.sin(6.283 * (90 - 300 * t) * t) * math.exp(-t * 30)
            self.music = self._sound(buf)
            if self.want_music:
                self.play_music()
        except Exception:
            self.music = None

    def play(self, name, vol=1.0):
        if not self.ok or name not in self.sounds:
            return
        ch = self.sounds[name].play()
        if ch:
            ch.set_volume(vol)

    def play_music(self):
        self.want_music = True
        if not self.ok or not self.music_on or self.music is None:
            return
        if self.music_ch and self.music_ch.get_busy():
            return
        self.music_ch = self.music.play(loops=-1)
        if self.music_ch:
            self.music_ch.set_volume(0.35)

    def stop_music(self):
        self.want_music = False
        if self.music_ch:
            self.music_ch.stop()
            self.music_ch = None

    def toggle_music(self):
        self.music_on = not self.music_on
        if self.music_on:
            if self.want_music:
                self.play_music()
        elif self.music_ch:
            self.music_ch.stop()
            self.music_ch = None


# ---------------------------------------------------------------- sprites
SOLDIER_BODY = [
    "....hhh.....",
    "....hhhh....",
    "....sss.....",
    "...cccc.....",
    "...cCcc.....",
    "...cCcc.....",
    "...bbbb.....",
    "...pppp.....",
]
SOLDIER_LEGS = [
    ["...p..p.....", "...p..p.....", "...k..k....."],
    ["....pp......", "....pp......", "....kk......"],
    ["..p....p....", ".p......p...", ".k......k..."],
]
RIDER = [
    ".......hhh......",
    ".......hhhh.....",
    ".......sss......",
    "......cccc......",
    "......cCcc......",
    "......cCcc......",
]
HORSE_BODY = [
    "......pp....HH..",
    "...HHHpHHHHHHHH.",
    ".DHHHHpHHHHHH...",
    "D.HHHHkHHHHHH...",
    "...HHHHHHHHH....",
]
HORSE_BODY_EMPTY = [r.replace("p", "H").replace("k", "H") for r in HORSE_BODY]
HORSE_LEGS = [
    ["...H.H....H.H...", "...H.H....H.H...", "...D.D....D.D..."],
    ["...H..H..H..H...", "..H....HH....H..", "..D....DD....D.."],
]


def cmap(f):
    return {"h": f["hat"], "s": SKIN, "c": f["coat"], "C": f["coatd"], "b": BELT, "p": f["pants"],
            "k": BOOT, "H": HORSE, "D": HORSED}


def paint(surf, rows, cm, ox=0, oy=0):
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != ".":
                surf.set_at((ox + x, oy + y), cm[ch])


def make_soldier(f, frame, firing):
    s = pygame.Surface((12, 11), pygame.SRCALPHA)
    cm = cmap(f)
    paint(s, SOLDIER_BODY, cm)
    paint(s, SOLDIER_LEGS[frame], cm, 0, 8)
    s.set_at((5, 6), f["trim"])
    if firing:
        pygame.draw.line(s, f["coat"], (6, 4), (7, 4))
        pygame.draw.line(s, WOOD, (4, 5), (8, 4))
        pygame.draw.line(s, STEEL, (9, 4), (11, 4))
    else:
        pygame.draw.line(s, WOOD, (6, 7), (7, 3))
        pygame.draw.line(s, STEEL, (7, 2), (8, 0))
    return s


def make_cav(f, frame, charge):
    s = pygame.Surface((16, 14), pygame.SRCALPHA)
    cm = cmap(f)
    paint(s, RIDER, cm)
    paint(s, HORSE_BODY, cm, 0, 6)
    paint(s, HORSE_LEGS[frame], cm, 0, 11)
    s.set_at((7, 5), f["trim"])
    if charge:
        pygame.draw.line(s, STEEL, (10, 3), (14, 0))
    else:
        pygame.draw.line(s, STEEL, (9, 4), (10, 9))
    return s


def make_cannon(f, recoil):
    s = pygame.Surface((24, 12), pygame.SRCALPHA)
    gun = make_soldier(f, 0, False)
    s.blit(gun, (0, 1))
    ox = 8 - recoil
    pygame.draw.line(s, (46, 46, 52), (ox + 2, 6), (ox + 14, 3), 3)
    pygame.draw.line(s, (120, 120, 132), (ox + 3, 5), (ox + 13, 2))
    pygame.draw.polygon(s, (96, 60, 30), [(ox + 0, 10), (ox + 8, 6), (ox + 9, 8), (ox + 1, 11)])
    pygame.draw.circle(s, (70, 44, 20), (ox + 7, 8), 3, 1)
    s.set_at((ox + 7, 8), (40, 30, 20))
    return s


def make_flag(fi, w=16, h=11):
    s = opaque_surface((w, h))
    if fi == 0:
        s.fill((34, 52, 152))
        pygame.draw.line(s, (240, 240, 240), (0, 0), (w - 1, h - 1), max(1, h // 6))
        pygame.draw.line(s, (240, 240, 240), (0, h - 1), (w - 1, 0), max(1, h // 6))
        pygame.draw.circle(s, GOLD, (w // 2, h // 2), max(1, h // 4))
    else:
        s.fill((150, 150, 158))
        b = h // 3
        pygame.draw.rect(s, (196, 52, 44), (0, b, w, h - 2 * b))
        cx, cy, rad = w // 4, h // 2, max(2, h // 4)
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            rr = rad if i % 2 == 0 else rad * 0.45
            pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
        pygame.draw.polygon(s, WHITE, pts)
    return s


def wave_flag(surf, flag, x, y, t, amp=2.0, pole=True):
    w, h = flag.get_size()
    if pole:
        pygame.draw.line(surf, (70, 50, 30), (x - 1, y - 1), (x - 1, y + h + 10))
        surf.set_at((x - 1, y - 2), GOLD)
    for cx in range(w):
        a = t * 5 - cx * 0.45
        off = math.sin(a) * amp * (cx / w)
        surf.blit(flag, (x + cx, y + round(off)), (cx, 0, 1, h))
        if math.cos(a) > 0.55:
            dark = pygame.Surface((1, h), pygame.SRCALPHA)
            dark.fill((0, 0, 0, 55))
            surf.blit(dark, (x + cx, y + round(off)))


def make_tree(seed):
    rnd = random.Random(seed)
    s = pygame.Surface((16, 20), pygame.SRCALPHA)
    pygame.draw.rect(s, (88, 58, 30), (7, 12, 3, 8))
    s.set_at((7, 19), (60, 40, 20))
    for _ in range(7):
        cx, cy = rnd.randint(4, 11), rnd.randint(3, 10)
        pygame.draw.circle(s, (34, 86, 36), (cx, cy), rnd.randint(3, 4))
    for _ in range(6):
        cx, cy = rnd.randint(4, 10), rnd.randint(2, 8)
        pygame.draw.circle(s, (54, 120, 50), (cx, cy), 2)
    for _ in range(5):
        s.set_at((rnd.randint(4, 10), rnd.randint(2, 7)), (110, 170, 80))
    return s


class Sprites:
    def __init__(self):
        self.sold, self.cav, self.art, self.corpse = {}, {}, {}, {}
        self.flags, self.flags_big, self.icon, self.icon_dim = [], [], [], []
        for fi, f in enumerate(FACTIONS):
            for fr in range(3):
                for fire in (0, 1):
                    s = make_soldier(f, fr, fire)
                    self.sold[(fi, fr, fire, 1)] = s
                    self.sold[(fi, fr, fire, -1)] = pygame.transform.flip(s, True, False)
            for fr in range(2):
                for ch in (0, 1):
                    s = make_cav(f, fr, ch)
                    self.cav[(fi, fr, ch, 1)] = s
                    self.cav[(fi, fr, ch, -1)] = pygame.transform.flip(s, True, False)
            for rc in (0, 1):
                s = make_cannon(f, 2 if rc else 0)
                self.art[(fi, rc, 1)] = s
                self.art[(fi, rc, -1)] = pygame.transform.flip(s, True, False)
            for kind, base in (("inf", make_soldier(f, 0, 0)), ("cav", make_cav(f, 0, 0)), ("art", make_cannon(f, 0))):
                c = pygame.transform.rotate(base, 90 if kind == "inf" else 0)
                if kind == "cav":
                    c = pygame.transform.flip(base, False, True)
                if kind == "art":
                    c = pygame.transform.rotate(base, 14)
                c = c.copy()
                c.fill((150, 140, 130, 255), special_flags=pygame.BLEND_RGBA_MULT)
                self.corpse[(fi, kind)] = c
            self.flags.append(make_flag(fi, 7, 5))
            self.flags_big.append(make_flag(fi, 34, 22))
            ic = make_soldier(f, 0, 0)
            self.icon.append(ic)
            d = ic.copy()
            d.fill((120, 120, 120, 255), special_flags=pygame.BLEND_RGBA_MULT)
            self.icon_dim.append(d)
        self.trees = [make_tree(i * 7 + 3) for i in range(4)]
        self.hud_flags = [make_flag(0, 14, 9), make_flag(1, 14, 9)]


# ---------------------------------------------------------------- world map
class World:
    def __init__(self, seed=1861):
        n = len(PROVS)
        self.n = n
        sx = [p[1] for p in PROVS]
        sy = [p[2] for p in PROVS]
        ids = [[-1] * W for _ in range(MAP_H)]
        shd = [[0] * W for _ in range(MAP_H)]
        self.pix = [[] for _ in range(n)]
        rng = range(n)
        for y in range(MAP_H):
            xc = 286 + (vnoise(0.5, y * 0.045, seed) - 0.5) * 40 + (vnoise(3.1, y * 0.17, seed + 3) - 0.5) * 8
            row, srow = ids[y], shd[y]
            for x in range(W):
                yc = 161 + (vnoise(x * 0.045, 7.7, seed + 1) - 0.5) * 14 - max(0.0, 26 - abs(x - 272) * 0.9)
                if x >= xc or y >= yc:
                    continue
                px = x + (vnoise(x * 0.07, y * 0.07, seed + 5) - 0.5) * 24
                py = y + (vnoise(x * 0.07 + 40, y * 0.07, seed + 6) - 0.5) * 24
                best, bd = 0, 1e9
                for i in rng:
                    d = (px - sx[i]) ** 2 + (py - sy[i]) ** 2
                    if d < bd:
                        bd, best = d, i
                row[x] = best
                v = vnoise(x * 0.11, y * 0.11, seed + 9)
                srow[x] = 1 if v > 0.66 else (-1 if v < 0.3 else 0)
                self.pix[best].append((x, y))
        self.ids, self.shd = ids, shd
        # adjacency, borders
        kind = [[0] * W for _ in range(MAP_H)]
        adjc = {}
        self.border = [[] for _ in range(n)]
        for y in range(MAP_H):
            for x in range(W):
                a = ids[y][x]
                if a < 0:
                    continue
                k = 0
                for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < W and 0 <= ny < MAP_H:
                        b = ids[ny][nx]
                        if b < 0:
                            k = max(k, 2) if k != 1 else 1
                        elif b != a:
                            k = 1
                            key = (min(a, b), max(a, b))
                            adjc[key] = adjc.get(key, 0) + 1
                kind[y][x] = k
                if k:
                    self.border[a].append((x, y))
        self.kind = kind
        self.adj = [set() for _ in range(n)]
        for (a, b), c in adjc.items():
            if c >= 8:
                self.adj[a].add(b)
                self.adj[b].add(a)
        # rivers
        self.rivers = []
        main = []
        for x in range(0, W):
            y = 86 + 6 * math.sin(x * 0.045) + 3 * math.sin(x * 0.13 + 1.3)
            main.append((x, y))
            if ids[int(y)][x] < 0:
                break
        self.rivers.append(main)
        ry = dict((int(x), y) for x, y in main)
        trib = []
        for y in range(0, MAP_H):
            x = 136 + 5 * math.sin(y * 0.11)
            trib.append((x, y))
            if y >= ry.get(int(x), 90):
                break
        self.rivers.append(trib)
        south = []
        y0 = ry.get(64, 90)
        for y in range(int(y0), MAP_H):
            x = 64 + 4 * math.sin(y * 0.12)
            south.append((x, y))
            if ids[y][int(x)] < 0:
                break
        self.rivers.append(south)
        # terrain objects
        rnd = random.Random(seed + 77)
        self.decor = []
        for i, p in enumerate(PROVS):
            terr = p[6]
            cnt = {"forest": 34, "hills": 9, "swamp": 16}.get(terr, 0)
            extra = 4
            pts = self.pix[i]
            placed = 0
            tries = 0
            while placed < cnt + extra and tries < 600:
                tries += 1
                x, y = rnd.choice(pts)
                if kind[y][x] or abs(x - p[1]) < 11 and abs(y - p[2]) < 9:
                    continue
                if abs(x - (p[1] - 8)) < 8 and abs(y - (p[2] + 2)) < 10:
                    continue
                if x < 3 or y < 5 or x > W - 4 or y > MAP_H - 3:
                    continue
                t = terr if placed < cnt else "tree"
                if t == "forest":
                    t = "tree"
                if t == "plain":
                    t = "tree"
                self.decor.append((t, x, y))
                placed += 1
        self.decor.sort(key=lambda d: d[2])
        self.sea_pts = []
        for _ in range(500):
            x, y = rnd.randrange(W), rnd.randrange(MAP_H)
            if ids[y][x] < 0:
                self.sea_pts.append((x, y, rnd.random() * 6.28))
        self.masks = []
        for i in range(n):
            xs = [q[0] for q in self.pix[i]]
            ys = [q[1] for q in self.pix[i]]
            r = pygame.Rect(min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)
            m = pygame.Surface(r.size, pygame.SRCALPHA)
            for x, y in self.pix[i]:
                m.set_at((x - r.x, y - r.y), (255, 255, 255, 70))
            self.masks.append((m, r))

    def prov_at(self, pos):
        x, y = int(pos[0]), int(pos[1])
        if 0 <= x < W and 0 <= y < MAP_H:
            return self.ids[y][x]
        return -1

    def render(self, owners, winter=False):
        surf = opaque_surface((W, MAP_H))
        pa = pygame.PixelArray(surf)
        cols = []
        for fi in (0, 1):
            c1, c2 = FACTIONS[fi]["land"]
            if winter:
                c1, c2 = lerpc(c1, (230, 236, 244), 0.55), lerpc(c2, (220, 228, 240), 0.55)
            cols.append({(s, d): shade(c1 if d else c2, s * 12) for s in (-1, 0, 1) for d in (0, 1)})
        sea1, sea2 = (26, 52, 118), (32, 64, 140)
        bord, coast = (52, 42, 28), (214, 198, 142)
        ids, shd, kind = self.ids, self.shd, self.kind
        for y in range(MAP_H):
            row, srow, krow = ids[y], shd[y], kind[y]
            for x in range(W):
                a = row[x]
                if a < 0:
                    pa[x, y] = sea1 if (x + y) & 1 else sea2
                else:
                    k = krow[x]
                    if k == 1:
                        pa[x, y] = bord
                    elif k == 2:
                        pa[x, y] = coast
                    else:
                        pa[x, y] = cols[owners[a]][(srow[x], (x + y) & 1)]
        del pa
        for riv in self.rivers:
            if len(riv) > 1:
                pygame.draw.lines(surf, (50, 96, 190), False, riv, 2)
                pygame.draw.lines(surf, (120, 170, 236), False, [(x, y - 1) for x, y in riv], 1)
        for a, b in RAILS:
            self._rail(surf, PROVS[a][1:3], PROVS[b][1:3])
        for t, x, y in self.decor:
            if t == "tree":
                pygame.draw.rect(surf, (80, 54, 30), (x, y, 1, 2))
                pygame.draw.circle(surf, (30, 82, 38) if not winter else (60, 90, 70), (x, y - 1), 2)
                surf.set_at((x - 1, y - 2), (70, 140, 70) if not winter else (240, 244, 250))
            elif t == "hills":
                pygame.draw.polygon(surf, (120, 92, 58), [(x - 5, y + 1), (x, y - 5), (x + 5, y + 1)])
                pygame.draw.polygon(surf, (170, 140, 96), [(x - 3, y + 1), (x, y - 5), (x + 1, y + 1)])
                pygame.draw.line(surf, (240, 240, 240), (x - 1, y - 4), (x + 1, y - 4))
            elif t == "swamp":
                pygame.draw.line(surf, (60, 110, 150), (x - 2, y), (x + 2, y))
                surf.set_at((x, y - 1), (60, 120, 50))
                surf.set_at((x + 1, y - 2), (60, 120, 50))
        for i, p in enumerate(PROVS):
            x, y = p[1], p[2]
            if p[5]:
                pygame.draw.rect(surf, (90, 86, 80), (x - 5, y - 5, 11, 8))
                pygame.draw.rect(surf, (150, 146, 136), (x - 4, y - 4, 9, 6))
                for cx in range(x - 5, x + 6, 2):
                    surf.set_at((cx, y - 6), (150, 146, 136))
                pygame.draw.rect(surf, (50, 34, 20), (x - 1, y - 1, 3, 3))
            else:
                house = ["..R..", ".RRR.", "RRRRR", ".WDW.", ".WWW."]
                paint(surf, house, {"R": (178, 52, 40), "W": (234, 222, 200), "D": (60, 40, 30)}, x - 2, y - 4)
                if p[4]:
                    pygame.draw.rect(surf, (30, 30, 30), (x + 3, y - 2, 4, 3))
                    surf.set_at((x + 4, y - 3), (30, 30, 30))
        pygame.draw.rect(surf, (40, 30, 20), (0, 0, W, MAP_H), 1)
        return surf

    @staticmethod
    def _rail(surf, a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        d = math.hypot(dx, dy)
        if d < 1:
            return
        ux, uy = dx / d, dy / d
        for i in range(int(d)):
            x, y = a[0] + ux * i, a[1] + uy * i
            surf.set_at((int(x), int(y)), (56, 44, 34))
            if i % 3 == 0:
                surf.set_at((int(x - uy), int(y + ux)), (100, 76, 50))
                surf.set_at((int(x + uy), int(y - ux)), (100, 76, 50))


# ---------------------------------------------------------------- campaign
class Army:
    def __init__(self, owner, prov, inf, cav, art):
        self.owner, self.prov = owner, prov
        self.c = [inf, cav, art]
        self.moved = False

    def total(self):
        return sum(self.c)

    def strength(self):
        return sum(n * v for n, v in zip(self.c, UNIT_VALUE))


def auto_resolve(a, d, bonus=1.15):
    a, d = list(a), list(d)

    def st(c):
        return sum(n * v for n, v in zip(c, UNIT_VALUE))

    def lose(c, amount):
        while amount > 0.3 and sum(c) > 0:
            k = random.choices((0, 1, 2), weights=[c[0] * 3, c[1] * 1.5, c[2]])[0]
            c[k] -= 1
            amount -= UNIT_VALUE[k]

    a0, d0 = st(a), st(d)
    for _ in range(40):
        sa, sd = st(a), st(d) * bonus
        if sa <= 0 or sd <= 0 or sa < a0 * 0.3 or st(d) < d0 * 0.3:
            break
        la = sd * 0.16 * random.uniform(0.6, 1.4)
        ld = sa * 0.16 * random.uniform(0.6, 1.4)
        lose(a, la)
        lose(d, ld / bonus)
    sa, sd = st(a), st(d)
    att_won = sa > 0 and (sd <= 0 or sa / max(1e-6, a0) > sd / max(1e-6, d0))
    return a, d, att_won


def bfs(adj, start):
    dist = [99] * len(adj)
    dist[start] = 0
    q = [start]
    while q:
        p = q.pop(0)
        for n in adj[p]:
            if dist[n] > dist[p] + 1:
                dist[n] = dist[p] + 1
                q.append(n)
    return dist


class MapScene:
    def __init__(self, game, player, diff):
        self.game = game
        self.world = game.get_world()
        self.player, self.ai, self.diff = player, 1 - player, diff
        self.owners = [p[3] for p in PROVS]
        self.capital = [next(i for i, p in enumerate(PROVS) if p[5] and p[3] == s) for s in (0, 1)]
        self.dist = [bfs(self.world.adj, self.capital[s]) for s in (0, 1)]
        self.armies = [Army(0, self.capital[0], 6, 2, 1), Army(0, 5, 4, 1, 0), Army(0, 7, 4, 1, 0),
                       Army(1, self.capital[1], 6, 2, 1), Army(1, 9, 4, 1, 0), Army(1, 11, 4, 1, 0)]
        self.gold = [10, 10]
        self.month, self.year, self.rounds = 3, 1861, 0
        self.mapsurf = None
        self.dirty = True
        self.msgs = []
        self.sel = None
        self.anim = None
        self.dialog = None
        self.ai_gen = None
        self.wait = 0.0
        self.phase = "player"
        self.mouse = (0, 0)
        self.t = 0.0
        self.finished = False
        self.snow = [[random.uniform(0, W), random.uniform(0, MAP_H), random.uniform(8, 20)] for _ in range(70)]
        self.buttons = [Button((206, 173, 54, 22), "Recruit", self.open_recruit, 14, lambda: self.can_act()),
                        Button((263, 173, 54, 22), "End turn", self.end_turn, 14, lambda: self.can_act())]
        self.msg(f"{FACTIONS[player]['name']}: capture the fort of {PROVS[self.capital[self.ai]][0]}!")
        game.audio.play_music()

    # --- helpers
    def msg(self, s):
        self.msgs.append([s, 4.5])
        self.msgs = self.msgs[-3:]

    def can_act(self):
        return self.phase == "player" and not self.anim and not self.dialog and not self.finished

    def busy(self):
        return bool(self.anim or self.dialog or self.game.scene is not self)

    def winter(self):
        return self.month in (11, 0, 1)

    def army_in(self, prov, owner):
        for a in self.armies:
            if a.prov == prov and a.owner == owner:
                return a
        return None

    def anchor(self, prov):
        p = PROVS[prov]
        return p[1] - 9, p[2] + 6

    def income(self, prov):
        p = PROVS[prov]
        return 1 + (1 if p[4] else 0) + (2 if p[5] else 0)

    def side_income(self, side):
        return sum(self.income(i) for i in range(len(PROVS)) if self.owners[i] == side)

    def army_at_point(self, pos):
        for a in self.armies:
            ax, ay = self.anchor(a.prov)
            if ax - 7 <= pos[0] <= ax + 7 and ay - 13 <= pos[1] <= ay + 4:
                return a
        return None

    def reachable(self, army):
        return list(self.world.adj[army.prov])

    def merge(self, dst, src):
        for k in range(3):
            tot = dst.c[k] + src.c[k]
            dst.c[k] = min(CAPS[k], tot)
            src.c[k] = tot - dst.c[k]
        if src.total() == 0 and src in self.armies:
            self.armies.remove(src)

    # --- recruitment
    def recruit(self, side, k):
        name, idx, amount, cost = RECRUIT[k]
        if self.gold[side] < cost:
            return False
        cap = self.capital[side]
        a = self.army_in(cap, side)
        if a is None:
            a = Army(side, cap, 0, 0, 0)
            a.moved = True
            self.armies.append(a)
        if a.c[idx] >= CAPS[idx]:
            return False
        a.c[idx] = min(CAPS[idx], a.c[idx] + amount)
        self.gold[side] -= cost
        return True

    def open_recruit(self):
        if not self.can_act():
            return
        g = self.gold[self.player]
        cap = PROVS[self.capital[self.player]][0]

        def buy(k):
            def f():
                if self.recruit(self.player, k):
                    self.game.audio.play("coin")
                    self.msg(f"New {RECRUIT[k][0].lower()} arrived at the fort of {cap}.")
                else:
                    self.msg("Not enough gold, or the army is full.")
                self.open_recruit()
            return f

        self.dialog = Dialog("RECRUITMENT", [f"Treasury: {g} gold   (capital: {cap})",
                                          "Infantry +3 = 8 gold",
                                          "Cavalry +2 = 10 gold",
                                          "Artillery +1 = 12 gold"],
                             [("Infantry", buy(0)), ("Cavalry", buy(1)), ("Cannon", buy(2)), ("Done", None)], 250)
        for b, (_, _, _, cost) in zip(self.dialog.buttons, RECRUIT):
            b.enabled = (lambda c=cost: self.gold[self.player] >= c)

    # --- movement
    def order_move(self, army, target):
        army.moved = True
        self.sel = None
        origin = army.prov
        self.game.audio.play("click")
        self.start_anim(army, target, lambda: self.resolve_move(army, origin, target))

    def start_anim(self, army, target, cb):
        self.anim = dict(army=army, a=self.anchor(army.prov), b=self.anchor(target), t=0.0, dur=1.1, cb=cb)

    def resolve_move(self, army, origin, target):
        foe = 1 - army.owner
        enemy = self.army_in(target, foe)
        name = PROVS[target][0]
        if enemy:
            if army.owner == self.player:
                title, line = "BATTLE!", f"Your army attacks the enemy: {name}"
            else:
                title, line = "ATTACK!", f"The {FACTIONS[army.owner]['name']} strikes: {name}"
            pc = army.c if army.owner == self.player else enemy.c
            ac = enemy.c if army.owner == self.player else army.c
            self.dialog = Dialog(title, [line, f"You: {pc[0]} infantry, {pc[1]} cavalry, {pc[2]} cannon",
                                         f"Enemy: {ac[0]} infantry, {ac[1]} cavalry, {ac[2]} cannon"],
                                 [("To battle!", lambda: self.start_battle(army, enemy, origin, target, True)),
                                  ("Quick resolve", lambda: self.start_battle(army, enemy, origin, target, False))],
                                 240)
            self.game.audio.play("bugle")
            return
        friend = self.army_in(target, army.owner)
        if friend:
            self.merge(friend, army)
            return
        army.prov = target
        if self.owners[target] != army.owner:
            self.capture(target, army.owner)

    def capture(self, prov, owner):
        self.owners[prov] = owner
        self.dirty = True
        self.msg(f"{FACTIONS[owner]['short']} captured: {PROVS[prov][0]}")
        if self.check_end():
            return
        if owner == self.player and PROVS[prov][4]:
            self.dialog = Dialog("WAGON CHASE", [f"{PROVS[prov][0]}: a supply wagon is fleeing", "from the station!",
                                                   "Can you catch it before the hills?"],
                                 [("Give chase!", self.start_chase), ("Let it go", None)], 220)

    def start_chase(self):
        def done(gold):
            self.game.set_scene(self)
            if gold > 0:
                self.gold[self.player] += gold
                self.msg(f"Loot: +{gold} gold!")
                self.game.audio.play("coin")
            else:
                self.msg("The wagon got away...")
        self.game.audio.stop_music()
        self.game.set_scene(ChaseScene(self.game, self.player, self.ai, done))

    def check_end(self):
        if self.finished:
            return True
        if self.owners[self.capital[self.ai]] == self.player:
            self.finished = True
            self.game.set_scene(EndScene(self.game, True, self))
            return True
        if self.owners[self.capital[self.player]] == self.ai:
            self.finished = True
            self.game.set_scene(EndScene(self.game, False, self))
            return True
        return False

    # --- battle
    def start_battle(self, att, dfn, origin, target, interactive):
        pa = att if att.owner == self.player else dfn
        aa = dfn if pa is att else att

        def done(pc, ac, player_won, retreated=False):
            self.game.set_scene(self)
            self.game.audio.play_music()
            pa.c, aa.c = list(pc), list(ac)
            att_won = player_won if pa is att else not player_won
            self.after_battle(att, dfn, origin, target, att_won)

        if interactive:
            self.game.audio.stop_music()
            self.game.set_scene(BattleScene(self.game, tuple(pa.c), tuple(aa.c), pa.owner, aa.owner,
                                            PROVS[target][6], pa is att, PROVS[target][0], self.winter(), done))
        else:
            ac, dc, att_won = auto_resolve(att.c, dfn.c)
            if att is pa:
                done(ac, dc, att_won)
            else:
                done(dc, ac, not att_won)
            self.game.audio.play("boom", 0.6)

    def after_battle(self, att, dfn, origin, target, att_won):
        name = PROVS[target][0]
        for a in (att, dfn):
            if a.total() == 0 and a in self.armies:
                self.armies.remove(a)
        if att_won:
            self.msg(f"Victory at {name}: {FACTIONS[att.owner]['short']}!")
            if dfn in self.armies:
                opts = [n for n in self.world.adj[target]
                        if self.owners[n] == dfn.owner and not self.army_in(n, att.owner)]
                if opts:
                    dest = random.choice(opts)
                    f = self.army_in(dest, dfn.owner)
                    if f:
                        self.merge(f, dfn)
                        if dfn in self.armies:
                            self.armies.remove(dfn)
                    else:
                        dfn.prov = dest
                    self.msg(f"The defeated army retreated to {PROVS[dest][0]}.")
                else:
                    self.armies.remove(dfn)
                    self.msg("The surrounded army has surrendered!")
            if att in self.armies:
                att.prov = target
                if self.owners[target] != att.owner:
                    self.capture(target, att.owner)
        else:
            self.msg(f"{name}: the defenders held out! ({FACTIONS[dfn.owner]['short']})")
        self.dirty = True

    # --- turns
    def end_turn(self):
        if not self.can_act():
            return
        self.phase = "ai"
        self.sel = None
        self.msg(f"{FACTIONS[self.ai]['name']} is moving...")
        self.ai_gen = self.ai_turn()

    def ai_turn(self):
        self.ai_recruit()
        yield ("wait", 0.5)
        order = sorted([a for a in self.armies if a.owner == self.ai], key=lambda a: -a.strength())
        for army in order:
            if self.finished:
                return
            if army not in self.armies or army.moved:
                continue
            army.moved = True
            tgt = self.ai_choose(army)
            if tgt is None:
                continue
            origin = army.prov
            self.start_anim(army, tgt, lambda a=army, o=origin, t=tgt: self.resolve_move(a, o, t))
            while self.busy():
                yield None
            if self.finished:
                return
            yield ("wait", 0.25)
        self.end_round()

    def ai_recruit(self):
        side = self.ai
        for _ in range(6):
            g = self.gold[side]
            cap_army = self.army_in(self.capital[side], side)
            arts = cap_army.c[2] if cap_army else 0
            if g >= 12 and arts < 2 and random.random() < 0.4:
                k = 2
            elif g >= 10 and random.random() < 0.35:
                k = 1
            elif g >= 8:
                k = 0
            else:
                break
            if not self.recruit(side, k):
                if not self.recruit(side, 0):
                    break

    def frontier(self, prov, side):
        return any(self.owners[n] != side for n in self.world.adj[prov])

    def ai_choose(self, army):
        me, foe = army.owner, 1 - army.owner
        adj = self.world.adj
        my_cap, foe_cap = self.capital[me], self.capital[foe]
        dcap = self.dist[foe]
        st = army.strength()
        if army.prov == my_cap:
            near = [n for n in adj[my_cap]] + [m for n in adj[my_cap] for m in adj[n]]
            threat = max((self.army_in(n, foe).strength() for n in near if self.army_in(n, foe)), default=0)
            if threat > 0 and threat * 0.8 >= st * 0.5:
                best = None
                for n in adj[my_cap]:
                    e = self.army_in(n, foe)
                    if e and st > e.strength() * 1.6:
                        best = n
                return best
        best, bs = None, 0.6 + random.random() * 0.6
        for n in adj[army.prov]:
            e = self.army_in(n, foe)
            if e:
                r = st / max(0.1, e.strength())
                s = (r - 1.15) * 9 + (14 if n == foe_cap else 0) if r > 1.15 else -5
            elif self.owners[n] == foe:
                s = 5 + self.income(n) * 1.5 + (30 if n == foe_cap else 0) + random.random() * 2
                danger = max((self.army_in(m, foe).strength() for m in adj[n] if self.army_in(m, foe)), default=0)
                if danger > st * 1.3:
                    s -= 6
            else:
                s = (dcap[army.prov] - dcap[n]) * 1.6 + random.random()
                if self.frontier(army.prov, me):
                    s -= 2.5
                f = self.army_in(n, me)
                if f and f.total() + army.total() > sum(CAPS) - 4:
                    s -= 3
            if s > bs:
                bs, best = s, n
        return best

    def end_round(self):
        mult = (0.8, 1.0, 1.35)[self.diff]
        for side in (0, 1):
            inc = self.side_income(side)
            if side == self.ai:
                inc = int(round(inc * mult))
            self.gold[side] += inc
        self.rounds += 1
        self.month += 1
        if self.month == 12:
            self.month = 0
            self.year += 1
        if self.rounds % 4 == 0:
            for side in (0, 1):
                cap = self.capital[side]
                a = self.army_in(cap, side)
                if a is None:
                    a = Army(side, cap, 0, 0, 0)
                    self.armies.append(a)
                a.c[0] = min(CAPS[0], a.c[0] + 2)
            self.msg("Volunteers have arrived in both capitals (+2 infantry).")
        for a in self.armies:
            a.moved = False
        self.phase = "player"
        self.dirty = True
        self.msg(f"{MONTHS[self.month]} {self.year} — +{self.side_income(self.player)} gold. Your move!")

    # --- events
    def handle(self, e):
        if e.type == pygame.MOUSEMOTION:
            self.mouse = e.pos
        if self.dialog:
            close, cb = self.dialog.handle(e)
            if close:
                self.dialog = None
                self.game.audio.play("click", 0.6)
                if cb:
                    cb()
            return
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                if self.sel:
                    self.sel = None
                else:
                    self.dialog = Dialog("PAUSED", ["Quit to the main menu?", "(the campaign will be lost)"],
                                         [("Continue", None), ("Main menu", lambda: self.game.set_scene(TitleScene(self.game)))])
            elif e.key in (pygame.K_RETURN, pygame.K_e, pygame.K_KP_ENTER):
                self.end_turn()
            elif e.key == pygame.K_t:
                self.open_recruit()
            elif e.key == pygame.K_TAB and self.can_act():
                mine = [a for a in self.armies if a.owner == self.player and not a.moved]
                if mine:
                    i = (mine.index(self.sel) + 1) % len(mine) if self.sel in mine else 0
                    self.sel = mine[i]
        if e.type == pygame.MOUSEBUTTONDOWN:
            if e.button == 3:
                self.sel = None
                return
            if e.button != 1:
                return
            for b in self.buttons:
                if b.rect.collidepoint(e.pos) and b.enabled():
                    self.game.audio.play("click", 0.6)
                    b.cb()
                    return
            if not self.can_act() or e.pos[1] >= MAP_H:
                return
            a = self.army_at_point(e.pos)
            if a and a.owner == self.player and a is not self.sel:
                if a.moved:
                    self.msg("This army has already moved this month.")
                else:
                    self.sel = a
                    self.game.audio.play("click", 0.5)
                return
            p = self.world.prov_at(e.pos)
            if self.sel and p >= 0 and p in self.reachable(self.sel):
                self.order_move(self.sel, p)
            elif self.sel and p == self.sel.prov:
                pass
            else:
                self.sel = None

    def update(self, dt):
        self.t += dt
        for m in self.msgs:
            m[1] -= dt
        self.msgs = [m for m in self.msgs if m[1] > 0]
        if self.anim:
            self.anim["t"] += dt
            if self.anim["t"] >= self.anim["dur"]:
                cb = self.anim["cb"]
                self.anim = None
                cb()
        if self.wait > 0:
            self.wait -= dt
        elif self.ai_gen and not self.busy():
            try:
                r = next(self.ai_gen)
                if r and r[0] == "wait":
                    self.wait = r[1]
            except StopIteration:
                self.ai_gen = None
        if self.winter():
            for s in self.snow:
                s[1] += s[2] * dt
                s[0] += math.sin(self.t + s[2]) * 6 * dt
                if s[1] > MAP_H:
                    s[1] = -2
                    s[0] = random.uniform(0, W)

    # --- drawing
    def draw(self, surf):
        if self.dirty or self.mapsurf is None:
            self.mapsurf = self.world.render(self.owners, self.winter())
            self.dirty = False
            self.last_winter = self.winter()
        surf.blit(self.mapsurf, (0, 0))
        t = self.t
        for x, y, ph in self.world.sea_pts:
            if math.sin(t * 1.7 + ph) > 0.8:
                surf.set_at((x, y), (110, 150, 220))
                if x + 1 < W:
                    surf.set_at((x + 1, y), (80, 120, 200))
        spr = self.game.sprites
        for s in (0, 1):
            cap = self.capital[s]
            x, y = PROVS[cap][1], PROVS[cap][2]
            wave_flag(surf, spr.flags[self.owners[cap]], x + 1, y - 13, t + s, 1.0)
        # selection
        mx, my = self.mouse
        hov = self.world.prov_at(self.mouse) if my < MAP_H else -1
        if self.sel:
            pulse = int(60 + 50 * math.sin(t * 6))
            for p in self.reachable(self.sel):
                m, r = self.world.masks[p]
                mm = m.copy()
                mm.set_alpha(pulse + (90 if p == hov else 0))
                surf.blit(mm, r.topleft)
                ax, ay = PROVS[p][1], PROVS[p][2] - 9
                col = RED if self.army_in(p, 1 - self.sel.owner) else YELLOW
                pygame.draw.polygon(surf, col, [(ax - 2, ay - 3), (ax + 2, ay - 3), (ax, ay)])
            for x, y in self.world.border[self.sel.prov]:
                if (x + y + int(t * 12)) % 4 < 2:
                    surf.set_at((x, y), YELLOW)
        elif hov >= 0:
            for x, y in self.world.border[hov]:
                surf.set_at((x, y), (250, 240, 200))
        # armies
        for a in sorted(self.armies, key=lambda a: self.anchor(a.prov)[1]):
            if self.anim and self.anim["army"] is a:
                continue
            ax, ay = self.anchor(a.prov)
            self.draw_army(surf, a, ax, ay)
        if self.anim:
            an = self.anim
            k = clamp(an["t"] / an["dur"], 0, 1)
            k = k * k * (3 - 2 * k)
            ax = lerp(an["a"][0], an["b"][0], k)
            ay = lerp(an["a"][1], an["b"][1], k) - math.sin(k * math.pi) * 6
            self.draw_army(surf, an["army"], int(ax), int(ay), True)
        if self.winter():
            for s in self.snow:
                surf.set_at((int(s[0]) % W, int(s[1])), (240, 244, 255))
        self.draw_hud(surf)
        # messages
        for i, (m, tl) in enumerate(self.msgs):
            bar = pygame.Surface((W, 11), pygame.SRCALPHA)
            bar.fill((0, 0, 0, int(150 * min(1, tl))))
            surf.blit(bar, (0, 1 + i * 11))
            text(surf, m, 4, 2 + i * 11, (255, 246, 214), 14)
        if not self.dialog and hov >= 0 and not self.anim:
            self.draw_tooltip(surf, hov)
        if self.phase == "ai" and not self.dialog:
            dots = "." * (int(t * 3) % 4)
            text(surf, f"The enemy is thinking{dots}", W // 2, MAP_H - 12, (255, 230, 180), 14, BLACK, "center")
        if self.dialog:
            self.dialog.draw(surf, self.mouse)

    def draw_army(self, surf, a, ax, ay, moving=False):
        spr = self.game.sprites
        icon = spr.icon_dim[a.owner] if (a.moved and a.owner == self.player and self.phase == "player" and not moving) else spr.icon[a.owner]
        if a is self.sel and int(self.t * 4) % 2 == 0:
            pygame.draw.ellipse(surf, YELLOW, (ax - 7, ay - 2, 14, 5), 1)
        pygame.draw.ellipse(surf, (30, 30, 20), (ax - 5, ay - 1, 10, 3))
        surf.blit(icon, (ax - 6, ay - 11))
        pygame.draw.line(surf, (60, 40, 20), (ax + 5, ay - 1), (ax + 5, ay - 13))
        surf.blit(spr.flags[a.owner], (ax + 6, ay - 13))
        tiny_number(surf, a.total(), ax - 8, ay + 2, WHITE, FACTIONS[a.owner]["coatd"])

    def draw_tooltip(self, surf, p):
        pr = PROVS[p]
        lines = [(pr[0], GOLD), (FACTIONS[self.owners[p]]["name"], FACTIONS[self.owners[p]]["ui"]),
                 (f"Income: +{self.income(p)}" + ("  railway" if pr[4] else "") + ("  CAPITAL" if pr[5] else ""),
                  (230, 230, 230)),
                 ({"plain": "Terrain: plains", "hills": "Terrain: hills", "forest": "Terrain: forest",
                   "swamp": "Terrain: swamp"}[pr[6]], (200, 200, 190))]
        for s in (0, 1):
            a = self.army_in(p, s)
            if a:
                lines.append((f"{FACTIONS[s]['short']}: {a.c[0]} inf, {a.c[1]} cav, {a.c[2]} art", FACTIONS[s]["ui"]))
        w = max(font(14).size(l)[0] for l, _ in lines) + 8
        h = len(lines) * 10 + 5
        x = self.mouse[0] + 8
        y = self.mouse[1] + 8
        if x + w > W:
            x = self.mouse[0] - w - 4
        if y + h > MAP_H:
            y = self.mouse[1] - h - 4
        box = pygame.Surface((w, h), pygame.SRCALPHA)
        box.fill((16, 14, 24, 215))
        surf.blit(box, (x, y))
        pygame.draw.rect(surf, (140, 120, 80), (x, y, w, h), 1)
        for i, (l, c) in enumerate(lines):
            text(surf, l, x + 4, y + 3 + i * 10, c, 14)

    def draw_hud(self, surf):
        r = pygame.Rect(0, MAP_H, W, H - MAP_H)
        surf.fill((92, 62, 34), r)
        for y in range(r.top + 2, r.bottom, 4):
            pygame.draw.line(surf, (82, 54, 28), (0, y), (W, y))
        pygame.draw.line(surf, (160, 120, 70), (0, MAP_H), (W, MAP_H))
        pygame.draw.line(surf, (40, 26, 12), (0, MAP_H + 1), (W, MAP_H + 1))
        spr = self.game.sprites
        f = FACTIONS[self.player]
        surf.blit(spr.hud_flags[self.player], (4, MAP_H + 5))
        text(surf, f["short"], 21, MAP_H + 5, f["ui"], 16)
        pygame.draw.circle(surf, GOLD, (8, MAP_H + 23), 3)
        pygame.draw.circle(surf, (180, 140, 30), (8, MAP_H + 23), 3, 1)
        text(surf, f"{self.gold[self.player]}  (+{self.side_income(self.player)})", 14, MAP_H + 19, GOLD, 14)
        text(surf, f"{MONTHS[self.month]} {self.year}", 66, MAP_H + 5, (250, 236, 200), 16)
        mine = sum(1 for p in self.owners if p == self.player)
        text(surf, f"Land: {mine}/{len(PROVS)}", 66, MAP_H + 19, (220, 200, 170), 14)
        if self.sel:
            c = self.sel.c
            text(surf, f"I {c[0]} C {c[1]} A {c[2]}", 132, MAP_H + 19, YELLOW, 14)
        for b in self.buttons:
            b.draw(surf, self.mouse)


# ---------------------------------------------------------------- battle
UHP = {"inf": 3, "cav": 4, "art": 4}
USPEED = {"inf": 12, "cav": 28, "art": 7}
RANGE_INF = 86
RANGE_ART = (40, 235)
CAV_AGGRO = 46


class Unit:
    def __init__(self, side, kind, x, y):
        self.side, self.kind = side, kind
        self.x, self.y = float(x), float(y)
        self.hp = UHP[kind]
        self.alive = True
        self.state = "idle"
        self.target = None
        self.tx, self.ty = x, y
        self.face = 1 if side == 0 else -1
        self.reload = random.uniform(1.0, 3.0) if kind != "art" else random.uniform(3.0, 5.0)
        self.melee = 0.0
        self.fire_t = 0.0
        self.walk = random.random() * 4
        self.moving = False
        self.near = None
        self.retarget = 0.0
        self.hurt = 0.0
        self.sel = False


class BattleScene:
    def __init__(self, game, pc, ac, pfac, afac, terrain, player_attacks, place, winter, on_done):
        self.game, self.on_done = game, on_done
        self.fac = [pfac, afac]
        self.terrain, self.winter = terrain, winter
        self.player_attacks = player_attacks
        self.place = place
        self.start = (tuple(pc), tuple(ac))
        self.units = []
        self.trees = []
        self.make_ground()
        self.spawn(0, pc)
        self.spawn(1, ac)
        self.t = 0.0
        self.ai_t = 0.0
        self.over = False
        self.end_t = 0.0
        self.won = False
        self.retreat_t = 0.0
        self.retreated = False
        self.smokes, self.parts, self.tracers, self.shells = [], [], [], []
        self.snow = [[random.uniform(0, W), random.uniform(0, H), random.uniform(10, 25)] for _ in range(90)] if winter else []
        self.drag = None
        self.mouse = (0, 0)
        self.shake = 0.0
        self.help = 9.0
        self.smoke_layer = pygame.Surface((W, H), pygame.SRCALPHA)
        self.result = None
        game.audio.play("bugle")

    # --- setup
    def make_ground(self):
        g = opaque_surface((W, H))
        rnd = random.Random()
        seed = rnd.randrange(1000)
        base = {"plain": ((92, 146, 62), (104, 158, 70)), "forest": ((72, 124, 54), (82, 136, 60)),
                "hills": ((122, 140, 72), (134, 152, 80)), "swamp": ((84, 122, 82), (74, 112, 86))}[self.terrain]
        if self.winter:
            base = ((212, 218, 228), (198, 206, 220))
        pa = pygame.PixelArray(g)
        for y in range(H):
            for x in range(W):
                v = vnoise(x * 0.05, y * 0.05, seed)
                d = (x + y) & 1
                c = base[d]
                if v > 0.62:
                    c = shade(c, 10)
                elif v < 0.33:
                    c = shade(c, -10)
                pa[x, y] = c
        del pa
        # road
        road = (150, 120, 80) if not self.winter else (170, 160, 150)
        ry = rnd.randint(50, 150)
        for x in range(W):
            y = ry + 10 * math.sin(x * 0.02 + seed)
            pygame.draw.line(g, road, (x, y - 3), (x, y + 3))
            if rnd.random() < 0.3:
                g.set_at((x, int(y + rnd.randint(-2, 2))), shade(road, -25))
        # puddles / rocks / flowers
        if self.terrain == "swamp":
            for _ in range(7):
                x, y = rnd.randint(80, 240), rnd.randint(30, 190)
                pygame.draw.ellipse(g, (50, 90, 130), (x, y, rnd.randint(16, 34), rnd.randint(6, 12)))
                pygame.draw.ellipse(g, (80, 130, 170), (x + 3, y + 1, 8, 3))
        if self.terrain == "hills":
            for _ in range(10):
                x, y = rnd.randint(70, 250), rnd.randint(25, 190)
                pygame.draw.ellipse(g, (120, 116, 110), (x, y, 8, 5))
                pygame.draw.ellipse(g, (170, 166, 160), (x + 1, y, 4, 2))
        for _ in range(140):
            x, y = rnd.randrange(W), rnd.randrange(14, H)
            g.set_at((x, y), rnd.choice([(230, 220, 90), (240, 240, 240), (200, 80, 90), (60, 100, 40)]))
        # fence
        fx, fy = rnd.randint(110, 190), rnd.randint(30, 160)
        for i in range(6):
            pygame.draw.line(g, (110, 80, 50), (fx + i * 6, fy), (fx + i * 6, fy + 6))
        pygame.draw.line(g, (140, 100, 60), (fx, fy + 2), (fx + 30, fy + 2))
        pygame.draw.line(g, (140, 100, 60), (fx, fy + 4), (fx + 30, fy + 4))
        self.ground = g
        nt = {"plain": 6, "forest": 16, "hills": 5, "swamp": 6}[self.terrain]
        for _ in range(nt):
            for _try in range(20):
                x, y = rnd.randint(90, 230), rnd.randint(30, 196)
                if rnd.random() < 0.3:
                    x = rnd.randint(10, 310)
                    y = rnd.choice([rnd.randint(24, 32), rnd.randint(190, 198)])
                if all(abs(x - tx) > 12 or abs(y - ty) > 10 for tx, ty, _ in self.trees):
                    self.trees.append((x, y, rnd.randrange(4)))
                    break

    def spawn(self, side, counts):
        inf, cav, art = counts
        bx = 46 if side == 0 else W - 46
        d = 1 if side == 0 else -1
        rows = 8
        for i in range(inf):
            col, row = i // rows, i % rows
            nic = min(rows, inf - col * rows)
            y = 112 + (row - (nic - 1) / 2) * 14
            self.units.append(Unit(side, "inf", bx + d * (14 - col * 12), y))
        for i in range(cav):
            top = i % 2 == 0
            k = i // 2
            y = (40 + k * 10) if top else (186 - k * 10)
            self.units.append(Unit(side, "cav", bx + d * (8 - k * 4), y))
        for i in range(art):
            y = 112 + (i - (art - 1) / 2) * 30
            self.units.append(Unit(side, "art", bx - d * 30, y))

    # --- logic
    def alive(self, side):
        return [u for u in self.units if u.alive and u.side == side]

    def handle(self, e):
        if e.type == pygame.MOUSEMOTION:
            self.mouse = e.pos
        if self.over:
            if self.end_t > 1.2 and (e.type == pygame.MOUSEBUTTONDOWN or
                                     (e.type == pygame.KEYDOWN and e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_ESCAPE))):
                self.finish_out()
            return
        mine = self.alive(0)
        if e.type == pygame.MOUSEBUTTONDOWN:
            if e.button == 1:
                self.drag = e.pos
            elif e.button == 3:
                self.order(e.pos)
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1 and self.drag:
            x0, y0 = self.drag
            x1, y1 = e.pos
            add = pygame.key.get_mods() & pygame.KMOD_SHIFT
            if not add:
                for u in mine:
                    u.sel = False
            if abs(x1 - x0) < 3 and abs(y1 - y0) < 3:
                best = min(mine, key=lambda u: (u.x - x1) ** 2 + (u.y - 5 - y1) ** 2, default=None)
                if best and (best.x - x1) ** 2 + (best.y - 5 - y1) ** 2 < 100:
                    if pygame.key.get_mods() & pygame.KMOD_CTRL or e.button == 1 and getattr(self, "_dbl", 0) > self.t:
                        for u in mine:
                            if u.kind == best.kind:
                                u.sel = True
                    best.sel = True
                    self._dbl = self.t + 0.35
            else:
                r = pygame.Rect(min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0))
                for u in mine:
                    if r.collidepoint(u.x, u.y - 4):
                        u.sel = True
            self.drag = None
            self.game.audio.play("click", 0.4)
        elif e.type == pygame.KEYDOWN:
            k = e.key
            groups = {pygame.K_1: "inf", pygame.K_2: "cav", pygame.K_3: "art"}
            if k in groups:
                for u in mine:
                    u.sel = u.kind == groups[k]
            elif k in (pygame.K_4, pygame.K_a):
                for u in mine:
                    u.sel = True
            elif k == pygame.K_SPACE:
                for u in mine:
                    if u.sel:
                        u.state = "advance"
                self.game.audio.play("bugle", 0.6)
            elif k == pygame.K_h:
                for u in mine:
                    if u.sel:
                        u.state = "idle"
            elif k == pygame.K_F1:
                self.help = 0 if self.help > 0 else 999
            elif k in (pygame.K_r, pygame.K_ESCAPE):
                if self.retreat_t > 0:
                    self.do_retreat()
                else:
                    self.retreat_t = 2.5

    def order(self, pos):
        sel = [u for u in self.alive(0) if u.sel]
        if not sel:
            return
        foes = self.alive(1)
        tgt = min(foes, key=lambda u: (u.x - pos[0]) ** 2 + (u.y - 5 - pos[1]) ** 2, default=None)
        if tgt and (tgt.x - pos[0]) ** 2 + (tgt.y - 5 - pos[1]) ** 2 < 120:
            for u in sel:
                u.state, u.target = "attack", tgt
            self.parts.append([tgt.x, tgt.y - 14, 0, 0, 0.5, 0.5, RED, "mark"])
            return
        n = len(sel)
        cols = max(1, int(math.ceil(math.sqrt(n * 0.5))))
        rows = int(math.ceil(n / cols))
        sel.sort(key=lambda u: u.y)
        for i, u in enumerate(sel):
            c, r = i // rows, i % rows
            u.tx = clamp(pos[0] - c * 11, 6, W - 6)
            u.ty = clamp(pos[1] + (r - (rows - 1) / 2) * 11, 20, H - 3)
            u.state = "move"
        self.parts.append([pos[0], pos[1], 0, 0, 0.5, 0.5, YELLOW, "mark"])

    def do_retreat(self):
        mine = self.alive(0)
        random.shuffle(mine)
        for u in mine[: int(len(mine) * 0.3 + 0.5)]:
            u.alive = False
        self.retreated = True
        self.end(False)

    def damage(self, u, n):
        if not u.alive:
            return
        u.hp -= n
        u.hurt = 0.18
        if u.hp <= 0:
            u.alive = False
            c = self.game.sprites.corpse[(self.fac[u.side], u.kind)]
            if u.face < 0:
                c = pygame.transform.flip(c, True, False)
            self.ground.blit(c, (int(u.x - c.get_width() / 2), int(u.y - c.get_height() + 2)))
            for _ in range(5):
                self.parts.append([u.x, u.y - 4, random.uniform(-20, 20), random.uniform(-40, -10), 0.5, 0.5,
                                   (140, 30, 30), "p"])

    def smoke(self, x, y, n=3, big=False):
        for _ in range(n):
            life = random.uniform(1.0, 2.2) * (1.6 if big else 1)
            self.smokes.append([x + random.uniform(-2, 2), y + random.uniform(-2, 2), random.uniform(1.5, 3) * (2 if big else 1),
                                life, life, random.uniform(-4, 4), random.uniform(-9, -3)])

    def fire(self, u, tgt, d):
        if u.reload > 0:
            return
        u.reload = random.uniform(3.4, 4.6)          # muzzle-loading musket: slow reload
        u.fire_t = 0.3
        p = 0.50 - 0.30 * (d / RANGE_INF)
        if any(abs(tgt.x - tx) < 12 and abs(tgt.y - ty) < 10 for tx, ty, _ in self.trees):
            p *= 0.65
        hit = random.random() < p
        mx, my = u.x + 6 * u.face, u.y - 7
        ex, ey = (tgt.x, tgt.y - 5) if hit else (tgt.x + random.uniform(-10, 10), tgt.y + random.uniform(-8, 4))
        self.tracers.append([mx, my, ex, ey, 0.06])
        self.smoke(mx + 2 * u.face, my, 2)
        self.game.audio.play("shot", random.uniform(0.25, 0.45))
        if hit:
            self.damage(tgt, 1)
        else:
            self.parts.append([ex, ey, 0, -15, 0.2, 0.2, (200, 180, 140), "p"])

    def fire_art(self, u, tgt, d):
        if u.reload > 0:
            return
        u.reload = random.uniform(6.5, 8.0)
        u.fire_t = 0.35
        sp = 6 + d * 0.06
        tx, ty = tgt.x + random.uniform(-sp, sp), tgt.y + random.uniform(-sp * 0.6, sp * 0.6)
        mx, my = u.x + 10 * u.face, u.y - 8
        self.shells.append([mx, my, tx, ty, 0.0, 0.5 + d / 260, u.side])
        self.smoke(mx + 3 * u.face, my, 6, True)
        self.game.audio.play("boom", 0.5)
        self.shake = max(self.shake, 0.08)

    def step(self, u, dt, foes):
        u.reload -= dt
        u.melee -= dt
        u.fire_t -= dt
        u.hurt -= dt
        u.retarget -= dt
        if u.retarget <= 0 or (u.near is not None and not u.near.alive):
            u.near = min(foes, key=lambda f: (f.x - u.x) ** 2 + (f.y - u.y) ** 2, default=None)
            u.retarget = random.uniform(0.25, 0.45)
        goal = None
        tgt = None
        if u.state == "attack":
            if u.target is not None and u.target.alive:
                tgt = u.target
            else:
                u.state = "advance" if u.side == 1 else "idle"
                u.target = None
        if u.state == "advance":
            tgt = u.near
        if u.state == "move":
            goal = (u.tx, u.ty)
            if (u.x - u.tx) ** 2 + (u.y - u.ty) ** 2 < 4:
                u.state = "idle"
                goal = None
        if u.state == "idle" and u.near is not None:
            d = math.hypot(u.near.x - u.x, u.near.y - u.y)
            rng = {"inf": RANGE_INF, "cav": CAV_AGGRO, "art": RANGE_ART[1]}[u.kind]
            if d <= rng:
                tgt = u.near
        active = u.state in ("attack", "advance")
        if tgt is not None:
            d = math.hypot(tgt.x - u.x, tgt.y - u.y)
            if d < 9:
                if u.melee <= 0:
                    u.melee = {"inf": 1.4, "cav": 0.95, "art": 1.8}[u.kind]
                    chance = {"inf": 0.32, "cav": 0.55, "art": 0.22}[u.kind]
                    if random.random() < chance:
                        self.damage(tgt, 1)
                    self.game.audio.play("clash", 0.35)
                    u.fire_t = 0.15
                if u.kind == "cav":
                    goal = (tgt.x + random.uniform(-2, 2), tgt.y)
            elif u.kind == "inf":
                if d <= RANGE_INF:
                    self.fire(u, tgt, d)
                elif active:
                    goal = (tgt.x, tgt.y)
            elif u.kind == "cav":
                goal = (tgt.x, tgt.y)
            else:
                if RANGE_ART[0] <= d <= RANGE_ART[1]:
                    self.fire_art(u, tgt, d)
                elif active and d > RANGE_ART[1]:
                    goal = (tgt.x, tgt.y)
            if goal is None:
                u.face = 1 if tgt.x > u.x else -1
        if goal is not None:
            dx, dy = goal[0] - u.x, goal[1] - u.y
            d = math.hypot(dx, dy)
            sp = USPEED[u.kind] * (0.75 if self.terrain == "swamp" else 1.0) * (0.85 if self.winter else 1.0)
            if d > 0.5:
                s = min(d, sp * dt)
                u.x += dx / d * s
                u.y += dy / d * s
                if abs(dx) > 0.5:
                    u.face = 1 if dx > 0 else -1
                u.moving = True
                u.walk += dt * (9 if u.kind == "cav" else 6)
            else:
                u.moving = False
        else:
            u.moving = False
        u.x = clamp(u.x, 6, W - 6)
        u.y = clamp(u.y, 22, H - 2)

    def separate(self):
        al = [u for u in self.units if u.alive]
        n = len(al)
        for i in range(n):
            a = al[i]
            for j in range(i + 1, n):
                b = al[j]
                dx, dy = b.x - a.x, b.y - a.y
                if -7 < dx < 7 and -5 < dy < 5:
                    d = math.hypot(dx, dy * 1.4) or 0.01
                    if d < 6:
                        push = (6 - d) * 0.5
                        ux, uy = dx / d, dy / d
                        if a.kind != "art":
                            a.x -= ux * push
                            a.y -= uy * push
                        if b.kind != "art":
                            b.x += ux * push
                            b.y += uy * push
            for tx, ty, _ in self.trees:
                dx, dy = a.x - tx, a.y - ty
                if -5 < dx < 5 and -3 < dy < 3:
                    # going around the trunk: steps out vertically beside the tree so it can keep moving
                    sy = 1 if (dy > 0 or (dy == 0 and id(a) % 2)) else -1
                    a.y = clamp(ty + sy * 3.1, 22, H - 2)

    def ai_orders(self, dt):
        self.ai_t -= dt
        if self.ai_t > 0 or self.t < 1.2:
            return
        self.ai_t = 0.5
        pl = self.alive(0)
        if not pl:
            return
        for u in self.alive(1):
            if u.kind == "inf":
                if self.player_attacks and self.t < 22:
                    if u.near and math.hypot(u.near.x - u.x, u.near.y - u.y) < RANGE_INF + 25:
                        u.state = "advance"
                else:
                    if u.state != "attack":
                        u.state = "advance"
            elif u.kind == "cav":
                if self.t < 3.5:
                    continue
                if u.state != "attack" or u.target is None or not u.target.alive:
                    arts = [p for p in pl if p.kind == "art"]
                    if arts and random.random() < 0.6:
                        tgt = min(arts, key=lambda p: (p.x - u.x) ** 2 + (p.y - u.y) ** 2)
                    else:
                        tgt = u.near or pl[0]
                    u.state, u.target = "attack", tgt
            else:
                if u.near and math.hypot(u.near.x - u.x, u.near.y - u.y) > RANGE_ART[1]:
                    u.state = "advance"
                else:
                    u.state = "idle"

    def update(self, dt):
        self.t += dt
        self.shake = max(0.0, self.shake - dt)
        self.help -= dt
        if self.retreat_t > 0:
            self.retreat_t -= dt
        if not self.over:
            self.ai_orders(dt)
            al = [self.alive(0), self.alive(1)]
            for u in self.units:
                if u.alive:
                    self.step(u, dt, al[1 - u.side])
            self.separate()
            if not self.alive(0):
                self.end(False)
            elif not self.alive(1):
                self.end(True)
        else:
            self.end_t += dt
        for s in self.shells[:]:
            s[4] += dt
            if s[4] >= s[5]:
                self.shells.remove(s)
                self.explode(s[2], s[3], s[6])
        for s in self.smokes:
            s[0] += s[5] * dt
            s[1] += s[6] * dt
            s[2] += dt * 2.2
            s[3] -= dt
        self.smokes = [s for s in self.smokes if s[3] > 0]
        for p in self.parts:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += 90 * dt if p[7] == "p" else 0
            p[4] -= dt
        self.parts = [p for p in self.parts if p[4] > 0]
        for tr in self.tracers:
            tr[4] -= dt
        self.tracers = [t for t in self.tracers if t[4] > 0]
        for s in self.snow:
            s[1] += s[2] * dt
            s[0] += math.sin(self.t * 2 + s[2]) * 8 * dt
            if s[1] > H:
                s[1], s[0] = 12, random.uniform(0, W)

    def explode(self, x, y, side):
        self.game.audio.play("shell", 0.8)
        self.shake = max(self.shake, 0.3)
        self.smoke(x, y - 2, 8, True)
        for _ in range(16):
            self.parts.append([x, y - 2, random.uniform(-40, 40), random.uniform(-70, -20), 0.6, 0.6,
                               random.choice([(110, 80, 50), (80, 60, 40), (250, 200, 80)]), "p"])
        pygame.draw.ellipse(self.ground, (70, 56, 40), (x - 5, y - 2, 10, 4))
        for u in self.units:
            if u.alive and u.side != side:
                d = math.hypot(u.x - x, (u.y - y) * 1.3)
                if d < 6:
                    self.damage(u, 2)
                elif d < 13:
                    self.damage(u, 1)

    def end(self, won):
        if self.over:
            return
        self.over = True
        self.won = won
        self.end_t = 0
        self.game.audio.play("fanfare" if won else "defeat")
        cnt = []
        for side in (0, 1):
            c = [0, 0, 0]
            for u in self.alive(side):
                c[("inf", "cav", "art").index(u.kind)] += 1
            cnt.append(c)
        self.result = cnt

    def finish_out(self):
        pc, ac = self.result
        self.on_done(pc, ac, self.won, self.retreated)

    # --- drawing
    def sprite(self, u):
        spr = self.game.sprites
        f = self.fac[u.side]
        if u.kind == "inf":
            frame = (1, 0, 2, 0)[int(u.walk) % 4] if u.moving else 0
            return spr.sold[(f, frame, 1 if u.fire_t > 0 else 0, u.face)]
        if u.kind == "cav":
            return spr.cav[(f, int(u.walk) % 2 if u.moving else 0, 1 if (u.state in ("attack", "advance") or u.fire_t > 0) else 0, u.face)]
        return spr.art[(f, 1 if u.fire_t > 0 else 0, u.face)]

    def draw(self, surf):
        ox = int(random.uniform(-2, 2)) if self.shake > 0 else 0
        oy = int(random.uniform(-2, 2)) if self.shake > 0 else 0
        surf.blit(self.ground, (ox, oy))
        objs = [(ty, 0, (tx, ty, v)) for tx, ty, v in self.trees] + [(u.y, 1, u) for u in self.units if u.alive]
        objs.sort(key=lambda o: o[0])
        trees = self.game.sprites.trees
        for _, kind, o in objs:
            if kind == 0:
                tx, ty, v = o
                surf.blit(trees[v], (tx - 8 + ox, ty - 19 + oy))
            else:
                u = o
                s = self.sprite(u)
                x, y = int(u.x - s.get_width() / 2) + ox, int(u.y - s.get_height()) + oy
                if u.sel:
                    pygame.draw.ellipse(surf, YELLOW, (int(u.x) - 5 + ox, int(u.y) - 1 + oy, 10, 4), 1)
                surf.blit(s, (x, y))
                if u.hurt > 0:
                    surf.set_at((int(u.x) + ox, y - 2), (255, 80, 60))
                if u.fire_t > 0.15 and u.kind != "cav":
                    fx = int(u.x + (7 if u.kind == "inf" else 12) * u.face) + ox
                    fy = int(u.y - (7 if u.kind == "inf" else 9)) + oy
                    pygame.draw.circle(surf, (255, 230, 120), (fx, fy), 2 if u.kind == "inf" else 3)
        for s in self.shells:
            k = s[4] / s[5]
            x = lerp(s[0], s[2], k)
            yb = lerp(s[1], s[3], k)
            hgt = math.sin(k * math.pi) * (20 + abs(s[2] - s[0]) * 0.22)
            pygame.draw.ellipse(surf, (40, 50, 30), (x - 2 + ox, yb - 1 + oy, 4, 2))
            pygame.draw.circle(surf, (30, 30, 30), (int(x) + ox, int(yb - hgt) + oy), 2)
        for tr in self.tracers:
            pygame.draw.line(surf, (255, 240, 160), (tr[0] + ox, tr[1] + oy), (tr[2] + ox, tr[3] + oy))
        self.smoke_layer.fill((0, 0, 0, 0))
        for s in self.smokes:
            a = int(170 * (s[3] / s[4]))
            pygame.draw.circle(self.smoke_layer, (232, 232, 226, a), (int(s[0]) + ox, int(s[1]) + oy), int(s[2]))
        surf.blit(self.smoke_layer, (0, 0))
        for p in self.parts:
            if p[7] == "mark":
                k = p[4] / p[5]
                r = int(2 + 5 * (1 - k))
                pygame.draw.circle(surf, p[6], (int(p[0]), int(p[1])), r, 1)
            else:
                surf.set_at((int(p[0]) + ox, int(p[1]) + oy), p[6])
        for s in self.snow:
            surf.set_at((int(s[0]) % W, int(s[1])), (250, 250, 255))
        if self.drag:
            x0, y0 = self.drag
            x1, y1 = self.mouse
            pygame.draw.rect(surf, YELLOW, (min(x0, x1), min(y0, y1), abs(x1 - x0) + 1, abs(y1 - y0) + 1), 1)
        self.draw_hud(surf)

    def draw_hud(self, surf):
        surf.fill((22, 20, 30), (0, 0, W, 13))
        pygame.draw.line(surf, (120, 100, 70), (0, 13), (W, 13))
        spr = self.game.sprites
        for side in (0, 1):
            al = self.alive(side)
            c = [sum(1 for u in al if u.kind == k) for k in ("inf", "cav", "art")]
            f = FACTIONS[self.fac[side]]
            s = f"{f['short']}  {c[0]}/{c[1]}/{c[2]}"
            if side == 0:
                surf.blit(spr.flags[self.fac[0]], (3, 4))
                text(surf, s, 13, 2, f["ui"], 14)
            else:
                surf.blit(spr.flags[self.fac[1]], (W - 10, 4))
                text(surf, s, W - 13, 2, f["ui"], 14, BLACK, "right")
        nsel = sum(1 for u in self.alive(0) if u.sel)
        mid = f"Selected: {nsel}" if nsel else self.place
        text(surf, mid, W // 2, 2, (240, 220, 170), 14, BLACK, "center")
        if self.help > 0 and not self.over:
            bar = pygame.Surface((W, 23), pygame.SRCALPHA)
            bar.fill((0, 0, 0, 150))
            surf.blit(bar, (0, H - 23))
            text(surf, "Left mouse: select (drag)   Right mouse: move / attack", W // 2, H - 22, (240, 240, 220), 14, BLACK, "center")
            text(surf, "1-2-3: inf/cav/art  4: all  Space: charge  R: retreat  F1", W // 2, H - 11, (240, 240, 220), 14, BLACK, "center")
        if self.t < 2.2 and not self.over:
            outlined_title(surf, "BATTLE!", W // 2, 70, 40, (255, 240, 140), (210, 90, 40))
            text(surf, self.place, W // 2, 102, WHITE, 18, BLACK, "center")
        if self.retreat_t > 0 and not self.over:
            text(surf, "Retreat? Press R again!", W // 2, 30, (255, 150, 120), 16, BLACK, "center")
        if self.over:
            k = min(1.0, self.end_t * 2)
            box = pygame.Rect(0, 0, 220, 96)
            box.center = (W // 2, H // 2)
            sh = pygame.Surface((W, H), pygame.SRCALPHA)
            sh.fill((0, 0, 0, int(110 * k)))
            surf.blit(sh, (0, 0))
            bevel(surf, box, (110, 84, 56))
            if self.won:
                outlined_title(surf, "VICTORY!", W // 2, box.top + 6, 32, (255, 246, 160), (220, 140, 40))
            else:
                outlined_title(surf, "RETREAT" if self.retreated else "DEFEAT", W // 2, box.top + 6, 32,
                               (230, 230, 240), (130, 130, 160))
            pc, ac = self.result
            p0, a0 = self.start
            text(surf, f"Your losses:  inf -{p0[0]-pc[0]}  cav -{p0[1]-pc[1]}  art -{p0[2]-pc[2]}", W // 2, box.top + 38, WHITE, 14, BLACK, "center")
            text(surf, f"Enemy:  inf -{a0[0]-ac[0]}  cav -{a0[1]-ac[1]}  art -{a0[2]-ac[2]}", W // 2, box.top + 50, WHITE, 14, BLACK, "center")
            if self.end_t > 1.2:
                text(surf, "Click to continue", W // 2, box.bottom - 16, YELLOW if int(self.t * 3) % 2 else GOLD, 14, BLACK, "center")


# ---------------------------------------------------------------- wagon chase
def make_wagon(fac, frame):
    f = FACTIONS[fac]
    s = pygame.Surface((40, 20), pygame.SRCALPHA)
    cm = cmap(f)
    paint(s, HORSE_BODY_EMPTY, cm, 22, 4)
    paint(s, HORSE_LEGS[frame], cm, 22, 9)
    pygame.draw.ellipse(s, (236, 230, 210), (2, 0, 22, 18))
    pygame.draw.rect(s, (0, 0, 0, 0), (0, 10, 26, 10))
    for x in (7, 13, 19):
        pygame.draw.line(s, (196, 186, 160), (x, 1), (x, 9))
    pygame.draw.rect(s, (126, 84, 42), (2, 9, 22, 6))
    pygame.draw.line(s, (90, 58, 30), (2, 11), (23, 11))
    pygame.draw.line(s, (90, 58, 30), (24, 12), (28, 11))
    for cx in (7, 19):
        pygame.draw.circle(s, (70, 44, 20), (cx, 16), 4, 1)
        if frame:
            pygame.draw.line(s, (70, 44, 20), (cx - 3, 16), (cx + 3, 16))
            pygame.draw.line(s, (70, 44, 20), (cx, 13), (cx, 19))
        else:
            pygame.draw.line(s, (70, 44, 20), (cx - 2, 14), (cx + 2, 18))
            pygame.draw.line(s, (70, 44, 20), (cx + 2, 14), (cx - 2, 18))
    paint(s, ["hhh", "sss", "ccc"], cm, 22, 3)
    return pygame.transform.scale(s, (80, 40))


def make_obstacle(kind):
    if kind == "fence":
        s = pygame.Surface((12, 9), pygame.SRCALPHA)
        for x in (1, 10):
            pygame.draw.line(s, (100, 70, 40), (x, 0), (x, 8))
        pygame.draw.line(s, (150, 110, 64), (0, 2), (11, 2))
        pygame.draw.line(s, (150, 110, 64), (0, 5), (11, 5))
    elif kind == "rock":
        s = pygame.Surface((11, 7), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (110, 106, 100), (0, 0, 11, 9))
        pygame.draw.ellipse(s, (170, 166, 160), (2, 1, 5, 3))
    elif kind == "log":
        s = pygame.Surface((14, 5), pygame.SRCALPHA)
        pygame.draw.rect(s, (110, 72, 36), (0, 0, 14, 5))
        pygame.draw.line(s, (80, 52, 24), (0, 2), (13, 2))
        pygame.draw.ellipse(s, (190, 150, 100), (11, 0, 3, 5))
    else:
        s = pygame.Surface((7, 8), pygame.SRCALPHA)
        pygame.draw.rect(s, (130, 86, 44), (0, 0, 7, 8))
        pygame.draw.line(s, (60, 60, 60), (0, 2), (6, 2))
        pygame.draw.line(s, (60, 60, 60), (0, 5), (6, 5))
    return pygame.transform.scale(s, (s.get_width() * 2, s.get_height() * 2))


class ChaseScene:
    GROUND = 160
    RX = 70
    JUMP_V, GRAVITY = 215.0, 400.0     # jump: approx. 1.07 s air time, 58 units high
    HIT_X = (-8, 8)                    # horizontal collision range of the horse's body relative to RX
    CLEAR = 5                          # the hooves still clear the obstacle when this far below its top

    def __init__(self, game, pfac, efac, on_done):
        self.game, self.on_done = game, on_done
        self.rider = [pygame.transform.scale(make_cav(FACTIONS[pfac], fr, 1), (32, 28)) for fr in (0, 1)]
        self.wagon = [make_wagon(efac, fr) for fr in (0, 1)]
        self.osp = {k: make_obstacle(k) for k in ("fence", "rock", "log", "barrel")}
        self.px, self.py, self.vy = 0.0, 0.0, 0.0
        self.speed, self.stam = 60.0, 1.0
        self.wx, self.wspeed = 150.0, 70.0
        self.obs = []
        x = 150.0
        while x < 5000:
            x += random.uniform(170, 300)
            self.obs.append([x, random.choice(["fence", "rock", "log"]), False])
        self.t, self.state, self.stumble, self.drop = 0.0, "intro", 0.0, 5.0
        self.shake = 0.0
        self.gold = 0
        self.dust = []
        self.mx = [vnoise(i * 0.03, 1.5, 5) for i in range(2000)]

    def handle(self, e):
        if e.type == pygame.KEYDOWN and e.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w) or \
                e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.state == "run" and self.py <= 0 and self.stumble <= 0:
                self.vy = self.JUMP_V
                self.game.audio.play("jump")
            elif self.state == "run":
                self.jbuf = 0.18               # buffered jump: starts on landing
            elif self.state == "end" and self.t > 1.5:
                self.on_done(self.gold)
        if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE and self.state != "end":
            self.state, self.t, self.gold = "end", 0, 0
            self.result = "The wagon got away..."

    def update(self, dt):
        self.t += dt
        self.shake = max(0, self.shake - dt)
        if self.state == "intro":
            if self.t > 2.2:
                self.state, self.t = "run", 0.0
            return
        if self.state != "run":
            return
        keys = pygame.key.get_pressed()
        spur = keys[pygame.K_RIGHT] or keys[pygame.K_d] or pygame.mouse.get_pressed()[2]
        if self.stumble > 0:
            self.stumble -= dt
            target = 22
        elif spur and self.stam > 0.02:
            target = 112
            self.stam -= 0.3 * dt
        else:
            target = 58
            self.stam = min(1.0, self.stam + 0.2 * dt)
        self.speed += (target - self.speed) * min(1.0, dt * 1.8)
        self.px += self.speed * dt
        if self.py > 0 or self.vy > 0:
            self.vy -= self.GRAVITY * dt
            self.py += self.vy * dt
            if self.py <= 0:
                self.py, self.vy = 0.0, 0.0
        self.jbuf = getattr(self, "jbuf", 0.0) - dt
        if self.jbuf > 0 and self.py <= 0 and self.vy <= 0 and self.stumble <= 0:
            self.jbuf = 0.0
            self.vy = self.JUMP_V
            self.game.audio.play("jump")
        self.wspeed = 72 + 9 * math.sin(self.t * 0.8)
        self.wx += self.wspeed * dt
        self.drop -= dt
        if self.drop <= 0:
            bx = self.wx - 6
            if any(abs(o[0] - bx) < 80 for o in self.obs):
                self.drop = 0.4                # spot taken: drops the barrel a little later
            else:
                self.drop = random.uniform(4.5, 7.5)
                self.obs.append([bx, "barrel", False])
                self.obs.sort(key=lambda o: o[0])
        for o in self.obs:
            if o[2]:
                continue
            spr = self.osp[o[1]]
            ox = o[0] - self.px + self.RX
            if ox + spr.get_width() > self.RX + self.HIT_X[0] and ox < self.RX + self.HIT_X[1] and \
                    self.py < spr.get_height() - self.CLEAR:
                o[2] = True
                self.stumble = 0.8
                self.speed *= 0.35
                self.shake = 0.3
                self.game.audio.play("thud")
        if random.random() < 0.5:
            self.dust.append([self.RX - 8, self.GROUND - self.py, random.uniform(-30, -10), random.uniform(-12, -2), 0.5])
        for d in self.dust:
            d[0] += d[2] * dt
            d[1] += d[3] * dt
            d[4] -= dt
        self.dust = [d for d in self.dust if d[4] > 0]
        gap = self.wx - self.px
        if gap < 24:
            self.state, self.t = "end", 0.0
            self.gold = random.randint(14, 22)
            self.result = f"You caught it! Loot: {self.gold} gold"
            self.game.audio.play("fanfare")
        elif self.t > 35 or gap > 330:
            self.state, self.t = "end", 0.0
            self.gold = 0
            self.result = "The wagon got away..."
            self.game.audio.play("defeat")

    def draw(self, surf):
        sx = int(random.uniform(-2, 2)) if self.shake > 0 else 0
        copper(surf, (0, 0, W, 120), [(0, (40, 30, 90)), (0.5, (200, 100, 90)), (0.8, (250, 180, 100)), (1, (255, 220, 150))], 3)
        pygame.draw.circle(surf, (255, 236, 170), (250, 70), 16)
        cam = self.px
        mx = self.mx
        for x in range(W):
            i = int((x + cam * 0.15) * 0.5) % 2000
            h = 55 + mx[i] * 40
            pygame.draw.line(surf, (110, 80, 120), (x, 120 - h + 20), (x, 120))
        for x in range(W):
            i = int((x + cam * 0.4) * 0.8 + 700) % 2000
            h = 20 + mx[i] * 26
            pygame.draw.line(surf, (60, 110, 60), (x, 140 - h), (x, 140))
        surf.fill((84, 140, 56), (0, 140, W, 60))
        surf.fill((150, 112, 70), (0, self.GROUND - 2, W, 14))
        for i in range(-1, 12):
            x = int(i * 32 - cam % 32)
            pygame.draw.line(surf, (120, 88, 52), (x, self.GROUND + 3), (x + 10, self.GROUND + 3))
            pygame.draw.line(surf, (70, 120, 48), (x + 16, 180), (x + 18, 176))
        for i in range(-1, 6):
            x = int(i * 70 - (cam * 0.7) % 70)
            pygame.draw.line(surf, (100, 70, 40), (x, 146), (x, 154))
            pygame.draw.line(surf, (120, 90, 56), (x - 35, 148), (x + 35, 148))
        for o in self.obs:
            ox = o[0] - cam + self.RX
            if -30 < ox < W + 30:
                s = self.osp[o[1]]
                surf.blit(s, (int(ox) + sx, self.GROUND - s.get_height() + 4))
        gap = self.wx - self.px
        wxs = self.RX + gap
        fr = int(self.t * 8) % 2
        if wxs < W + 40:
            surf.blit(self.wagon[fr], (int(wxs) - 30 + sx, self.GROUND - 36 + int(math.sin(self.t * 14) * 1)))
        for d in self.dust:
            pygame.draw.circle(surf, (190, 160, 120), (int(d[0]), int(d[1])), 2)
        rf = int(self.t * (10 if self.speed > 70 else 6)) % 2 if self.py <= 0 else 1
        img = self.rider[rf]
        if self.stumble > 0:
            img = pygame.transform.rotate(img, 12)
        surf.blit(img, (self.RX - 16 + sx, self.GROUND - 26 - int(self.py)))
        # HUD
        surf.fill((22, 20, 30), (0, 0, W, 14))
        text(surf, "WAGON CHASE", 4, 2, GOLD, 16)
        text(surf, "Pwr", 110, 3, WHITE, 14)
        pygame.draw.rect(surf, (60, 60, 60), (130, 4, 60, 6))
        pygame.draw.rect(surf, (90, 220, 90) if self.stam > 0.3 else (230, 90, 60), (130, 4, int(60 * self.stam), 6))
        left = max(0, 35 - self.t) if self.state == "run" else 35
        text(surf, f"Time: {int(left)}", 200, 2, WHITE, 16)
        text(surf, f"Dist: {int(max(0, gap - 24))} m", W - 4, 2, WHITE, 16, BLACK, "right")
        if wxs >= W + 10:
            text(surf, ">>", W - 16, self.GROUND - 30, YELLOW, 18)
        if self.state == "intro":
            outlined_title(surf, "GIVE CHASE!", W // 2, 50, 40, (255, 240, 140), (210, 90, 40))
            text(surf, "Right arrow / D / right mouse: gallop (uses stamina)", W // 2, 88, WHITE, 14, BLACK, "center")
            text(surf, "Space / Up / left mouse: jump over obstacles", W // 2, 100, WHITE, 14, BLACK, "center")
        if self.state == "end":
            text(surf, self.result, W // 2, 70, YELLOW if self.gold else (230, 200, 200), 20, BLACK, "center")
            if self.t > 1.5:
                text(surf, "Click to continue", W // 2, 94, WHITE, 14, BLACK, "center")


# ---------------------------------------------------------------- main menu / end
class TitleScene:
    def __init__(self, game):
        self.game = game
        self.t = 0.0
        self.side = 0
        self.diff = 1
        self.idx = 3
        self.mouse = (0, 0)
        self.marchers = []
        for i in range(7):
            self.marchers.append([-20 - i * 16, 0])
            self.marchers.append([W + 20 + i * 16, 1])
        self.hills = [vnoise(i * 0.04, 2.2, 3) for i in range(1200)]
        game.audio.play_music()

    def items(self):
        return [f"Side: {FACTIONS[self.side]['name']}",
                f"Difficulty: {('Easy', 'Normal', 'Hard')[self.diff]}",
                f"Music: {'On' if self.game.audio.music_on else 'Off'}  (M)",
                "New campaign",
                "Quit"]

    def item_rect(self, i):
        return pygame.Rect(W // 2 - 80, 112 + i * 15, 160, 13)

    def activate(self, i):
        self.game.audio.play("click", 0.6)
        if i == 0:
            self.side = 1 - self.side
        elif i == 1:
            self.diff = (self.diff + 1) % 3
        elif i == 2:
            self.game.audio.toggle_music()
        elif i == 3:
            self.game.set_scene(MapScene(self.game, self.side, self.diff))
        elif i == 4:
            pygame.event.post(pygame.event.Event(pygame.QUIT))

    def handle(self, e):
        if e.type == pygame.MOUSEMOTION:
            self.mouse = e.pos
            for i in range(5):
                if self.item_rect(i).collidepoint(e.pos):
                    self.idx = i
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for i in range(5):
                if self.item_rect(i).collidepoint(e.pos):
                    self.activate(i)
        elif e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_UP, pygame.K_w):
                self.idx = (self.idx - 1) % 5
            elif e.key in (pygame.K_DOWN, pygame.K_s):
                self.idx = (self.idx + 1) % 5
            elif e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self.activate(self.idx)
            elif e.key in (pygame.K_LEFT, pygame.K_RIGHT) and self.idx in (0, 1):
                self.activate(self.idx)
            elif e.key == pygame.K_ESCAPE:
                pygame.event.post(pygame.event.Event(pygame.QUIT))

    def update(self, dt):
        self.t += dt
        for m in self.marchers:
            m[0] += (14 if m[1] == 0 else -14) * dt
        if all(m[0] > W + 20 for m in self.marchers if m[1] == 0):
            for i, m in enumerate([m for m in self.marchers if m[1] == 0]):
                m[0] = -20 - i * 16
        if all(m[0] < -20 for m in self.marchers if m[1] == 1):
            for i, m in enumerate([m for m in self.marchers if m[1] == 1]):
                m[0] = W + 20 + i * 16

    def draw(self, surf):
        copper(surf, (0, 0, W, 150), [(0, (16, 18, 60)), (0.45, (90, 50, 110)), (0.75, (220, 110, 80)), (1, (255, 200, 120))], 3)
        pygame.draw.circle(surf, (255, 230, 160), (W // 2, 128), 26)
        for i in range(0, 52, 6):
            pygame.draw.line(surf, (255, 200, 120), (W // 2 - 30, 128 + i - 26), (W // 2 + 30, 128 + i - 26))
        for x in range(W):
            h = 30 + self.hills[int(x + self.t * 4) % 1200] * 40
            pygame.draw.line(surf, (70, 50, 90), (x, 150 - h), (x, 150))
        for x in range(W):
            h = 12 + self.hills[(int(x + self.t * 10) + 500) % 1200] * 22
            pygame.draw.line(surf, (40, 76, 50), (x, 166 - h), (x, 166))
        surf.fill((60, 104, 52), (0, 166, W, 34))
        for i in range(0, W, 8):
            surf.set_at(((i + int(self.t * 20)) % W, 170 + (i * 7) % 26), (90, 140, 70))
        spr = self.game.sprites
        for m in self.marchers:
            fr = (1, 0, 2, 0)[int(self.t * 6 + m[0] * 0.1) % 4]
            s = spr.sold[(m[1], fr, 0, 1 if m[1] == 0 else -1)]
            surf.blit(s, (int(m[0]), 178 + (0 if m[1] == 0 else 10)))
        wave_flag(surf, spr.flags_big[0], 20, 16, self.t, 2.5)
        wave_flag(surf, spr.flags_big[1], W - 56, 16, self.t + 1.3, 2.5)
        outlined_title(surf, "North & South", W // 2, 14, 44, (255, 246, 180), (220, 120, 40))
        text(surf, "B O R D E R   W A R", W // 2, 48, (250, 230, 200), 18, (40, 10, 30), "center")
        text(surf, "a chronicle of a fictional frontier, 1861", W // 2, 64, (230, 200, 220), 14, (30, 10, 30), "center")
        panel = pygame.Surface((176, 80), pygame.SRCALPHA)
        panel.fill((10, 8, 24, 170))
        surf.blit(panel, (W // 2 - 88, 108))
        pygame.draw.rect(surf, (200, 160, 90), (W // 2 - 88, 108, 176, 80), 1)
        for i, it in enumerate(self.items()):
            r = self.item_rect(i)
            if i == self.idx:
                copper(surf, r, [(0, (120, 60, 30)), (0.5, (220, 140, 60)), (1, (120, 60, 30))], 1)
            text(surf, it, r.centerx, r.top + 2, WHITE if i == self.idx else (220, 210, 190), 14, BLACK, "center")
        text(surf, "F11: fullscreen", W - 3, H - 10, (200, 220, 200), 12, BLACK, "right")


class EndScene:
    def __init__(self, game, won, mapscene):
        self.game, self.won = game, won
        self.t = 0.0
        self.ms = mapscene
        self.parts = []
        self.rain = [[random.uniform(0, W), random.uniform(0, H)] for _ in range(120)]
        game.audio.stop_music()
        game.audio.play("fanfare" if won else "defeat")

    def handle(self, e):
        if self.t > 1.5 and (e.type == pygame.MOUSEBUTTONDOWN or e.type == pygame.KEYDOWN):
            self.game.set_scene(TitleScene(self.game))

    def update(self, dt):
        self.t += dt
        if self.won:
            if random.random() < dt * 2.5:
                x, y = random.uniform(40, W - 40), random.uniform(30, 100)
                col = random.choice([(255, 220, 90), (120, 180, 255), (255, 120, 120), (220, 255, 220)])
                for _ in range(40):
                    a = random.uniform(0, 6.28)
                    sp = random.uniform(20, 60)
                    self.parts.append([x, y, math.cos(a) * sp, math.sin(a) * sp, 1.6, col])
                self.game.audio.play("boom", 0.25)
            for p in self.parts:
                p[0] += p[2] * dt
                p[1] += p[3] * dt
                p[3] += 30 * dt
                p[4] -= dt
            self.parts = [p for p in self.parts if p[4] > 0]
        else:
            for r in self.rain:
                r[1] += 160 * dt
                r[0] -= 30 * dt
                if r[1] > H:
                    r[1], r[0] = 0, random.uniform(0, W + 60)

    def draw(self, surf):
        if self.won:
            copper(surf, (0, 0, W, H), [(0, (8, 8, 30)), (1, (40, 30, 80))], 4)
            for p in self.parts:
                surf.set_at((int(p[0]) % W, int(p[1]) % H), p[5])
        else:
            copper(surf, (0, 0, W, H), [(0, (40, 40, 50)), (1, (80, 80, 90))], 4)
            for r in self.rain:
                pygame.draw.line(surf, (150, 160, 190), (r[0], r[1]), (r[0] - 2, r[1] + 5))
        ms = self.ms
        spr = self.game.sprites
        wave_flag(surf, spr.flags_big[ms.player if self.won else ms.ai], W // 2 - 17, 108, self.t, 2.5)
        if self.won:
            outlined_title(surf, "VICTORY!", W // 2, 30, 44, (255, 246, 160), (220, 130, 40))
            line = f"The fort of {PROVS[ms.capital[ms.ai]][0]} has fallen. The war is over!"
        else:
            outlined_title(surf, "DEFEAT", W // 2, 30, 44, (230, 230, 240), (110, 110, 150))
            line = f"{PROVS[ms.capital[ms.player]][0]} has fallen. The campaign is lost."
        text(surf, line, W // 2, 72, WHITE, 14, BLACK, "center")
        text(surf, f"{MONTHS[ms.month]} {ms.year}  —  campaign length: {ms.rounds} mo.", W // 2, 86, (220, 210, 180), 14, BLACK, "center")
        if self.t > 1.5:
            text(surf, "Press any key", W // 2, 170, YELLOW, 14, BLACK, "center")


# ---------------------------------------------------------------- game
class Game:
    def __init__(self):
        pygame.mixer.pre_init(22050, -16, 1, 512)
        pygame.init()
        pygame.display.set_caption(TITLE)
        self.screen = pygame.display.set_mode((W, H), pygame.SCALED | pygame.RESIZABLE)
        self.clock = pygame.time.Clock()
        self.audio = Audio()
        self.sprites = Sprites()
        icon = pygame.Surface((32, 32), pygame.SRCALPHA)
        icon.blit(pygame.transform.scale(make_flag(0, 16, 11), (32, 22)), (0, 5))
        pygame.display.set_icon(icon)
        self.world = None
        self.scene = TitleScene(self)

    def get_world(self):
        if self.world is None:
            self.screen.fill((16, 12, 24))
            text(self.screen, "Drawing the map...", W // 2, H // 2 - 6, GOLD, 18, BLACK, "center")
            pygame.display.flip()
            self.world = World()
        return self.world

    def set_scene(self, sc):
        self.scene = sc

    def run(self):
        while True:
            dt = min(0.05, self.clock.tick(60) / 1000.0)
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    pygame.quit()
                    return
                if e.type == pygame.KEYDOWN and e.key == pygame.K_F11:
                    pygame.display.toggle_fullscreen()
                    continue
                if e.type == pygame.KEYDOWN and e.key == pygame.K_m:
                    self.audio.toggle_music()
                    continue
                self.scene.handle(e)
            self.scene.update(dt)
            self.scene.draw(self.screen)
            pygame.display.flip()


# ##############################################################################
# PART 2 — MODERN INTERFACE
# ##############################################################################

HERE = Path(__file__).resolve().parent
SETTINGS_PATH = HERE / "North_and_South_settings.json"
SAVE_PATH = HERE / "North_and_South_save.json"

TXT = (236, 239, 245)
MUTED = (150, 158, 176)
ACCENT = (246, 196, 96)
GOOD = (110, 210, 130)
BAD = (236, 104, 92)
PANEL = (15, 18, 26, 222)
FUI = [(104, 148, 245), (196, 196, 204)]
KIND_NAMES = ("Infantry", "Cavalry", "Artillery")
TERRAIN_NAMES = {"plain": "plains", "hills": "hills", "forest": "forest", "swamp": "swamp"}
SEASONS = ["Winter", "Winter", "Spring", "Spring", "Spring", "Summer", "Summer", "Summer", "Autumn", "Autumn", "Autumn", "Winter"]

DEFAULT_SETTINGS = dict(music=0.6, sfx=0.8, fullscreen=False, edge_scroll=True, hints=True)


# ====================================================================== UI helpers
def rpanel(surf, rect, fill=PANEL, radius=12, border=(255, 255, 255, 26), shadow=True):
    r = pygame.Rect(rect)
    if r.w <= 0 or r.h <= 0:
        return r
    if shadow:
        sh = pygame.Surface((r.w + 12, r.h + 12), pygame.SRCALPHA)
        pygame.draw.rect(sh, (0, 0, 0, 70), (6, 9, r.w, r.h), border_radius=radius + 2)
        surf.blit(sh, (r.x - 6, r.y - 6))
    tmp = pygame.Surface(r.size, pygame.SRCALPHA)
    pygame.draw.rect(tmp, fill, tmp.get_rect(), border_radius=radius)
    if border:
        pygame.draw.rect(tmp, border, tmp.get_rect(), 1, border_radius=radius)
    surf.blit(tmp, r.topleft)
    return r


def bar(surf, rect, frac, col, bg=(255, 255, 255, 30), radius=None):
    r = pygame.Rect(rect)
    radius = r.h // 2 if radius is None else radius
    tmp = pygame.Surface(r.size, pygame.SRCALPHA)
    pygame.draw.rect(tmp, bg, tmp.get_rect(), border_radius=radius)
    w = int(r.w * clamp(frac, 0, 1))
    if w > 0:
        pygame.draw.rect(tmp, col, (0, 0, max(w, min(r.w, r.h)), r.h), border_radius=radius)
    surf.blit(tmp, r.topleft)


def bezier(p0, p1, p2, n=28):
    out = []
    for i in range(n + 1):
        t = i / n
        a, b, c = (1 - t) ** 2, 2 * (1 - t) * t, t * t
        out.append((a * p0[0] + b * p1[0] + c * p2[0], a * p0[1] + b * p1[1] + c * p2[1]))
    return out


class UIButton:
    PAL = {"primary": ((204, 148, 54), (244, 192, 92), (30, 20, 8)),
           "danger": ((136, 46, 42), (186, 66, 58), (255, 240, 236)),
           "secondary": ((46, 54, 72), (70, 82, 108), TXT),
           "ghost": ((32, 36, 46), (54, 62, 80), (214, 220, 230))}

    def __init__(self, label, cb=None, key=None, style="secondary", enabled=None, tip=None, keylabel=None):
        self.label, self.cb, self.key, self.style = label, cb, key, style
        self.enabled = enabled
        self.tip = tip
        self.keylabel = keylabel
        self.rect = pygame.Rect(0, 0, 0, 0)
        self.h = 0.0

    def is_enabled(self):
        return self.enabled() if self.enabled else True

    def width(self, g, size=15):
        w = g.font(size, True).size(self.label)[0] + int(28 * g.s)
        if self.keylabel and g.settings["hints"]:
            w += keycap_width(g, self.keylabel) + int(8 * g.s)
        return w

    def hit(self, pos):
        return self.rect.collidepoint(pos) and self.is_enabled()

    def draw(self, g, surf, mouse, focus=False, size=15):
        en = self.is_enabled()
        r = self.rect
        hov = en and (r.collidepoint(mouse) or focus)
        self.h += ((1.0 if hov else 0.0) - self.h) * 0.3
        c0, c1, fg = self.PAL[self.style]
        base = lerpc(c0, c1, self.h)
        if not en:
            base, fg = (38, 42, 52), (112, 118, 130)
        rad = int(8 * g.s)
        pygame.draw.rect(surf, shade(base, -45), r.move(0, max(1, int(2 * g.s))), border_radius=rad)
        pygame.draw.rect(surf, base, r, border_radius=rad)
        pygame.draw.rect(surf, shade(base, 16), (r.x + 2, r.y + 2, r.w - 4, max(1, r.h // 2 - 2)), border_radius=rad)
        f = g.font(size, True)
        lw = f.size(self.label)[0]
        kw = keycap_width(g, self.keylabel) + int(8 * g.s) if (self.keylabel and g.settings["hints"]) else 0
        x = r.centerx - (lw + kw) // 2
        g.text(surf, self.label, (x, r.centery), size, fg, True, "midleft", shadow=self.style != "primary")
        if kw:
            keycap(g, surf, self.keylabel, x + lw + int(8 * g.s), r.centery, dark=self.style == "primary" and en)
        if hov and self.tip and r.collidepoint(mouse):
            g.tip = [(self.tip, TXT, False)]


def keycap_width(g, label):
    return g.font(11, True).size(label)[0] + int(10 * g.s)


def keycap(g, surf, label, x, cy, dark=False):
    f = g.font(11, True)
    w = keycap_width(g, label)
    h = f.get_height() + int(3 * g.s)
    r = pygame.Rect(int(x), int(cy - h / 2), w, h)
    tmp = pygame.Surface(r.size, pygame.SRCALPHA)
    pygame.draw.rect(tmp, (0, 0, 0, 70) if dark else (255, 255, 255, 34), tmp.get_rect(), border_radius=int(4 * g.s))
    pygame.draw.rect(tmp, (0, 0, 0, 90) if dark else (255, 255, 255, 70), tmp.get_rect(), 1, border_radius=int(4 * g.s))
    surf.blit(tmp, r.topleft)
    g.text(surf, label, r.center, 11, (40, 26, 10) if dark else TXT, True, "center", shadow=False)
    return w


def hint_strip(g, surf, items, cx, y):
    """Key hint strip: [(key, description)], centred."""
    if not g.settings["hints"]:
        g.hint_rect = None
        return
    f = g.font(12)
    gap = int(14 * g.s)
    parts = []
    total = 0
    for k, d in items:
        kw = keycap_width(g, k)
        dw = f.size(d)[0]
        parts.append((k, d, kw, dw))
        total += kw + int(5 * g.s) + dw + gap
    total -= gap
    h = int(26 * g.s)
    r = pygame.Rect(0, 0, total + int(24 * g.s), h)
    r.midbottom = (cx, y)
    g.hint_rect = r
    rpanel(surf, r, (12, 14, 20, 190), h // 2, shadow=False)
    x = r.x + int(12 * g.s)
    for k, d, kw, dw in parts:
        keycap(g, surf, k, x, r.centery)
        x += kw + int(5 * g.s)
        g.text(surf, d, (x, r.centery), 12, MUTED, False, "midleft", shadow=False)
        x += dw + gap


# ====================================================================== camera
class Camera:
    def __init__(self, ww, wh, max_mult=4.0):
        self.ww, self.wh = ww, wh
        self.zoom = self.tzoom = 1.0
        self.cx, self.cy = ww / 2, wh / 2
        self.view = pygame.Rect(0, 0, 1, 1)
        self.anchor = None
        self.focus = None
        self.max_mult = max_mult
        self.inited = False

    def fit(self):
        return min(self.view.w / self.ww, self.view.h / self.wh)

    def set_view(self, rect):
        rect = pygame.Rect(rect)
        if rect == self.view and self.inited:
            return
        old = self.fit() if self.inited else None
        self.view = rect
        if not self.inited:
            self.zoom = self.tzoom = self.fit()
            self.inited = True
        elif old:
            f = self.fit()
            self.zoom = self.zoom / old * f
            self.tzoom = self.tzoom / old * f
        self.clamp()

    def zoomed(self):
        return self.zoom > self.fit() * 1.04

    def zoom_at(self, spos, steps):
        f = self.fit()
        self.tzoom = clamp(self.tzoom * (1.25 ** steps), f, f * self.max_mult)
        self.anchor = (spos, self.s2w(spos))
        self.focus = None

    def reset(self):
        self.tzoom = self.fit()
        self.anchor = None
        self.focus = (self.ww / 2, self.wh / 2)

    def pan(self, dx, dy):
        self.cx -= dx / self.zoom
        self.cy -= dy / self.zoom
        self.focus = None
        self.anchor = None
        self.clamp()

    def center_on(self, x, y):
        self.focus = (x, y)

    def jump_to(self, x, y):
        self.cx, self.cy = x, y
        self.focus = None
        self.clamp()

    def update(self, dt):
        if abs(self.tzoom - self.zoom) > 1e-4:
            self.zoom += (self.tzoom - self.zoom) * min(1.0, dt * 14)
            if abs(self.tzoom - self.zoom) < 1e-3:
                self.zoom = self.tzoom
            if self.anchor:
                (sx, sy), (wx, wy) = self.anchor
                self.cx = wx - (sx - self.view.centerx) / self.zoom
                self.cy = wy - (sy - self.view.centery) / self.zoom
        else:
            self.anchor = None
        if self.focus:
            fx, fy = self.focus
            k = min(1.0, dt * 7)
            self.cx += (fx - self.cx) * k
            self.cy += (fy - self.cy) * k
            if abs(fx - self.cx) < 0.3 and abs(fy - self.cy) < 0.3:
                self.focus = None
        self.clamp()

    def clamp(self):
        hw = self.view.w / 2 / self.zoom
        hh = self.view.h / 2 / self.zoom
        self.cx = self.ww / 2 if hw * 2 >= self.ww else clamp(self.cx, hw, self.ww - hw)
        self.cy = self.wh / 2 if hh * 2 >= self.wh else clamp(self.cy, hh, self.wh - hh)

    def w2s(self, x, y):
        return (self.view.centerx + (x - self.cx) * self.zoom, self.view.centery + (y - self.cy) * self.zoom)

    def s2w(self, p):
        return (self.cx + (p[0] - self.view.centerx) / self.zoom, self.cy + (p[1] - self.view.centery) / self.zoom)

    def world_rect(self):
        x0, y0 = self.s2w(self.view.topleft)
        x1, y1 = self.s2w(self.view.bottomright)
        return pygame.Rect(int(x0), int(y0), int(x1 - x0) + 1, int(y1 - y0) + 1)

    def render(self, dst, low):
        z = self.zoom
        x0 = self.cx - self.view.w / 2 / z
        y0 = self.cy - self.view.h / 2 / z
        sx0, sy0 = max(0, int(math.floor(x0))), max(0, int(math.floor(y0)))
        sx1 = min(self.ww, int(math.ceil(x0 + self.view.w / z)) + 1)
        sy1 = min(self.wh, int(math.ceil(y0 + self.view.h / z)) + 1)
        if sx1 <= sx0 or sy1 <= sy0:
            return
        sub = low.subsurface((sx0, sy0, sx1 - sx0, sy1 - sy0))
        img = pygame.transform.scale(sub, (max(1, round((sx1 - sx0) * z)), max(1, round((sy1 - sy0) * z))))
        px, py = self.w2s(sx0, sy0)
        dst.set_clip(self.view)
        dst.blit(img, (round(px), round(py)))
        dst.set_clip(None)


# ====================================================================== sound
class ModernAudio(Audio):
    def __init__(self, settings):
        self.settings = settings
        super().__init__()

    def play(self, name, vol=1.0):
        super().play(name, vol * self.settings["sfx"])

    def play_music(self):
        super().play_music()
        self.update_music_volume()

    def update_music_volume(self):
        if self.music_ch:
            self.music_ch.set_volume(0.55 * self.settings["music"])


# ====================================================================== dialogs
class ModernDialog:
    """Replaces Dialog (same signature) with high-resolution drawing."""

    def __init__(self, title, lines, buttons, width=None, versus=None, terrain=None):
        self.title, self.lines = title, lines
        self.versus, self.terrain = versus, terrain
        self.t = 0.0
        self.buttons = []
        n = len(buttons)
        for i, b in enumerate(buttons):
            label, cb = b[0], b[1]
            key = b[2] if len(b) > 2 else (pygame.K_RETURN if i == 0 else (pygame.K_ESCAPE if i == n - 1 else None))
            style = b[3] if len(b) > 3 else ("primary" if i == 0 else "secondary")
            kl = {pygame.K_RETURN: "Enter", pygame.K_ESCAPE: "Esc"}.get(key, pygame.key.name(key).upper() if key else None)
            self.buttons.append(UIButton(label, cb, key, style, keylabel=kl))

    def handle(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for b in self.buttons:
                if b.hit(e.pos):
                    return True, b.cb
        if e.type == pygame.KEYDOWN:
            for b in self.buttons:
                if b.key is not None and (e.key == b.key or (b.key == pygame.K_RETURN and e.key == pygame.K_KP_ENTER)) \
                        and b.is_enabled():
                    return True, b.cb
        return False, None

    def draw(self, g, surf, mouse):
        self.t += g.dt
        s = g.s
        sw, sh = surf.get_size()
        dim = pygame.Surface((sw, sh), pygame.SRCALPHA)
        dim.fill((0, 0, 0, int(120 * min(1, self.t * 5))))
        surf.blit(dim, (0, 0))
        bgap = int(10 * s)
        bw_sum = sum(b.width(g) for b in self.buttons) + bgap * max(0, len(self.buttons) - 1)
        w = max(int((560 if self.versus else 460) * s), bw_sum + int(40 * s))
        h = int(70 * s) + len(self.lines) * int(22 * s) + int(64 * s) + (int(150 * s) if self.versus else 0)
        k = min(1.0, self.t * 6)
        r = pygame.Rect(0, 0, w, h)
        r.center = (sw // 2, sh // 2 + int((1 - k) * 20 * s))
        rpanel(surf, r, (18, 22, 32, 240), int(14 * s), (255, 255, 255, 40))
        pygame.draw.rect(surf, ACCENT, (r.x + int(18 * s), r.y + int(16 * s), int(4 * s), int(24 * s)), border_radius=2)
        g.text(surf, self.title, (r.x + int(30 * s), r.y + int(28 * s)), 24, TXT, True, "midleft")
        y = r.y + int(56 * s)
        for ln in self.lines:
            g.text(surf, ln, (r.x + int(30 * s), y), 15, (210, 216, 228), False, "topleft")
            y += int(22 * s)
        if self.versus:
            self.draw_versus(g, surf, pygame.Rect(r.x + int(20 * s), y + int(6 * s), r.w - int(40 * s), int(136 * s)))
        bh = int(38 * s)
        gap = int(10 * s)
        widths = [b.width(g) for b in self.buttons]
        x = r.right - int(20 * s) - sum(widths) - gap * (len(widths) - 1)
        for b, bw in zip(self.buttons, widths):
            b.rect = pygame.Rect(x, r.bottom - int(20 * s) - bh, bw, bh)
            b.draw(g, surf, mouse)
            x += bw + gap

    def draw_versus(self, g, surf, r):
        s = g.s
        pc, ac, pf, af, odds = self.versus
        rpanel(surf, r, (255, 255, 255, 10), int(10 * s), None, False)
        colw = (r.w - int(90 * s)) // 2
        for i, (c, f) in enumerate(((pc, pf), (ac, af))):
            x = r.x + int(14 * s) if i == 0 else r.right - colw - int(14 * s)
            flag = g.scaled(g.sprites.flags_big[f], 1.0 * s)
            surf.blit(flag, (x, r.y + int(12 * s)))
            g.text(surf, ("You — " if i == 0 else "") + FACTIONS[f]["name"], (x + flag.get_width() + int(8 * s), r.y + int(23 * s)),
                   15, FUI[f], True, "midleft")
            for k in range(3):
                yy = r.y + int(48 * s) + k * int(26 * s)
                ic = g.unit_icon(f, k, 2.0 * s)
                surf.blit(ic, (x, yy + int(10 * s) - ic.get_height() // 2))
                g.text(surf, KIND_NAMES[k], (x + int(46 * s), yy + int(10 * s)), 13, MUTED, False, "midleft")
                g.text(surf, str(c[k]), (x + colw, yy + int(10 * s)), 16, TXT, True, "midright")
        cx = r.centerx
        g.text(surf, "VS", (cx, r.y + int(36 * s)), 22, ACCENT, True, "center")
        if self.terrain:
            g.text(surf, TERRAIN_NAMES[self.terrain], (cx, r.y + int(58 * s)), 12, MUTED, False, "center")
        g.text(surf, f"{int(round(odds * 100))}%", (cx, r.y + int(90 * s)), 22, GOOD if odds >= 0.5 else BAD, True, "center")
        g.text(surf, "odds", (cx, r.y + int(110 * s)), 11, MUTED, False, "center")


class RecruitDialog:
    def __init__(self, ms):
        self.ms = ms
        self.t = 0.0
        self.buy_btns = [UIButton(f"Buy · {RECRUIT[k][3]}", (lambda k=k: ms.buy(k)), pygame.K_1 + k, "primary",
                                  enabled=(lambda k=k: self.can_buy(k)), keylabel=str(k + 1)) for k in range(3)]
        self.close = UIButton("Done", None, pygame.K_ESCAPE, "secondary", keylabel="Esc")

    def can_buy(self, k):
        ms = self.ms
        a = ms.army_in(ms.capital[ms.player], ms.player)
        full = a is not None and a.c[RECRUIT[k][1]] >= CAPS[RECRUIT[k][1]]
        return ms.gold[ms.player] >= RECRUIT[k][3] and not full

    def handle(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for b in self.buy_btns:
                if b.hit(e.pos):
                    b.cb()
                    return False, None
            if self.close.hit(e.pos):
                return True, None
        if e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_KP1, pygame.K_KP2, pygame.K_KP3):
                k = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2, pygame.K_KP1: 0, pygame.K_KP2: 1, pygame.K_KP3: 2}[e.key]
                if self.can_buy(k):
                    self.ms.buy(k)
                return False, None
            if e.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_t, pygame.K_KP_ENTER):
                return True, None
        return False, None

    def draw(self, g, surf, mouse):
        self.t += g.dt
        s = g.s
        ms = self.ms
        sw, sh = surf.get_size()
        dim = pygame.Surface((sw, sh), pygame.SRCALPHA)
        dim.fill((0, 0, 0, int(130 * min(1, self.t * 5))))
        surf.blit(dim, (0, 0))
        r = pygame.Rect(0, 0, int(700 * s), int(400 * s))
        r.center = (sw // 2, sh // 2 + int((1 - min(1, self.t * 6)) * 20 * s))
        rpanel(surf, r, (18, 22, 32, 242), int(14 * s), (255, 255, 255, 40))
        pygame.draw.rect(surf, ACCENT, (r.x + int(18 * s), r.y + int(16 * s), int(4 * s), int(24 * s)), border_radius=2)
        g.text(surf, "Recruit", (r.x + int(30 * s), r.y + int(28 * s)), 24, TXT, True, "midleft")
        cap = PROVS[ms.capital[ms.player]][0]
        g.text(surf, f"New units muster at the fort of {cap}.", (r.x + int(30 * s), r.y + int(56 * s)), 14, MUTED)
        g.coin(surf, (r.right - int(120 * s), r.y + int(28 * s)), int(9 * s))
        g.text(surf, f"{ms.gold[ms.player]} gold", (r.right - int(106 * s), r.y + int(28 * s)), 18, ACCENT, True, "midleft")
        army = ms.army_in(ms.capital[ms.player], ms.player)
        cw = (r.w - int(60 * s)) // 3
        for k in range(3):
            name, idx, amount, cost = RECRUIT[k]
            c = pygame.Rect(r.x + int(20 * s) + k * (cw + int(10 * s)), r.y + int(84 * s), cw, int(250 * s))
            hov = c.collidepoint(mouse)
            rpanel(surf, c, (255, 255, 255, 18 if hov else 10), int(12 * s), (255, 255, 255, 50 if hov else 22), False)
            ped = pygame.Rect(0, 0, int(cw * 0.7), int(16 * s))
            ped.center = (c.centerx, c.y + int(104 * s))
            sh_ = pygame.Surface(ped.size, pygame.SRCALPHA)
            pygame.draw.ellipse(sh_, (0, 0, 0, 90), sh_.get_rect())
            surf.blit(sh_, ped.topleft)
            ic = g.unit_icon(ms.player, idx, 5.0 * s)
            surf.blit(ic, (c.centerx - ic.get_width() // 2, c.y + int(106 * s) - ic.get_height()))
            g.text(surf, name, (c.centerx, c.y + int(128 * s)), 18, TXT, True, "midtop")
            g.text(surf, f"+{amount} unit{'s' if amount != 1 else ''}", (c.centerx, c.y + int(152 * s)), 13, MUTED, False, "midtop")
            have = army.c[idx] if army else 0
            g.text(surf, f"Capital army: {have}/{CAPS[idx]}", (c.x + int(14 * s), c.y + int(180 * s)), 12, MUTED)
            bar(surf, (c.x + int(14 * s), c.y + int(198 * s), c.w - int(28 * s), int(6 * s)), have / CAPS[idx], FUI[ms.player])
            b = self.buy_btns[k]
            b.label = f"Buy · {cost}"
            b.rect = pygame.Rect(c.x + int(12 * s), c.bottom - int(44 * s), c.w - int(24 * s), int(34 * s))
            b.draw(g, surf, mouse, size=14)
        self.close.rect = pygame.Rect(0, 0, self.close.width(g), int(36 * s))
        self.close.rect.bottomright = (r.right - int(20 * s), r.bottom - int(16 * s))
        self.close.draw(g, surf, mouse)
        g.text(surf, "Gold comes in every month from your provinces, railway stations and capital.",
               (r.x + int(24 * s), self.close.rect.centery), 12, MUTED, False, "midleft")


class SettingsDialog:
    ROWS = [("Music volume", "music", "slider"), ("Effects volume", "sfx", "slider"),
            ("Fullscreen (F11)", "fullscreen", "toggle"), ("Move camera at screen edges", "edge_scroll", "toggle"),
            ("Show key hints", "hints", "toggle")]

    def __init__(self, game):
        self.g = game
        self.t = 0.0
        self.drag = None
        self.rects = {}
        self.done = UIButton("Done", None, pygame.K_RETURN, "primary", keylabel="Enter")

    def set_slider(self, key, x):
        r = self.rects[key]
        self.g.settings[key] = round(clamp((x - r.x) / r.w, 0, 1), 2)
        if key == "music":
            self.g.audio.update_music_volume()

    def handle(self, e):
        g = self.g
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.done.hit(e.pos):
                g.save_settings()
                return True, None
            for label, key, kind in self.ROWS:
                r = self.rects.get(key)
                if r and r.inflate(int(10 * g.s), int(16 * g.s)).collidepoint(e.pos):
                    if kind == "slider":
                        self.drag = key
                        self.set_slider(key, e.pos[0])
                    else:
                        if key == "fullscreen":
                            g.set_fullscreen(not g.settings["fullscreen"])
                        else:
                            g.settings[key] = not g.settings[key]
                        g.audio.play("click", 0.7)
        elif e.type == pygame.MOUSEMOTION and self.drag:
            self.set_slider(self.drag, e.pos[0])
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1 and self.drag:
            if self.drag == "sfx":
                g.audio.play("shot", 0.6)
            self.drag = None
        elif e.type == pygame.KEYDOWN and e.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER):
            g.save_settings()
            return True, None
        return False, None

    def draw(self, g, surf, mouse):
        self.t += g.dt
        s = g.s
        sw, sh = surf.get_size()
        dim = pygame.Surface((sw, sh), pygame.SRCALPHA)
        dim.fill((0, 0, 0, int(130 * min(1, self.t * 5))))
        surf.blit(dim, (0, 0))
        r = pygame.Rect(0, 0, int(520 * s), int(360 * s))
        r.center = (sw // 2, sh // 2)
        rpanel(surf, r, (18, 22, 32, 244), int(14 * s), (255, 255, 255, 40))
        pygame.draw.rect(surf, ACCENT, (r.x + int(18 * s), r.y + int(16 * s), int(4 * s), int(24 * s)), border_radius=2)
        g.text(surf, "Settings", (r.x + int(30 * s), r.y + int(28 * s)), 24, TXT, True, "midleft")
        y = r.y + int(76 * s)
        for label, key, kind in self.ROWS:
            g.text(surf, label, (r.x + int(30 * s), y), 15, TXT, False, "midleft")
            if kind == "slider":
                sr = pygame.Rect(r.right - int(210 * s), y - int(4 * s), int(170 * s), int(8 * s))
                self.rects[key] = sr
                v = g.settings[key]
                bar(surf, sr, v, ACCENT)
                kx = sr.x + int(sr.w * v)
                pygame.draw.circle(surf, (20, 20, 24), (kx, sr.centery + 1), int(9 * s))
                pygame.draw.circle(surf, TXT, (kx, sr.centery), int(8 * s))
                g.text(surf, f"{int(v * 100)}%", (sr.right + int(10 * s), y), 12, MUTED, False, "midleft")
            else:
                tr = pygame.Rect(r.right - int(84 * s), y - int(12 * s), int(46 * s), int(24 * s))
                self.rects[key] = tr
                on = g.settings[key]
                pygame.draw.rect(surf, (90, 170, 110) if on else (70, 76, 92), tr, border_radius=tr.h // 2)
                kx = tr.right - tr.h // 2 if on else tr.x + tr.h // 2
                pygame.draw.circle(surf, TXT, (kx, tr.centery), tr.h // 2 - int(3 * s))
            y += int(46 * s)
        self.done.rect = pygame.Rect(0, 0, self.done.width(g), int(38 * s))
        self.done.rect.bottomright = (r.right - int(20 * s), r.bottom - int(18 * s))
        self.done.draw(g, surf, mouse)
        g.text(surf, "M: music on/off anywhere", (r.x + int(30 * s), self.done.rect.centery), 12, MUTED, False, "midleft")


# ====================================================================== saving
def save_game(ms):
    data = dict(v=1, player=ms.player, diff=ms.diff, owners=ms.owners, gold=ms.gold, month=ms.month, year=ms.year,
                rounds=ms.rounds, stats=ms.stats, armies=[[a.owner, a.prov, a.c, a.moved] for a in ms.armies])
    try:
        SAVE_PATH.write_text(json.dumps(data), encoding="utf-8")
        return True
    except OSError:
        return False


def load_game(game):
    data = json.loads(SAVE_PATH.read_text(encoding="utf-8"))
    ms = ModernMap(game, data["player"], data["diff"], intro=False)
    ms.owners = data["owners"]
    ms.gold = data["gold"]
    ms.month, ms.year, ms.rounds = data["month"], data["year"], data["rounds"]
    ms.stats.update(data.get("stats", {}))
    ms.armies = []
    for o, p, c, moved in data["armies"]:
        a = Army(o, p, *c)
        a.moved = moved
        ms.armies.append(a)
    ms.dirty = True
    ms.banner = [f"{MONTHS[ms.month]} {ms.year}", "The campaign continues", 2.4]
    return ms


# ====================================================================== campaign (map)
class ModernMap(MapScene):
    def __init__(self, game, player, diff, intro=True):
        self.cam = Camera(W, MAP_H, 4.5)
        self.stats = dict(won=0, lost=0, captured=0)
        super().__init__(game, player, diff)
        self.low = opaque_surface((W, MAP_H))
        self.mouse_s = (0, 0)
        self.hover_prov = -1
        self.hover_t = 0.0
        self.drag_army = None
        self.drag_start = (0, 0)
        self.dragging = False
        self.pan_drag = False
        self.rdown = None
        self.rpan = False
        self.odds_cache = {}
        self.ui_rects = []
        self.banner = [f"{MONTHS[self.month]} {self.year}", f"Capture the fort of {PROVS[self.capital[self.ai]][0]}!", 3.0] if intro else None
        self.btn_recruit = UIButton("Recruit", self.open_recruit, pygame.K_t, "secondary", self.can_act, keylabel="T")
        self.btn_end = UIButton("End turn", self.end_turn, pygame.K_RETURN, "primary", self.can_act, keylabel="Enter")
        self.btn_menu = UIButton("Menu", self.open_pause, pygame.K_ESCAPE, "ghost", keylabel="Esc")
        self.btn_help = UIButton("Help", game.open_help, pygame.K_F1, "ghost", keylabel="F1")
        self.btn_next = UIButton("Next army", self.next_army, pygame.K_TAB, "secondary", self.can_act, keylabel="Tab")

    # --- overridden logic
    def msg(self, s):
        self.game.toast(s)

    def odds(self, a, e):
        key = (tuple(a.c), tuple(e.c))
        if key not in self.odds_cache:
            st = random.getstate()
            wins = sum(1 for _ in range(150) if auto_resolve(a.c, e.c)[2])
            random.setstate(st)
            self.odds_cache[key] = wins / 150
        return self.odds_cache[key]

    def resolve_move(self, army, origin, target):
        enemy = self.army_in(target, 1 - army.owner)
        if not enemy:
            return super().resolve_move(army, origin, target)
        name = PROVS[target][0]
        pa, aa = (army, enemy) if army.owner == self.player else (enemy, army)
        att_odds = self.odds(army, enemy)
        if army.owner == self.player:
            podds = att_odds
            title, line = "Battle", f"Your army attacks the enemy: {name}."
            buttons = [("To battle!", lambda: self.start_battle(army, enemy, origin, target, True), pygame.K_RETURN, "primary"),
                       ("Quick resolve", lambda: self.start_battle(army, enemy, origin, target, False), pygame.K_q, "secondary"),
                       ("Cancel", lambda: self.cancel_attack(army), pygame.K_ESCAPE, "ghost")]
        else:
            podds = 1 - att_odds
            title, line = "Attack!", f"The {FACTIONS[army.owner]['name']} strikes: {name}."
            buttons = [("Defend!", lambda: self.start_battle(army, enemy, origin, target, True), pygame.K_RETURN, "primary"),
                       ("Quick resolve", lambda: self.start_battle(army, enemy, origin, target, False), pygame.K_q, "secondary")]
        self.dialog = ModernDialog(title, [line, "Odds are for quick resolve; in battle, fate is in your hands."],
                                   buttons, versus=(list(pa.c), list(aa.c), pa.owner, aa.owner, podds),
                                   terrain=PROVS[target][6])
        self.game.audio.play("bugle")
        if self.cam.zoomed():
            self.cam.center_on(PROVS[target][1], PROVS[target][2])

    def cancel_attack(self, army):
        army.moved = False
        self.game.toast("You called off the attack.")

    def capture(self, prov, owner):
        if owner == self.player:
            self.stats["captured"] += 1
        super().capture(prov, owner)

    def after_battle(self, att, dfn, origin, target, att_won):
        player_won = att_won if att.owner == self.player else not att_won
        self.stats["won" if player_won else "lost"] += 1
        self.odds_cache.clear()
        super().after_battle(att, dfn, origin, target, att_won)

    def end_round(self):
        super().end_round()
        self.odds_cache.clear()
        self.banner = [f"{MONTHS[self.month]} {self.year}", "Your turn", 2.2]
        if not self.finished:
            save_game(self)

    def open_recruit(self):
        if self.can_act():
            self.dialog = RecruitDialog(self)

    def buy(self, k):
        if self.recruit(self.player, k):
            self.game.audio.play("coin")
            self.game.toast(f"+{RECRUIT[k][2]} {RECRUIT[k][0].lower()} — {PROVS[self.capital[self.player]][0]}", GOOD)
        else:
            self.game.toast("Not enough gold, or the army is full.", BAD)

    def open_pause(self):
        def do_save():
            ok = self.phase == "player" and save_game(self)
            self.game.toast("Game saved." if ok else "You can't save right now.", GOOD if ok else BAD)
        self.dialog = ModernDialog("Pause", ["The campaign is saved automatically at the start of every turn."],
                                   [("Continue", None, pygame.K_ESCAPE, "primary"),
                                    ("Save", do_save, pygame.K_F5, "secondary"),
                                    ("Settings", lambda: setattr(self, "dialog", SettingsDialog(self.game)), pygame.K_o, "secondary"),
                                    ("Main menu", lambda: self.game.set_scene(TitleScene(self.game)), None, "ghost")])

    def next_army(self):
        if not self.can_act():
            return
        mine = [a for a in self.armies if a.owner == self.player and not a.moved]
        if not mine:
            self.game.toast("All your armies have moved. Enter: end turn.")
            return
        i = (mine.index(self.sel) + 1) % len(mine) if self.sel in mine else 0
        self.sel = mine[i]
        ax, ay = self.anchor(self.sel.prov)
        self.cam.center_on(ax, ay - 4)
        self.game.audio.play("click", 0.5)

    # --- events
    def over_ui(self, pos):
        return pos[1] < self.cam.view.top or any(r.collidepoint(pos) for r in self.ui_rects)

    def handle(self, e):
        g = self.game
        if e.type == pygame.MOUSEMOTION:
            self.mouse_s = e.pos
            if self.pan_drag:
                self.cam.pan(*e.rel)
            if self.rdown and e.buttons[2]:
                if self.rpan or abs(e.pos[0] - self.rdown[0]) + abs(e.pos[1] - self.rdown[1]) > 6:
                    self.rpan = True
                    self.cam.pan(*e.rel)
            if self.drag_army and abs(e.pos[0] - self.drag_start[0]) + abs(e.pos[1] - self.drag_start[1]) > 8:
                self.dragging = True
        if self.dialog:
            close, cb = self.dialog.handle(e)
            if close:
                self.dialog = None
                g.audio.play("click", 0.6)
                if cb:
                    cb()
            return
        if e.type == pygame.KEYDOWN:
            k = e.key
            if k == pygame.K_ESCAPE:
                if self.drag_army:
                    self.drag_army, self.dragging = None, False
                elif self.sel:
                    self.sel = None
                else:
                    self.open_pause()
            elif k in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.end_turn()
            elif k == pygame.K_t:
                self.open_recruit()
            elif k == pygame.K_TAB:
                self.next_army()
            elif k == pygame.K_HOME:
                self.cam.reset()
            elif k == pygame.K_F5:
                ok = self.phase == "player" and save_game(self)
                g.toast("Game saved." if ok else "You can't save right now.", GOOD if ok else BAD)
            elif k in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                self.cam.zoom_at(self.cam.view.center, 1)
            elif k in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self.cam.zoom_at(self.cam.view.center, -1)
        elif e.type == pygame.MOUSEWHEEL:
            self.cam.zoom_at(pygame.mouse.get_pos(), e.y)
        elif e.type == pygame.MOUSEBUTTONDOWN:
            if e.button == 1:
                for b in (self.btn_recruit, self.btn_end, self.btn_menu, self.btn_help, self.btn_next):
                    if b.hit(e.pos):
                        g.audio.play("click", 0.6)
                        b.cb()
                        return
                if self.over_ui(e.pos) or not self.can_act():
                    return
                wp = self.cam.s2w(e.pos)
                a = self.army_at_point(wp)
                if a and a.owner == self.player:
                    if a.moved:
                        g.toast("This army has already moved this month.")
                    else:
                        self.sel = a
                        self.drag_army, self.drag_start, self.dragging = a, e.pos, False
                        g.audio.play("click", 0.5)
                    return
                p = self.world.prov_at(wp)
                if self.sel and p >= 0 and p in self.reachable(self.sel):
                    self.order_move(self.sel, p)
                else:
                    self.sel = None
            elif e.button == 2:
                self.pan_drag = True
            elif e.button == 3:
                self.rdown, self.rpan = e.pos, False
        elif e.type == pygame.MOUSEBUTTONUP:
            if e.button == 1 and self.drag_army:
                a = self.drag_army
                if self.dragging and self.can_act():
                    p = self.world.prov_at(self.cam.s2w(e.pos))
                    if p >= 0 and p in self.reachable(a):
                        self.order_move(a, p)
                self.drag_army, self.dragging = None, False
            elif e.button == 2:
                self.pan_drag = False
            elif e.button == 3 and self.rdown:
                if not self.rpan and not self.over_ui(e.pos):
                    p = self.world.prov_at(self.cam.s2w(e.pos))
                    if self.sel and self.can_act() and p >= 0 and p in self.reachable(self.sel):
                        self.order_move(self.sel, p)
                    else:
                        self.sel = None
                self.rdown, self.rpan = None, False

    def update(self, dt):
        g = self.game
        super().update(dt)
        if not g.audio.want_music:
            g.audio.play_music()
        self.cam.update(dt)
        if not self.dialog and not g.help_open:
            keys = pygame.key.get_pressed()
            dx = (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT])
            dy = (keys[pygame.K_s] or keys[pygame.K_DOWN]) - (keys[pygame.K_w] or keys[pygame.K_UP])
            sp = 700 * g.s * dt
            if g.settings["edge_scroll"] and pygame.mouse.get_focused() and self.cam.zoomed():
                mx, my = pygame.mouse.get_pos()
                sw, sh = g.screen.get_size()
                dx += (mx >= sw - 3) - (mx <= 2)
                dy += (my >= sh - 3) - (my <= 2)
            if dx or dy:
                self.cam.pan(-dx * sp, -dy * sp)
        if self.anim and self.anim["army"].owner == self.ai and self.cam.zoomed():
            self.cam.center_on(*self.anim["b"])
        if self.banner:
            self.banner[2] -= dt
            if self.banner[2] <= 0:
                self.banner = None
        hp = -1
        if self.cam.view.collidepoint(self.mouse_s) and not self.over_ui(self.mouse_s):
            hp = self.world.prov_at(self.cam.s2w(self.mouse_s))
        if hp != self.hover_prov:
            self.hover_prov, self.hover_t = hp, 0.0
        else:
            self.hover_t += dt

    # --- drawing
    def target_prov(self):
        if not self.sel or self.hover_prov < 0:
            return -1
        return self.hover_prov if self.hover_prov in self.reachable(self.sel) else -1

    def draw_world(self, low):
        if self.dirty or self.mapsurf is None:
            self.mapsurf = self.world.render(self.owners, self.winter())
            self.dirty = False
        low.blit(self.mapsurf, (0, 0))
        t = self.t
        for x, y, ph in self.world.sea_pts:
            if math.sin(t * 1.7 + ph) > 0.8:
                low.set_at((x, y), (110, 150, 220))
        spr = self.game.sprites
        for sd in (0, 1):
            cap = self.capital[sd]
            wave_flag(low, spr.flags[self.owners[cap]], PROVS[cap][1] + 1, PROVS[cap][2] - 13, t + sd, 1.0)
        tgt = self.target_prov()
        if self.sel:
            pulse = int(50 + 40 * math.sin(t * 5))
            for p in self.reachable(self.sel):
                m, r = self.world.masks[p]
                mm = m.copy()
                mm.set_alpha(pulse + (110 if p == tgt else 0))
                low.blit(mm, r.topleft)
            for x, y in self.world.border[self.sel.prov]:
                if (x + y + int(t * 12)) % 4 < 2:
                    low.set_at((x, y), YELLOW)
        elif self.hover_prov >= 0:
            for x, y in self.world.border[self.hover_prov]:
                low.set_at((x, y), (250, 240, 200))
        for a in sorted(self.armies, key=lambda a: self.anchor(a.prov)[1]):
            if self.anim and self.anim["army"] is a:
                continue
            ax, ay = self.anchor(a.prov)
            self.draw_army_low(low, a, ax, ay)
        if self.anim:
            an = self.anim
            k = clamp(an["t"] / an["dur"], 0, 1)
            k = k * k * (3 - 2 * k)
            self.draw_army_low(low, an["army"], int(lerp(an["a"][0], an["b"][0], k)),
                               int(lerp(an["a"][1], an["b"][1], k) - math.sin(k * math.pi) * 6), True)
        if self.winter():
            for sn in self.snow:
                low.set_at((int(sn[0]) % W, int(sn[1]) % MAP_H), (240, 244, 255))

    def draw_army_low(self, surf, a, ax, ay, moving=False):
        spr = self.game.sprites
        dim = a.moved and a.owner == self.player and self.phase == "player" and not moving
        if a is self.sel:
            pygame.draw.ellipse(surf, YELLOW, (ax - 7, ay - 2, 14, 5), 1)
        pygame.draw.ellipse(surf, (30, 30, 20), (ax - 5, ay - 1, 10, 3))
        surf.blit(spr.icon_dim[a.owner] if dim else spr.icon[a.owner], (ax - 6, ay - 11))
        pygame.draw.line(surf, (60, 40, 20), (ax + 5, ay - 1), (ax + 5, ay - 13))
        surf.blit(spr.flags[a.owner], (ax + 6, ay - 13))

    def draw(self, screen):
        g = self.game
        s = g.s
        sw, sh = screen.get_size()
        tb = int(58 * s)
        self.cam.set_view((0, tb, sw, sh - tb))
        screen.fill((22, 44, 100))
        self.draw_world(self.low)
        self.cam.render(screen, self.low)
        self.ui_rects = []
        mouse = self.mouse_s
        self.draw_labels(screen)
        self.draw_badges(screen)
        self.draw_preview(screen)
        self.draw_side_panel(screen, mouse)
        self.draw_topbar(screen, mouse, tb)
        g.toast_y = tb + int(10 * s)
        if self.phase == "ai":
            r = pygame.Rect(0, 0, int(220 * s), int(34 * s))
            r.midtop = (sw // 2, tb + int(10 * s))
            rpanel(screen, r, (20, 16, 14, 220), r.h // 2)
            c = (r.x + int(20 * s), r.centery)
            a0 = self.t * 6
            pygame.draw.arc(screen, ACCENT, (c[0] - int(8 * s), c[1] - int(8 * s), int(16 * s), int(16 * s)), a0, a0 + 4.2, max(2, int(3 * s)))
            g.text(screen, f"{FACTIONS[self.ai]['name']} is moving…", (r.x + int(36 * s), r.centery), 14, TXT, True, "midleft")
        hint_strip(g, screen, [("Left click", "select"), ("Right click / drag", "move"), ("Wheel", "zoom"),
                               ("WASD / right-drag", "camera"), ("Tab", "next"), ("F1", "help")],
                   sw // 2, sh - int(10 * s))
        if self.banner:
            self.draw_banner(screen)
        if not self.dialog and not self.dragging:
            self.set_tooltip()
        if self.dialog:
            self.dialog.draw(g, screen, mouse)

    def draw_labels(self, screen):
        g = self.game
        zr = self.cam.zoom / self.cam.fit()
        if zr < 1.5:
            return
        a = int(255 * clamp((zr - 1.5) / 0.4, 0, 1))
        for i, p in enumerate(PROVS):
            x, y = self.cam.w2s(p[1], p[2] + 3)
            if self.cam.view.collidepoint(x, y):
                g.text(screen, p[0], (x, y), 12, (255, 250, 235), True, "midtop", alpha=a)

    def draw_badges(self, screen):
        g = self.game
        s = g.s
        f = g.font(12, True)
        for a in self.armies:
            if self.anim and self.anim["army"] is a:
                continue
            ax, ay = self.anchor(a.prov)
            x, y = self.cam.w2s(ax, ay + 2)
            txt = str(a.total())
            w = f.size(txt)[0] + int(12 * s)
            h = f.get_height() + int(2 * s)
            r = pygame.Rect(0, 0, w, h)
            r.midtop = (int(x), int(y))
            dim = a.moved and a.owner == self.player and self.phase == "player"
            col = FACTIONS[a.owner]["coatd"]
            tmp = pygame.Surface(r.size, pygame.SRCALPHA)
            pygame.draw.rect(tmp, col + ((140,) if dim else (235,)), tmp.get_rect(), border_radius=h // 2)
            pygame.draw.rect(tmp, (255, 255, 255, 200 if a is self.sel else 70), tmp.get_rect(), 1 if a is not self.sel else 2,
                             border_radius=h // 2)
            screen.blit(tmp, r.topleft)
            g.text(screen, txt, r.center, 12, (160, 164, 172) if dim else WHITE, True, "center", shadow=False)

    def draw_preview(self, screen):
        g = self.game
        s = g.s
        if not self.sel or not self.can_act():
            return
        tgt = self.target_prov()
        if self.dragging:
            pos = self.mouse_s
            if tgt < 0:
                a = self.sel
                ax, ay = self.anchor(a.prov)
                p0 = self.cam.w2s(ax, ay - 5)
                self.path(screen, p0, pos, (200, 200, 210), False)
                return
        if tgt < 0:
            return
        a = self.sel
        ax, ay = self.anchor(a.prov)
        p0 = self.cam.w2s(ax, ay - 5)
        p2 = self.cam.w2s(PROVS[tgt][1], PROVS[tgt][2] - 2)
        enemy = self.army_in(tgt, self.ai)
        friend = self.army_in(tgt, self.player)
        if enemy:
            col, title = BAD, "Attack"
            od = self.odds(a, enemy)
            sub = f"Estimated odds: {int(round(od * 100))}%   (enemy units: {enemy.total()})"
        elif self.owners[tgt] != self.player:
            col, title = ACCENT, "Capture"
            sub = f"+{self.income(tgt)} gold / month" + ("  ·  railway station: wagon chase!" if PROVS[tgt][4] else "")
        elif friend:
            col, title = GOOD, "Merge"
            sub = f"The two armies merge ({friend.total()} + {a.total()})"
        else:
            col, title = (210, 220, 235), "Move"
            sub = "Marching through friendly territory"
        self.path(screen, p0, p2, col, True)
        f1, f2 = g.font(14, True), g.font(12)
        w = max(f1.size(title + " · " + PROVS[tgt][0])[0], f2.size(sub)[0]) + int(24 * s)
        h = int(46 * s)
        r = pygame.Rect(0, 0, w, h)
        r.midbottom = (int(p2[0]), int(p2[1] - 18 * s))
        r.clamp_ip(self.cam.view)
        rpanel(screen, r, (14, 16, 24, 230), int(8 * s))
        pygame.draw.rect(screen, col, (r.x, r.y + int(8 * s), int(3 * s), r.h - int(16 * s)), border_radius=2)
        g.text(screen, f"{title} · {PROVS[tgt][0]}", (r.x + int(12 * s), r.y + int(8 * s)), 14, col, True)
        g.text(screen, sub, (r.x + int(12 * s), r.y + int(26 * s)), 12, MUTED)

    def path(self, screen, p0, p2, col, head):
        s = self.game.s
        dx, dy = p2[0] - p0[0], p2[1] - p0[1]
        d = math.hypot(dx, dy) or 1
        ctrl = ((p0[0] + p2[0]) / 2 + dy / d * d * 0.0, (p0[1] + p2[1]) / 2 - d * 0.22)
        pts = bezier(p0, ctrl, p2)
        lens = [0.0]
        for i in range(1, len(pts)):
            lens.append(lens[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
        total = lens[-1]
        spacing = 11 * s
        off = (self.t * 40 * s) % spacing
        dd = off
        j = 1
        end = total - (12 * s if head else 0)
        while dd < end:
            while j < len(lens) - 1 and lens[j] < dd:
                j += 1
            k = (dd - lens[j - 1]) / max(1e-6, lens[j] - lens[j - 1])
            x = lerp(pts[j - 1][0], pts[j][0], k)
            y = lerp(pts[j - 1][1], pts[j][1], k)
            pygame.draw.circle(screen, (10, 10, 14), (int(x), int(y) + 1), max(2, int(3.6 * s)))
            pygame.draw.circle(screen, col, (int(x), int(y)), max(2, int(3 * s)))
            dd += spacing
        if head and len(pts) > 2:
            (x1, y1), (x2, y2) = pts[-3], pts[-1]
            ang = math.atan2(y2 - y1, x2 - x1)
            L = 14 * s
            tri = [(x2, y2), (x2 - math.cos(ang - 0.45) * L, y2 - math.sin(ang - 0.45) * L),
                   (x2 - math.cos(ang + 0.45) * L, y2 - math.sin(ang + 0.45) * L)]
            pygame.draw.polygon(screen, (10, 10, 14), [(x, y + 1) for x, y in tri])
            pygame.draw.polygon(screen, col, tri)

    def draw_side_panel(self, screen, mouse):
        g = self.game
        s = g.s
        def corner(w, h):
            # bottom right corner of the map; moved above the key hint strip if it would overlap it
            r = pygame.Rect(0, 0, w, h)
            r.bottomright = (self.cam.view.right - int(14 * s), self.cam.view.bottom - int(14 * s))
            hr = getattr(g, "hint_rect", None)
            if hr and r.colliderect(hr):
                r.bottom = hr.top - int(10 * s)
            return r
        if self.sel:
            a = self.sel
            r = corner(int(270 * s), int(292 * s))
            rpanel(screen, r, PANEL, int(12 * s))
            self.ui_rects.append(r)
            fl = g.scaled(g.sprites.flags_big[a.owner], 0.8 * s)
            screen.blit(fl, (r.x + int(14 * s), r.y + int(14 * s)))
            g.text(screen, "Army", (r.x + int(14 * s) + fl.get_width() + int(10 * s), r.y + int(12 * s)), 12, MUTED)
            g.text(screen, PROVS[a.prov][0], (r.x + int(14 * s) + fl.get_width() + int(10 * s), r.y + int(26 * s)), 17, TXT, True)
            yy = r.y + int(62 * s)
            for k in range(3):
                ic = g.unit_icon(a.owner, k, 2.0 * s)
                screen.blit(ic, (r.x + int(16 * s), yy + int(12 * s) - ic.get_height() // 2))
                g.text(screen, KIND_NAMES[k], (r.x + int(60 * s), yy + int(4 * s)), 13, TXT)
                g.text(screen, f"{a.c[k]}/{CAPS[k]}", (r.right - int(16 * s), yy + int(4 * s)), 13, TXT, True, "topright")
                bar(screen, (r.x + int(60 * s), yy + int(22 * s), r.w - int(76 * s), int(5 * s)), a.c[k] / CAPS[k], FUI[a.owner])
                yy += int(38 * s)
            g.text(screen, f"Strength: {a.strength():.1f}", (r.x + int(16 * s), yy + int(4 * s)), 13, ACCENT, True)
            st, col = ("Ready to move", GOOD) if not a.moved else ("Already moved", MUTED)
            g.text(screen, st, (r.right - int(16 * s), yy + int(4 * s)), 13, col, True, "topright")
            g.text(screen, "Drag to or right-click a highlighted", (r.x + int(16 * s), yy + int(28 * s)), 12, MUTED)
            g.text(screen, "neighbouring province.", (r.x + int(16 * s), yy + int(44 * s)), 12, MUTED)
            self.btn_next.rect = pygame.Rect(r.x + int(14 * s), r.bottom - int(44 * s), r.w - int(28 * s), int(32 * s))
            self.btn_next.draw(g, screen, mouse, size=13)
        else:
            ready = [a for a in self.armies if a.owner == self.player and not a.moved]
            tot = [a for a in self.armies if a.owner == self.player]
            r = corner(int(230 * s), int(92 * s))
            rpanel(screen, r, PANEL, int(12 * s))
            self.ui_rects.append(r)
            g.text(screen, "Your armies", (r.x + int(14 * s), r.y + int(12 * s)), 12, MUTED)
            g.text(screen, f"{len(ready)} ready / {len(tot)}", (r.x + int(14 * s), r.y + int(26 * s)), 17, TXT, True)
            self.btn_next.rect = pygame.Rect(r.x + int(14 * s), r.bottom - int(40 * s), r.w - int(28 * s), int(30 * s))
            self.btn_next.draw(g, screen, mouse, size=13)

    def draw_topbar(self, screen, mouse, tb):
        g = self.game
        s = g.s
        sw = screen.get_width()
        bg = pygame.Surface((sw, tb), pygame.SRCALPHA)
        bg.fill((12, 14, 20, 238))
        screen.blit(bg, (0, 0))
        pygame.draw.line(screen, (255, 255, 255, 30), (0, tb - 1), (sw, tb - 1))
        pygame.draw.line(screen, FUI[self.player], (0, tb - 1), (int(sw * 0.25), tb - 1), 2)
        x = int(14 * s)
        cy = tb // 2
        fl = g.scaled(g.sprites.flags_big[self.player], 1.05 * s)
        screen.blit(fl, (x, cy - fl.get_height() // 2))
        x += fl.get_width() + int(10 * s)
        g.text(screen, FACTIONS[self.player]["name"], (x, cy - int(9 * s)), 16, FUI[self.player], True, "midleft")
        g.text(screen, ("Easy", "Normal", "Hard")[self.diff] + " campaign", (x, cy + int(10 * s)), 11, MUTED, False, "midleft")
        x += int(170 * s)
        g.coin(screen, (x + int(10 * s), cy), int(10 * s))
        g.text(screen, str(self.gold[self.player]), (x + int(26 * s), cy - int(8 * s)), 19, ACCENT, True, "midleft")
        g.text(screen, f"+{self.side_income(self.player)} / month", (x + int(26 * s), cy + int(11 * s)), 11, MUTED, False, "midleft")
        x += int(120 * s)
        g.text(screen, f"{MONTHS[self.month]} {self.year}", (x, cy - int(8 * s)), 16, TXT, True, "midleft")
        g.text(screen, f"{SEASONS[self.month]} · month {self.rounds + 1}", (x, cy + int(11 * s)), 11, MUTED, False, "midleft")
        x += int(150 * s)
        mine = sum(1 for p in self.owners if p == self.player)
        bw = int(200 * s)
        right_btns = [self.btn_help, self.btn_menu, self.btn_end, self.btn_recruit]
        bx = sw - int(14 * s)
        for b in right_btns:
            w = b.width(g, 14)
            b.rect = pygame.Rect(bx - w, cy - int(17 * s), w, int(34 * s))
            bx -= w + int(8 * s)
        bw = min(bw, bx - x - int(20 * s))
        if bw > 60 * s:
            g.text(screen, "Territory", (x, cy - int(14 * s)), 11, MUTED, False, "midleft")
            g.text(screen, f"{mine} / {len(PROVS)}", (x + bw, cy - int(14 * s)), 11, TXT, True, "midright")
            br = pygame.Rect(x, cy + int(2 * s), bw, int(10 * s))
            bar(screen, br, 1.0, FUI[self.ai])
            bar(screen, br, mine / len(PROVS), FUI[self.player], (0, 0, 0, 0))
            pygame.draw.line(screen, (255, 255, 255), (br.x + br.w // 2, br.y - int(3 * s)), (br.x + br.w // 2, br.bottom + int(2 * s)))
        for b in right_btns:
            b.draw(g, screen, mouse, size=14)

    def draw_banner(self, screen):
        g = self.game
        s = g.s
        title, sub, tl = self.banner
        a = clamp(tl * 2.5, 0, 1)
        sw, sh = screen.get_size()
        h = int(96 * s)
        y = self.cam.view.centery - h // 2
        strip = pygame.Surface((sw, h), pygame.SRCALPHA)
        for xx in range(0, sw, 4):
            k = 1 - abs(xx / sw - 0.5) * 2
            pygame.draw.line(strip, (10, 12, 18, int(200 * k * a)), (xx, 0), (xx, h), 4)
        screen.blit(strip, (0, y))
        g.text(screen, title, (sw // 2, y + int(36 * s)), 32, (255, 246, 220), True, "center", alpha=int(255 * a))
        g.text(screen, sub, (sw // 2, y + int(70 * s)), 15, ACCENT, False, "center", alpha=int(255 * a))

    def set_tooltip(self):
        g = self.game
        p = self.hover_prov
        if p < 0 or self.hover_t < 0.35 or self.target_prov() >= 0:
            return
        pr = PROVS[p]
        o = self.owners[p]
        lines = [(pr[0], ACCENT, True), (FACTIONS[o]["name"], FUI[o], False),
                 (f"Income: +{self.income(p)} gold" + ("  ·  railway" if pr[4] else "") + ("  ·  CAPITAL" if pr[5] else ""), TXT, False),
                 (f"Terrain: {TERRAIN_NAMES[pr[6]]}", MUTED, False)]
        for sd in (0, 1):
            a = self.army_in(p, sd)
            if a:
                lines.append((f"{FACTIONS[sd]['short']} army: {a.c[0]} infantry · {a.c[1]} cavalry · {a.c[2]} cannon", FUI[sd], False))
        g.tip = lines


# ====================================================================== battle
class ModernBattle(BattleScene):
    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        self.low = opaque_surface((W, H))
        self.cam = Camera(W, H, 4.0)
        self.speed = 1
        self.paused = False
        self.modal = None
        self.groups = {}
        self.last_group = (None, 0.0)
        self.sel_drag = None
        self.mm_drag = False
        self.pan_drag = False
        self.rdown = None
        self.rpan = False
        self.amove_mode = False
        self.mouse_s = (0, 0)
        self.rt = 0.0
        self.last_click = (0.0, None)
        self.mm_cache = None
        self.mm_t = 0.0
        self.cursor = None
        self.chips = []
        self.minimap = pygame.Rect(0, 0, 0, 0)
        self.cmds = [UIButton("Charge", self.cmd_charge, pygame.K_SPACE, "primary", self.can_command, "Selected units charge the nearest enemy", "Space"),
                     UIButton("Attack move", self.cmd_amove, pygame.K_a, "secondary", self.can_command, "March to the target, fighting along the way", "A"),
                     UIButton("Hold", self.cmd_hold, pygame.K_h, "secondary", self.can_command, "Stop and fire from where they stand", "H"),
                     UIButton("Pause", self.cmd_pause, pygame.K_p, "ghost", self.live, "Pause the battle (you can still give orders)", "P"),
                     UIButton("Speed 1×", self.cmd_speed, pygame.K_f, "ghost", self.live, "Change game speed", "F"),
                     UIButton("Retreat", self.cmd_retreat, pygame.K_r, "danger", self.live, "Leave the battlefield (with losses)", "R")]
        self.cont = UIButton("Continue", None, pygame.K_RETURN, "primary", keylabel="Enter")
        self.btn_help = UIButton("Help", self.game.open_help, pygame.K_F1, "ghost", keylabel="F1")
        self.steering = False
        for u in self.mine():
            u.sel = True

    # --- commands
    def mine(self):
        return self.alive(0)

    def selected(self):
        return [u for u in self.alive(0) if u.sel]

    def live(self):
        return not self.over

    def can_command(self):
        return bool(self.mine()) and not self.over

    def command_units(self):
        """Who receives the order: the selected units, or the whole army if none are selected (as with right click)."""
        if not self.selected():
            for u in self.mine():
                u.sel = True
        return self.selected()

    def cmd_charge(self):
        for u in self.command_units():
            u.state = "advance"
        self.game.audio.play("bugle", 0.6)

    def cmd_amove(self):
        if self.command_units():
            self.amove_mode = True

    def cmd_hold(self):
        for u in self.command_units():
            u.state, u.target = "idle", None

    def cmd_pause(self):
        self.paused = not self.paused

    def cmd_speed(self):
        self.speed = 2 if self.speed == 1 else 1
        self.cmds[4].label = f"Speed {self.speed}×"

    def cmd_retreat(self):
        if self.over:
            return
        self.modal = ModernDialog("Retreat?", ["About 30% of your army will be lost in the retreat,",
                                                     "and the province will stay in enemy hands."],
                                  [("Retreat", self.do_retreat, pygame.K_RETURN, "danger"),
                                   ("Keep fighting", None, pygame.K_ESCAPE, "secondary")])

    def select_kind(self, kind, add=False):
        for u in self.mine():
            if u.kind == kind:
                u.sel = True
            elif not add:
                u.sel = False

    def amove_to(self, wpos):
        self.order(wpos)
        for u in self.selected():
            if u.state == "move":
                u.state = "amove"
        if self.parts and self.parts[-1][7] == "mark":
            self.parts[-1][6] = (255, 150, 60)

    def step(self, u, dt, foes):
        if u.state == "amove":
            if u.near is not None and u.near.alive:
                d = math.hypot(u.near.x - u.x, u.near.y - u.y)
                rng = {"inf": RANGE_INF, "cav": 60, "art": RANGE_ART[1]}[u.kind]
                if d <= rng:
                    # fight the nearby enemy, but keep the order:
                    # if this opponent falls or leaves range, they resume the march
                    u.state = "advance"
                    super().step(u, dt, foes)
                    if u.state == "advance":
                        u.state = "amove"
                    return
            u.state = "move"
            super().step(u, dt, foes)
            if u.state == "move":
                u.state = "amove"
            return
        return super().step(u, dt, foes)

    # --- events
    def world_unit_at(self, wpos, side=None, r=7.0):
        best, bd = None, r * r
        for u in self.units:
            if u.alive and (side is None or u.side == side):
                d = (u.x - wpos[0]) ** 2 + (u.y - 5 - wpos[1]) ** 2
                if d < bd:
                    best, bd = u, d
        return best

    def handle(self, e):
        g = self.game
        if e.type == pygame.MOUSEMOTION:
            self.mouse_s = e.pos
            self.mouse = self.cam.s2w(e.pos)
            if self.pan_drag:
                self.cam.pan(*e.rel)
            if self.rdown and e.buttons[2]:
                if self.rpan or abs(e.pos[0] - self.rdown[0]) + abs(e.pos[1] - self.rdown[1]) > 6:
                    self.rpan = True
                    self.cam.pan(*e.rel)
            if self.mm_drag:
                self.minimap_jump(e.pos)
        if self.modal:
            close, cb = self.modal.handle(e)
            if close:
                self.modal = None
                if cb:
                    cb()
            return
        if self.over:
            if self.end_t > 0.6 and ((e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.cont.rect.collidepoint(e.pos)) or
                                     (e.type == pygame.KEYDOWN and e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER))):
                self.finish_out()
            return
        mods = pygame.key.get_mods()
        if e.type == pygame.KEYDOWN:
            k = e.key
            types = {pygame.K_1: "inf", pygame.K_2: "cav", pygame.K_3: "art",
                     pygame.K_KP1: "inf", pygame.K_KP2: "cav", pygame.K_KP3: "art"}
            if k in types:
                self.select_kind(types[k], mods & pygame.KMOD_SHIFT)
                return
            if k in (pygame.K_4, pygame.K_KP4):
                for u in self.mine():
                    u.sel = True
                return
            if pygame.K_5 <= k <= pygame.K_9:
                n = k - pygame.K_0
                if mods & pygame.KMOD_CTRL:
                    self.groups[n] = self.selected()
                    g.toast(f"Group {n} saved (units: {len(self.groups[n])})")
                else:
                    grp = [u for u in self.groups.get(n, []) if u.alive]
                    if grp:
                        for u in self.mine():
                            u.sel = u in grp
                        last, t0 = self.last_group
                        if last == n and self.rt - t0 < 0.4:
                            self.cam.center_on(sum(u.x for u in grp) / len(grp), sum(u.y for u in grp) / len(grp))
                        self.last_group = (n, self.rt)
                return
            if k == pygame.K_a and mods & pygame.KMOD_CTRL:
                for u in self.mine():
                    u.sel = True
                return
            if k == pygame.K_q:
                self.select_kind("inf", mods & pygame.KMOD_SHIFT)
            elif k == pygame.K_w:
                self.select_kind("cav", mods & pygame.KMOD_SHIFT)
            elif k == pygame.K_e:
                self.select_kind("art", mods & pygame.KMOD_SHIFT)
            elif k == pygame.K_ESCAPE:
                if self.amove_mode:
                    self.amove_mode = False
                elif self.selected():
                    for u in self.mine():
                        u.sel = False
                else:
                    self.paused = not self.paused
            elif k == pygame.K_HOME:
                self.cam.reset()
            elif k in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                self.cam.zoom_at(self.cam.view.center, 1)
            elif k in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self.cam.zoom_at(self.cam.view.center, -1)
            else:
                for b in self.cmds:
                    if b.key == k and b.is_enabled():
                        b.cb()
                        break
        elif e.type == pygame.MOUSEWHEEL:
            mp = pygame.mouse.get_pos()
            if self.cam.view.collidepoint(mp):
                self.cam.zoom_at(mp, e.y)
        elif e.type == pygame.MOUSEBUTTONDOWN:
            if e.button == 1:
                for b in self.cmds + [self.btn_help]:
                    if b.hit(e.pos):
                        g.audio.play("click", 0.5)
                        b.cb()
                        return
                for r, kind in self.chips:
                    if r.collidepoint(e.pos):
                        self.select_kind(kind, mods & pygame.KMOD_SHIFT)
                        return
                if self.minimap.collidepoint(e.pos):
                    self.mm_drag = True
                    self.minimap_jump(e.pos)
                    return
                if not self.cam.view.collidepoint(e.pos):
                    return
                if self.amove_mode:
                    self.amove_to(self.cam.s2w(e.pos))
                    self.amove_mode = False
                    g.audio.play("click", 0.5)
                    return
                self.sel_drag = e.pos
            elif e.button == 2:
                self.pan_drag = True
            elif e.button == 3:
                if self.amove_mode:
                    self.amove_mode = False
                    return
                self.rdown, self.rpan = e.pos, False
        elif e.type == pygame.MOUSEBUTTONUP:
            if e.button == 1:
                self.mm_drag = False
                if self.sel_drag:
                    self.finish_select(self.sel_drag, e.pos, mods)
                    self.sel_drag = None
            elif e.button == 2:
                self.pan_drag = False
            elif e.button == 3 and self.rdown:
                if not self.rpan and self.cam.view.collidepoint(e.pos):
                    if not self.selected():
                        for u in self.mine():
                            u.sel = True
                    if mods & pygame.KMOD_SHIFT or mods & pygame.KMOD_CTRL:
                        self.amove_to(self.cam.s2w(e.pos))
                    else:
                        self.order(self.cam.s2w(e.pos))
                self.rdown, self.rpan = None, False

    def finish_select(self, p0, p1, mods):
        add = mods & pygame.KMOD_SHIFT
        mine = self.mine()
        if abs(p1[0] - p0[0]) < 5 and abs(p1[1] - p0[1]) < 5:
            u = self.world_unit_at(self.cam.s2w(p1), 0, 8.0)
            if not add:
                for m in mine:
                    m.sel = False
            if u:
                t0, last = self.last_click
                if (last is u.kind and self.rt - t0 < 0.35) or mods & pygame.KMOD_CTRL:
                    vr = self.cam.world_rect()
                    for m in mine:
                        if m.kind == u.kind and vr.collidepoint(m.x, m.y):
                            m.sel = True
                u.sel = True
                self.last_click = (self.rt, u.kind)
                self.game.audio.play("click", 0.4)
        else:
            w0, w1 = self.cam.s2w(p0), self.cam.s2w(p1)
            r = pygame.Rect(min(w0[0], w1[0]), min(w0[1], w1[1]), abs(w1[0] - w0[0]) + 1, abs(w1[1] - w0[1]) + 1)
            if not add:
                for m in mine:
                    m.sel = False
            for m in mine:
                if r.collidepoint(m.x, m.y - 4):
                    m.sel = True
            self.game.audio.play("click", 0.4)

    def minimap_jump(self, pos):
        r = self.minimap
        wx = (pos[0] - r.x) / r.w * W
        wy = (pos[1] - r.y) / r.h * H
        self.cam.jump_to(clamp(wx, 0, W), clamp(wy, 0, H))

    def update(self, dt):
        g = self.game
        self.rt += dt
        self.cam.update(dt)
        keys = pygame.key.get_pressed()
        sx = keys[pygame.K_RIGHT] - keys[pygame.K_LEFT]
        sy = keys[pygame.K_DOWN] - keys[pygame.K_UP]
        frozen = self.modal or g.help_open or self.over
        sel = self.selected() if not frozen else []
        if (sx or sy) and sel:
            # direct, joystick-like control: the selected units march in the direction of the arrow
            n = math.hypot(sx, sy)
            for u in sel:
                u.state, u.target = "move", None
                u.tx = clamp(u.x + sx / n * 10, 6, W - 6)
                u.ty = clamp(u.y + sy / n * 10, 22, H - 2)
            self.steering = True
        elif self.steering:
            for u in sel:
                if u.state == "move":
                    u.state = "idle"
            self.steering = False
        dx = dy = 0
        if g.settings["edge_scroll"] and pygame.mouse.get_focused() and self.cam.zoomed() and not self.modal:
            mx, my = pygame.mouse.get_pos()
            sw, sh = g.screen.get_size()
            dx += (mx >= sw - 3) - (mx <= 2)
            dy += (my >= sh - 3) - (my <= 2)
        if dx or dy:
            self.cam.pan(-dx * 700 * g.s * dt, -dy * 700 * g.s * dt)
        if self.modal or g.help_open or (self.paused and not self.over):
            return
        super().update(dt * self.speed)

    def draw_hud(self, surf):
        pass  # high-resolution UI instead of the old low-resolution HUD

    # --- drawing
    def draw(self, screen):
        g = self.game
        s = g.s
        sw, sh = screen.get_size()
        tb, cb = int(52 * s), int(132 * s)
        self.cam.set_view((0, tb, sw, sh - tb - cb))
        screen.fill((10, 12, 16))
        super().draw(self.low)
        self.cam.render(screen, self.low)
        mouse = self.mouse_s
        self.draw_unit_overlays(screen)
        if self.sel_drag:
            x0, y0 = self.sel_drag
            r = pygame.Rect(min(x0, mouse[0]), min(y0, mouse[1]), abs(mouse[0] - x0), abs(mouse[1] - y0))
            if r.w > 4 or r.h > 4:
                tmp = pygame.Surface(r.size, pygame.SRCALPHA)
                tmp.fill((255, 230, 120, 40))
                screen.blit(tmp, r.topleft)
                pygame.draw.rect(screen, (255, 230, 120), r, 1)
        self.draw_topbar(screen, tb)
        self.draw_command_card(screen, mouse, cb)
        if not self.over:
            hint_strip(g, screen, [("Left click / drag", "select"), ("Right click", "move / attack"),
                                   ("Arrows", "direct control"), ("1-2-3 · 4", "type · all"),
                                   ("Space", "charge"), ("F1", "help")], sw // 2, sh - cb - int(8 * s))
        g.toast_y = tb + int(10 * s)
        if self.t < 2.4 and not self.over:
            a = int(255 * clamp(min(self.t * 3, (2.4 - self.t) * 2.5), 0, 1))
            g.text(screen, "BATTLE", (sw // 2, self.cam.view.centery - int(22 * s)), 48, (255, 240, 200), True, "center", alpha=a)
            g.text(screen, f"{self.place} · {TERRAIN_NAMES[self.terrain]}" + (" · winter" if self.winter else ""),
                   (sw // 2, self.cam.view.centery + int(20 * s)), 16, ACCENT, False, "center", alpha=a)
        if self.paused and not self.over and not self.modal:
            r = pygame.Rect(0, 0, int(260 * s), int(52 * s))
            r.center = (sw // 2, self.cam.view.top + int(46 * s))
            rpanel(screen, r, (12, 14, 20, 225), int(10 * s))
            g.text(screen, "PAUSED", (r.centerx, r.centery - int(6 * s)), 20, TXT, True, "center")
            g.text(screen, "P / Esc: resume · you can still give orders", (r.centerx, r.centery + int(14 * s)), 11, MUTED, False, "center")
        if self.amove_mode:
            g.text(screen, "Attack move: click the target", (mouse[0] + int(18 * s), mouse[1] + int(14 * s)), 13, (255, 170, 80), True)
        if self.over:
            self.draw_result(screen, mouse)
        if self.modal:
            self.modal.draw(g, screen, mouse)
        self.update_cursor()

    def update_cursor(self):
        want = pygame.SYSTEM_CURSOR_ARROW
        if self.amove_mode:
            want = pygame.SYSTEM_CURSOR_CROSSHAIR
        elif self.selected() and self.cam.view.collidepoint(self.mouse_s) and \
                self.world_unit_at(self.cam.s2w(self.mouse_s), 1, 8.0):
            want = pygame.SYSTEM_CURSOR_HAND
        if want != self.cursor:
            try:
                pygame.mouse.set_cursor(want)
            except pygame.error:
                pass
            self.cursor = want

    def draw_unit_overlays(self, screen):
        g = self.game
        z = self.cam.zoom
        hov = self.world_unit_at(self.cam.s2w(self.mouse_s), None, 8.0) if self.cam.view.collidepoint(self.mouse_s) else None
        screen.set_clip(self.cam.view)
        for u in self.units:
            if not u.alive:
                continue
            show = u.sel or u is hov or (u.hp < UHP[u.kind])
            if u.sel and u.state in ("move", "amove"):
                pygame.draw.line(screen, (255, 150, 60) if u.state == "amove" else (140, 230, 140),
                                 self.cam.w2s(u.x, u.y), self.cam.w2s(u.tx, u.ty), 1)
            if u.sel and u.state == "attack" and u.target is not None and u.target.alive:
                pygame.draw.line(screen, BAD, self.cam.w2s(u.x, u.y - 4), self.cam.w2s(u.target.x, u.target.y - 4), 1)
            if show:
                hgt = {"inf": 11, "cav": 14, "art": 12}[u.kind]
                x, y = self.cam.w2s(u.x, u.y - hgt - 2)
                bw = max(12, int(8 * z))
                bh = max(3, int(z * 0.7))
                frac = u.hp / UHP[u.kind]
                col = GOOD if frac > 0.6 else (ACCENT if frac > 0.3 else BAD)
                pygame.draw.rect(screen, (10, 10, 12), (int(x - bw / 2) - 1, int(y) - 1, bw + 2, bh + 2))
                pygame.draw.rect(screen, col, (int(x - bw / 2), int(y), int(bw * frac), bh))
        screen.set_clip(None)
        if hov and not self.sel_drag:
            nm = {"inf": "Infantryman", "cav": "Cavalry", "art": "Cannon"}[hov.kind]
            f = FACTIONS[self.fac[hov.side]]
            st = {"idle": "idle", "move": "marching", "amove": "attack-moving", "attack": "attacking", "advance": "charging"}.get(hov.state, "")
            g.tip = [(f"{nm} · {f['short']}", FUI[self.fac[hov.side]], True),
                     (f"Health: {hov.hp}/{UHP[hov.kind]}  ·  {st}", MUTED, False)]

    def side_counts(self, side):
        al = self.alive(side)
        c = [sum(1 for u in al if u.kind == k) for k in ("inf", "cav", "art")]
        return c, sum(n * v for n, v in zip(c, UNIT_VALUE))

    def draw_topbar(self, screen, tb):
        g = self.game
        s = g.s
        sw = screen.get_width()
        bg = pygame.Surface((sw, tb), pygame.SRCALPHA)
        bg.fill((12, 14, 20, 240))
        screen.blit(bg, (0, 0))
        cy = tb // 2
        (pc, ps), (ac, as_) = self.side_counts(0), self.side_counts(1)
        for side, c in ((0, pc), (1, ac)):
            fi = self.fac[side]
            fl = g.scaled(g.sprites.flags_big[fi], 0.8 * s)
            if side == 0:
                x = int(14 * s)
                screen.blit(fl, (x, cy - fl.get_height() // 2))
                x += fl.get_width() + int(10 * s)
                g.text(screen, FACTIONS[fi]["short"], (x, cy), 16, FUI[fi], True, "midleft")
                x += int(70 * s)
                for k in range(3):
                    ic = g.unit_icon(fi, k, 1.5 * s)
                    screen.blit(ic, (x, cy - ic.get_height() // 2))
                    g.text(screen, str(c[k]), (x + ic.get_width() + int(4 * s), cy), 14, TXT, True, "midleft")
                    x += int(60 * s)
            else:
                bw = self.btn_help.width(g, 13)
                self.btn_help.rect = pygame.Rect(sw - int(14 * s) - bw, cy - int(16 * s), bw, int(32 * s))
                self.btn_help.draw(g, screen, self.mouse_s, size=13)
                x = self.btn_help.rect.x - int(16 * s) - fl.get_width()
                screen.blit(fl, (x, cy - fl.get_height() // 2))
                x -= int(10 * s)
                g.text(screen, FACTIONS[fi]["short"], (x, cy), 16, FUI[fi], True, "midright")
                x -= int(90 * s)
                for k in (2, 1, 0):
                    ic = g.unit_icon(fi, k, 1.5 * s)
                    x2 = x - ic.get_width()
                    screen.blit(ic, (x2, cy - ic.get_height() // 2))
                    g.text(screen, str(c[k]), (x + int(4 * s), cy), 14, TXT, True, "midleft")
                    x -= int(60 * s)
        tot = ps + as_
        br = pygame.Rect(0, 0, int(240 * s), int(8 * s))
        br.midtop = (sw // 2, cy + int(5 * s))
        bar(screen, br, 1.0, FUI[self.fac[1]])
        bar(screen, br, ps / tot if tot else 0.5, FUI[self.fac[0]], (0, 0, 0, 0))
        mm, ss = divmod(int(self.t), 60)
        g.text(screen, f"{self.place}  ·  {mm}:{ss:02d}" + (f"  ·  {self.speed}×" if self.speed > 1 else ""),
               (sw // 2, cy - int(9 * s)), 14, TXT, True, "center")

    def draw_command_card(self, screen, mouse, cb):
        g = self.game
        s = g.s
        sw, sh = screen.get_size()
        r = pygame.Rect(0, sh - cb, sw, cb)
        bg = pygame.Surface(r.size, pygame.SRCALPHA)
        bg.fill((12, 14, 20, 242))
        screen.blit(bg, r.topleft)
        pygame.draw.line(screen, (60, 66, 80), r.topleft, r.topright)
        pad = int(14 * s)
        # left: selection
        left = pygame.Rect(pad, r.y + pad, int(330 * s), cb - 2 * pad)
        sel = self.selected()
        mine = self.mine()
        g.text(screen, f"Selected: {len(sel)} / {len(mine)}" if sel else "No selection: orders go to everyone",
               (left.x, left.y), 13, TXT if sel else MUTED, True)
        self.chips = []
        cw = (left.w - int(16 * s)) // 3
        for i, kind in enumerate(("inf", "cav", "art")):
            cr = pygame.Rect(left.x + i * (cw + int(8 * s)), left.y + int(22 * s), cw, int(54 * s))
            ns = sum(1 for u in sel if u.kind == kind)
            nt = sum(1 for u in mine if u.kind == kind)
            hov = cr.collidepoint(mouse)
            rpanel(screen, cr, (255, 255, 255, 30 if ns else (20 if hov else 10)), int(8 * s),
                   (255, 230, 120, 160) if ns else (255, 255, 255, 30), False)
            ic = g.unit_icon(self.fac[0], i, 2.4 * s)
            screen.blit(ic, (cr.x + int(8 * s), cr.centery - ic.get_height() // 2))
            g.text(screen, f"{ns}/{nt}", (cr.right - int(8 * s), cr.y + int(8 * s)), 14, TXT, True, "topright")
            g.text(screen, "123"[i], (cr.right - int(8 * s), cr.bottom - int(6 * s)), 11, MUTED, True, "bottomright")
            self.chips.append((cr, kind))
        gl = "  ".join(f"{n}:{sum(1 for u in v if u.alive)}" for n, v in sorted(self.groups.items()) if any(u.alive for u in v))
        g.text(screen, ("Groups  " + gl) if gl else "Ctrl+5–9: save group · 5–9: recall",
               (left.x, left.bottom), 11, MUTED, False, "bottomleft")
        # right: minimap
        mh = cb - 2 * pad
        mw = int(mh * W / H)
        self.minimap = pygame.Rect(sw - pad - mw, r.y + pad, mw, mh)
        self.draw_minimap(screen)
        # centre: commands
        mid = pygame.Rect(left.right + int(24 * s), r.y + pad, self.minimap.x - left.right - int(48 * s), cb - 2 * pad)
        cols = 3
        bw = (mid.w - (cols - 1) * int(8 * s)) // cols
        bh = (mid.h - int(8 * s)) // 2
        for i, b in enumerate(self.cmds):
            b.rect = pygame.Rect(mid.x + (i % cols) * (bw + int(8 * s)), mid.y + (i // cols) * (bh + int(8 * s)), bw, bh)
            b.draw(g, screen, mouse, focus=(b is self.cmds[3] and self.paused) or (b is self.cmds[1] and self.amove_mode), size=13)

    def draw_minimap(self, screen):
        r = self.minimap
        self.mm_t -= self.game.dt
        if self.mm_cache is None or self.mm_t <= 0 or self.mm_cache.get_size() != r.size:
            self.mm_cache = pygame.transform.smoothscale(self.ground, r.size)
            self.mm_t = 0.5
        screen.blit(self.mm_cache, r.topleft)
        kx, ky = r.w / W, r.h / H
        for tx, ty, _ in self.trees:
            pygame.draw.circle(screen, (30, 70, 34), (int(r.x + tx * kx), int(r.y + (ty - 6) * ky)), max(2, int(4 * kx)))
        for u in self.units:
            if u.alive:
                col = (255, 230, 120) if u.sel else FUI[self.fac[u.side]]
                pygame.draw.rect(screen, col, (int(r.x + u.x * kx) - 1, int(r.y + u.y * ky) - 1, 3, 3))
        vr = self.cam.world_rect().clip(pygame.Rect(0, 0, W, H))
        pygame.draw.rect(screen, WHITE, (r.x + vr.x * kx, r.y + vr.y * ky, vr.w * kx, vr.h * ky), 1)
        pygame.draw.rect(screen, (80, 86, 100), r, 1)

    def draw_result(self, screen, mouse):
        g = self.game
        s = g.s
        sw, sh = screen.get_size()
        k = clamp(self.end_t * 3, 0, 1)
        dim = pygame.Surface((sw, sh), pygame.SRCALPHA)
        dim.fill((0, 0, 0, int(130 * k)))
        screen.blit(dim, (0, 0))
        r = pygame.Rect(0, 0, int(560 * s), int(330 * s))
        r.center = (sw // 2, sh // 2 + int((1 - k) * 24 * s))
        rpanel(screen, r, (18, 22, 32, 245), int(14 * s), (255, 255, 255, 40))
        if self.won:
            title, col = "Victory!", ACCENT
        else:
            title, col = ("Retreat" if self.retreated else "Defeat"), (190, 196, 214)
        g.text(screen, title, (r.centerx, r.y + int(40 * s)), 34, col, True, "center")
        g.text(screen, f"{self.place} · {int(self.t // 60)}:{int(self.t % 60):02d} min", (r.centerx, r.y + int(72 * s)), 13, MUTED, False, "center")
        pc, ac = self.result
        p0, a0 = self.start
        colw = (r.w - int(60 * s)) // 2
        for i, (now, was, fi, label) in enumerate(((pc, p0, self.fac[0], "Your army"), (ac, a0, self.fac[1], "Enemy"))):
            x = r.x + int(20 * s) + i * (colw + int(20 * s))
            y = r.y + int(98 * s)
            g.text(screen, label, (x, y), 14, FUI[fi], True)
            for kk in range(3):
                yy = y + int(28 * s) + kk * int(36 * s)
                ic = g.unit_icon(fi, kk, 1.8 * s)
                screen.blit(ic, (x, yy + int(8 * s) - ic.get_height() // 2))
                g.text(screen, f"{now[kk]}/{was[kk]}", (x + colw, yy), 13, TXT, True, "topright")
                lost = was[kk] - now[kk]
                if lost:
                    g.text(screen, f"−{lost}", (x + colw - int(46 * s), yy), 13, BAD, True, "topright")
                bar(screen, (x + int(40 * s), yy + int(20 * s), colw - int(40 * s), int(5 * s)),
                    now[kk] / was[kk] if was[kk] else 0, FUI[fi])
        self.cont.rect = pygame.Rect(0, 0, self.cont.width(g) + int(20 * s), int(40 * s))
        self.cont.rect.midbottom = (r.centerx, r.bottom - int(18 * s))
        if self.end_t > 0.6:
            self.cont.draw(g, screen, mouse)


# ====================================================================== wagon chase
class ModernChase(ChaseScene):
    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        self.low = opaque_surface((W, H))
        self.cont = UIButton("Continue", None, pygame.K_RETURN, "primary", keylabel="Enter")

    def handle(self, e):
        if e.type == pygame.KEYDOWN and e.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and self.state == "end" and self.t > 1.5:
            self.on_done(self.gold)
            return
        super().handle(e)

    def draw_low(self, surf):
        sx = int(random.uniform(-2, 2)) if self.shake > 0 else 0
        copper(surf, (0, 0, W, 120), [(0, (40, 30, 90)), (0.5, (200, 100, 90)), (0.8, (250, 180, 100)), (1, (255, 220, 150))], 3)
        pygame.draw.circle(surf, (255, 236, 170), (250, 70), 16)
        cam = self.px
        mx = self.mx
        for x in range(W):
            h = 55 + mx[int((x + cam * 0.15) * 0.5) % 2000] * 40
            pygame.draw.line(surf, (110, 80, 120), (x, 140 - h), (x, 120))
        for x in range(W):
            h = 20 + mx[int((x + cam * 0.4) * 0.8 + 700) % 2000] * 26
            pygame.draw.line(surf, (60, 110, 60), (x, 140 - h), (x, 140))
        surf.fill((84, 140, 56), (0, 140, W, 60))
        surf.fill((150, 112, 70), (0, self.GROUND - 2, W, 14))
        for i in range(-1, 12):
            x = int(i * 32 - cam % 32)
            pygame.draw.line(surf, (120, 88, 52), (x, self.GROUND + 3), (x + 10, self.GROUND + 3))
            pygame.draw.line(surf, (70, 120, 48), (x + 16, 180), (x + 18, 176))
        for i in range(-1, 6):
            x = int(i * 70 - (cam * 0.7) % 70)
            pygame.draw.line(surf, (100, 70, 40), (x, 146), (x, 154))
            pygame.draw.line(surf, (120, 90, 56), (x - 35, 148), (x + 35, 148))
        for o in self.obs:
            ox = o[0] - cam + self.RX
            if -30 < ox < W + 30:
                sp = self.osp[o[1]]
                surf.blit(sp, (int(ox) + sx, self.GROUND - sp.get_height() + 4))
        gap = self.wx - self.px
        wxs = self.RX + gap
        if wxs < W + 40:
            surf.blit(self.wagon[int(self.t * 8) % 2], (int(wxs) - 30 + sx, self.GROUND - 36 + int(math.sin(self.t * 14))))
        for d in self.dust:
            pygame.draw.circle(surf, (190, 160, 120), (int(d[0]), int(d[1])), 2)
        rf = int(self.t * (10 if self.speed > 70 else 6)) % 2 if self.py <= 0 else 1
        img = self.rider[rf]
        if self.stumble > 0:
            img = pygame.transform.rotate(img, 12)
        surf.blit(img, (self.RX - 16 + sx, self.GROUND - 26 - int(self.py)))

    def draw(self, screen):
        g = self.game
        s = g.s
        sw, sh = screen.get_size()
        self.draw_low(self.low)
        k = min(sw / W, sh / H)
        img = pygame.transform.scale(self.low, (int(W * k), int(H * k)))
        screen.fill((8, 8, 12))
        screen.blit(img, ((sw - img.get_width()) // 2, (sh - img.get_height()) // 2))
        mouse = pygame.mouse.get_pos()
        # HUD
        r = pygame.Rect(0, 0, int(760 * s), int(62 * s))
        r.midtop = (sw // 2, int(14 * s))
        rpanel(screen, r, (12, 14, 20, 215), int(12 * s))
        g.text(screen, "Wagon Chase", (r.x + int(18 * s), r.centery), 18, ACCENT, True, "midleft")
        x = r.x + int(190 * s)
        g.text(screen, "Pwr", (x, r.y + int(14 * s)), 11, MUTED)
        bar(screen, (x, r.y + int(32 * s), int(150 * s), int(10 * s)), self.stam, GOOD if self.stam > 0.3 else BAD)
        x += int(176 * s)
        gap = self.wx - self.px
        g.text(screen, "Distance", (x, r.y + int(14 * s)), 11, MUTED)
        tr = pygame.Rect(x, r.y + int(32 * s), int(200 * s), int(10 * s))
        bar(screen, tr, 1.0, (255, 255, 255, 24))
        k2 = clamp((gap - 24) / 300, 0, 1)
        pygame.draw.circle(screen, FUI[0] if self.rider else TXT, (tr.x, tr.centery), int(7 * s))
        pygame.draw.circle(screen, ACCENT, (int(tr.x + tr.w * k2), tr.centery), int(7 * s))
        g.text(screen, f"{int(max(0, gap - 24))} m", (tr.right + int(10 * s), tr.centery), 14, TXT, True, "midleft")
        left = max(0, 35 - self.t) if self.state == "run" else 35
        g.text(screen, f"{int(left)} s", (r.right - int(18 * s), r.centery), 20, TXT if left > 8 else BAD, True, "midright")
        if self.state == "intro":
            c = pygame.Rect(0, 0, int(520 * s), int(170 * s))
            c.center = (sw // 2, sh // 2)
            rpanel(screen, c, (14, 16, 24, 230), int(14 * s))
            g.text(screen, "Give chase!", (c.centerx, c.y + int(36 * s)), 32, ACCENT, True, "center")
            for i, (keys, desc) in enumerate(((("Right", "D", "Right mouse"), "gallop — uses stamina"),
                                              (("Space", "Up", "Left mouse"), "jump over obstacles"))):
                y = c.y + int(84 * s) + i * int(36 * s)
                xx = c.x + int(40 * s)
                for kk in keys:
                    xx += keycap(g, screen, kk, xx, y) + int(6 * s)
                g.text(screen, desc, (xx + int(8 * s), y), 14, TXT, False, "midleft")
        if self.state == "end":
            c = pygame.Rect(0, 0, int(460 * s), int(170 * s))
            c.center = (sw // 2, sh // 2)
            rpanel(screen, c, (14, 16, 24, 235), int(14 * s))
            g.text(screen, "You caught it!" if self.gold else "It got away…", (c.centerx, c.y + int(38 * s)), 30,
                   ACCENT if self.gold else (200, 204, 220), True, "center")
            g.text(screen, f"Loot: {self.gold} gold" if self.gold else "The wagon reached the hills.",
                   (c.centerx, c.y + int(76 * s)), 15, TXT, False, "center")
            if self.t > 1.5:
                self.cont.rect = pygame.Rect(0, 0, self.cont.width(g) + int(20 * s), int(38 * s))
                self.cont.rect.midbottom = (c.centerx, c.bottom - int(18 * s))
                self.cont.draw(g, screen, mouse)


# ====================================================================== end
class ModernEnd(EndScene):
    def __init__(self, game, won, mapscene):
        super().__init__(game, won, mapscene)
        self.low = opaque_surface((W, H))
        try:
            SAVE_PATH.unlink()
        except OSError:
            pass
        self.btn = UIButton("Main menu", None, pygame.K_RETURN, "primary", keylabel="Enter")

    def handle(self, e):
        if self.t > 1.5 and ((e.type == pygame.MOUSEBUTTONDOWN and e.button == 1) or
                             (e.type == pygame.KEYDOWN and e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_ESCAPE, pygame.K_KP_ENTER))):
            self.game.set_scene(TitleScene(self.game))

    def draw(self, screen):
        g = self.game
        s = g.s
        low = self.low
        if self.won:
            copper(low, (0, 0, W, H), [(0, (8, 8, 30)), (1, (40, 30, 80))], 4)
            for p in self.parts:
                low.set_at((int(p[0]) % W, int(p[1]) % H), p[5])
        else:
            copper(low, (0, 0, W, H), [(0, (40, 40, 50)), (1, (80, 80, 90))], 4)
            for r in self.rain:
                pygame.draw.line(low, (150, 160, 190), (r[0], r[1]), (r[0] - 2, r[1] + 5))
        sw, sh = screen.get_size()
        screen.blit(pygame.transform.scale(low, (sw, sh)), (0, 0))
        ms = self.ms
        g.text(screen, "Victory!" if self.won else "Defeat", (sw // 2, int(sh * 0.2)), 64,
               ACCENT if self.won else (200, 204, 222), True, "center")
        line = (f"The fort of {PROVS[ms.capital[ms.ai]][0]} has fallen. The war is over!" if self.won
                else f"{PROVS[ms.capital[ms.player]][0]} has fallen. The campaign is lost.")
        g.text(screen, line, (sw // 2, int(sh * 0.2) + int(52 * s)), 17, TXT, False, "center")
        r = pygame.Rect(0, 0, int(520 * s), int(230 * s))
        r.center = (sw // 2, int(sh * 0.58))
        rpanel(screen, r, (14, 16, 24, 225), int(14 * s))
        fl = g.scaled(g.sprites.flags_big[ms.player if self.won else ms.ai], 1.6 * s)
        wave = fl
        screen.blit(wave, (r.x + int(26 * s), r.y + int(26 * s)))
        stats = [("Campaign length", f"{ms.rounds} month{'s' if ms.rounds != 1 else ''}"), ("Battles won", str(ms.stats["won"])),
                 ("Battles lost", str(ms.stats["lost"])), ("Provinces captured", str(ms.stats["captured"])),
                 ("Your provinces at the end", f"{sum(1 for o in ms.owners if o == ms.player)} / {len(PROVS)}")]
        for i, (k, v) in enumerate(stats):
            y = r.y + int(28 * s) + i * int(30 * s)
            g.text(screen, k, (r.x + int(130 * s), y), 14, MUTED)
            g.text(screen, v, (r.right - int(26 * s), y), 15, TXT, True, "topright")
        if self.t > 1.5:
            self.btn.rect = pygame.Rect(0, 0, self.btn.width(g) + int(24 * s), int(40 * s))
            self.btn.rect.midtop = (sw // 2, r.bottom + int(20 * s))
            self.btn.draw(g, screen, pygame.mouse.get_pos())


# ====================================================================== main menu
class ModernTitle:
    def __init__(self, game):
        self.game = game
        self.t = 0.0
        self.low = opaque_surface((W, H))
        self.hills = [vnoise(i * 0.04, 2.2, 3) for i in range(1200)]
        self.marchers = [[-20 - i * 16, 0] for i in range(7)] + [[W + 20 + i * 16, 1] for i in range(7)]
        self.mode = "main"
        self.modal = None
        self.side = 0
        self.diff = 1
        self.focus = 0
        self.has_save = SAVE_PATH.exists()
        self.main_btns = []
        if self.has_save:
            self.main_btns.append(UIButton("Continue", self.continue_game, None, "primary"))
        self.main_btns += [UIButton("New campaign", lambda: self.set_mode("setup"), None, "secondary" if self.has_save else "primary"),
                           UIButton("Settings", lambda: setattr(self, "modal", SettingsDialog(game)), None, "secondary"),
                           UIButton("Help", game.open_help, None, "secondary"),
                           UIButton("Quit", lambda: pygame.event.post(pygame.event.Event(pygame.QUIT)), None, "ghost")]
        self.start_btn = UIButton("Start campaign", self.start, pygame.K_RETURN, "primary", keylabel="Enter")
        self.back_btn = UIButton("Back", lambda: self.set_mode("main"), pygame.K_ESCAPE, "ghost", keylabel="Esc")
        self.fcards = [pygame.Rect(0, 0, 0, 0), pygame.Rect(0, 0, 0, 0)]
        self.dsegs = [pygame.Rect(0, 0, 0, 0) for _ in range(3)]
        game.audio.play_music()

    def set_mode(self, m):
        self.mode = m
        self.focus = 0
        self.game.audio.play("click", 0.6)

    def continue_game(self):
        try:
            self.game.set_scene(load_game(self.game))
        except Exception:
            self.game.toast("The save could not be loaded.", BAD)
            self.has_save = False

    def start(self):
        self.game.set_scene(ModernMap(self.game, self.side, self.diff))

    def handle(self, e):
        g = self.game
        if self.modal:
            close, cb = self.modal.handle(e)
            if close:
                self.modal = None
            return
        if self.mode == "main":
            if e.type == pygame.KEYDOWN:
                if e.key in (pygame.K_UP, pygame.K_w):
                    self.focus = (self.focus - 1) % len(self.main_btns)
                elif e.key in (pygame.K_DOWN, pygame.K_s):
                    self.focus = (self.focus + 1) % len(self.main_btns)
                elif e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                    g.audio.play("click", 0.6)
                    self.main_btns[self.focus].cb()
                elif e.key == pygame.K_ESCAPE:
                    pygame.event.post(pygame.event.Event(pygame.QUIT))
            elif e.type == pygame.MOUSEMOTION:
                for i, b in enumerate(self.main_btns):
                    if b.rect.collidepoint(e.pos):
                        self.focus = i
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                for b in self.main_btns:
                    if b.hit(e.pos):
                        g.audio.play("click", 0.6)
                        b.cb()
                        return
        else:
            if e.type == pygame.KEYDOWN:
                if e.key in (pygame.K_LEFT, pygame.K_a):
                    self.side = 0
                elif e.key in (pygame.K_RIGHT, pygame.K_d):
                    self.side = 1
                elif e.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                    self.diff = e.key - pygame.K_1
                elif e.key == pygame.K_TAB:
                    self.diff = (self.diff + 1) % 3
                elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    self.start()
                elif e.key == pygame.K_ESCAPE:
                    self.set_mode("main")
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                for i, r in enumerate(self.fcards):
                    if r.collidepoint(e.pos):
                        self.side = i
                        g.audio.play("click", 0.6)
                for i, r in enumerate(self.dsegs):
                    if r.collidepoint(e.pos):
                        self.diff = i
                        g.audio.play("click", 0.6)
                if self.start_btn.hit(e.pos):
                    self.start()
                elif self.back_btn.hit(e.pos):
                    self.back_btn.cb()

    def update(self, dt):
        self.t += dt
        for m in self.marchers:
            m[0] += (14 if m[1] == 0 else -14) * dt
        for side in (0, 1):
            group = [m for m in self.marchers if m[1] == side]
            if side == 0 and all(m[0] > W + 20 for m in group):
                for i, m in enumerate(group):
                    m[0] = -20 - i * 16
            if side == 1 and all(m[0] < -20 for m in group):
                for i, m in enumerate(group):
                    m[0] = W + 20 + i * 16

    def draw_bg(self, low):
        copper(low, (0, 0, W, 150), [(0, (16, 18, 60)), (0.45, (90, 50, 110)), (0.75, (220, 110, 80)), (1, (255, 200, 120))], 3)
        pygame.draw.circle(low, (255, 230, 160), (W // 2, 128), 26)
        for x in range(W):
            h = 30 + self.hills[int(x + self.t * 4) % 1200] * 40
            pygame.draw.line(low, (70, 50, 90), (x, 150 - h), (x, 166))
        for x in range(W):
            h = 12 + self.hills[(int(x + self.t * 10) + 500) % 1200] * 22
            pygame.draw.line(low, (40, 76, 50), (x, 166 - h), (x, 166))
        low.fill((60, 104, 52), (0, 166, W, 34))
        spr = self.game.sprites
        for m in self.marchers:
            fr = (1, 0, 2, 0)[int(self.t * 6 + m[0] * 0.1) % 4]
            low.blit(spr.sold[(m[1], fr, 0, 1 if m[1] == 0 else -1)], (int(m[0]), 178 + (0 if m[1] == 0 else 10)))
        wave_flag(low, spr.flags_big[0], 18, 18, self.t, 2.5)
        wave_flag(low, spr.flags_big[1], W - 52, 18, self.t + 1.3, 2.5)

    def draw(self, screen):
        g = self.game
        s = g.s
        sw, sh = screen.get_size()
        self.draw_bg(self.low)
        k = max(sw / W, sh / H)
        img = pygame.transform.scale(self.low, (int(W * k) + 1, int(H * k) + 1))
        screen.blit(img, ((sw - img.get_width()) // 2, (sh - img.get_height()) // 2))
        mouse = pygame.mouse.get_pos()
        logo = g.gradient_text("North & South", 84, (255, 246, 196), (226, 128, 46))
        screen.blit(logo, logo.get_rect(midtop=(sw // 2, int(sh * 0.07))))
        y = int(sh * 0.07) + logo.get_height()
        g.text(screen, "B O R D E R   W A R", (sw // 2, y + int(4 * s)), 22, (255, 236, 210), True, "midtop")
        g.text(screen, "Modern edition · a chronicle of a fictional frontier, 1861", (sw // 2, y + int(36 * s)), 14,
               (230, 210, 225), False, "midtop")
        if self.mode == "main":
            bw, bh = int(300 * s), int(46 * s)
            r = pygame.Rect(0, 0, bw + int(40 * s), len(self.main_btns) * (bh + int(10 * s)) + int(30 * s))
            r.midtop = (sw // 2, int(sh * 0.48))
            rpanel(screen, r, (12, 12, 22, 200), int(16 * s))
            for i, b in enumerate(self.main_btns):
                b.rect = pygame.Rect(r.x + int(20 * s), r.y + int(20 * s) + i * (bh + int(10 * s)), bw, bh)
                b.draw(g, screen, mouse, focus=i == self.focus, size=17)
        else:
            self.draw_setup(screen, mouse)
        g.text(screen, "F11: fullscreen · M: music · F1: help", (sw - int(14 * s), sh - int(12 * s)), 12, (220, 230, 220), False, "bottomright")
        if self.modal:
            self.modal.draw(g, screen, mouse)

    def draw_setup(self, screen, mouse):
        g = self.game
        s = g.s
        sw, sh = screen.get_size()
        r = pygame.Rect(0, 0, int(700 * s), int(380 * s))
        r.midtop = (sw // 2, int(sh * 0.4))
        if r.bottom > sh - int(30 * s):
            r.bottom = sh - int(30 * s)
        rpanel(screen, r, (12, 12, 22, 225), int(16 * s))
        g.text(screen, "Choose your side", (r.x + int(24 * s), r.y + int(18 * s)), 18, TXT, True)
        desc = [["Lord of the northern woods and hills.", "Capital: Frosthold", "Strong railway junctions."],
                ["People of the southern plains and swamps.", "Capital: Dusthold", "Rich harbours and mines."]]
        cw = (r.w - int(60 * s)) // 2
        for i in range(2):
            c = pygame.Rect(r.x + int(24 * s) + i * (cw + int(12 * s)), r.y + int(52 * s), cw, int(170 * s))
            self.fcards[i] = c
            on = self.side == i
            hov = c.collidepoint(mouse)
            rpanel(screen, c, (255, 255, 255, 26 if on else (16 if hov else 8)), int(12 * s),
                   FUI[i] + (230,) if on else (255, 255, 255, 30), False)
            fl = g.scaled(g.sprites.flags_big[i], 1.5 * s)
            screen.blit(fl, (c.x + int(16 * s), c.y + int(18 * s)))
            g.text(screen, FACTIONS[i]["name"], (c.x + int(16 * s) + fl.get_width() + int(12 * s), c.y + int(24 * s)), 18, FUI[i], True)
            g.text(screen, "key: A" if i == 0 else "key: D", (c.x + int(16 * s) + fl.get_width() + int(12 * s), c.y + int(48 * s)), 11, MUTED)
            for j, ln in enumerate(desc[i]):
                g.text(screen, ln, (c.x + int(16 * s), c.y + int(78 * s) + j * int(22 * s)), 13, TXT if j == 0 else MUTED)
            ic = g.unit_icon(i, 0, 5.0 * s)
            screen.blit(ic, (c.right - ic.get_width() - int(16 * s), c.bottom - ic.get_height() - int(12 * s)))
        y = r.y + int(240 * s)
        g.text(screen, "Difficulty", (r.x + int(24 * s), y), 15, TXT, True)
        names = ("Easy", "Normal", "Hard")
        info = ("The enemy receives 20% less gold.", "A balanced campaign.", "The enemy receives 35% more gold.")
        segw = int(120 * s)
        sx = r.x + int(130 * s)
        for i in range(3):
            sr = pygame.Rect(sx + i * segw, y - int(4 * s), segw - int(4 * s), int(30 * s))
            self.dsegs[i] = sr
            on = self.diff == i
            pygame.draw.rect(screen, ACCENT if on else (46, 52, 68), sr, border_radius=int(8 * s))
            g.text(screen, f"{names[i]}", sr.center, 14, (30, 20, 8) if on else TXT, True, "center", shadow=not on)
        g.text(screen, info[self.diff] + "   (1–3 / Tab)", (r.x + int(24 * s), y + int(38 * s)), 12, MUTED)
        self.start_btn.rect = pygame.Rect(0, 0, self.start_btn.width(g, 16), int(44 * s))
        self.start_btn.rect.bottomright = (r.right - int(24 * s), r.bottom - int(18 * s))
        self.back_btn.rect = pygame.Rect(0, 0, self.back_btn.width(g), int(44 * s))
        self.back_btn.rect.bottomright = (self.start_btn.rect.x - int(10 * s), r.bottom - int(18 * s))
        self.back_btn.draw(g, screen, mouse)
        self.start_btn.draw(g, screen, mouse, size=16)


# ====================================================================== hooking the modern version into the engine
Dialog = ModernDialog
BattleScene = ModernBattle
ChaseScene = ModernChase
EndScene = ModernEnd
TitleScene = ModernTitle

HELP = [
    ("Campaign", [("Left click", "select an army"), ("Right click / drag", "move to a highlighted province"),
                  ("Tab", "next ready army"), ("T", "recruit"), ("Enter", "end turn"),
                  ("Wheel / + −", "zoom to cursor"), ("WASD / arrows", "move camera"),
                  ("Right or middle drag", "move camera"), ("Home", "full map"), ("F5", "save")]),
    ("Battle", [("Left drag", "box select"), ("Double click / Ctrl+click", "select all of the same type"),
               ("1 / 2 / 3 · 4", "infantry / cavalry / artillery · all"), ("Arrows", "direct control of selected units"),
               ("Right click", "move / attack"), ("A, then click", "attack move (Shift+right click)"),
               ("Space · H", "charge · hold"), ("Ctrl+5–9 · 5–9", "save · recall group"),
               ("P · F · R", "pause · speed · retreat"), ("Right drag / minimap", "camera")]),
]


def icon_images(data):
    """Raw data of the PNG images stored in the .ico or .icns file."""
    out, pos = [], 8
    if data[:4] == b"icns":
        while pos + 8 <= len(data):
            n = int.from_bytes(data[pos + 4:pos + 8], "big")
            if n < 8:
                break
            out.append(data[pos + 8:pos + n])
            pos += n
    elif data[:4] == b"\0\0\1\0":
        for i in range(int.from_bytes(data[4:6], "little")):
            e = data[6 + i * 16:22 + i * 16]
            n, off = int.from_bytes(e[8:12], "little"), int.from_bytes(e[12:16], "little")
            out.append(data[off:off + n])
    return [d for d in out if d[:8] == b"\x89PNG\r\n\x1a\n"]


def app_icon():
    """The game's icon from the bundled .ico file, or from the bundle's .icns file for a macOS .app.
    If neither exists, a flag drawn from code."""
    files = [HERE / "North_and_South.ico"]
    if sys.platform == "darwin" and getattr(sys, "frozen", False):
        files += sorted((Path(sys.executable).resolve().parent.parent / "Resources").glob("*.icns"))
    for path in files:
        try:
            imgs = [pygame.image.load(io.BytesIO(d), "icon.png") for d in icon_images(path.read_bytes())]
        except (OSError, pygame.error):
            continue
        if imgs:
            return max(imgs, key=lambda s: s.get_width())
    icon = pygame.Surface((32, 32), pygame.SRCALPHA)
    icon.blit(pygame.transform.scale(make_flag(0, 16, 11), (32, 22)), (0, 5))
    return icon


class ModernGame:
    def __init__(self):
        if sys.platform == "win32":
            try:
                import ctypes
                ctypes.windll.shcore.SetProcessDpiAwareness(1)
            except Exception:
                try:
                    import ctypes
                    ctypes.windll.user32.SetProcessDPIAware()
                except Exception:
                    pass
        pygame.mixer.pre_init(22050, -16, 1, 512)
        pygame.init()
        pygame.display.set_caption(TITLE + " — Modern Edition")
        self.settings = dict(DEFAULT_SETTINGS)
        try:
            self.settings.update(json.loads(SETTINGS_PATH.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
        try:
            dw, dh = pygame.display.get_desktop_sizes()[0]
        except Exception:
            dw, dh = 1600, 1000
        self.win_size = (max(960, min(1600, int(dw * 0.8))), max(600, min(1000, int(dh * 0.8))))
        self.s = 1.0
        self._fonts, self._scaled, self._grad = {}, {}, {}
        pygame.display.set_icon(app_icon())     # before the window is created, so no other icon flashes up
        self.apply_display()
        self.clock = pygame.time.Clock()
        self.dt = 0.0
        self.toasts = []
        self.toast_y = 16
        self.tip = None
        self.fade = 1.0
        self.help_open = False
        self.audio = ModernAudio(self.settings)
        self.sprites = Sprites()
        self.world = None
        self.scene = ModernTitle(self)

    # --- display / settings
    def apply_display(self):
        if self.settings["fullscreen"]:
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.screen = pygame.display.set_mode(self.win_size, pygame.RESIZABLE)
        self.update_scale()

    def open_help(self):
        self.help_open = True

    def set_fullscreen(self, v):
        self.settings["fullscreen"] = v
        self.apply_display()
        self.save_settings()

    def save_settings(self):
        try:
            SETTINGS_PATH.write_text(json.dumps(self.settings, indent=1), encoding="utf-8")
        except OSError:
            pass

    def update_scale(self):
        sw, sh = self.screen.get_size()
        ns = clamp(min(sw / 1280, sh / 800), 0.72, 1.7)
        if abs(ns - self.s) > 1e-3:
            self._fonts.clear()
            self._grad.clear()
            self._scaled.clear()
        self.s = ns

    # --- resources
    def font(self, size, bold=False):
        px = max(9, int(size * self.s))
        key = (px, bold)
        f = self._fonts.get(key)
        if f is None:
            f = pygame.font.SysFont("segoeui,helveticaneue,arial,dejavusans", px, bold=bold)
            self._fonts[key] = f
        return f

    def text(self, surf, s, pos, size=16, col=TXT, bold=False, anchor="topleft", shadow=True, alpha=255):
        f = self.font(size, bold)
        img = f.render(s, True, col)
        r = img.get_rect(**{anchor: (int(pos[0]), int(pos[1]))})
        if shadow:
            sh = f.render(s, True, (0, 0, 0))
            sh.set_alpha(int(120 * alpha / 255))
            o = max(1, int(self.s * 1.2))
            surf.blit(sh, (r.x + o, r.y + o))
        if alpha < 255:
            img.set_alpha(alpha)
        surf.blit(img, r)
        return r

    def gradient_text(self, s, size, top, bottom):
        key = (s, size, top, bottom)
        if key in self._grad:
            return self._grad[key]
        f = self.font(size, True)
        white = f.render(s, True, WHITE).convert_alpha()
        w, h = white.get_size()
        grad = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(h):
            grad.fill(lerpc(top, bottom, y / max(1, h - 1)) + (255,), (0, y, w, 1))
        grad.blit(white, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        o = max(2, int(3 * self.s))
        out = pygame.Surface((w + o * 2 + o, h + o * 2 + o), pygame.SRCALPHA)
        dark = f.render(s, True, (24, 12, 10)).convert_alpha()
        for dx in range(-o, o + 1):
            for dy in range(-o, o + 1):
                if dx * dx + dy * dy <= o * o:
                    out.blit(dark, (o + dx, o + dy))
        sh = f.render(s, True, (0, 0, 0)).convert_alpha()
        sh.set_alpha(110)
        out.blit(sh, (o * 2, o * 3))
        out.blit(grad, (o, o))
        self._grad[key] = out
        return out

    def scaled(self, surf, k):
        key = (id(surf), round(k, 3))
        img = self._scaled.get(key)
        if img is None:
            img = pygame.transform.scale(surf, (max(1, int(surf.get_width() * k)), max(1, int(surf.get_height() * k))))
            self._scaled[key] = img
        return img

    def unit_icon(self, fac, kind, k):
        spr = self.sprites
        base = (spr.sold[(fac, 0, 0, 1)], spr.cav[(fac, 0, 0, 1)], spr.art[(fac, 0, 1)])[kind]
        return self.scaled(base, k)

    def coin(self, surf, c, r):
        pygame.draw.circle(surf, (150, 100, 20), (c[0], c[1] + 1), r)
        pygame.draw.circle(surf, GOLD, c, r)
        pygame.draw.circle(surf, (255, 236, 150), c, max(1, r - 3), max(1, r // 4))

    def toast(self, text, col=TXT):
        self.toasts.append(dict(text=text, t=0.0, life=4.5, col=col))
        self.toasts = self.toasts[-5:]

    def get_world(self):
        if self.world is None:
            self.screen.fill((14, 16, 24))
            sw, sh = self.screen.get_size()
            self.text(self.screen, "Drawing the map…", (sw // 2, sh // 2), 22, ACCENT, True, "center")
            pygame.display.flip()
            self.world = World()
        return self.world

    def set_scene(self, sc):
        self.scene = sc
        self.fade = 1.0
        try:
            pygame.mouse.set_cursor(pygame.SYSTEM_CURSOR_ARROW)
        except pygame.error:
            pass

    # --- drawing
    def draw_toasts(self):
        s = self.s
        sw = self.screen.get_width()
        y = self.toast_y
        for tst in self.toasts:
            tst["t"] += self.dt
            k_in = clamp(tst["t"] * 5, 0, 1)
            k_out = clamp((tst["life"] - tst["t"]) * 2, 0, 1)
            a = min(k_in, k_out)
            f = self.font(14, True)
            w = f.size(tst["text"])[0] + int(30 * s)
            h = int(34 * s)
            x = sw - w - int(14 * s) + int((1 - k_in) * 40 * s)
            tmp = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.rect(tmp, (14, 16, 24, int(225 * a)), tmp.get_rect(), border_radius=int(9 * s))
            pygame.draw.rect(tmp, tst["col"] + (int(230 * a),), (0, int(8 * s), int(3 * s), h - int(16 * s)), border_radius=2)
            self.screen.blit(tmp, (x, y))
            self.text(self.screen, tst["text"], (x + int(14 * s), y + h // 2), 14, tst["col"], True, "midleft", alpha=int(255 * a))
            y += h + int(6 * s)
        self.toasts = [t for t in self.toasts if t["t"] < t["life"]]

    def draw_tip(self):
        if not self.tip:
            return
        s = self.s
        lines = self.tip
        w = max(self.font(13, b).size(t)[0] for t, _, b in lines) + int(24 * s)
        lh = int(20 * s)
        h = len(lines) * lh + int(16 * s)
        mx, my = pygame.mouse.get_pos()
        sw, sh = self.screen.get_size()
        x, y = mx + int(18 * s), my + int(20 * s)
        if x + w > sw - 4:
            x = mx - w - int(12 * s)
        if y + h > sh - 4:
            y = my - h - int(12 * s)
        rpanel(self.screen, (x, y, w, h), (12, 14, 20, 238), int(8 * s))
        for i, (t, c, b) in enumerate(lines):
            self.text(self.screen, t, (x + int(12 * s), y + int(8 * s) + i * lh), 13, c, b)

    def draw_help(self):
        s = self.s
        sw, sh = self.screen.get_size()
        dim = pygame.Surface((sw, sh), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 150))
        self.screen.blit(dim, (0, 0))
        r = pygame.Rect(0, 0, int(900 * s), int(470 * s))
        r.center = (sw // 2, sh // 2)
        rpanel(self.screen, r, (16, 20, 30, 246), int(16 * s), (255, 255, 255, 40))
        self.text(self.screen, "Controls", (r.x + int(28 * s), r.y + int(22 * s)), 24, TXT, True)
        self.text(self.screen, "F1 / Esc / click: close", (r.right - int(28 * s), r.y + int(30 * s)), 12, MUTED, False, "topright")
        cw = (r.w - int(84 * s)) // 2
        for i, (title, rows) in enumerate(HELP):
            x = r.x + int(28 * s) + i * (cw + int(28 * s))
            y = r.y + int(72 * s)
            self.text(self.screen, title, (x, y), 16, ACCENT, True)
            for j, (k, d) in enumerate(rows):
                yy = y + int(32 * s) + j * int(34 * s)
                rr = pygame.Rect(x, yy, cw, int(28 * s))
                pygame.draw.rect(self.screen, (24, 28, 38) if j % 2 else (32, 36, 48), rr, border_radius=int(6 * s))
                self.text(self.screen, k, (x + int(10 * s), rr.centery), 13, TXT, True, "midleft")
                self.text(self.screen, d, (rr.right - int(10 * s), rr.centery), 13, MUTED, False, "midright")

    # --- main loop
    def run(self):
        while True:
            self.dt = min(0.05, self.clock.tick(60) / 1000.0)
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    self.save_settings()
                    pygame.quit()
                    return
                if e.type == pygame.VIDEORESIZE and not self.settings["fullscreen"]:
                    self.win_size = (max(800, e.w), max(500, e.h))
                    self.screen = pygame.display.get_surface()
                    self.update_scale()
                    continue
                if e.type == pygame.KEYDOWN and e.key == pygame.K_F11:
                    self.set_fullscreen(not self.settings["fullscreen"])
                    continue
                if e.type == pygame.KEYDOWN and e.key == pygame.K_m:
                    self.audio.toggle_music()
                    self.toast("Music: " + ("on" if self.audio.music_on else "off"))
                    continue
                if e.type == pygame.KEYDOWN and e.key == pygame.K_F1:
                    self.help_open = not self.help_open
                    continue
                if self.help_open:
                    if e.type == pygame.MOUSEBUTTONDOWN or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                        self.help_open = False
                    continue
                self.scene.handle(e)
            self.screen = pygame.display.get_surface()
            self.update_scale()
            self.scene.update(self.dt)
            self.tip = None
            self.toast_y = int(16 * self.s)
            self.scene.draw(self.screen)
            self.draw_toasts()
            if self.help_open:
                self.draw_help()
            else:
                self.draw_tip()
            if self.fade > 0:
                ov = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
                ov.fill((0, 0, 0, int(255 * self.fade)))
                self.screen.blit(ov, (0, 0))
                self.fade = max(0.0, self.fade - self.dt * 3.5)
            pygame.display.flip()


# ##############################################################################
# PART 3 — HD GRAPHICS
# ##############################################################################

K = 3           # internal resolution multiplier (world unit -> HD pixel)
SS = 4          # supersampling for drawing the figures

HD_SKIN = (234, 188, 146)
SKIN_D = (196, 146, 110)
HAIR = (70, 48, 30)
BEARD = (112, 76, 46)
HD_BOOT = (36, 26, 20)
BOOT_D = (24, 17, 12)
HD_BELT = (40, 30, 22)
STRAP = (222, 212, 184)
WOODC = (128, 84, 44)
WOODD = (86, 54, 28)
STEELC = (196, 204, 216)
IRON = (58, 60, 68)
IRONL = (128, 132, 144)
BRASS = (232, 196, 90)
HORSEC = (134, 86, 46)
HD_HORSED = (90, 55, 30)
MANE = (42, 28, 18)

_CoreBattle = ModernBattle.__mro__[1]   # the original BattleScene (the modern module has already overridden the name)


# ====================================================================== drawing "pen" (floating-point, scaled coordinates)
class Pen:
    def __init__(self, surf, q, ox=0.0, oy=0.0):
        self.s, self.q, self.ox, self.oy = surf, q, ox, oy

    def p(self, x, y):
        return (self.ox + x * self.q, self.oy + y * self.q)

    def poly(self, c, pts):
        pygame.draw.polygon(self.s, c, [self.p(x, y) for x, y in pts])

    def line(self, c, a, b, w=1.0):
        pa, pb = self.p(*a), self.p(*b)
        wp = max(1, int(round(w * self.q)))
        pygame.draw.line(self.s, c, pa, pb, wp)
        if wp >= 3:
            pygame.draw.circle(self.s, c, pa, wp / 2)
            pygame.draw.circle(self.s, c, pb, wp / 2)

    def path(self, c, pts, w=1.0):
        for a, b in zip(pts, pts[1:]):
            self.line(c, a, b, w)

    def circle(self, c, ctr, r, w=0):
        width = max(1, int(round(w * self.q))) if w else 0
        pygame.draw.circle(self.s, c, self.p(*ctr), max(1.0, r * self.q), width)

    def ellipse(self, c, cx, cy, rw, rh, w=0):
        x, y = self.p(cx - rw, cy - rh)
        width = max(1, int(round(w * self.q))) if w else 0
        pygame.draw.ellipse(self.s, c, (int(x), int(y), max(1, int(2 * rw * self.q)), max(1, int(2 * rh * self.q))), width)

    def rect(self, c, x, y, w, h):
        X, Y = self.p(x, y)
        pygame.draw.rect(self.s, c, (int(X), int(Y), max(1, int(round(w * self.q))), max(1, int(round(h * self.q)))))


def build_sprite(fn, box, F, outline=True):
    """fn(pen) draws in design units; F = pixels / design unit. -> (surface, (anchor_x, anchor_y))"""
    x0, y0, x1, y1 = box
    fw, fh = max(1, round((x1 - x0) * F)), max(1, round((y1 - y0) * F))
    big = pygame.Surface((fw * SS, fh * SS), pygame.SRCALPHA)
    q = fw * SS / (x1 - x0)
    fn(Pen(big, q, -x0 * q, -y0 * q))
    small = pygame.transform.smoothscale(big, (fw, fh))
    out = pygame.Surface((fw + 2, fh + 2), pygame.SRCALPHA)
    if outline:
        m = pygame.mask.from_surface(small, 110)
        sil = m.to_surface(setcolor=(20, 16, 12, 235), unsetcolor=(0, 0, 0, 0))
        for dx, dy in ((0, 1), (2, 1), (1, 0), (1, 2)):
            out.blit(sil, (dx, dy))
    out.blit(small, (1, 1))
    return out, (-x0 * fw / (x1 - x0) + 1, -y0 * q / SS + 1)


def flipped(spr):
    s, (ax, ay) = spr
    return pygame.transform.flip(s, True, False), (s.get_width() - ax, ay)


# ====================================================================== figure designs (facing right, foot point = (0,0))
def draw_hat(pen, hx, hy, r, style, f):
    hat = f["hat"]
    k = r / 4.2
    if style == 0:  # Blue: peaked cap
        pen.poly(hat, [(hx - 4.6 * k, hy - 2.2 * k), (hx + 3.6 * k, hy - 2.4 * k), (hx + 2.8 * k, hy - 8.2 * k), (hx - 4.2 * k, hy - 7.0 * k)])
        pen.poly(shade(hat, 34), [(hx - 4.2 * k, hy - 7 * k), (hx + 2.8 * k, hy - 8.2 * k), (hx + 2.7 * k, hy - 7.1 * k), (hx - 4.2 * k, hy - 6.1 * k)])
        pen.line(f["trim"], (hx - 4.5 * k, hy - 3.1 * k), (hx + 3.5 * k, hy - 3.2 * k), 0.9 * k)
        pen.poly((18, 18, 24), [(hx + 1.5 * k, hy - 2.8 * k), (hx + 7.4 * k, hy - 2.2 * k), (hx + 6.8 * k, hy - 1.1 * k), (hx + 1.5 * k, hy - 1.6 * k)])
    else:           # Grey: wide-brimmed hat
        pen.ellipse(shade(hat, -14), hx + 0.3 * k, hy - 2.9 * k, 7.9 * k, 1.9 * k)
        pen.ellipse(hat, hx - 0.2 * k, hy - 5.4 * k, 4.4 * k, 3.4 * k)
        pen.line(shade(hat, -48), (hx - 4.2 * k, hy - 3.9 * k), (hx + 3.9 * k, hy - 3.9 * k), 1.0 * k)
        pen.ellipse(shade(hat, 24), hx - 1.2 * k, hy - 6.9 * k, 1.8 * k, 1.0 * k)


def draw_head(pen, hx, hy, r, style, f):
    pen.circle(HAIR, (hx - 0.9, hy + 0.2), r * 0.92)
    pen.circle(HD_SKIN, (hx + 0.5, hy), r * 0.88)
    pen.circle(SKIN_D, (hx - 1.5, hy + 0.7), r * 0.33)
    pen.circle((36, 26, 22), (hx + r * 0.62, hy - r * 0.15), max(0.5, r * 0.16))
    if style == 1:
        pen.poly(BEARD, [(hx - 0.8, hy + r * 0.3), (hx + r * 1.0, hy + r * 0.25), (hx + r * 0.75, hy + r * 1.05), (hx, hy + r * 1.15)])
    draw_hat(pen, hx, hy, r, style, f)


def draw_soldier(pen, f, frame, firing, style, weapon="musket"):
    coat, dark = f["coat"], shade(f["coat"], -38)
    pants, pd = f["pants"], shade(f["pants"], -34)
    feet = {0: (-3, 3), 1: (-7, 6), 2: (5, -5)}[frame]
    pen.line(pd, (-1, -14), (feet[0], -2.5), 4.2)
    pen.line(pants, (1, -14), (feet[1], -2.5), 4.4)
    for fx, col in ((feet[0], BOOT_D), (feet[1], HD_BOOT)):
        pen.poly(col, [(fx - 2.3, -3.4), (fx + 2.2, -3.4), (fx + 3.8, 0), (fx - 2.3, 0)])
    pen.poly(dark, [(-6, -15), (-2, -15), (-3, -9.5), (-7.6, -10.5)])
    pen.poly(coat, [(-5.6, -28.5), (5, -28.5), (6.3, -14), (-6.3, -14)])
    pen.poly(dark, [(-5.6, -28.5), (-1.6, -28.5), (-2.1, -14), (-6.3, -14)])
    pen.line(STRAP, (-4.6, -27.8), (5.4, -16.2), 1.5)
    pen.rect(HD_BELT, -6.4, -16.6, 12.8, 2.4)
    pen.rect(f["trim"], 1, -16.4, 2.2, 2)
    for yy in (-25.5, -22.5, -19.5):
        pen.circle(BRASS, (3.7, yy), 0.7)
    pen.rect(SKIN_D, -1.2, -31, 3, 3)
    draw_head(pen, 1, -33.8, 4.2, style, f)
    if weapon == "rammer":
        pen.line(WOODC, (9, -6), (-1, -40), 1.3)
        pen.ellipse((40, 40, 44), -1.2, -40.5, 1.6, 2.0)
        pen.line(coat, (2.5, -27), (5.5, -20), 3.3)
        pen.circle(HD_SKIN, (5.6, -19.6), 1.3)
    elif firing:
        pen.line(dark, (-2, -26), (3, -24.4), 3.0)
        pen.line(WOODC, (-4.5, -24.5), (12, -26.6), 2.5)
        pen.line(STEELC, (8.5, -26.9), (20.5, -27.7), 1.3)
        pen.line(coat, (0, -26.5), (6.5, -25.5), 3.2)
        pen.circle(HD_SKIN, (7, -25.4), 1.3)
    else:
        pen.line(WOODC, (5.6, -11.5), (7.3, -30), 2.4)
        pen.line(STEELC, (7.3, -30), (8.5, -42.5), 1.2)
        pen.line(coat, (2.8, -27.5), (5.6, -19.2), 3.3)
        pen.circle(HD_SKIN, (5.9, -18.6), 1.3)


SOLDIER_BOX = (-10, -44, 22, 1)


def draw_cav(pen, f, frame, charge, style):
    legs = [((-12, -14), (-14, 0)), ((-8, -14), (-7, 0)), ((9, -14), (8, 0)), ((13, -14), (14, 0))] if frame == 0 else \
           [((-12, -14), (-19, -3.5)), ((-8, -14), (-3, -0.5)), ((9, -14), (4, -0.5)), ((13, -14), (20, -4.5))]
    for i, (hip, foot) in enumerate(legs):
        col = HD_HORSED if i in (1, 2) else HORSEC
        knee = ((hip[0] + foot[0]) / 2 + (1.2 if i < 2 else -0.6), (hip[1] + foot[1]) / 2)
        pen.line(col, hip, knee, 3.0)
        pen.line(col, knee, foot, 2.4)
        pen.circle((30, 24, 20), foot, 1.4)
    pen.line(MANE, (-15, -21), (-21, -9), 2.4)
    pen.line(MANE, (-15, -21), (-18.5, -7.5), 1.6)
    pen.ellipse(HD_HORSED, -1, -17.5, 15.6, 6.8)
    pen.ellipse(HORSEC, -1, -18.6, 15.0, 5.9)
    pen.ellipse(shade(HORSEC, 22), -3, -21.2, 9, 2.0)
    pen.poly(HORSEC, [(8.5, -23), (15, -34), (19.2, -32.5), (16, -17.5)])
    pen.poly(HORSEC, [(14, -35.5), (23.5, -30), (23, -27.2), (15, -29.6)])
    pen.poly(HD_HORSED, [(14.2, -36.8), (15.6, -39.4), (16.8, -35.2)])
    pen.line(MANE, (9.5, -23.5), (15, -35), 2.0)
    pen.circle((20, 16, 14), (18.2, -32.6), 0.75)
    pen.circle((30, 20, 16), (22.6, -28.4), 0.6)
    pen.line((60, 40, 26), (21, -28), (8, -27), 0.7)            # bridle
    coat, dark = f["coat"], shade(f["coat"], -38)
    pen.poly(f["trim"], [(-6.5, -24.5), (4.5, -24.5), (4, -18.5), (-6, -18.5)])
    pen.poly(shade(f["trim"], -40), [(-6, -19.8), (4, -19.8), (4, -18.5), (-6, -18.5)])
    pen.line(f["pants"], (0, -25), (3.4, -18), 3.6)
    pen.line(f["pants"], (3.4, -18), (2.6, -13), 3.2)
    pen.poly(HD_BOOT, [(0.8, -14.5), (4.6, -14.5), (5.6, -11), (0.8, -11)])
    pen.poly(coat, [(-4.6, -38.5), (3.6, -38.5), (4.6, -24.5), (-4.6, -24.5)])
    pen.poly(dark, [(-4.6, -38.5), (-1, -38.5), (-1.2, -24.5), (-4.6, -24.5)])
    pen.line(STRAP, (-3.8, -38), (4.2, -27), 1.3)
    pen.rect(HD_BELT, -4.8, -27, 9.6, 2.2)
    pen.rect(SKIN_D, -0.8, -41, 2.6, 2.8)
    draw_head(pen, 0.6, -43.6, 3.9, style, f)
    if charge:
        pen.line(coat, (1, -36.5), (6.2, -42), 3.0)
        pen.line(STEELC, (6.6, -42.6), (15, -53.5), 1.3)
        pen.circle(BRASS, (6.4, -42.2), 1.1)
    else:
        pen.line(coat, (1, -35.5), (5, -29), 3.0)
        pen.line(STEELC, (5.2, -28.6), (11.5, -20.5), 1.2)
        pen.circle(BRASS, (5.2, -28.8), 1.0)


CAV_BOX = (-23, -57, 26, 2)


def draw_dead_cav(pen, f, style):
    """Horse fallen on its side, with the rider beside it."""
    for hip, foot in (((-9, -3), (-16, -0.5)), ((-5, -3), (-11, 1)), ((6, -3), (1, 1)), ((10, -3), (6, -0.5))):
        pen.line(HD_HORSED, hip, foot, 2.4)
        pen.circle((30, 24, 20), foot, 1.3)
    pen.line(MANE, (-15, -6), (-21, -2), 2.2)
    pen.ellipse(HD_HORSED, 0, -6, 15.5, 6.0)
    pen.ellipse(HORSEC, 0, -7, 15, 5.0)
    pen.poly(HORSEC, [(12, -9), (20, -6), (23, -2), (19, 0), (13, -3)])
    pen.line(MANE, (11, -10), (19, -7), 1.6)
    pen.circle((20, 16, 14), (19, -4), 0.7)
    pen.poly(f["trim"], [(-4, -11.5), (5, -11.5), (4.5, -7), (-3.5, -7)])
    pen.ellipse(shade(f["coat"], -30), 2, 1.6, 7, 2.4)
    pen.line(f["pants"], (-4, 1.6), (-11, 2.4), 2.6)
    pen.circle(HD_SKIN, (10, 1.2), 2.3)
    pen.ellipse(f["hat"], 13.5, 1.5, 2.2, 1.6)


DEAD_CAV_BOX = (-23, -14, 25, 5)


def draw_cannon(pen, f, recoil, style):
    gun = Pen(pen.s, pen.q, pen.ox - 11 * pen.q, pen.oy)
    draw_soldier(gun, f, 0, False, style, "rammer")
    r = 3 if recoil else 0
    pen.line(WOODD, (6 - r, -7.5), (-5 - r, -0.8), 3.4)
    pen.poly(WOODC, [(2 - r, -12), (17 - r, -14.5), (17 - r, -9), (1 - r, -6)])
    pen.poly(IRON, [(3.5 - r, -15), (31 - r, -18.6), (31.6 - r, -14.6), (3.5 - r, -9.8)])
    pen.line(IRONL, (6 - r, -14), (30 - r, -17.3), 1.1)
    pen.line((34, 36, 40), (30.6 - r, -19), (31.4 - r, -14.1), 1.8)
    pen.circle(IRON, (3 - r, -12.4), 2.4)
    c = (13 - r, -8)
    pen.circle(WOODD, c, 8.2, 1.7)
    for i in range(8):
        a = i * math.pi / 4 + (0.2 if recoil else 0)
        pen.line(WOODC, c, (c[0] + math.cos(a) * 7.4, c[1] + math.sin(a) * 7.4), 0.9)
    pen.circle(IRON, c, 1.9)


ART_BOX = (-22, -46, 34, 1)


def draw_tree(pen, kind, seed, snow):
    rnd = random.Random(seed)
    pen.ellipse((0, 0, 0, 60), 1.5, 0, 11, 3)
    if kind == "oak":
        pen.poly((96, 64, 36), [(-2.2, 0), (2.2, 0), (1.4, -15), (-1.4, -15)])
        pen.poly((70, 46, 26), [(-2.2, 0), (-0.4, 0), (-0.6, -15), (-1.4, -15)])
        pen.line((96, 64, 36), (0, -12), (-5, -19), 1.4)
        pen.line((96, 64, 36), (0.5, -13), (5, -20), 1.4)
        for _ in range(7):
            pen.circle((34, 84, 38), (rnd.uniform(-8, 8), rnd.uniform(-30, -18)), rnd.uniform(6.5, 8.5))
        for _ in range(6):
            pen.circle((52, 116, 50), (rnd.uniform(-7, 5), rnd.uniform(-33, -21)), rnd.uniform(4.5, 6))
        for _ in range(5):
            pen.circle((96, 160, 76), (rnd.uniform(-6, 2), rnd.uniform(-35, -25)), rnd.uniform(2, 3.2))
        if snow:
            for _ in range(6):
                pen.ellipse((240, 244, 252), rnd.uniform(-7, 5), rnd.uniform(-37, -29), rnd.uniform(2.5, 4.5), 1.6)
    else:
        pen.rect((86, 58, 32), -1.4, -9, 2.8, 9)
        layers = [(-9, 12, -8), (-17, 10, -6.5), (-25, 8, -5.5), (-32, 6, -4), (-38, 0, 0)]
        for i, (y, hw, _) in enumerate(layers[:-1]):
            top = layers[i + 1][0] - 4
            pen.poly((28, 74, 44), [(-hw, y), (hw, y), (0, top)])
            pen.poly((52, 108, 62), [(-hw, y), (-hw * 0.25, y), (0, top)])
            if snow:
                pen.poly((240, 244, 252), [(-hw * 0.55, y - (y - top) * 0.45), (0, top), (hw * 0.4, y - (y - top) * 0.5), (0, y - (y - top) * 0.35)])


TREE_BOX = (-15, -48, 15, 4)


def _star(cx, cy, rad, inner=0.45):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = rad if i % 2 == 0 else rad * inner
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    return pts


def make_flag_hd(fi, w, h, fringe=None):
    """Anti-aliased flag at actual size: fabric effect, border, pole sleeve, gold fringe at larger sizes."""
    w, h = max(4, int(w)), max(3, int(h))
    if fringe is None:
        fringe = w >= 40
    q = 4
    big = pygame.Surface((w * q, h * q), pygame.SRCALPHA)
    pen = Pen(big, q)
    fr = max(1.2, h * 0.075) if fringe else 0.0
    fx, fy, fw, fh = 0.0, fr, w - fr, h - 2 * fr        # area of the cloth
    sleeve = max(1.0, w * 0.045)
    clip = pygame.Rect(int(fx * q), int(fy * q), int(round(fw * q)), int(round(fh * q)))
    big.set_clip(clip)
    if fi == 0:
        pen.rect((30, 48, 146), fx, fy, fw, fh)
        cx, cy = fx + sleeve + (fw - sleeve) / 2, fy + fh / 2
        x0, x1 = fx + sleeve, fx + fw
        sw = fh / 6
        for c, ww in (((214, 170, 70), sw + max(0.5, fh / 22)), ((244, 244, 238), sw)):
            pen.line(c, (x0, fy), (x1, fy + fh), ww)
            pen.line(c, (x0, fy + fh), (x1, fy), ww)
        r = fh / 4.0
        if h >= 14:
            for i in range(12):
                a = i * math.pi / 6 + math.pi / 12
                b1, b2 = a - 0.13, a + 0.13
                pen.poly((236, 186, 64), [(cx + math.cos(b1) * r * 0.9, cy + math.sin(b1) * r * 0.9),
                                          (cx + math.cos(a) * r * 1.55, cy + math.sin(a) * r * 1.55),
                                          (cx + math.cos(b2) * r * 0.9, cy + math.sin(b2) * r * 0.9)])
        pen.circle((150, 100, 26), (cx, cy), r * 1.08)
        pen.circle((248, 204, 76), (cx, cy), r)
        pen.circle((255, 236, 150), (cx - r * 0.25, cy - r * 0.25), r * 0.45)
    else:
        pen.rect((158, 160, 168), fx, fy, fw, fh)
        by, bh = fy + fh / 3, fh / 3
        pen.rect((246, 244, 238), fx, by - fh / 30, fw, bh + fh / 15)
        pen.rect((188, 44, 38), fx, by, fw, bh)
        cx, cy, rad = fx + sleeve + (fw - sleeve) * 0.26, fy + fh / 2, fh / 3.6
        pen.poly((214, 170, 70), _star(cx, cy, rad * 1.22, 0.47))
        pen.poly((250, 250, 246), _star(cx, cy, rad, 0.45))
    big.set_clip(None)
    # fabric: lighter at the top, darker at the bottom, fine horizontal threads
    tone = pygame.Surface(big.get_size(), pygame.SRCALPHA)
    H = big.get_height()
    for y in range(H):
        v = int(255 - 38 * (y / H) ** 1.3)
        if (y // q) % 2 == 0:
            v = max(0, v - 6)
        tone.fill((v, v, v, 255), (0, y, big.get_width(), 1))
    big.blit(tone, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    # pole sleeve
    sl = pygame.Surface((int(sleeve * q), clip.h), pygame.SRCALPHA)
    sl.fill((0, 0, 0, 70))
    pygame.draw.line(sl, (255, 255, 255, 60), (sl.get_width() - 2, 0), (sl.get_width() - 2, clip.h), max(1, q // 2))
    big.blit(sl, clip.topleft)
    pygame.draw.rect(big, (26, 20, 14, 255), clip, max(1, int(q * 0.55)))
    if fringe:
        gold, dark, lite = (206, 160, 62), (120, 84, 26), (250, 222, 140)
        F = int(fr * q)
        bands = [pygame.Rect(clip.x, 0, clip.w, F), pygame.Rect(clip.x, clip.bottom, clip.w, F)]
        for b in bands:
            pygame.draw.rect(big, gold, b)
            for x in range(b.x, b.right, max(2, q)):
                pygame.draw.line(big, dark, (x, b.y), (x, b.bottom - 1), 1)
            pygame.draw.line(big, lite, (b.x, b.y + F // 3), (b.right, b.y + F // 3), 1)
        side = pygame.Rect(clip.right, 0, int(w * q) - clip.right, big.get_height())
        if side.w > 0:
            pygame.draw.rect(big, gold, side)
            for y in range(0, side.h, max(2, q)):
                pygame.draw.line(big, dark, (side.x, y), (side.right - 1, y), 1)
            pygame.draw.line(big, lite, (side.x + side.w // 3, 0), (side.x + side.w // 3, side.h), 1)
    return pygame.transform.smoothscale(big, (w, h))


_flag_cache = {}


def flag_art(fi, w, h, fringe=None):
    key = (fi, int(w), int(h), fringe)
    f = _flag_cache.get(key)
    if f is None:
        f = make_flag_hd(fi, w, h, fringe)
        _flag_cache[key] = f
    return f


def draw_pole(surf, x, top, bottom, lw):
    """Wooden flagpole with a gold spearhead; x is the centre of the pole."""
    x, top, bottom, lw = int(x), int(top), int(bottom), max(2, int(lw))
    pygame.draw.line(surf, (24, 16, 10), (x, top), (x, bottom), lw + 2)
    pygame.draw.line(surf, (110, 76, 42), (x, top), (x, bottom), lw)
    if lw >= 3:
        pygame.draw.line(surf, (160, 118, 70), (x - lw // 2 + 1, top), (x - lw // 2 + 1, bottom), 1)
    sh = lw * 3
    tip = [(x, top - sh - lw), (x + lw + 1, top - lw), (x, top), (x - lw - 1, top - lw)]
    pygame.draw.polygon(surf, (70, 48, 14), [(px, py + 1) for px, py in tip])
    pygame.draw.polygon(surf, (236, 190, 84), tip)
    pygame.draw.line(surf, (255, 236, 160), (x, top - sh - lw + 2), (x, top - 1), 1)
    pygame.draw.circle(surf, (70, 48, 14), (x, top + 1), lw // 2 + 2)
    pygame.draw.circle(surf, (236, 190, 84), (x, top), lw // 2 + 1)


class HDSprites:
    LOW_H = (11, 14, 12)

    def __init__(self):
        self.sold, self.cav, self.art, self.corpse, self.icon = {}, {}, {}, {}, {}
        for fi, f in enumerate(FACTIONS):
            for fr in range(3):
                for fire in (0, 1):
                    s = build_sprite(lambda p, fr=fr, fire=fire: draw_soldier(p, f, fr, fire, fi), SOLDIER_BOX, 0.75)
                    self.sold[(fi, fr, fire, 1)] = s
                    self.sold[(fi, fr, fire, -1)] = flipped(s)
            for fr in range(2):
                for ch in (0, 1):
                    s = build_sprite(lambda p, fr=fr, ch=ch: draw_cav(p, f, fr, ch, fi), CAV_BOX, 0.72)
                    self.cav[(fi, fr, ch, 1)] = s
                    self.cav[(fi, fr, ch, -1)] = flipped(s)
            for rc in (0, 1):
                s = build_sprite(lambda p, rc=rc: draw_cannon(p, f, rc, fi), ART_BOX, 0.72)
                self.art[(fi, rc, 1)] = s
                self.art[(fi, rc, -1)] = flipped(s)
            for kind, spr in (("inf", self.sold[(fi, 0, 0, 1)]), ("cav", self.cav[(fi, 0, 0, 1)]), ("art", self.art[(fi, 0, 1)])):
                surf = spr[0]
                if kind == "inf":
                    c = pygame.transform.rotate(surf, 90)
                elif kind == "cav":
                    c = build_sprite(lambda p: draw_dead_cav(p, f, fi), DEAD_CAV_BOX, 0.72)[0]
                else:
                    c = pygame.transform.rotate(surf, 14)
                c = c.copy()
                c.fill((150, 138, 128, 255), special_flags=pygame.BLEND_RGBA_MULT)
                for face in (1, -1):
                    cc = c if face == 1 else pygame.transform.flip(c, True, False)
                    self.corpse[(fi, kind, face)] = (cc, (cc.get_width() / 2, cc.get_height() - 3))
            ic = build_sprite(lambda p: draw_soldier(p, f, 0, False, fi), SOLDIER_BOX, 0.62)
            dim = ic[0].copy()
            dim.fill((125, 125, 130, 255), special_flags=pygame.BLEND_RGBA_MULT)
            self.icon[fi] = ic
            self.icon[(fi, "dim")] = (dim, ic[1])
        self.flag_cap = [make_flag_hd(i, 27, 18) for i in (0, 1)]
        self.flag_army = [make_flag_hd(i, 15, 10) for i in (0, 1)]
        self.trees = {}
        for kind in ("oak", "pine"):
            for v in range(2):
                for snow in (0, 1):
                    self.trees[(kind, v, snow)] = build_sprite(lambda p, kind=kind, v=v, snow=snow: draw_tree(p, kind, v * 13 + 5, snow),
                                                               TREE_BOX, 1.05)
        self.shadow = {}
        for kind, (w, h) in (("inf", (20, 7)), ("cav", (38, 9)), ("art", (44, 9))):
            s = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.ellipse(s, (0, 0, 0, 70), s.get_rect())
            self.shadow[kind] = s

    def tree_for(self, v, terrain, winter):
        kind = "pine" if (terrain in ("forest", "hills") and v >= 2) or (winter and v == 3) else "oak"
        return self.trees[(kind, v % 2, 1 if winter else 0)]


# ====================================================================== HD map
def _exact_id(x, y, sx, sy):
    seed = 1861
    xc = 286 + (vnoise(0.5, y * 0.045, seed) - 0.5) * 40 + (vnoise(3.1, y * 0.17, seed + 3) - 0.5) * 8
    yc = 161 + (vnoise(x * 0.045, 7.7, seed + 1) - 0.5) * 14 - max(0.0, 26 - abs(x - 272) * 0.9)
    if x >= xc or y >= yc:
        return -1
    px = x + (vnoise(x * 0.07, y * 0.07, seed + 5) - 0.5) * 24
    py = y + (vnoise(x * 0.07 + 40, y * 0.07, seed + 6) - 0.5) * 24
    best, bd = 0, 1e9
    for i in range(len(sx)):
        d = (px - sx[i]) ** 2 + (py - sy[i]) ** 2
        if d < bd:
            bd, best = d, i
    return best


def erode(m, n=1):
    for _ in range(n):
        e = m
        for off in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            e = e.overlap_mask(m, off)
        m = e
    return m


def dilate(m, r):
    d = m.copy()
    for dx in range(-r, r + 1):
        for dy in range(-r, r + 1):
            if (dx or dy) and dx * dx + dy * dy <= r * r:
                d.draw(m, (dx, dy))
    return d


def mask_surf(m, col, bbox=None):
    s = m.to_surface(setcolor=col, unsetcolor=(0, 0, 0, 0))
    return s.subsurface(bbox).copy() if bbox else s


def noise_tex(size, small, lo, hi, seed):
    rnd = random.Random(seed)
    s = opaque_surface(small)
    for y in range(small[1]):
        for x in range(small[0]):
            v = int(lo + (hi - lo) * (vnoise(x * 0.35, y * 0.35, seed) * 0.65 + rnd.random() * 0.35))
            s.set_at((x, y), (v, v, v))
    return pygame.transform.smoothscale(s, size)


def grain_tex(size, lo, seed, tile=64):
    rnd = random.Random(seed)
    t = opaque_surface((tile, tile))
    for y in range(tile):
        for x in range(tile):
            v = rnd.randint(lo, 255)
            t.set_at((x, y), (v, v, v))
    s = opaque_surface(size)
    for y in range(0, size[1], tile):
        for x in range(0, size[0], tile):
            s.blit(t, (x, y))
    return s


LAND = {(0, 0): (152, 204, 130), (1, 0): (236, 214, 150), (0, 1): (214, 232, 244), (1, 1): (240, 234, 222)}
EDGE = [(36, 76, 196), (176, 70, 54)]


class HDMapArt:
    def __init__(self, world, progress=None):
        self.world = world
        w, h = W * K, MAP_H * K
        self.size = (w, h)
        sx = [p[1] for p in PROVS]
        sy = [p[2] for p in PROVS]
        ids = world.ids
        idsurf = opaque_surface((w, h))
        mapped = {-1: idsurf.map_rgb((0, 0, 0))}
        for i in range(len(PROVS)):
            mapped[i] = idsurf.map_rgb((i + 1, 0, 0))
        pa = pygame.PixelArray(idsurf)
        for y in range(MAP_H):
            row = ids[y]
            up = ids[y - 1] if y > 0 else row
            dn = ids[y + 1] if y < MAP_H - 1 else row
            for x in range(W):
                a = row[x]
                if (x == 0 or row[x - 1] == a) and (x == W - 1 or row[x + 1] == a) and up[x] == a and dn[x] == a:
                    pa[x * K:(x + 1) * K, y * K:(y + 1) * K] = mapped[a]
                else:
                    for j in range(K):
                        Y = y * K + j
                        for i in range(K):
                            X = x * K + i
                            pa[X, Y] = mapped[_exact_id((X - 1) / K, (Y - 1) / K, sx, sy)]
            if progress and y % 24 == 0:
                progress(0.6 * y / MAP_H)
        del pa
        self.idsurf = idsurf
        sea = pygame.mask.from_threshold(idsurf, (0, 0, 0, 255), (1, 1, 1, 255))
        land = sea.copy()
        land.invert()
        if progress:
            progress(0.65)
        # textures
        shade_tex = noise_tex((w, h), (W // 2, MAP_H // 2), 205, 255, 11)
        shade_tex.blit(grain_tex((w, h), 228, 3), (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        sea_s = opaque_surface((w, h))
        sea_s.fill((40, 84, 168))
        sea_s.blit(noise_tex((w, h), (W // 4, MAP_H // 4), 170, 255, 21), (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        sea_s.blit(mask_surf(dilate(land, 11).overlap_mask(sea, (0, 0)), (90, 150, 214, 60)), (0, 0))
        sea_s.blit(mask_surf(dilate(land, 5).overlap_mask(sea, (0, 0)), (110, 170, 226, 90)), (0, 0))
        rnd = random.Random(4)
        waves = pygame.Surface((w, h), pygame.SRCALPHA)
        for _ in range(650):
            x, y = rnd.randrange(w), rnd.randrange(h)
            if sea.get_at((x, y)):
                pygame.draw.arc(waves, (150, 190, 236, 120), (x, y, rnd.randint(6, 12), 5), 0.4, 2.7, 1)
        sea_s.blit(waves, (0, 0))
        self.sea = sea_s
        if progress:
            progress(0.75)
        # provinces
        self.bbox, self.prov = [], []
        self.white, self.yellow, self.light = [], [], []
        div = pygame.mask.Mask((w, h))
        for i in range(len(PROVS)):
            m = pygame.mask.from_threshold(idsurf, (i + 1, 0, 0, 255), (1, 1, 1, 255))
            rects = m.get_bounding_rects()
            bb = rects[0].unionall(rects[1:]) if rects else pygame.Rect(0, 0, 1, 1)
            self.bbox.append(bb)
            white = mask_surf(m, (255, 255, 255, 255), bb)
            ring = m.copy()
            ring.erase(erode(m, 5), (0, 0))
            ring_s = mask_surf(ring, (255, 255, 255, 255), bb)
            r1 = m.copy()
            r1.erase(erode(m, 1), (0, 0))
            div.draw(r1, (0, 0))
            b2 = m.copy()
            b2.erase(erode(m, 3), (0, 0))
            self.yellow.append(mask_surf(b2, (255, 232, 100, 255), bb))
            self.light.append(mask_surf(b2, (255, 250, 228, 200), bb))
            self.white.append(white)
            per = {}
            for o in (0, 1):
                for wi in (0, 1):
                    s = pygame.Surface(bb.size, pygame.SRCALPHA)
                    s.fill(LAND[(o, wi)] + (255,))
                    s.blit(shade_tex, (0, 0), area=bb, special_flags=pygame.BLEND_RGB_MULT)
                    rs = ring_s.copy()
                    rs.fill(EDGE[o] + (255,), special_flags=pygame.BLEND_RGBA_MULT)
                    rs.set_alpha(95)
                    s.blit(rs, (0, 0))
                    s.blit(white, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
                    per[(o, wi)] = s
            self.prov.append(per)
        div.erase(dilate(sea, 2), (0, 0))
        self.divider = mask_surf(div, (46, 38, 26, 215))
        self.sand = mask_surf(dilate(sea, 3).overlap_mask(land, (0, 0)), (226, 210, 156, 255))
        self.edge = mask_surf(dilate(sea, 1).overlap_mask(land, (0, 0)), (54, 62, 74, 210))
        if progress:
            progress(0.85)
        self.decor = [self.build_decor(False), self.build_decor(True)]
        rnd = random.Random(8)
        self.sea_pts = []
        while len(self.sea_pts) < 320:
            x, y = rnd.randrange(w), rnd.randrange(h)
            if sea.get_at((x, y)) and not dilate_free(land, x, y):
                self.sea_pts.append((x, y, rnd.random() * 6.28))
        if progress:
            progress(1.0)

    def prov_at(self, pos):
        X, Y = int(pos[0] * K + 1), int(pos[1] * K + 1)
        if 0 <= X < self.size[0] and 0 <= Y < self.size[1]:
            return self.idsurf.get_at((X, Y))[0] - 1
        return -1

    def compose(self, owners, winter):
        base = self.sea.copy()
        wi = 1 if winter else 0
        for i, bb in enumerate(self.bbox):
            base.blit(self.prov[i][(owners[i], wi)], bb.topleft)
        base.blit(self.sand, (0, 0))
        base.blit(self.edge, (0, 0))
        base.blit(self.divider, (0, 0))
        base.blit(self.decor[wi], (0, 0))
        return base

    def build_decor(self, winter):
        q = K * 2
        big = pygame.Surface((W * q, MAP_H * q), pygame.SRCALPHA)
        pen = Pen(big, q)
        world = self.world
        for riv in world.rivers:
            pts = [(x, y) for x, y in riv]
            pen.path((36, 76, 160) if not winter else (120, 150, 190), pts, 2.2)
            pen.path((92, 146, 222) if not winter else (200, 220, 240), pts, 1.0)
        for a, b in RAILS:
            draw_rail(pen, PROVS[a][1:3], PROVS[b][1:3])
        rnd = random.Random(31)
        items = []
        for t, x, y in world.decor:
            items.append((y, t, x))
            if t == "tree":
                for _ in range(2):
                    nx, ny = x + rnd.uniform(-2.5, 2.5), y + rnd.uniform(-1.5, 1.5)
                    ix, iy = int(nx), int(ny)
                    if 0 <= iy < MAP_H and 0 <= ix < W and world.ids[iy][ix] == world.ids[y][x] and world.kind[iy][ix] == 0:
                        p = PROVS[world.ids[y][x]]
                        if abs(nx - p[1]) > 9 or abs(ny - p[2]) > 7:
                            items.append((ny, t, nx))
        items.sort()
        for y, t, x in items:
            if t == "tree":
                map_tree(pen, x, y, winter, rnd)
            elif t == "hills":
                map_mountain(pen, x, y, winter)
            elif t == "swamp":
                map_swamp(pen, x, y, winter)
        for i, p in enumerate(PROVS):
            if p[5]:
                map_fort(pen, p[1], p[2])
            else:
                map_town(pen, p[1], p[2], p[4], winter)
        return pygame.transform.smoothscale(big, self.size)


def dilate_free(land, x, y):
    """True if the point is within 6 pixels of land (no wave glints are placed there)."""
    for dx, dy in ((6, 0), (-6, 0), (0, 6), (0, -6)):
        X, Y = x + dx, y + dy
        if 0 <= X < land.get_size()[0] and 0 <= Y < land.get_size()[1] and land.get_at((X, Y)):
            return True
    return False


def draw_rail(pen, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dx, dy)
    if d < 1:
        return
    ux, uy = dx / d, dy / d
    nx, ny = -uy, ux
    t = 0.0
    while t < d:
        x, y = a[0] + ux * t, a[1] + uy * t
        pen.line((112, 80, 52), (x - nx * 1.1, y - ny * 1.1), (x + nx * 1.1, y + ny * 1.1), 0.45)
        t += 1.5
    for s in (-0.55, 0.55):
        pen.line((60, 58, 62), (a[0] + nx * s, a[1] + ny * s), (b[0] + nx * s, b[1] + ny * s), 0.32)


def map_tree(pen, x, y, winter, rnd):
    pen.ellipse((0, 0, 0, 60), x + 0.8, y + 0.2, 2.0, 0.6)
    pen.rect((84, 56, 32), x - 0.3, y - 1.4, 0.6, 1.6)
    if rnd.random() < 0.4:
        pen.poly((22, 52, 30), [(x - 2.3, y - 0.9), (x + 2.3, y - 0.9), (x, y - 5.6)])
        pen.poly((40, 92, 52) if not winter else (70, 104, 84), [(x - 1.9, y - 1.2), (x + 1.9, y - 1.2), (x, y - 5.2)])
        pen.poly((70, 130, 76) if not winter else (236, 242, 250), [(x - 1.9, y - 1.2), (x - 0.2, y - 1.2), (x, y - 5.2)])
    else:
        pen.circle((22, 52, 30), (x, y - 2.8), 2.35)
        pen.circle((44, 102, 48) if not winter else (78, 106, 88), (x, y - 2.8), 2.0)
        pen.circle((86, 150, 72) if not winter else (236, 242, 250), (x - 0.6, y - 3.4), 0.95)


def map_mountain(pen, x, y, winter):
    for ox, oy, s in ((3.4, -1.0, 0.72), (0, 0, 1.0)):
        cx, cy = x + ox, y + oy
        L, T, R, B = (cx - 6 * s, cy + 1), (cx, cy - 7.5 * s), (cx + 6 * s, cy + 1), (cx + 0.6 * s, cy + 1)
        pen.poly((70, 54, 36), [(L[0] - 0.4, L[1] + 0.2), (T[0], T[1] - 0.5), (R[0] + 0.4, R[1] + 0.2)])
        pen.poly((176, 150, 108) if not winter else (226, 230, 238), [L, T, B])
        pen.poly((118, 92, 62) if not winter else (170, 180, 198), [T, R, B])
        pen.poly((248, 250, 255), [(cx - 1.9 * s, cy - 4.6 * s), T, (cx + 2.0 * s, cy - 4.5 * s), (cx + 0.7 * s, cy - 5.1 * s),
                                   (cx - 0.5 * s, cy - 4.3 * s)])


def map_swamp(pen, x, y, winter):
    pen.ellipse((60, 110, 120) if not winter else (190, 214, 232), x, y, 2.4, 0.85)
    pen.ellipse((110, 160, 190) if not winter else (230, 240, 250), x - 0.5, y - 0.2, 1.0, 0.3)
    for dx, h in ((-1.6, 2.2), (-1.0, 2.8), (1.4, 2.0)):
        pen.line((56, 104, 44), (x + dx, y), (x + dx - 0.3, y - h), 0.3)


def map_house(pen, x, y, s, roof):
    pen.rect((52, 40, 30), x - 1.7 * s, y - 2.0 * s, 3.4 * s, 2.2 * s)
    pen.rect((236, 226, 204), x - 1.5 * s, y - 1.9 * s, 3.0 * s, 1.9 * s)
    pen.rect((196, 184, 160), x + 0.6 * s, y - 1.9 * s, 0.9 * s, 1.9 * s)
    pen.poly((52, 30, 24), [(x - 2.1 * s, y - 1.8 * s), (x, y - 4.1 * s), (x + 2.1 * s, y - 1.8 * s)])
    pen.poly(roof, [(x - 1.8 * s, y - 1.95 * s), (x, y - 3.8 * s), (x + 1.8 * s, y - 1.95 * s)])
    pen.rect((70, 48, 34), x - 0.4 * s, y - 1.0 * s, 0.8 * s, 1.0 * s)


def map_town(pen, x, y, station, winter):
    roof = (186, 60, 44) if not winter else (236, 240, 248)
    map_house(pen, x + 1.8, y + 0.6, 0.8, roof)
    map_house(pen, x - 0.8, y, 1.0, roof)
    if station:
        sx, sy = x + 4.6, y - 0.4
        pen.rect((40, 30, 26), sx - 2.0, sy - 2.0, 4.0, 2.4)
        pen.rect((150, 78, 56), sx - 1.8, sy - 1.9, 3.6, 2.1)
        pen.poly((70, 74, 84), [(sx - 2.4, sy - 1.9), (sx + 2.4, sy - 1.9), (sx + 1.6, sy - 3.0), (sx - 1.6, sy - 3.0)])
        pen.rect((246, 236, 200), sx - 0.4, sy - 2.8, 0.8, 0.8)


def map_fort(pen, x, y):
    stone, sd, sl = (150, 146, 138), (92, 88, 84), (190, 186, 176)
    pen.rect((50, 46, 42), x - 6.2, y - 5.0, 12.4, 7.2)
    pen.rect(stone, x - 6.0, y - 4.8, 12.0, 6.8)
    pen.rect(sd, x - 6.0, y + 0.8, 12.0, 1.2)
    for cx in range(-6, 6):
        if cx % 2 == 0:
            pen.rect(stone, x + cx, y - 5.8, 1.0, 1.0)
    for tx, ty in ((-6, -4.6), (6, -4.6), (-6, 1.4), (6, 1.4)):
        pen.circle((50, 46, 42), (x + tx, y + ty), 1.75)
        pen.circle(sl, (x + tx, y + ty), 1.5)
        pen.circle(sd, (x + tx + 0.4, y + ty + 0.4), 0.7)
    pen.rect((50, 46, 42), x - 2.4, y - 7.6, 4.8, 4.0)
    pen.rect(sl, x - 2.2, y - 7.4, 4.4, 3.8)
    pen.rect((40, 30, 24), x - 0.8, y - 0.4, 1.6, 2.6)


# ====================================================================== HD campaign map
class HDMap(ModernMap):
    def __init__(self, game, player, diff, intro=True):
        super().__init__(game, player, diff, intro)
        self.cam = HDCamera(W, MAP_H, 4.5)
        self.low = opaque_surface((W * K, MAP_H * K))
        self.art = game.hdmap
        self.base = None
        self.base_key = None

    def anchor(self, prov):
        p = PROVS[prov]
        return p[1] - 12, p[2] + 5

    def draw_world(self, hi):
        art = self.art
        key = (tuple(self.owners), self.winter())
        if self.dirty or key != self.base_key or self.base is None:
            self.base = art.compose(self.owners, self.winter())
            self.base_key = key
            self.dirty = False
        hi.blit(self.base, (0, 0))
        t = self.t
        for x, y, ph in art.sea_pts:
            if math.sin(t * 1.6 + ph) > 0.82:
                pygame.draw.line(hi, (200, 226, 255), (x, y), (x + 3, y))
        hd = self.game.hd
        for sd in (0, 1):
            cap = self.capital[sd]
            p = PROVS[cap]
            wave_flag(hi, hd.flag_cap[self.owners[cap]], p[1] * K + 2, (p[2] - 7.6) * K - 30, t + sd, 2.5)
        tgt = self.target_prov()
        if self.sel:
            pulse = int(55 + 40 * math.sin(t * 5))
            for pv in self.reachable(self.sel):
                s = art.white[pv]
                s.set_alpha(pulse + (95 if pv == tgt else 0))
                hi.blit(s, art.bbox[pv].topleft)
            ys = art.yellow[self.sel.prov]
            ys.set_alpha(int(175 + 80 * math.sin(t * 6)))
            hi.blit(ys, art.bbox[self.sel.prov].topleft)
        elif self.hover_prov >= 0:
            hi.blit(art.light[self.hover_prov], art.bbox[self.hover_prov].topleft)
        for a in sorted(self.armies, key=lambda a: self.anchor(a.prov)[1]):
            if self.anim and self.anim["army"] is a:
                continue
            ax, ay = self.anchor(a.prov)
            self.draw_army_low(hi, a, ax, ay)
        if self.anim:
            an = self.anim
            k = clamp(an["t"] / an["dur"], 0, 1)
            k = k * k * (3 - 2 * k)
            self.draw_army_low(hi, an["army"], lerp(an["a"][0], an["b"][0], k),
                               lerp(an["a"][1], an["b"][1], k) - math.sin(k * math.pi) * 6, True)
        if self.winter():
            for sn in self.snow:
                pygame.draw.circle(hi, (246, 248, 255), (int(sn[0] % W * K), int(sn[1] % MAP_H * K)), 2)

    def draw_army_low(self, hi, a, ax, ay, moving=False):
        hd = self.game.hd
        x, y = ax * K, ay * K
        dim = a.moved and a.owner == self.player and self.phase == "player" and not moving
        hi.blit(hd.shadow["inf"], (x - 10, y - 4))
        if a is self.sel:
            pygame.draw.ellipse(hi, (255, 226, 90), (x - 16, y - 6, 32, 12), 2)
        spr, (axx, ayy) = hd.icon[(a.owner, "dim")] if dim else hd.icon[a.owner]
        hi.blit(spr, (x - axx, y - ayy))
        px = x + 11
        pygame.draw.line(hi, (40, 28, 18), (px, y + 1), (px, y - 32), 2)
        pygame.draw.circle(hi, GOLD, (px, y - 33), 2)
        hi.blit(hd.flag_army[a.owner], (px + 1, y - 32))

    def draw_labels(self, screen):
        g = self.game
        zr = self.cam.zoom / self.cam.fit()
        a = 225 if zr < 1.5 else 255
        for i, p in enumerate(PROVS):
            x, y = self.cam.w2s(p[1] + 1, p[2] + (3.4 if p[5] else 2.4))
            if self.cam.view.collidepoint(x, y):
                g.text(screen, p[0], (x, y), 11 if zr < 1.5 else 13, (255, 250, 236), True, "midtop", alpha=a)


class HDCamera(Camera):
    def render(self, dst, hi):
        z = self.zoom
        x0 = self.cx - self.view.w / 2 / z
        y0 = self.cy - self.view.h / 2 / z
        sx0 = max(0, int(math.floor(x0 * K)))
        sy0 = max(0, int(math.floor(y0 * K)))
        sx1 = min(self.ww * K, int(math.ceil((x0 + self.view.w / z) * K)) + 1)
        sy1 = min(self.wh * K, int(math.ceil((y0 + self.view.h / z) * K)) + 1)
        if sx1 <= sx0 or sy1 <= sy0:
            return
        sub = hi.subsurface((sx0, sy0, sx1 - sx0, sy1 - sy0))
        r = z / K
        size = (max(1, round((sx1 - sx0) * r)), max(1, round((sy1 - sy0) * r)))
        img = pygame.transform.smoothscale(sub, size) if r < 2.6 else pygame.transform.scale(sub, size)
        px, py = self.w2s(sx0 / K, sy0 / K)
        dst.set_clip(self.view)
        dst.blit(img, (round(px), round(py)))
        dst.set_clip(None)


# ====================================================================== HD battle
def build_battle_ground(terrain, winter):
    rnd = random.Random()
    w, h = W * K, H * K
    base = {"plain": (118, 172, 76), "forest": (92, 148, 66), "hills": (150, 164, 92), "swamp": (104, 146, 96)}[terrain]
    if winter:
        base = (232, 238, 246)
    g = opaque_surface((w, h))
    g.fill(base)
    g.blit(noise_tex((w, h), (40, 25), 200, 255, rnd.randrange(999)), (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    g.blit(noise_tex((w, h), (120, 75), 228, 255, rnd.randrange(999)), (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    g.blit(grain_tex((w, h), 236, rnd.randrange(999)), (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    dark, light = shade(base, -34), shade(base, 26)
    for _ in range(1100):
        x, y = rnd.randrange(w), rnd.randrange(42, h)
        c = dark if rnd.random() < 0.6 else light
        if winter:
            c = (190, 198, 212) if rnd.random() < 0.7 else (150, 160, 150)
        pygame.draw.line(g, c, (x, y), (x - 2, y - rnd.randint(3, 6)))
        pygame.draw.line(g, c, (x + 1, y), (x + 2, y - rnd.randint(4, 7)))
    # road
    ry, ph = rnd.uniform(55, 150), rnd.uniform(0, 6)
    pts = [(x * K, (ry + 10 * math.sin(x * 0.02 + ph)) * K) for x in range(-6, W + 8, 3)]
    road, edge = ((172, 138, 96), (128, 98, 66)) if not winter else ((196, 190, 186), (150, 146, 144))
    for p in pts:
        pygame.draw.circle(g, edge, p, 15)
    for p in pts:
        pygame.draw.circle(g, road, p, 12)
    for off in (-5, 5):
        pygame.draw.lines(g, shade(road, -22), False, [(x, y + off) for x, y in pts], 2)
    for _ in range(160):
        x = rnd.uniform(0, w)
        y = (ry + 10 * math.sin(x / K * 0.02 + ph)) * K + rnd.uniform(-11, 11)
        pygame.draw.circle(g, shade(road, rnd.choice((-30, 26))), (x, y), rnd.choice((1, 1, 2)))
    if terrain == "swamp":
        for _ in range(8):
            x, y = rnd.randint(240, 720), rnd.randint(90, 570)
            rw, rh = rnd.randint(40, 90), rnd.randint(16, 30)
            pygame.draw.ellipse(g, (70, 104, 70), (x - 4, y - 3, rw + 8, rh + 6))
            pygame.draw.ellipse(g, (54, 96, 132) if not winter else (190, 214, 232), (x, y, rw, rh))
            pygame.draw.ellipse(g, (90, 138, 176) if not winter else (226, 238, 248), (x + rw // 5, y + 3, rw // 2, rh // 3))
            for _ in range(7):
                rx = x + rnd.randint(0, rw)
                pygame.draw.line(g, (58, 100, 46), (rx, y + rh), (rx + rnd.randint(-2, 2), y + rh - rnd.randint(6, 12)), 2)
    if terrain == "hills":
        for _ in range(14):
            x, y = rnd.randint(200, 760), rnd.randint(70, 580)
            s = rnd.uniform(0.7, 1.4)
            pts_r = [(x - 10 * s, y + 4 * s), (x - 7 * s, y - 5 * s), (x + 2 * s, y - 8 * s), (x + 10 * s, y - 2 * s), (x + 9 * s, y + 5 * s)]
            pygame.draw.polygon(g, (70, 66, 62), [(px, py + 2) for px, py in pts_r])
            pygame.draw.polygon(g, (132, 128, 122), pts_r)
            pygame.draw.polygon(g, (182, 178, 170), [(x - 7 * s, y - 5 * s), (x + 2 * s, y - 8 * s), (x + 1 * s, y - 2 * s), (x - 5 * s, y)])
    if terrain == "forest" and not winter:
        for _ in range(420):
            x, y = rnd.randrange(w), rnd.randrange(40, h)
            pygame.draw.circle(g, rnd.choice([(98, 80, 40), (70, 110, 46), (120, 96, 50)]), (x, y), 1)
    if not winter:
        for _ in range(240):
            x, y = rnd.randrange(w), rnd.randrange(40, h)
            pygame.draw.circle(g, rnd.choice([(244, 226, 90), (250, 250, 250), (214, 90, 110), (170, 140, 230)]), (x, y), 1.6)
    else:
        for _ in range(30):
            x, y = rnd.randrange(w), rnd.randrange(40, h)
            pygame.draw.ellipse(g, (204, 214, 232), (x, y + 3, rnd.randint(20, 50), 8))
            pygame.draw.ellipse(g, (250, 252, 255), (x, y, rnd.randint(20, 46), 8))
    fx, fy = rnd.randint(330, 570), rnd.randint(90, 480)
    for i in range(7):
        pygame.draw.rect(g, (64, 44, 26), (fx + i * 18, fy - 2, 5, 20))
        pygame.draw.rect(g, (132, 92, 54), (fx + i * 18, fy - 2, 4, 19))
    for oy in (4, 11):
        pygame.draw.line(g, (60, 40, 22), (fx, fy + oy + 1), (fx + 112, fy + oy + 1), 3)
        pygame.draw.line(g, (150, 108, 64), (fx, fy + oy), (fx + 112, fy + oy), 3)
    return g


TRACK_STEP = {"inf": 3.0, "cav": 4.6, "art": 1.0}      # a new track is left on the ground every this many world units
TRACK_FLAT = 0.6                                       # perspective distortion of the ground (vertical squash)
MAX_SMOKE = 600
SMOKE_SIZE = 0.8                                       # size of the smoke puffs
SMOKE_FLAT = 0.6                                       # height / width (1 = circle)
_puff_cache = {}


def smoke_puff(radius, alpha, dark):
    """Soft-edged smoke puff from the cache (radius and opacity are quantised so that few images are needed)."""
    r = max(2, int(radius / 2 + 0.5) * 2)
    a = int(clamp(alpha, 0, 255)) // 12 * 12
    if a <= 0:
        return None
    key = (r, a, dark)
    img = _puff_cache.get(key)
    if img is None:
        base = _puff_cache.get(dark)
        if base is None:
            col = (128, 119, 107) if dark else (204, 204, 202)
            base = pygame.Surface((96, 96), pygame.SRCALPHA)
            base.fill(col + (0,))
            for i in range(48, 0, -1):
                k = min(1.0, (1 - i / 48) / 0.45)      # solid centre, only the outer 45% fades
                pygame.draw.circle(base, col + (int(255 * k * k * (3 - 2 * k)),), (48, 48), i)
            _puff_cache[dark] = base
        img = pygame.transform.smoothscale(base, (r * 2, max(2, round(r * 2 * SMOKE_FLAT))))
        img.fill((255, 255, 255, a), special_flags=pygame.BLEND_RGBA_MULT)
        _puff_cache[key] = img
    return img


class HDBattleRender(_CoreBattle):
    """Layer inserted between the original battle and the modern UI: HD ground, figures, effects."""

    def make_ground(self):
        super().make_ground()
        self.ground_hd = build_battle_ground(self.terrain, self.winter)
        self.ground = pygame.transform.smoothscale(self.ground_hd, (W, H))
        self.track_col = (112, 128, 162, 170) if self.winter else \
            {"plain": (62, 48, 24, 125), "forest": (48, 36, 20, 130), "hills": (78, 60, 34, 130), "swamp": (42, 34, 22, 160)}[self.terrain]
        self.track_img = {}

    # --- tracks on the ground
    def track_stamp(self, kind, ang):
        """A boot print or hoofprint rotated to the direction of travel (16 directions, cached)."""
        d = int(round(ang / (math.pi / 8))) % 16
        img = self.track_img.get((kind, d))
        if img is None:
            big = pygame.Surface((64, 64), pygame.SRCALPHA)
            big.fill(self.track_col[:3] + (0,))
            c = self.track_col
            if kind == "boot":          # sole + heel
                pygame.draw.ellipse(big, c, (29, 25, 21, 14))
                pygame.draw.ellipse(big, c, (14, 26, 12, 12))
            else:                       # horseshoe: arc open at the back
                pygame.draw.circle(big, c, (32, 32), 15)
                pygame.draw.circle(big, c[:3] + (c[3] // 3,), (30, 32), 8)
                pygame.draw.rect(big, c[:3] + (c[3] // 3,), (14, 28, 16, 8))
            big = pygame.transform.rotate(big, -d * 22.5)
            f = 1 / 5.5
            img = pygame.transform.smoothscale(big, (max(1, int(big.get_width() * f)), max(1, int(big.get_height() * f * TRACK_FLAT))))
            self.track_img[(kind, d)] = img
        return img

    def put_track(self, kind, x, y, ang, along, side):
        """x, y: HD pixels; along / side: offset in the direction of travel and perpendicular to it."""
        ca, sa = math.cos(ang), math.sin(ang)
        img = self.track_stamp(kind, ang)
        px = x + ca * along - sa * side
        py = y + (sa * along + ca * side) * TRACK_FLAT
        self.ground_hd.blit(img, (round(px - img.get_width() / 2), round(py - img.get_height() / 2)))

    def put_ruts(self, x0, y0, x1, y1, ang):
        """The cannon's two wheel ruts between its previous and current position."""
        ox, oy = -math.sin(ang) * 8, math.cos(ang) * 8 * TRACK_FLAT
        r = pygame.Rect(int(min(x0, x1)) - 12, int(min(y0, y1)) - 10, int(abs(x1 - x0)) + 25, int(abs(y1 - y0)) + 21)
        tmp = pygame.Surface(r.size, pygame.SRCALPHA)
        for sg in (-1, 1):
            pygame.draw.line(tmp, self.track_col, (x0 + ox * sg - r.x, y0 + oy * sg - r.y),
                             (x1 + ox * sg - r.x, y1 + oy * sg - r.y), 2)
        self.ground_hd.blit(tmp, r.topleft)

    def leave_tracks(self):
        for u in self.units:
            if not u.alive:
                continue
            last = getattr(u, "track", None)
            if last is None:
                u.track, u.track_n = (u.x, u.y), 0
                continue
            if not u.moving:
                continue
            dx, dy = u.x - last[0], u.y - last[1]
            if dx * dx + dy * dy < TRACK_STEP[u.kind] ** 2:
                continue
            ang = math.atan2(dy, dx)
            x, y = u.x * K, u.y * K
            u.track = (u.x, u.y)
            u.track_n += 1
            sg = 1 if u.track_n % 2 else -1
            if u.kind == "inf":
                self.put_track("boot", x, y, ang, 0, 3 * sg)
            elif u.kind == "cav":
                self.put_track("hoof", x, y, ang, 4, 3.5 * sg)
                self.put_track("hoof", x, y, ang, -4, -3.5 * sg)
            else:
                self.put_ruts(last[0] * K, last[1] * K, x, y, ang)
                if u.track_n % 3 == 0:      # the crew walk between the wheels
                    self.put_track("boot", x, y, ang, 0, 2.5 if u.track_n % 2 else -2.5)

    # --- gunpowder smoke: [x, y, radius, life, total life, vx, vy, extra growth, dark]
    def add_smoke(self, x, y, r, life, vx, vy, grow, dark=False):
        self.smokes.append([x, y, r, life, life, vx, vy, grow, dark])

    def smoke(self, x, y, n=3, big=False):
        for _ in range(n):
            self.add_smoke(x + random.uniform(-2, 2), y + random.uniform(-2, 2), random.uniform(2, 3.2) * (1.8 if big else 1),
                           random.uniform(1.2, 2.4) * (1.5 if big else 1), random.uniform(-5, 5), random.uniform(-9, -3),
                           1.5 if big else 0.3)

    def fire(self, u, tgt, d):
        ready = u.reload <= 0
        super().fire(u, tgt, d)
        if ready:
            mx, my = u.x + 7 * u.face, u.y - 7
            for i in range(5):              # cloud bursting out of the barrel, then slowing down
                self.add_smoke(mx + i * 1.2 * u.face, my + random.uniform(-1, 1), random.uniform(1.6, 2.6),
                               random.uniform(1.8, 3.2), u.face * random.uniform(6, 30), random.uniform(-6, 1), 0.6)

    def fire_art(self, u, tgt, d):
        ready = u.reload <= 0
        super().fire_art(u, tgt, d)
        if ready:
            mx, my = u.x + 10 * u.face, u.y - 5
            for i in range(14):
                self.add_smoke(mx + i * 0.9 * u.face, my + random.uniform(-2, 2), random.uniform(2.5, 4.5),
                               random.uniform(2.4, 4.4), u.face * random.uniform(8, 62), random.uniform(-9, 4), 1.4)

    def update(self, dt):
        super().update(dt)
        self.leave_tracks()
        drag = math.exp(-2.6 * dt)
        for s in self.smokes:
            s[2] += s[7] * dt
            s[5] = 3.0 + (s[5] - 3.0) * drag        # the momentum fades, the light wind remains
            s[6] = -3.5 + (s[6] + 3.5) * drag
        if len(self.smokes) > MAX_SMOKE:
            del self.smokes[:len(self.smokes) - MAX_SMOKE]

    def damage(self, u, n):
        was = u.alive
        super().damage(u, n)
        if was and not u.alive:
            c, (ax, ay) = self.game.hd.corpse[(self.fac[u.side], u.kind, u.face)]
            self.ground_hd.blit(c, (int(u.x * K - ax), int(u.y * K - ay)))

    def explode(self, x, y, side):
        super().explode(x, y, side)
        for _ in range(8):                  # kicked-up earth and dust
            self.add_smoke(x + random.uniform(-3, 3), y - random.uniform(0, 4), random.uniform(2.5, 4.5), random.uniform(1.4, 2.8),
                           random.uniform(-22, 22), random.uniform(-30, -6), 1.2, True)
        g = self.ground_hd
        pygame.draw.ellipse(g, (92, 72, 50), (x * K - 17, y * K - 7, 34, 14))
        pygame.draw.ellipse(g, (58, 44, 32), (x * K - 11, y * K - 4, 22, 8))
        for _ in range(12):
            a = random.uniform(0, 6.28)
            r = random.uniform(14, 24)
            pygame.draw.circle(g, (96, 74, 50), (x * K + math.cos(a) * r, y * K + math.sin(a) * r * 0.45), 2)

    def hd_sprite(self, u):
        hd = self.game.hd
        f = self.fac[u.side]
        if u.kind == "inf":
            frame = (1, 0, 2, 0)[int(u.walk) % 4] if u.moving else 0
            return hd.sold[(f, frame, 1 if u.fire_t > 0 else 0, u.face)]
        if u.kind == "cav":
            charge = 1 if (u.state in ("attack", "advance") or u.fire_t > 0) else 0
            return hd.cav[(f, int(u.walk) % 2 if u.moving else 0, charge, u.face)]
        return hd.art[(f, 1 if u.fire_t > 0 else 0, u.face)]

    def draw(self, surf):
        hd = self.game.hd
        ox = int(random.uniform(-2, 2) * K) if self.shake > 0 else 0
        oy = int(random.uniform(-2, 2) * K) if self.shake > 0 else 0
        surf.blit(self.ground_hd, (ox, oy))
        objs = [(ty, 0, (tx, ty, v)) for tx, ty, v in self.trees] + [(u.y, 1, u) for u in self.units if u.alive]
        objs.sort(key=lambda o: o[0])
        for _, kind, o in objs:
            if kind == 0:
                tx, ty, v = o
                spr, (ax, ay) = hd.tree_for(v, self.terrain, self.winter)
                surf.blit(spr, (tx * K - ax + ox, ty * K - ay + oy))
                continue
            u = o
            x, y = u.x * K + ox, u.y * K + oy
            sh = hd.shadow[u.kind]
            surf.blit(sh, (x - sh.get_width() / 2 + (2 if u.kind != "inf" else 0), y - sh.get_height() / 2))
            if u.sel:
                rw = {"inf": 12, "cav": 20, "art": 22}[u.kind]
                pygame.draw.ellipse(surf, (255, 226, 90), (x - rw, y - 6, rw * 2, 12), 2)
            spr, (ax, ay) = self.hd_sprite(u)
            surf.blit(spr, (x - ax, y - ay))
            if u.hurt > 0:
                pygame.draw.circle(surf, (255, 90, 70), (x, y - spr.get_height() + 2), 3)
            if u.fire_t > 0.15 and u.kind != "cav":
                fx = x + (16 if u.kind == "inf" else 18) * u.face
                fy = y - (21 if u.kind == "inf" else 13)
                pygame.draw.circle(surf, (255, 214, 110), (fx, fy), 5 if u.kind == "inf" else 8)
                pygame.draw.circle(surf, (255, 252, 224), (fx, fy), 2 if u.kind == "inf" else 4)
        for s in self.shells:
            k = s[4] / s[5]
            x = lerp(s[0], s[2], k) * K
            yb = lerp(s[1], s[3], k) * K
            hgt = math.sin(k * math.pi) * (20 + abs(s[2] - s[0]) * 0.22) * K
            pygame.draw.ellipse(surf, (40, 50, 30), (x - 4 + ox, yb - 2 + oy, 8, 4))
            pygame.draw.circle(surf, (24, 24, 28), (x + ox, yb - hgt + oy), 4)
            pygame.draw.circle(surf, (120, 120, 130), (x - 1 + ox, yb - hgt - 1 + oy), 1)
        for tr in self.tracers:
            pygame.draw.line(surf, (255, 236, 160), (tr[0] * K + ox, tr[1] * K + oy), (tr[2] * K + ox, tr[3] * K + oy), 2)
        for s in self.smokes:
            img = smoke_puff(s[2] * K * SMOKE_SIZE, 175 * (s[3] / s[4]), s[8])
            if img:
                surf.blit(img, (s[0] * K - img.get_width() / 2 + ox, s[1] * K - img.get_height() / 2 + oy))
        for p in self.parts:
            if p[7] == "mark":
                k = p[4] / p[5]
                pygame.draw.circle(surf, p[6], (p[0] * K, p[1] * K), (2 + 5 * (1 - k)) * K, 2)
            else:
                pygame.draw.rect(surf, p[6], (p[0] * K + ox, p[1] * K + oy, 3, 3))
        for s in self.snow:
            pygame.draw.circle(surf, (250, 250, 255), (s[0] % W * K, s[1] * K), 2)


class HDBattle(ModernBattle, HDBattleRender):
    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        self.low = opaque_surface((W * K, H * K))
        self.cam = HDCamera(W, H, 4.0)


# ====================================================================== game
class HDGame(ModernGame):
    def __init__(self):
        super().__init__()
        pygame.display.set_caption(TITLE)
        self.hd = HDSprites()
        self.hdmap = None
        self._lowflags = {id(f): i for i, f in enumerate(self.sprites.flags_big)}
        self.get_world()                   # the map is also the title screen background
        if getattr(self.audio, "ready_evt", None):
            self.audio.ready_evt.set()         # music and the remaining sounds can now be generated
        self.scene = HDTitle(self)

    def loading(self, msg, frac=None):
        self.screen.fill((14, 16, 24))
        sw, sh = self.screen.get_size()
        self.text(self.screen, msg, (sw // 2, sh // 2 - int(16 * self.s)), 22, ACCENT, True, "center")
        if frac is not None:
            bar(self.screen, (sw // 2 - int(160 * self.s), sh // 2 + int(14 * self.s), int(320 * self.s), int(8 * self.s)), frac, ACCENT)
        pygame.display.flip()
        pygame.event.pump()

    def get_world(self):
        if self.world is None:
            self.loading("Drawing the map…", 0.0)
            self.world = World()
        if self.hdmap is None:
            self.hdmap = HDMapArt(self.world, lambda f: self.loading("Preparing the HD map… (one-time, a few seconds)", f))
            self.world.prov_at = self.hdmap.prov_at
        return self.world

    def scaled(self, surf, k):
        fi = self._lowflags.get(id(surf))
        if fi is not None:
            return flag_art(fi, round(surf.get_width() * k), round(surf.get_height() * k), False)
        return super().scaled(surf, k)

    def unit_icon(self, fac, kind, k):
        spr = (self.hd.sold[(fac, 0, 0, 1)], self.hd.cav[(fac, 0, 0, 1)], self.hd.art[(fac, 0, 1)])[kind][0]
        f = HDSprites.LOW_H[kind] * k * 1.12 / spr.get_height()
        key = ("hd", fac, kind, round(f, 3))
        img = self._scaled.get(key)
        if img is None:
            img = pygame.transform.smoothscale(spr, (max(1, int(spr.get_width() * f)), max(1, int(spr.get_height() * f))))
            self._scaled[key] = img
        return img


# ====================================================================== HD title screen (painted map, gold and dark blue style)
SERIF = "georgia,cambria,palatinolinotype,bookantiqua,constantia,timesnewroman,dejavuserif"
NAVY_T, NAVY_B = (32, 46, 70), (15, 23, 37)
GOLD_EDGE, GOLD_LITE = (178, 136, 64), (238, 204, 128)
PARCH = (240, 230, 206)
_title_cache = {}


def serif(g, size, bold=True, italic=False):
    px = max(9, int(size * g.s))
    key = ("serif", px, bold, italic)
    f = g._fonts.get(key)
    if f is None:
        f = pygame.font.SysFont(SERIF, px, bold=bold, italic=italic)
        g._fonts[key] = f
    return f


def serif_text(g, surf, s, pos, size=16, col=PARCH, bold=True, anchor="topleft", italic=False, shadow=True, spacing=0):
    f = serif(g, size, bold, italic)
    if spacing:
        parts = [f.render(ch, True, col) for ch in s]
        w = sum(p.get_width() for p in parts) + int(spacing * g.s) * (len(parts) - 1)
        img = pygame.Surface((max(1, w), f.get_height()), pygame.SRCALPHA)
        x = 0
        for p in parts:
            img.blit(p, (x, 0))
            x += p.get_width() + int(spacing * g.s)
    else:
        img = f.render(s, True, col)
    r = img.get_rect(**{anchor: (int(pos[0]), int(pos[1]))})
    if shadow:
        sh = img.copy()
        sh.fill((0, 0, 0, 150), special_flags=pygame.BLEND_RGBA_MULT)
        o = max(1, int(1.5 * g.s))
        surf.blit(sh, (r.x + o, r.y + o))
    surf.blit(img, r)
    return r


def vgrad(size, top, bottom, radius=0, alpha=255):
    """Vertical gradient with rounded corners (cached)."""
    key = ("vg", size, top, bottom, radius, alpha)
    s = _title_cache.get(key)
    if s is None:
        w, h = size
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(h):
            s.fill(lerpc(top, bottom, y / max(1, h - 1)) + (alpha,), (0, y, w, 1))
        if radius:
            m = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.rect(m, (255, 255, 255, 255), m.get_rect(), border_radius=radius)
            s.blit(m, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        _title_cache[key] = s
    return s


def gold_panel(g, surf, rect, alpha=236, ornaments=True):
    """Dark blue panel with a double gold frame and corner ornaments."""
    r = pygame.Rect(rect)
    s = g.s
    key = ("gp", r.size, alpha, ornaments, round(s, 3))
    img = _title_cache.get(key)
    if img is None:
        rad = int(7 * s)
        pad = int(14 * s)
        img = pygame.Surface((r.w + pad * 2, r.h + pad * 2), pygame.SRCALPHA)
        pygame.draw.rect(img, (0, 0, 0, 60), (pad - 2, pad + int(6 * s), r.w + 4, r.h + 4), border_radius=rad + 4)
        pygame.draw.rect(img, (0, 0, 0, 90), (pad, pad + int(4 * s), r.w, r.h), border_radius=rad + 2)
        img.blit(vgrad(r.size, NAVY_T, NAVY_B, rad, alpha), (pad, pad))
        inner = pygame.Rect(pad, pad, r.w, r.h)
        pygame.draw.rect(img, (70, 50, 20, 255), inner, max(1, int(3 * s)), border_radius=rad)
        pygame.draw.rect(img, GOLD_EDGE + (255,), inner.inflate(-2, -2), max(1, int(2 * s)), border_radius=rad)
        ins = int(6 * s)
        pygame.draw.rect(img, GOLD_LITE + (90,), inner.inflate(-ins * 2, -ins * 2), 1, border_radius=max(0, rad - 3))
        if ornaments:
            d = int(4 * s)
            for cx, cy in ((inner.x + ins, inner.y + ins), (inner.right - ins - 1, inner.y + ins),
                           (inner.x + ins, inner.bottom - ins - 1), (inner.right - ins - 1, inner.bottom - ins - 1)):
                pygame.draw.polygon(img, (60, 40, 14), [(cx, cy - d - 1), (cx + d + 1, cy), (cx, cy + d + 1), (cx - d - 1, cy)])
                pygame.draw.polygon(img, GOLD_LITE, [(cx, cy - d), (cx + d, cy), (cx, cy + d), (cx - d, cy)])
        _title_cache[key] = img
    surf.blit(img, (r.x - int(14 * s), r.y - int(14 * s)))
    return r


def ornament_rule(g, surf, cx, y, half, col=GOLD_LITE):
    """— ◆ — ornamental rule, centred."""
    s = g.s
    d = max(3, int(4 * s))
    for sign in (-1, 1):
        x0 = cx + sign * int(10 * s)
        x1 = cx + sign * half
        pygame.draw.line(surf, (40, 26, 10), (x0, y + 1), (x1, y + 1), max(1, int(2 * s)))
        pygame.draw.line(surf, col, (x0, y), (x1, y), max(1, int(1.5 * s)))
        pygame.draw.circle(surf, col, (x1, y), max(2, int(2 * s)))
    pygame.draw.polygon(surf, (40, 26, 10), [(cx + 1, y - d + 1), (cx + d + 1, y + 1), (cx + 1, y + d + 1), (cx - d + 1, y + 1)])
    pygame.draw.polygon(surf, col, [(cx, y - d), (cx + d, y), (cx, y + d), (cx - d, y)])


def fancy_title(g, text, size):
    """Small-caps, serif, gold title with a dark outline (cached)."""
    key = ("ft", text, size, round(g.s, 3))
    if key in _title_cache:
        return _title_cache[key]
    fb = serif(g, size, True)
    fs = serif(g, size * 0.8, True)
    track = int(size * g.s * 0.03)
    pieces, x = [], 0
    for wi, word in enumerate(text.split(" ")):
        if wi:
            x += fb.size(" ")[0]
        for ci, ch in enumerate(word):
            f = fb if (ci == 0 or not ch.isalpha()) else fs
            img = f.render(ch, True, WHITE)
            pieces.append((img, x, fb.get_ascent() - f.get_ascent()))
            x += img.get_width() + track
    w, h = x - track, fb.get_height()
    white = pygame.Surface((w, h), pygame.SRCALPHA)
    for img, px, py in pieces:
        white.blit(img, (px, py))
    grad = pygame.Surface((w, h), pygame.SRCALPHA)
    stops = [(0.0, (255, 246, 206)), (0.45, (244, 206, 120)), (0.62, (206, 150, 60)), (1.0, (238, 190, 96))]
    for y in range(h):
        k = y / max(1, h - 1)
        for (k0, c0), (k1, c1) in zip(stops, stops[1:]):
            if k0 <= k <= k1:
                grad.fill(lerpc(c0, c1, (k - k0) / (k1 - k0)) + (255,), (0, y, w, 1))
                break
    grad.blit(white, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    m = pygame.mask.from_surface(white, 60)
    sil = m.to_surface(setcolor=(36, 20, 8, 255), unsetcolor=(0, 0, 0, 0))
    shadow = m.to_surface(setcolor=(0, 0, 0, 120), unsetcolor=(0, 0, 0, 0))
    o = max(2, int(3 * g.s))
    out = pygame.Surface((w + o * 4, h + o * 4), pygame.SRCALPHA)
    out.blit(shadow, (o * 2 + o, o * 2 + o + o // 2))
    for dx in range(-o, o + 1):
        for dy in range(-o, o + 1):
            if dx * dx + dy * dy <= o * o:
                out.blit(sil, (o * 2 + dx, o * 2 + dy))
    out.blit(grad, (o * 2, o * 2))
    hl = m.to_surface(setcolor=(255, 255, 240, 70), unsetcolor=(0, 0, 0, 0))
    hl.blit(white, (0, max(1, int(2 * g.s))), special_flags=pygame.BLEND_RGBA_SUB)
    out.blit(hl, (o * 2, o * 2))
    _title_cache[key] = out
    return out


def fancy_button(g, surf, b, mouse, focus=False, size=17):
    """Classic-style button: gold (primary) or dark blue, with a key tab at the bottom."""
    en = b.is_enabled()
    r = b.rect
    s = g.s
    hov = en and (r.collidepoint(mouse) or focus)
    b.h += ((1.0 if hov else 0.0) - b.h) * 0.3
    if b.style == "primary":
        top, bot, edge, fg = (252, 222, 140), (206, 150, 58), (104, 68, 22), (46, 28, 8)
    elif b.style == "ghost":
        top, bot, edge, fg = (34, 46, 66), (22, 31, 47), (96, 112, 138), (212, 204, 184)
    else:
        top, bot, edge, fg = (48, 68, 100), (28, 41, 64), (136, 156, 188), (242, 234, 214)
    k = b.h
    top, bot = shade(top, int(18 * k)), shade(bot, int(18 * k))
    if not en:
        top, bot, edge, fg = (40, 44, 52), (30, 33, 40), (70, 74, 84), (120, 122, 130)
    rad = int(5 * s)
    pygame.draw.rect(surf, (8, 10, 16), r.move(0, max(2, int(3 * s))), border_radius=rad)
    surf.blit(vgrad(r.size, top, bot, rad), r.topleft)
    pygame.draw.line(surf, shade(top, 30), (r.x + rad, r.y + 2), (r.right - rad, r.y + 2))
    ec = lerpc(edge, GOLD_LITE, k) if b.style != "primary" else lerpc(edge, (150, 96, 28), k)
    pygame.draw.rect(surf, ec, r, max(1, int(1.5 * s)), border_radius=rad)
    if b.style == "primary" and k > 0.05:
        glow = pygame.Surface((r.w + 16, r.h + 16), pygame.SRCALPHA)
        pygame.draw.rect(glow, (255, 214, 120, int(60 * k)), glow.get_rect(), max(2, int(3 * s)), border_radius=rad + 6)
        surf.blit(glow, (r.x - 8, r.y - 8))
    f = serif(g, size, True)
    img = f.render(b.label, True, fg)
    ir = img.get_rect(center=r.center)
    if b.style == "primary":
        hi = f.render(b.label, True, (255, 244, 210))
        hi.set_alpha(110)
        surf.blit(hi, ir.move(0, 1))
    else:
        sh = f.render(b.label, True, (0, 0, 0))
        sh.set_alpha(150)
        surf.blit(sh, ir.move(1, 2))
    surf.blit(img, ir)
    if b.keylabel and g.settings["hints"]:
        kf = g.font(11, True)
        tw = kf.size(b.keylabel)[0] + int(14 * s)
        th = kf.get_height() + int(2 * s)
        tr = pygame.Rect(0, 0, tw, th)
        tr.midtop = (r.centerx, r.bottom - int(2 * s))
        pygame.draw.rect(surf, (14, 20, 32), tr, border_radius=int(4 * s))
        pygame.draw.rect(surf, GOLD_EDGE, tr, 1, border_radius=int(4 * s))
        g.text(surf, b.keylabel, tr.center, 11, PARCH, True, "center", shadow=False)


def wave_flag_smooth(surf, flag, x, y, t, amp=2.0, alpha=255):
    """Gently waving flag: the wave adapts to the width, light and shadow change continuously."""
    w, h = flag.get_size()
    col = pygame.Surface((1, h), pygame.SRCALPHA)
    for cx in range(w):
        k = cx / max(1, w - 1)
        ph = t * 3.6 - k * 5.2
        off = math.sin(ph) * amp * (0.15 + 0.85 * k)
        yy = y + round(off)
        piece = flag.subsurface((cx, 0, 1, h))
        if alpha < 255:
            piece = piece.copy()
            piece.set_alpha(alpha)
        surf.blit(piece, (x + cx, yy))
        c = math.cos(ph) * (0.3 + 0.7 * k)
        if c > 0:
            col.fill((0, 0, 0, int(70 * c * alpha / 255)))
        else:
            col.fill((255, 255, 255, int(-40 * c * alpha / 255)))
        surf.blit(col, (x + cx, yy))


class HDTitle(ModernTitle):
    """Title screen: slowly drifting, painterly campaign map, marching troops, gold and dark blue interface."""

    GROUPS = [
        dict(f=0, kind="inf", a=(30, 84), b=(86, 90), n=6, v=2.6, ph=0.0),
        dict(f=1, kind="inf", a=(266, 100), b=(200, 94), n=6, v=2.4, ph=7.0),
        dict(f=0, kind="cav", a=(132, 40), b=(200, 52), n=2, v=5.5, ph=3.0),
        dict(f=1, kind="cav", a=(140, 132), b=(66, 124), n=2, v=5.0, ph=11.0),
        dict(f=1, kind="art", pos=(182, 124), face=-1, ph=0.0),
        dict(f=0, kind="art", pos=(118, 78), face=1, ph=3.4),
    ]

    def __init__(self, game):
        super().__init__(game)
        world = game.get_world()
        self.base = game.hdmap.compose([p[3] for p in PROVS], False)
        self.bg_key = None
        self.bg = None
        self.vignette = None
        self.spr_cache = {}
        self.header = pygame.Rect(0, 0, 0, 0)
        self.flag_big = {}
        self.capitals = [next(i for i, p in enumerate(PROVS) if p[5] and p[3] == sd) for sd in (0, 1)]
        self.owners0 = [p[3] for p in PROVS]

    def update(self, dt):
        self.t += dt

    # --- background
    def prepare_bg(self, sw, sh):
        if self.bg_key == (sw, sh):
            return
        bw, bh = self.base.get_size()
        f = max(sw * 1.16 / bw, sh * 1.16 / bh)
        self.bg = pygame.transform.smoothscale(self.base, (int(bw * f) + 1, int(bh * f) + 1))
        self.bg_f = f
        small = pygame.Surface((48, 30), pygame.SRCALPHA)
        for y in range(30):
            for x in range(48):
                dx, dy = (x - 23.5) / 24, (y - 14.5) / 15
                d = math.sqrt(dx * dx * 0.9 + dy * dy)
                a = clamp((d - 0.55) * 230, 0, 170)
                a = max(a, clamp((0.42 - y / 30) * 260, 0, 120))
                small.set_at((x, y), (8, 10, 18, int(a)))
        self.vignette = pygame.transform.smoothscale(small, (sw, sh))
        self.spr_cache.clear()
        self.flag_big.clear()
        self.bg_key = (sw, sh)

    def cam_offset(self, sw, sh):
        mx, my = self.bg.get_width() - sw, self.bg.get_height() - sh
        t = self.t
        return (int(mx * (0.5 + 0.48 * math.sin(t * 0.045))), int(my * (0.5 + 0.46 * math.sin(t * 0.031 + 1.2))))

    def spr(self, sp, k):
        surf, (ax, ay) = sp
        key = (id(surf), round(k, 3))
        out = self.spr_cache.get(key)
        if out is None:
            img = pygame.transform.smoothscale(surf, (max(1, int(surf.get_width() * k)), max(1, int(surf.get_height() * k))))
            out = (img, (ax * k, ay * k))
            self.spr_cache[key] = out
        return out

    def draw_bg(self, screen):
        sw, sh = screen.get_size()
        self.prepare_bg(sw, sh)
        ox, oy = self.cam_offset(sw, sh)
        screen.blit(self.bg, (-ox, -oy))
        m = K * self.bg_f                                  # pixels / world unit

        def w2s(x, y):
            return x * m - ox, y * m - oy

        hd = self.game.hd
        t = self.t
        # capital flags
        for sd in (0, 1):
            p = PROVS[self.capitals[sd]]
            fl = flag_art(self.owners0[self.capitals[sd]], 27 * self.bg_f, 18 * self.bg_f)
            x, y = w2s(p[1] + 0.7, p[2] - 7.6 - 10 / K)
            lw = max(2, int(self.bg_f * 1.3))
            draw_pole(screen, x - lw // 2 - 1, y, y + fl.get_height() * 2.1, lw)
            wave_flag_smooth(screen, fl, int(x), int(y), t + sd, 2.5 * self.bg_f)
        # troops
        us = sh * 0.062 / hd.sold[(0, 0, 0, 1)][0].get_height()
        draws = []
        for gi, gr in enumerate(self.GROUPS):
            fi = gr["f"]
            if gr["kind"] == "art":
                x, y = gr["pos"]
                face = gr["face"]
                cyc = (t + gr["ph"]) % 6.8
                rc = 1 if cyc < 0.35 else 0
                draws.append((y, "art", fi, x, y, face, rc, 255, cyc))
                for j, (dx, dy) in enumerate(((-7, -2.5), (-9, 2.5))):
                    draws.append((y + dy, "crew", fi, x + dx * face, y + dy, face, j, 255, 0))
                continue
            (ax, ay), (bx, by) = gr["a"], gr["b"]
            L = math.hypot(bx - ax, by - ay)
            p = ((t + gr["ph"]) * gr["v"] / L) % 1.0
            alpha = int(255 * clamp(min(p, 1 - p) * 7, 0, 1))
            hx, hy = lerp(ax, bx, p), lerp(ay, by, p)
            ux, uy = (bx - ax) / L, (by - ay) / L
            face = 1 if bx > ax else -1
            if gr["kind"] == "inf":
                for i in range(gr["n"]):
                    col, row = i // 2, i % 2
                    x = hx - ux * col * 5.5 + (row - 0.5) * 1.2
                    y = hy - uy * col * 5.5 + (row - 0.5) * 4.5
                    draws.append((y, "inf", fi, x, y, face, int(t * 7 + i * 1.7), alpha, i == 1))
            else:
                for i in range(gr["n"]):
                    x = hx - ux * i * 11 - 1.5 * i
                    y = hy - uy * i * 11 + 4 * i
                    draws.append((y, "cav", fi, x, y, face, int(t * 9 + i), alpha, i == 0))
        for y0, kind, fi, x, y, face, fr, alpha, extra in sorted(draws, key=lambda d: d[0]):
            sx, sy = w2s(x, y)
            if kind == "inf":
                sp = hd.sold[(fi, (1, 0, 2, 0)[fr % 4], 0, face)]
                shd = hd.shadow["inf"]
            elif kind == "crew":
                sp = hd.sold[(fi, 0, 0, face)]
                shd = hd.shadow["inf"]
            elif kind == "cav":
                sp = hd.cav[(fi, fr % 2, 0, face)]
                shd = hd.shadow["cav"]
            else:
                sp = hd.art[(fi, fr, face)]
                shd = hd.shadow["art"]
            img, (ax, ay) = self.spr(sp, us)
            sh_img = self.spr((shd, (0, 0)), us)[0]
            if alpha < 255:
                img.set_alpha(alpha)
                sh_img.set_alpha(alpha)
            screen.blit(sh_img, (sx - sh_img.get_width() / 2, sy - sh_img.get_height() / 2))
            screen.blit(img, (sx - ax, sy - ay))
            if extra is True and kind in ("inf", "cav") and alpha > 0:
                # standard-bearer
                ph = img.get_height() * (1.25 if kind == "inf" else 1.05)
                px = sx + (img.get_width() * 0.18) * -face
                lw = max(2, int(us * 1.6))
                pad = lw * 5
                pole = pygame.Surface((pad * 2, int(ph) + pad * 2), pygame.SRCALPHA)
                draw_pole(pole, pad, pad, pad + int(ph - img.get_height() * 0.35), lw)
                if alpha < 255:
                    pole.fill((255, 255, 255, alpha), special_flags=pygame.BLEND_RGBA_MULT)
                screen.blit(pole, (px - pad, sy - ph - pad))
                fl = flag_art(fi, 15 * us * 1.35, 10 * us * 1.35, False)
                wave_flag_smooth(screen, fl, int(px) + 1, int(sy - ph + 1), t * 1.2 + fi, 1.5 * us, alpha)
            if kind == "art" and extra < 1.6:
                k = extra / 1.6
                mx = sx + face * img.get_width() * 0.52
                my = sy - img.get_height() * 0.62
                puff = pygame.Surface((int(120 * us), int(80 * us)), pygame.SRCALPHA)
                for j in range(5):
                    rr = int((6 + 14 * k + j * 3) * us)
                    cx = int(puff.get_width() / 2 + face * (j * 6 + 18 * k) * us)
                    cy = int(puff.get_height() / 2 - (j * 2 + 10 * k) * us)
                    pygame.draw.circle(puff, (236, 232, 224, int(150 * (1 - k))), (cx, cy), rr)
                if extra < 0.12:
                    pygame.draw.circle(puff, (255, 220, 130, 220), (puff.get_width() // 2, puff.get_height() // 2), int(7 * us))
                screen.blit(puff, (mx - puff.get_width() / 2, my - puff.get_height() / 2))
            img.set_alpha(255)
            sh_img.set_alpha(255)
        screen.blit(self.vignette, (0, 0))

    # --- header
    def draw_header(self, screen):
        g = self.game
        s = g.s
        sw, sh = screen.get_size()
        logo = fancy_title(g, "North & South", 78)
        w = max(logo.get_width() + int(110 * s), int(560 * s))
        h = logo.get_height() + int(74 * s)
        r = pygame.Rect(0, 0, w, h)
        r.midtop = (sw // 2, int(sh * 0.045))
        gold_panel(g, screen, r, 225)
        screen.blit(logo, logo.get_rect(midtop=(r.centerx, r.y + int(10 * s))))
        y = r.y + int(10 * s) + logo.get_height() - int(4 * s)
        rr = serif_text(g, screen, "BORDER WAR", (r.centerx, y), 19, GOLD_LITE, True, "midtop", spacing=7)
        ornament_rule(g, screen, r.centerx - rr.w // 2 - int(60 * s), rr.centery, int(46 * s))
        ornament_rule(g, screen, r.centerx + rr.w // 2 + int(60 * s), rr.centery, int(46 * s))
        serif_text(g, screen, "A chronicle of a fictional frontier · 1861", (r.centerx, rr.bottom + int(8 * s)), 14,
                   (214, 206, 186), False, "midtop", italic=True)
        # flags on both sides of the header
        fw, fh = int(96 * s), int(64 * s)
        for sd in (0, 1):
            fl = flag_art(sd, fw, fh, True)
            px = r.x - int(40 * s) - fw if sd == 0 else r.right + int(40 * s)
            py = r.y + int(14 * s)
            lw = max(3, int(4 * s))
            draw_pole(screen, px - lw // 2 - 1, py - int(4 * s), r.bottom + int(4 * s), lw)
            wave_flag_smooth(screen, fl, px, py, self.t + sd * 1.3, 3.5 * s)
        self.header = r

    def draw(self, screen):
        g = self.game
        s = g.s
        sw, sh = screen.get_size()
        mouse = pygame.mouse.get_pos()
        self.draw_bg(screen)
        self.draw_header(screen)
        if self.mode == "main":
            bw, bh = int(300 * s), int(48 * s)
            gap = int(12 * s)
            r = pygame.Rect(0, 0, bw + int(56 * s), int(62 * s) + len(self.main_btns) * (bh + gap) + int(14 * s))
            top = self.header.bottom + int(28 * s)
            r.midtop = (sw // 2, max(top, min(int(sh * 0.5), sh - r.h - int(70 * s))))
            gold_panel(g, screen, r, 232)
            serif_text(g, screen, "Headquarters", (r.centerx, r.y + int(20 * s)), 18, GOLD_LITE, True, "midtop")
            ornament_rule(g, screen, r.centerx, r.y + int(52 * s), int(110 * s))
            for i, b in enumerate(self.main_btns):
                b.rect = pygame.Rect(r.x + int(28 * s), r.y + int(66 * s) + i * (bh + gap), bw, bh)
                fancy_button(g, screen, b, mouse, focus=i == self.focus, size=18)
        else:
            self.draw_setup(screen, mouse)
        txt = "F11: fullscreen  ·  M: music  ·  F1: help"
        f = g.font(12)
        hr = pygame.Rect(0, 0, f.size(txt)[0] + int(32 * s), int(32 * s))
        hr.bottomright = (sw - int(16 * s), sh - int(14 * s))
        gold_panel(g, screen, hr, 225, ornaments=False)
        g.text(screen, txt, hr.center, 12, (226, 220, 204), False, "center", shadow=False)
        if self.modal:
            self.modal.draw(g, screen, mouse)

    def draw_setup(self, screen, mouse):
        g = self.game
        s = g.s
        sw, sh = screen.get_size()
        hd = g.hd
        r = pygame.Rect(0, 0, int(740 * s), int(420 * s))
        r.midtop = (sw // 2, self.header.bottom + int(24 * s))
        if r.bottom > sh - int(60 * s):
            r.bottom = sh - int(60 * s)
        gold_panel(g, screen, r, 238)
        serif_text(g, screen, "Choose your side", (r.centerx, r.y + int(18 * s)), 20, GOLD_LITE, True, "midtop")
        ornament_rule(g, screen, r.centerx, r.y + int(52 * s), int(130 * s))
        desc = [["Lord of the northern woods and hills.", "Capital: Frosthold", "Strong railway junctions."],
                ["People of the southern plains and swamps.", "Capital: Dusthold", "Rich harbours and mines."]]
        cw = (r.w - int(68 * s)) // 2
        for i in range(2):
            c = pygame.Rect(r.x + int(28 * s) + i * (cw + int(12 * s)), r.y + int(68 * s), cw, int(176 * s))
            self.fcards[i] = c
            on = self.side == i
            hov = c.collidepoint(mouse)
            screen.blit(vgrad(c.size, (26, 38, 58) if on else (20, 29, 45), (12, 18, 30), int(6 * s), 235), c.topleft)
            pygame.draw.rect(screen, FUI[i], (c.x + int(6 * s), c.y + 1, c.w - int(12 * s), max(2, int(3 * s))))
            bc = GOLD_LITE if on else ((150, 160, 180) if hov else (70, 80, 100))
            pygame.draw.rect(screen, bc, c, max(1, int((2.5 if on else 1) * s)), border_radius=int(6 * s))
            fk = ("setupflag", i)
            fl = flag_art(i, int(60 * s), int(40 * s), True)
            draw_pole(screen, c.x + int(18 * s), c.y + int(18 * s), c.y + int(70 * s), max(2, int(3 * s)))
            wave_flag_smooth(screen, fl, c.x + int(20 * s), c.y + int(18 * s), self.t + i, 2.0 * s if on else 0.6 * s)
            tx = c.x + int(92 * s)
            serif_text(g, screen, FACTIONS[i]["name"], (tx, c.y + int(20 * s)), 20, FUI[i] if i == 0 else (222, 222, 230), True)
            g.text(screen, "key: A" if i == 0 else "key: D", (tx, c.y + int(50 * s)), 11, MUTED)
            for j, ln in enumerate(desc[i]):
                g.text(screen, ln, (c.x + int(18 * s), c.y + int(90 * s) + j * int(22 * s)), 13, PARCH if j == 0 else (170, 176, 192))
            us = int(96 * s) / hd.sold[(i, 0, 0, 1)][0].get_height()
            img, (ax, ay) = self.spr(hd.sold[(i, 0, 0, -1)], us)
            screen.blit(img, (c.right - int(16 * s) - img.get_width(), c.bottom - int(10 * s) - img.get_height()))
        y = r.y + int(270 * s)
        serif_text(g, screen, "Difficulty", (r.x + int(30 * s), y), 17, GOLD_LITE, True)
        names = ("Easy", "Normal", "Hard")
        info = ("The enemy receives 20% less gold.", "A balanced campaign.", "The enemy receives 35% more gold.")
        segw = int(124 * s)
        sx = r.x + int(150 * s)
        for i in range(3):
            sr = pygame.Rect(sx + i * segw, y - int(4 * s), segw - int(6 * s), int(32 * s))
            self.dsegs[i] = sr
            on = self.diff == i
            hov = sr.collidepoint(mouse)
            screen.blit(vgrad(sr.size, (252, 222, 140) if on else ((52, 72, 104) if hov else (40, 56, 84)),
                              (206, 150, 58) if on else (26, 38, 60), int(5 * s)), sr.topleft)
            pygame.draw.rect(screen, (104, 68, 22) if on else (120, 138, 168), sr, 1, border_radius=int(5 * s))
            serif_text(g, screen, names[i], sr.center, 15, (46, 28, 8) if on else PARCH, True, "center", shadow=not on)
        g.text(screen, info[self.diff] + "   (1–3 / Tab)", (r.x + int(30 * s), y + int(42 * s)), 12, (176, 182, 198))
        bh = int(44 * s)
        self.start_btn.rect = pygame.Rect(0, 0, serif(g, 17).size(self.start_btn.label)[0] + int(56 * s), bh)
        self.start_btn.rect.bottomright = (r.right - int(30 * s), r.bottom - int(30 * s))
        self.back_btn.rect = pygame.Rect(0, 0, serif(g, 16).size(self.back_btn.label)[0] + int(56 * s), bh)
        self.back_btn.rect.bottomright = (self.start_btn.rect.x - int(14 * s), r.bottom - int(30 * s))
        fancy_button(g, screen, self.back_btn, mouse, size=16)
        fancy_button(g, screen, self.start_btn, mouse, size=17)


class HDEnd(ModernEnd):
    """Victory / defeat: the final state of the campaign map in the background, slightly darkened."""

    def __init__(self, game, won, mapscene):
        super().__init__(game, won, mapscene)
        ms = mapscene
        self.snap = opaque_surface((W * K, MAP_H * K))
        try:
            ms.sel, ms.anim, ms.hover_prov = None, None, -1
            ms.draw_world(self.snap)
        except Exception:
            self.snap.fill((30, 34, 44))
        self.bg_key = None
        self.bg = None

    def prepare_bg(self, sw, sh):
        if self.bg_key == (sw, sh):
            return
        bw, bh = self.snap.get_size()
        f = max(sw / bw, sh / bh)
        img = pygame.transform.smoothscale(self.snap, (int(bw * f) + 1, int(bh * f) + 1))
        self.bg = opaque_surface((sw, sh))
        self.bg.blit(img, ((sw - img.get_width()) // 2, (sh - img.get_height()) // 2))
        dim = pygame.Surface((sw, sh), pygame.SRCALPHA)
        dim.fill((10, 12, 20, 105) if not self.won else (10, 12, 20, 80))
        self.bg.blit(dim, (0, 0))
        small = pygame.Surface((48, 30), pygame.SRCALPHA)
        for y in range(30):
            for x in range(48):
                dx, dy = (x - 23.5) / 24, (y - 14.5) / 15
                d = math.sqrt(dx * dx * 0.9 + dy * dy)
                small.set_at((x, y), (8, 10, 18, int(clamp((d - 0.5) * 220, 0, 150))))
        self.bg.blit(pygame.transform.smoothscale(small, (sw, sh)), (0, 0))
        self.bg_key = (sw, sh)

    def draw(self, screen):
        g = self.game
        s = g.s
        sw, sh = screen.get_size()
        self.prepare_bg(sw, sh)
        screen.blit(self.bg, (0, 0))
        ms = self.ms
        title = fancy_title(g, "VICTORY!" if self.won else "DEFEAT", 72)
        if not self.won:
            title = title.copy()
            title.fill((205, 210, 228, 255), special_flags=pygame.BLEND_RGBA_MULT)
        ty = int(sh * 0.12)
        screen.blit(title, title.get_rect(midtop=(sw // 2, ty)))
        y = ty + title.get_height()
        line = (f"The fort of {PROVS[ms.capital[ms.ai]][0]} has fallen. The war is over!" if self.won
                else f"{PROVS[ms.capital[ms.player]][0]} has fallen. The campaign is lost.")
        ornament_rule(g, screen, sw // 2, y + int(6 * s), int(170 * s))
        serif_text(g, screen, line, (sw // 2, y + int(22 * s)), 19, PARCH, False, "midtop", italic=True)
        r = pygame.Rect(0, 0, int(540 * s), int(250 * s))
        r.center = (sw // 2, int(sh * 0.58))
        gold_panel(g, screen, r, 232)
        fl = flag_art(ms.player if self.won else ms.ai, int(84 * s), int(56 * s), True)
        px, py = r.x + int(36 * s), r.y + int(40 * s)
        lw = max(2, int(3 * s))
        draw_pole(screen, px - lw // 2 - 1, py, py + int(150 * s), lw)
        wave_flag_smooth(screen, fl, px, py, self.t, 3 * s)
        serif_text(g, screen, "Campaign summary", (r.x + int(150 * s), r.y + int(22 * s)), 17, GOLD_LITE, True)
        stats = [("Campaign length", f"{ms.rounds} month{'s' if ms.rounds != 1 else ''}"), ("Battles won", str(ms.stats["won"])),
                 ("Battles lost", str(ms.stats["lost"])), ("Provinces captured", str(ms.stats["captured"])),
                 ("Your provinces at the end", f"{sum(1 for o in ms.owners if o == ms.player)} / {len(PROVS)}")]
        for i, (k, v) in enumerate(stats):
            yy = r.y + int(62 * s) + i * int(34 * s)
            g.text(screen, k, (r.x + int(150 * s), yy), 14, (196, 200, 214))
            g.text(screen, v, (r.right - int(32 * s), yy), 15, PARCH, True, "topright")
            if i < len(stats) - 1:
                pygame.draw.line(screen, (70, 80, 104), (r.x + int(150 * s), yy + int(25 * s)), (r.right - int(32 * s), yy + int(25 * s)))
        if self.t > 1.5:
            self.btn.rect = pygame.Rect(0, 0, serif(g, 17).size(self.btn.label)[0] + int(70 * s), int(46 * s))
            self.btn.rect.midtop = (sw // 2, r.bottom + int(26 * s))
            fancy_button(g, screen, self.btn, pygame.mouse.get_pos(), size=17)


# ====================================================================== period sound (1860s): music and sound effects
from operator import add as _op_add, mul as _op_mul


def _mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


class _Synth:
    """Fast synthesizer without numpy: wavetable repetition + C-speed list operations."""

    def __init__(self, rate):
        self.r = rate
        self.cycles, self.envs, self.notes = {}, {}, {}
        rnd = random.Random(77)
        y, br = 0.0, []
        for _ in range(int(rate * 2.5)):
            x = rnd.uniform(-1, 1)
            y += (x - y) * 0.35
            br.append(x - y)                       # high-passed "air" noise
        self.breath = br

    def cycle(self, f, harm, vol):
        key = (round(f, 3), tuple(harm), vol)
        c = self.cycles.get(key)
        if c is None:
            P = self.r / f
            m = max(1, math.ceil(260 / P))
            L = max(2, round(m * P))
            hs = [(k, a) for k, a in enumerate(harm, 1) if k * f < self.r * 0.42]
            norm = sum(a for _, a in hs) or 1.0
            w = 2 * math.pi * m / L
            c = [vol / norm * sum(a * math.sin(w * k * i) for k, a in hs) for i in range(L)]
            self.cycles[key] = c
        return c

    def env(self, kind, n):
        key = (kind, n)
        e = self.envs.get(key)
        if e is not None:
            return e
        r = self.r
        if kind == "fife":
            a, rel = int(0.014 * r), int(0.035 * r)
            def fn(i):
                return min(1.0, i / a) * (1.0 - 0.18 * min(1.0, i / (0.2 * r)))
        elif kind == "brass":
            a, rel = int(0.03 * r), int(0.05 * r)
            def fn(i):
                if i < a:
                    return (i / a) * 1.18
                return 0.86 + 0.32 * math.exp(-(i - a) / (0.05 * r))
        elif kind == "tuba":
            a, rel = int(0.025 * r), int(0.04 * r)
            def fn(i):
                return min(1.0, i / a) * (0.55 + 0.45 * math.exp(-i / (0.18 * r)))
        else:                                       # horn chord ("pah")
            a, rel = int(0.012 * r), int(0.03 * r)
            def fn(i):
                return min(1.0, i / a) * (0.35 + 0.65 * math.exp(-i / (0.08 * r)))
        rel = min(rel, n // 2)
        e = [fn(i) * (1.0 if i < n - rel else (n - i) / rel) for i in range(n)]
        self.envs[key] = e
        return e

    INST = {
        "fife": ([1, 0.32, 0.14, 0.05], 0.34, "fife"),
        "cornet": ([1, 0.85, 0.62, 0.48, 0.33, 0.22, 0.14, 0.09, 0.05], 0.30, "brass"),
        "tuba": ([1, 0.75, 0.45, 0.26, 0.12], 0.36, "tuba"),
        "horn": ([1, 0.5, 0.3, 0.14], 0.11, "horn"),
    }

    def note(self, inst, midi, n):
        key = (inst, midi, n)
        out = self.notes.get(key)
        if out is None:
            harm, vol, ek = self.INST[inst]
            c = self.cycle(_mtof(midi), harm, vol)
            w = (c * (n // len(c) + 1))[:n]
            e = self.env(ek, n)
            out = list(map(_op_mul, w, e))
            if inst == "fife":
                b0 = random.randrange(0, len(self.breath) - n - 1)
                br = [v * 0.10 for v in self.breath[b0:b0 + n]]
                chiff = [1.0 + 2.5 * math.exp(-i / (0.012 * self.r)) for i in range(min(n, int(0.06 * self.r)))]
                br[:len(chiff)] = list(map(_op_mul, br[:len(chiff)], chiff))
                out = list(map(_op_add, out, map(_op_mul, br, e)))
            self.notes[key] = out
        return out


def _mix(buf, pos, data, gain=1.0):
    if pos < 0 or pos >= len(buf):
        return
    end = min(len(buf), pos + len(data))
    seg = data[:end - pos] if gain == 1.0 else [v * gain for v in data[:end - pos]]
    buf[pos:end] = list(map(_op_add, buf[pos:end], seg))


def _lp(x, a):
    y, out = 0.0, []
    ap = out.append
    for v in x:
        y += (v - y) * a
        ap(y)
    return out


def _hp(x, a):
    return list(map(lambda v, l: v - l, x, _lp(x, a)))


def _noise(n, seed):
    rnd = random.Random(seed)
    return [rnd.uniform(-1, 1) for _ in range(n)]


class HDAudio(ModernAudio):
    """Period sound: fife-and-drum and brass band march, muzzle-loading weapons, cannons, bugle calls."""

    # --- helpers
    def _to_sound(self, buf, peak=0.92):
        m = max(1e-6, max(map(abs, buf)))
        k = 32767 * peak / m
        if self.chans == 2:
            arr = array.array("h", [int(v * k) for v in buf for _ in (0, 1)])
        else:
            arr = array.array("h", [int(v * k) for v in buf])
        return pygame.mixer.Sound(buffer=arr.tobytes())

    def _echo(self, x, taps, lp=0.25):
        """Echo: [(delay s, strength)], reflections are duller."""
        r = self.rate
        out = x + [0.0] * int(max(d for d, _ in taps) * r + 1)
        soft = _lp(x, lp)
        for d, g in taps:
            _mix(out, int(d * r), soft, g)
        return out

    def _brass_call(self, notes, base_vol=0.8, bright=1.0, scoop=True, harm=9):
        """Natural horn / trumpet: tiny pitch slide at the onset, volume-dependent brightness."""
        r = self.rate
        out = []
        ph = 0.0
        for midi, dur in notes:
            if midi is None:
                out += [0.0] * int(dur * r)
                continue
            f = _mtof(midi)
            n = int(dur * r)
            a = int(0.035 * r)
            rel = min(int(0.06 * r), n // 3)
            for i in range(n):
                t = i / r
                e = min(1.0, i / a) * (0.82 + 0.3 * math.exp(-t * 14))
                if i > n - rel:
                    e *= (n - i) / rel
                ff = f * (1 - 0.035 * math.exp(-t * 45) if scoop else 1) * (1 + 0.003 * math.sin(t * 33))
                ph += ff / r
                p = 6.283185 * ph
                s, kmax = 0.0, min(harm, int(r * 0.42 / f))
                for k in range(1, kmax + 1):
                    s += math.sin(p * k) * (e ** (0.6 + 0.35 * k * bright)) / k ** 0.55
                out.append(s * base_vol * e * 0.35)
        return out

    def _snare(self, n_s=0.32, seed=1, tone=185, dec=17):
        r = self.rate
        n = int(n_s * r)
        nz = _hp(_noise(n, seed), 0.22)
        out = []
        for i in range(n):
            t = i / r
            body = (math.sin(6.283 * tone * t) * 0.8 + math.sin(6.283 * tone * 1.62 * t) * 0.35) * math.exp(-t * 38)
            out.append(body + nz[i] * 0.95 * math.exp(-t * dec) * min(1.0, t / 0.0015))
        return out

    def _bass_drum(self, seed=2):
        r = self.rate
        n = int(0.7 * r)
        nz = _lp(_noise(n, seed), 0.08)
        out = []
        for i in range(n):
            t = i / r
            f = 48 + 22 * math.exp(-t * 18)
            out.append(math.sin(6.283 * f * t) * math.exp(-t * 6.5) + nz[i] * 0.7 * math.exp(-t * 28))
        return out

    def _cymbal(self, seed=3):
        r = self.rate
        n = int(1.6 * r)
        nz = _hp(_hp(_noise(n, seed), 0.5), 0.5)
        parts = [(3170, 0.25), (4430, 0.2), (5920, 0.15), (2210, 0.15)]
        out = []
        for i in range(n):
            t = i / r
            m = sum(a * math.sin(6.283 * f * t) for f, a in parts)
            out.append((nz[i] * 0.8 + m * 0.4) * math.exp(-t * 2.8) * min(1.0, t / 0.002))
        return out

    # --- sound effects
    def _build(self):
        r = self.rate
        S = self._to_sound
        self.sounds = {}
        self.ready_evt = threading.Event()

        def musket(seed):
            rnd = random.Random(seed)
            n = int(1.25 * r)
            wn = _noise(n, seed)
            body = _lp(wn, 0.16 + rnd.uniform(-0.03, 0.03))
            rum = _lp(_lp(_noise(n, seed + 50), 0.05), 0.3)
            d0 = int(rnd.uniform(0.006, 0.014) * r)          # percussion cap snap → shot
            out = [0.0] * n
            for i in range(min(n, int(0.003 * r))):
                out[i] = wn[i] * 0.35
            thump = 62 + rnd.uniform(-8, 8)
            for i in range(d0, n):
                t = (i - d0) / r
                v = wn[i] * math.exp(-t * 110) * 1.0
                v += body[i] * 2.2 * math.exp(-t * 15)
                v += math.sin(6.283 * thump * t) * 0.55 * math.exp(-t * 20)
                v += rum[i] * 3.2 * math.exp(-t * 3.6) * min(1.0, t / 0.04)
                out[i] = v
            return S(self._echo(out, [(0.11 + rnd.uniform(0, 0.05), 0.22), (0.31 + rnd.uniform(0, 0.08), 0.12)], 0.12))

        def cannon(seed, shell=False):
            rnd = random.Random(seed)
            n = int(3.0 * r)
            wn = _noise(n, seed)
            body = _lp(wn, 0.06)
            mid = _lp(wn, 0.22)
            rum = _lp(_lp(_noise(n, seed + 9), 0.02), 0.2)
            out = []
            for i in range(n):
                t = i / r
                f = 30 + 34 * math.exp(-t * 9)
                v = wn[i] * 0.9 * math.exp(-t * (70 if not shell else 45))
                v += body[i] * 3.0 * math.exp(-t * 4.2)
                v += math.sin(6.283 * f * t) * 1.1 * math.exp(-t * 5.5)
                v += rum[i] * 7.0 * math.exp(-t * 1.25) * min(1.0, t / 0.08)
                if shell:
                    v += mid[i] * 1.6 * math.exp(-t * 9)
                out.append(v)
            if shell:                                           # falling earth and gravel
                for _ in range(26):
                    p0 = int(rnd.uniform(0.12, 1.0) * r)
                    amp = rnd.uniform(0.05, 0.22) * (1.2 - p0 / r)
                    for j in range(int(0.012 * r)):
                        if p0 + j < n:
                            out[p0 + j] += rnd.uniform(-1, 1) * amp * math.exp(-j / (0.003 * r))
            return S(self._echo(out, [(0.42, 0.28), (1.05, 0.16), (1.7, 0.08)], 0.06))

        def sabre(seed):
            rnd = random.Random(seed)
            n = int(0.55 * r)
            base = rnd.uniform(780, 1080)
            parts = [(1.0, 1.0, 9), (2.76, 0.6, 12), (5.40, 0.38, 16), (8.93, 0.22, 22), (13.3, 0.12, 30)]
            scr = _hp(_noise(n, seed), 0.45)
            out = []
            for i in range(n):
                t = i / r
                v = sum(a * math.sin(6.283 * base * k * t + k) * math.exp(-t * d) for k, a, d in parts if base * k < r * 0.45)
                v += scr[i] * 0.9 * math.exp(-t * 70)
                out.append(v * min(1.0, t / 0.0008))
            return S(out)

        def wood_click():
            n = int(0.05 * r)
            nz = _noise(n, 4)
            return S([(math.sin(6.283 * 1900 * (i / r)) * 0.7 + math.sin(6.283 * 640 * (i / r)) * 0.5 + nz[i] * 0.4)
                      * math.exp(-(i / r) * 140) for i in range(n)], 0.55)

        def coins():
            n = int(0.5 * r)
            out = [0.0] * n
            rnd = random.Random(12)
            for k, (t0, amp) in enumerate(((0.0, 1.0), (0.075, 0.7), (0.16, 0.5), (0.21, 0.3))):
                f0 = rnd.uniform(2600, 3400)
                s0 = int(t0 * r)
                for i in range(n - s0):
                    t = i / r
                    out[s0 + i] += amp * (math.sin(6.283 * f0 * t) + 0.6 * math.sin(6.283 * f0 * 2.41 * t) * math.exp(-t * 20)
                                          + 0.3 * math.sin(6.283 * f0 * 0.53 * t)) * math.exp(-t * 18)
            return S(out, 0.6)

        def whip():
            n = int(0.35 * r)
            nz = _noise(n, 21)
            hp = _hp(nz, 0.5)
            out = [0.0] * n
            for i in range(int(0.07 * r)):                       # swish
                t = i / r
                out[i] += _lp_val(nz, i) * 0.25 * (t / 0.07) ** 2
            s0 = int(0.07 * r)
            for i in range(s0, n):                               # clash
                t = (i - s0) / r
                out[i] += hp[i] * 1.0 * math.exp(-t * 160) + math.sin(6.283 * 140 * t + 3 * math.sin(6.283 * 9 * t)) * 0.12 * math.exp(-t * 12)
            return S(out)

        def _lp_val(x, i):
            return (x[i] + x[i - 1] + x[i - 2]) / 3 if i >= 2 else x[i]

        def crash():
            n = int(0.9 * r)
            nz = _noise(n, 31)
            body = _lp(nz, 0.1)
            out = []
            for i in range(n):
                t = i / r
                out.append(math.sin(6.283 * (85 - 30 * t) * t) * 1.0 * math.exp(-t * 14) + body[i] * 2.0 * math.exp(-t * 9))
            rnd = random.Random(5)
            for _ in range(30):                                  # splinters
                p0 = int(rnd.uniform(0.0, 0.5) * r)
                amp = rnd.uniform(0.1, 0.35)
                f = rnd.uniform(900, 2500)
                for j in range(int(0.02 * r)):
                    if p0 + j < n:
                        out[p0 + j] += math.sin(6.283 * f * j / r) * amp * math.exp(-j / (0.004 * r))
            return S(out)

        def drum_roll(sec, cresc=True, seed=40):
            n = int(sec * r)
            out = [0.0] * (n + int(0.4 * r))
            st = self._snare(0.12, seed, 200, 30)
            step = 1 / 26
            k = 0
            while k * step < sec:
                g = (0.25 + 0.6 * (k * step / sec)) if cresc else 0.5
                _mix(out, int(k * step * r), st, g * random.uniform(0.85, 1.0))
                k += 1
            return out

        self.sounds["shot"] = [musket(s) for s in (3, 8, 15)]
        self.sounds["clash"] = [sabre(s) for s in (2, 9, 23)]
        self.sounds["click"] = wood_click()
        self.sounds["coin"] = coins()
        self.sounds["jump"] = whip()
        self.sounds["thud"] = crash()

        def slow():                                       # on a background thread, before the music
            self.sounds["boom"] = [cannon(s) for s in (5, 11)]
            self.sounds["shell"] = [cannon(s, True) for s in (7, 19)]
            # bugle calls (natural horn: only notes of the harmonic series)
            bugle = self._brass_call([(67, .11), (72, .11), (76, .11), (79, .26), (79, .1), (76, .1), (79, .1), (84, .62)], 0.8, 1.1)
            self.sounds["bugle"] = S(self._echo(bugle, [(0.16, 0.25), (0.37, 0.12)]), 0.8)
            fan = self._brass_call([(72, .2), (72, .1), (72, .1), (76, .4), (72, .2), (76, .2), (79, .6), (76, .2), (79, .2), (84, 1.1)], 0.8, 1.0)
            roll = drum_roll(2.6)
            total = [0.0] * (len(fan) + int(0.8 * r))
            _mix(total, 0, fan)
            _mix(total, int(0.5 * r), roll, 0.35)
            _mix(total, int(3.35 * r), self._bass_drum(), 0.7)
            _mix(total, int(3.35 * r), self._cymbal(), 0.3)
            self.sounds["fanfare"] = S(self._echo(total, [(0.18, 0.2), (0.4, 0.1)]), 0.8)
            dirge = self._brass_call([(62, .7), (60, .7), (58, .7), (55, 1.9)], 0.7, 0.55, scoop=False, harm=6)
            dirge2 = self._brass_call([(55, .7), (53, .7), (50, .7), (43, 1.9)], 0.6, 0.5, scoop=False, harm=6)
            total = [0.0] * (len(dirge) + int(1.2 * r))
            _mix(total, 0, dirge)
            _mix(total, 0, dirge2, 0.8)
            muffled = _lp(self._snare(0.45, 55, 120, 9), 0.18)
            for k in range(4):
                _mix(total, int(k * 0.7 * r), muffled, 0.7)
            self.sounds["defeat"] = S(self._echo(total, [(0.22, 0.22), (0.5, 0.12)]), 0.75)

        self._slow_build = slow

    def play(self, name, vol=1.0):
        if not self.ok:
            return
        s = self.sounds.get(name)
        if s is None:
            return
        if isinstance(s, list):
            s = random.choice(s)
        ch = s.play()
        if ch:
            ch.set_volume(clamp(vol * self.settings["sfx"], 0.0, 1.0))

    # --- music: original march with period instrumentation
    MEL_A = [(79, .75), (81, .25), (83, .5), (79, .5), (86, 1), (83, .5), (79, .5),
             (81, .75), (83, .25), (84, .5), (81, .5), (83, .5), (81, .5), (79, .5), (78, .5),
             (79, .75), (81, .25), (83, .5), (86, .5), (88, .5), (86, .5), (84, .5), (83, .5),
             (81, .5), (86, .5), (84, .5), (81, .5), (79, 1.5), (74, .5),
             (79, .75), (81, .25), (83, .5), (79, .5), (86, 1), (83, .5), (86, .5),
             (88, .75), (90, .25), (91, .5), (88, .5), (86, .5), (83, .5), (79, 1),
             (84, .75), (83, .25), (81, .5), (84, .5), (83, .75), (81, .25), (79, .5), (83, .5),
             (81, .5), (78, .5), (81, .5), (86, .5), (79, 1.5), (None, .5)]
    CH_A = ["G", "G", "D", "G", "G", "C", "D", "G", "G", "G", "Em", "G", "C", "G", "D", "G"]
    MEL_B = [(76, 1), (79, .5), (76, .5), (74, .75), (72, .25), (74, 1),
             (76, .5), (77, .5), (79, .5), (81, .5), (79, 1.5), (76, .5),
             (77, .75), (76, .25), (74, .5), (77, .5), (76, .5), (74, .5), (72, 1),
             (71, .5), (72, .5), (74, .5), (71, .5), (72, 1.5), (67, .5),
             (76, 1), (79, .5), (84, .5), (83, .75), (81, .25), (79, 1),
             (81, .5), (79, .5), (77, .5), (81, .5), (79, 1), (76, .5), (72, .5),
             (74, .75), (76, .25), (77, .5), (74, .5), (76, .5), (79, .5), (84, .5), (76, .5),
             (74, .5), (71, .5), (67, .5), (71, .5), (72, 1.5), (None, .5)]
    CH_B = ["C", "G", "Am", "C", "G7", "C", "G", "C", "C", "G", "F", "C", "G7", "C", "G", "C"]
    CHORDS = {"G": (43, [55, 59, 62]), "D": (50, [57, 62, 66]), "C": (48, [55, 60, 64]), "Em": (40, [55, 59, 64]),
              "Am": (45, [57, 60, 64]), "F": (41, [57, 60, 65]), "G7": (43, [55, 59, 65])}

    def _build_music(self):
        self.ready_evt.wait(20)                  # let the map finish first (so they don't compete for the CPU)
        try:
            self._make_music()
        except Exception:
            self.music = None
        try:
            self._slow_build()
        except Exception:
            pass

    def _make_music(self):
        if True:
            r = self.rate
            syn = _Synth(r)
            beat = 60.0 / 116
            BAR = 2
            bars = 4 + 16 + 16 + 2 + 16
            n = int(bars * BAR * beat * r)
            buf = [0.0] * n

            def at(b):
                return int(b * beat * r)

            snare = self._snare(0.3, 61)
            ghost = [v * 0.42 for v in self._snare(0.18, 62, 200, 26)]
            stroke = self._snare(0.12, 63, 205, 32)
            bass = self._bass_drum(64)
            cym = self._cymbal(65)

            def melody(inst, mel, start_bar, transpose=0, gain=1.0):
                b = start_bar * BAR
                for midi, d in mel:
                    if midi is not None:
                        nn = int(d * beat * r * (0.92 if d >= 0.5 else 0.85))
                        _mix(buf, at(b), syn.note(inst, midi + transpose, nn), gain)
                    b += d

            def band(chords, start_bar):
                for i, ch in enumerate(chords):
                    root, tri = self.CHORDS[ch]
                    b = (start_bar + i) * BAR
                    fifth = root + 7 if root + 7 <= 51 else root - 5
                    tl = int(0.48 * beat * r)
                    _mix(buf, at(b), syn.note("tuba", root, tl))
                    _mix(buf, at(b + 1), syn.note("tuba", fifth, tl))
                    hl = int(0.24 * beat * r)
                    for off in (0.5, 1.5):
                        for m in tri:
                            _mix(buf, at(b + off), syn.note("horn", m, hl))

            def roll(b0, b1, g0, g1):
                step = 1 / 26
                k = 0
                t0, t1 = b0 * beat, b1 * beat
                while t0 + k * step < t1:
                    p = k * step / (t1 - t0)
                    _mix(buf, int((t0 + k * step) * r), stroke, (g0 + (g1 - g0) * p) * random.uniform(0.85, 1.0))
                    k += 1

            def drums(start_bar, count, cymbals=False, final_roll=True):
                for i in range(count):
                    b = (start_bar + i) * BAR
                    _mix(buf, at(b), bass, 0.5)
                    _mix(buf, at(b + 1), bass, 0.38)
                    if cymbals and i % 4 == 0:
                        _mix(buf, at(b), cym, 0.16)
                    _mix(buf, at(b) - int(0.028 * r), ghost, 0.5)          # flam
                    _mix(buf, at(b), snare, 0.36)
                    _mix(buf, at(b + 0.5), ghost, 0.8)
                    _mix(buf, at(b + 0.75), ghost, 0.8)
                    if i % 4 == 3 and final_roll:
                        roll(b + 1, b + 1.5, 0.1, 0.22)
                        _mix(buf, at(b + 1.5), snare, 0.36)
                    else:
                        _mix(buf, at(b + 1), snare, 0.3)
                        _mix(buf, at(b + 1.5), ghost, 0.8)
                        _mix(buf, at(b + 1.75), ghost, 0.8)

            # drum intro (4 bars)
            drums(0, 3)
            roll(3 * BAR, 3 * BAR + 1.5, 0.08, 0.26)
            _mix(buf, at(3 * BAR + 1.5), snare, 0.4)
            _mix(buf, at(3 * BAR), bass, 0.5)
            # A: fife and drum
            melody("fife", self.MEL_A, 4)
            drums(4, 16)
            # B: brass band (trio)
            melody("cornet", self.MEL_B, 20)
            band(self.CH_B, 20)
            drums(20, 16, cymbals=True)
            # transition: drum roll
            roll(36 * BAR, 37 * BAR + 1.5, 0.06, 0.3)
            _mix(buf, at(37 * BAR + 1.5), snare, 0.42)
            for k in range(4):
                _mix(buf, at(36 * BAR + k), bass, 0.45)
            # A': fife + cornet + band
            melody("fife", self.MEL_A, 38)
            melody("cornet", self.MEL_A, 38, -12, 0.85)
            band(self.CH_A, 38)
            drums(38, 16, cymbals=True)
            # hall reverb (wraps around so the music loops seamlessly)
            d1, d2 = int(0.075 * r), int(0.16 * r)
            soft = _lp(buf, 0.3)
            e1 = soft[-d1:] + soft[:-d1]
            e2 = soft[-d2:] + soft[:-d2]
            buf = list(map(lambda a, b, c: a + 0.2 * b + 0.11 * c, buf, e1, e2))
            self.music = self._to_sound(buf, 0.8)
            if self.want_music:
                self.play_music()


# ====================================================================== HD wagon chase
CK = 5                  # internal resolution multiplier of the chase (1600x1000 for a 16:10 window)
GALLOP_N = 12           # frames of the gallop cycle
HOOF = (34, 27, 22)


def _curve(pts, n=6):
    """Closed Catmull-Rom curve through the points."""
    out, m = [], len(pts)
    for i in range(m):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % m], pts[(i + 2) % m]
        for j in range(n):
            t = j / n
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
                             for a, b, c, d in zip(p0, p1, p2, p3)))
    return out


def _grad_poly(pen, pts, top, bottom):
    """Polygon filled with a vertical gradient."""
    q = [pen.p(x, y) for x, y in pts]
    x0, y0 = int(min(p[0] for p in q)) - 1, int(min(p[1] for p in q)) - 1
    w, h = int(max(p[0] for p in q)) - x0 + 2, int(max(p[1] for p in q)) - y0 + 2
    m = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.polygon(m, (255, 255, 255, 255), [(x - x0, y - y0) for x, y in q])
    g = pygame.Surface((w, h), pygame.SRCALPHA)
    for y in range(h):
        g.fill((*lerpc(top, bottom, y / max(1, h - 1)), 255), (0, y, w, 1))
    g.blit(m, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    pen.s.blit(g, (x0, y0))


def _limb(pen, c, a, b, ra, rb):
    """Tapering limb between two joints."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / d, dx / d
    pen.poly(c, [(a[0] + nx * ra, a[1] + ny * ra), (b[0] + nx * rb, b[1] + ny * rb),
                 (b[0] - nx * rb, b[1] - ny * rb), (a[0] - nx * ra, a[1] - ny * ra)])
    pen.circle(c, a, ra)
    pen.circle(c, b, rb)


def _step(p, ang, length):
    return (p[0] + math.sin(ang) * length, p[1] + math.cos(ang) * length)


def _horse_legs(ph, jump=False):
    """Joints of the four legs: [(joints, front, far)]. Angles are measured from straight down, positive = forward."""
    legs = []
    for front, far, off in ((False, True, 0.10), (True, True, 0.60), (False, False, 0.0), (True, False, 0.48)):
        a = 2 * math.pi * (ph + off)
        sw, lift = math.sin(a), max(0.0, math.cos(a))
        if front:
            p0 = (11.5, -20.0)
            if jump:
                a1, a2, a3 = (1.25, -0.75, -1.2) if far else (1.0, -1.0, -1.5)
            else:
                a1 = 0.12 + 0.72 * sw + 0.25 * lift
                a2 = a1 - 0.05 - 1.35 * lift
                a3 = a2 + 0.25 - 0.5 * lift
            lens = (8.6, 7.6, 3.0)
        else:
            p0 = (-11.0, -21.0)
            if jump:
                a1, a2, a3, = (-0.45, -1.25, -1.0) if far else (-0.25, -1.1, -0.8)
            else:
                a1 = 0.38 + 0.55 * sw + 0.35 * lift
                a2 = -0.50 + 0.62 * sw - 0.45 * lift
                a3 = 0.12 + 0.66 * sw - 0.75 * lift
            lens = (7.6, 7.8, 7.4)
        p1 = _step(p0, a1, lens[0])
        p2 = _step(p1, a2, lens[1])
        p3 = _step(p2, a3, lens[2])
        legs.append(((p0, p1, p2, p3), front, far, a3))
    low = max(leg[0][3][1] for leg in legs)
    return legs, (0.0 if jump else min(0.0, -0.9 - low))


def draw_horse_hd(pen, ph, coat=HORSEC, jump=False, harness=False, blaze=True):
    """Galloping horse facing right, ground at y = 0. Returns the vertical shift of the body."""
    legs, lift = _horse_legs(ph, jump)
    pen = Pen(pen.s, pen.q, pen.ox, pen.oy + lift * pen.q)
    dark, light = lerpc(coat, (30, 18, 14), 0.42), lerpc(coat, (255, 214, 150), 0.26)
    sock = lerpc(coat, (28, 20, 18), 0.62)
    wave = math.sin(2 * math.pi * ph)

    def leg(joints, front, far, a3):
        c = lerpc(coat, (26, 16, 14), 0.5) if far else coat
        low = lerpc(sock, (20, 14, 12), 0.35) if far else sock
        p0, p1, p2, p3 = joints
        if front:
            _limb(pen, c, p0, p1, 3.4, 1.75)
            _limb(pen, c, p1, p2, 1.6, 1.15)
            _limb(pen, low, ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2), p2, 1.2, 1.2)
            _limb(pen, low, p2, p3, 1.15, 0.95)
        else:
            _limb(pen, c, p0, p1, 4.9, 3.0)
            _limb(pen, c, p1, p2, 2.9, 1.45)
            _limb(pen, low, p2, p3, 1.4, 1.05)
        f = (math.sin(a3), math.cos(a3))
        h = (p3[0] + f[0] * 0.2, p3[1] + f[1] * 0.2)
        n = (f[1], -f[0])                             # toe direction
        pen.poly(HOOF, [(h[0] - n[0] * 1.2, h[1] - n[1] * 1.2), (h[0] + n[0] * 1.3, h[1] + n[1] * 1.3),
                        (h[0] + n[0] * 2.3 + f[0] * 1.6, h[1] + n[1] * 2.3 + f[1] * 1.6),
                        (h[0] - n[0] * 1.3 + f[0] * 1.6, h[1] - n[1] * 1.3 + f[1] * 1.6)])

    for l in legs:
        if l[2]:
            leg(*l)
    # tail, streaming behind
    tail = [(-15, -26), (-20, -28 + wave), (-26, -26 + wave * 2.2), (-32, -21.5 - wave * 2), (-27, -21.5 + wave), (-22, -21 + wave), (-16.5, -21.5)]
    pen.poly(MANE, _curve(tail))
    pen.path(lerpc(MANE, (150, 110, 76), 0.35), [(-16, -25), (-21, -26 + wave), (-27, -24 + wave * 1.6)], 0.5)
    # neck and head nod around the withers
    na = (0.10 * math.sin(2 * math.pi * ph + 0.9)) + (-0.08 if jump else 0.10)

    def nk(x, y, k=1.0):
        c, s = math.cos(na * k), math.sin(na * k)
        dx, dy = x - 10, y + 24
        return (10 + dx * c - dy * s, -24 + dx * s + dy * c)

    pen.poly(dark, [nk(18.0, -37.5), nk(18.6, -41.6), nk(20.4, -37.6)])       # far ear
    body = [(-17.0, -22.5), (-15.2, -26.2), (-10.5, -28.0), (-4, -26.6), (3, -26.4), (8, -28.0), nk(12.6, -32.6, 0.6), nk(16.4, -37.2),
            nk(19.6, -38.8), nk(22.6, -36.4), nk(26.0, -32.4), nk(28.8, -29.4), nk(28.6, -27.0), nk(26.2, -26.4), nk(23.4, -28.6),
            nk(20.6, -29.6), nk(19.0, -27.4), nk(17.6, -23.8, 0.5), (16.4, -19.6), (12.6, -15.6), (5, -14.2), (-3, -15.2), (-9, -17.2),
            (-14.5, -16.6)]
    _grad_poly(pen, _curve(body), light, dark)
    _grad_poly(pen, _curve([(-16.0, -22.5), (-13.5, -26.4), (-8, -26.6), (-5.2, -22), (-8, -17.8), (-14, -17.4)]), lerpc(light, coat, 0.35), coat)
    _grad_poly(pen, _curve([(8.2, -25.6), (12.5, -26.5), (15.6, -21), (13, -16.6), (8.6, -17.6)]), lerpc(light, coat, 0.45), coat)
    pen.path(dark, [(-5.0, -23.5), (-4.6, -20.5), (-6.4, -17.6)], 0.4)
    pen.path(dark, [nk(20.8, -30.2), nk(21.6, -33.0), nk(20.4, -35.0)], 0.4)  # jaw
    for l in legs:
        if not l[2]:
            leg(*l)
    # head details
    pen.poly(lerpc(coat, (60, 40, 34), 0.55), _curve([nk(25.8, -30.8), nk(28.4, -29.4), nk(28.4, -27.2), nk(26.2, -26.8)]))
    if blaze:
        pen.line((236, 226, 210), nk(22.6, -35.7), nk(26.4, -31.3), 0.8)
    pen.poly(coat, [nk(17.6, -37.2), nk(16.9, -41.4), nk(19.9, -38.2)])
    pen.circle((18, 13, 12), nk(21.9, -34.2), 0.75)
    pen.circle((240, 234, 224), nk(22.15, -34.5), 0.22)
    pen.circle((24, 16, 14), nk(27.7, -28.8), 0.42)
    pen.line((60, 38, 30), nk(28.0, -27.4), nk(26.3, -27.7), 0.3)
    # mane: strands blown backwards
    for i in range(9):
        k = i / 8
        x, y = nk(lerp(18.6, 8.6, k), lerp(-39.2, -28.4, k), lerp(1.0, 0.4, k))
        w = math.sin(2 * math.pi * ph + i * 0.8) * 0.9
        pen.poly(MANE, [(x + 1.0, y - 0.2), (x - 4.6, y - 0.6 + w), (x - 5.4, y + 1.8 + w), (x - 0.4, y + 3.8)])
        pen.line(lerpc(MANE, (150, 110, 76), 0.35), (x, y + 0.7), (x - 4.4, y + 0.5 + w), 0.3)
    strap = (58, 36, 24) if not harness else (40, 28, 22)
    pen.path(strap, [nk(18.2, -37.6), nk(20.6, -30.6), nk(25.2, -28.0)], 0.6)  # bridle
    pen.line(strap, nk(26.6, -32.0), nk(24.6, -27.6), 0.6)
    pen.circle(BRASS, nk(24.9, -28.4), 0.55)
    if harness:
        pen.path((92, 58, 34), _curve([(9.0, -28.2), (13.8, -24.4), (14.8, -18.8), (12.8, -18.6), (11.2, -23.6)]) , 0.9)   # collar
        pen.line(strap, (13.4, -20.4), (-17, -20.4), 0.95)                      # trace
        pen.path(strap, [(-1.5, -26.8), (-0.6, -20), (-1.2, -14.9)], 0.9)
        pen.path(strap, [(8, -27.6), (-1.5, -27), (-13.5, -27.2)], 0.7)
        pen.path(strap, [(-10.5, -27.8), (-11.8, -20.4)], 0.7)
        pen.circle(BRASS, (-0.9, -20.4), 0.8)
        pen.circle(BRASS, (-1.5, -27.0), 0.7)
    return lift, nk(24.9, -28.4)


def draw_chase_rider(pen, f, fi, ph, jump=False):
    coat = f["coat"]
    dark, light = shade(coat, -40), lerpc(coat, (255, 240, 214), 0.22)
    lift, bit = draw_horse_hd(pen, ph, (142, 86, 44), jump)
    pen = Pen(pen.s, pen.q, pen.ox, pen.oy + lift * pen.q)
    flap = math.sin(2 * math.pi * ph + 1.2)
    # saddle blanket
    _grad_poly(pen, [(-8.0, -27.2), (6.4, -27.4), (6.8, -19.2), (-8.6, -18.4)], coat, dark)
    pen.path(f["trim"], [(-7.4, -26.4), (-8.0, -19.0), (6.2, -19.8), (5.8, -26.8)], 0.8)
    pen.poly((92, 54, 30), _curve([(-6.4, -29.8), (-3, -28.0), (3, -28.0), (6.0, -30.4), (6.6, -27.4), (3.6, -24.4), (-3.4, -24.6), (-6.6, -27)]))
    _limb(pen, (74, 70, 62), (-8.6, -29.0), (-8.6, -29.0), 2.0, 2.0)            # bedroll
    pen.circle((116, 108, 92), (-8.6, -29.2), 1.1)
    body = Pen(pen.s, pen.q, pen.ox, pen.oy - 0.7 * abs(flap) * pen.q)
    # far arm with the reins
    pen.path((60, 38, 26), [(11.2, -32.6), (17, -30.5), bit], 0.45)
    _limb(body, dark, (3.4, -39.4), (7.6, -34.6), 1.7, 1.4)
    _limb(body, dark, (7.6, -34.6), (10.6, -33.0), 1.4, 1.1)
    body.circle((214, 206, 188), (11.2, -32.7), 1.25)
    # coat tail
    _grad_poly(body, _curve([(-3.2, -31.6), (2.6, -31), (2.0, -27.4), (-4.5, -26.4 - flap * 0.6), (-9.2, -27.8 - flap * 1.4), (-6.4, -30.4)]), coat, dark)
    # near leg
    pants, pd = f["pants"], shade(f["pants"], -36)
    _limb(pen, pants, (0.2, -28.6), (6.4, -23.8), 2.7, 2.0)
    _limb(pen, pd, (6.4, -23.8), (4.2, -18.6), 1.8, 1.5)
    pen.line(f["trim"], (0.8, -28.8), (6.2, -24.4), 0.6)
    _limb(pen, HD_BOOT, (5.6, -21.6), (3.4, -15.4), 1.9, 1.4)
    pen.poly(HD_BOOT, _curve([(2.0, -16.4), (4.6, -16.4), (8.0, -14.2), (7.4, -13.0), (2.2, -13.2)]))
    pen.line((96, 74, 58), (6.0, -21.0), (4.8, -16.8), 0.5)
    pen.path(IRONL, [(3.4, -14.8), (3.2, -12.5), (6.4, -12.4), (5.6, -14.9)], 0.5)
    pen.line((60, 38, 26), (3.6, -25), (4.6, -15), 0.5)
    # torso, leaning forward
    _grad_poly(body, _curve([(-2.6, -29.4), (-2.8, -34), (-0.8, -39.6), (2.2, -41.8), (5.6, -40.8), (6.9, -37), (5.4, -32), (3.4, -29)]), light, dark)
    body.path(dark, [(-1.4, -36.6), (-1.4, -33), (-0.6, -30.4)], 0.5)
    body.line(STRAP, (0.4, -40.4), (4.9, -31.8), 1.1)
    body.line(HD_BELT, (-2.6, -30.8), (4.3, -30.6), 1.6)
    body.rect(BRASS, 2.6, -31.4, 1.6, 1.5)
    for k in range(3):
        body.circle(BRASS, (6.0 - k * 0.25, -38.4 + k * 2.3), 0.42)
    body.line(IRON, (-3.0, -30), (-10.4, -23.4 - flap * 0.5), 1.1)             # scabbard
    body.line(IRONL, (-3.2, -30.4), (-10.2, -24.0 - flap * 0.5), 0.35)
    # head
    body.line(SKIN_D, (3.4, -41), (4.4, -43.4), 2.2)
    body.line(f["trim"], (2.0, -41.2), (5.2, -41.0), 0.9)
    draw_head(body, 5.0, -45.6, 3.5, fi, f)
    body.circle(HD_SKIN, (8.2, -45.0), 0.6)
    # sabre arm
    tip = (25.5, -57.0 + flap * 0.6)
    hand = (12.6, -46.2)
    pts = [hand, (17, -50.6), (21.5, -54.4), tip]
    body.path((120, 128, 144), [(x + 0.25, y + 0.45) for x, y in pts], 1.0)
    body.path((228, 234, 242), pts, 0.7)
    _limb(body, coat, (2.4, -39.0), (7.6, -41.4), 2.0, 1.6)
    _limb(body, light, (7.6, -41.4), (11.6, -45.4), 1.55, 1.2)
    body.circle(f["trim"], (2.2, -40.2), 1.4)
    body.line(f["trim"], (10.2, -45.4), (11.8, -43.8), 0.7)
    body.circle((222, 214, 196), hand, 1.35)
    body.path(BRASS, [(12.4, -48.0), (14.6, -47.2), (14.2, -44.8), (12.4, -44.4)], 0.6)


def draw_wheel_hd(pen, r, rot, spokes):
    pen.circle((44, 40, 40), (0, 0), r)
    pen.circle((112, 108, 106), (-0.1, -0.1), r - 0.25, 0.3)
    pen.circle((146, 96, 50), (0, 0), r - 0.75)
    pen.circle((92, 58, 30), (0, 0), r - 1.75)
    # see-through between the spokes
    pygame.draw.circle(pen.s, (0, 0, 0, 0), pen.p(0, 0), (r - 2.0) * pen.q)
    for k in range(spokes):
        a = rot + k * 2 * math.pi / spokes
        e = (math.cos(a) * (r - 1.6), math.sin(a) * (r - 1.6))
        pen.line((84, 52, 28), (0.15, 0.2), (e[0] + 0.15, e[1] + 0.2), 0.95)
        pen.line((158, 106, 58), (0, 0), e, 0.6)
    pen.circle((70, 44, 26), (0, 0), 2.0)
    pen.circle((150, 100, 54), (-0.1, -0.1), 1.6)
    pen.circle((50, 48, 50), (0, 0), 0.9)
    pen.circle((150, 152, 160), (-0.25, -0.25), 0.35)


def draw_wagon_body(pen, f, fi):
    """Covered wagon without wheels and horses. Unit = world unit, ground y = 0."""
    p = pen
    wood = lerpc(f["coat"], (142, 94, 52), 0.62)
    wd, wl = lerpc(wood, (34, 22, 16), 0.5), lerpc(wood, (255, 226, 170), 0.3)
    iron = (52, 48, 50)
    # running gear
    p.line((66, 42, 24), (-24, -9.6), (13, -7.8), 1.6)
    p.line((96, 62, 34), (-24, -10.0), (13, -8.2), 0.5)
    for x, y in ((-21, -9.5), (9, -7.5)):
        p.poly((74, 48, 28), [(x - 3.2, -13.5), (x + 3.2, -13.5), (x + 1.6, y), (x - 1.6, y)])
    # driver's far side: foot board
    p.poly(wd, [(17, -14.5), (25.6, -18.6), (26.2, -17.4), (17.4, -12.8)])
    # box
    top, bot = [(-36, -26), (-12, -24.6), (4, -24.6), (21.5, -26.6)], [(17, -13), (-3, -12.4), (-20, -12.4), (-31, -13.4)]
    _grad_poly(p, top + bot, wl, wd)
    for k in (0.3, 0.62):
        a = [(lerp(t[0], b[0], k), lerp(t[1], b[1], k)) for t, b in zip(top, reversed(bot))]
        p.path(wd, a, 0.4)
        p.path(wl, [(x, y + 0.5) for x, y in a], 0.2)
    for x, dx in ((-28, 2.6), (-17, 1.4), (-6, 0.2), (5, -1.0), (14.5, -2.0)):
        p.line(wd, (x + 0.4, -25), (x + dx + 0.4, -12.8), 1.3)
        p.line(lerpc(wood, wl, 0.5), (x, -25), (x + dx, -12.8), 0.9)
        p.circle(iron, (x + 0.2, -22.6), 0.4)
        p.circle(iron, (x + dx * 0.9, -14.6), 0.4)
    p.path(f["trim"], [(x, y + 0.6) for x, y in top], 1.0)
    p.path(shade(f["trim"], -60), [(x, y + 1.25) for x, y in top], 0.35)
    # tool box and water keg on the side
    _grad_poly(p, [(-11.6, -20.6), (-3.2, -20.6), (-3.2, -15.4), (-11.6, -15.4)], (150, 102, 58), (92, 58, 32))
    p.line((70, 44, 26), (-11.6, -19.0), (-3.2, -19.0), 0.4)
    p.rect(BRASS, -8.0, -19.4, 1.2, 1.4)
    p.line(iron, (-33.0, -16.4), (-36.4, -16.4), 0.5)
    p.line(iron, (-36.2, -16.4), (-36.2, -13.6), 0.3)
    _grad_poly(p, [(-38.0, -13.6), (-34.4, -13.6), (-34.8, -9.4), (-37.6, -9.4)], (156, 112, 66), (92, 62, 36))   # bucket
    p.line(iron, (-37.8, -12.2), (-34.6, -12.2), 0.4)
    # canvas cover: hoops with slightly sagging cloth between them
    hoops = [(-39.5, -41.0), (-28.5, -45.0), (-17.0, -45.8), (-5.5, -45.8), (6.0, -45.2), (17.5, -42.4)]
    feet = [(-35.2, -26.0), (-25.6, -25.4), (-15.4, -24.9), (-5.2, -24.7), (5.4, -24.9), (16.6, -26.0)]
    ridge = []
    for a, b in zip(hoops, hoops[1:]):
        for j in range(6):
            t = j / 6
            ridge.append((lerp(a[0], b[0], t), lerp(a[1], b[1], t) + 0.75 * math.sin(math.pi * t)))
    ridge.append(hoops[-1])
    cl, cm_, cd = (255, 250, 234), (236, 224, 196), (176, 158, 128)
    p.poly((62, 48, 38), _curve([(17.0, -42.0), (19.4, -36), (18.6, -27), (15.4, -26), (15.0, -38)]))   # dark front opening
    _grad_poly(p, ridge + feet[::-1], cl, lerpc(cm_, cd, 0.5))
    for i, (h, b) in enumerate(zip(hoops, feet)):
        def at(t, off=0.0):
            return (lerp(h[0], b[0], t) + off - math.sin(math.pi * t) * (0.7 if i < 3 else -0.7), lerp(h[1], b[1], t))
        rib = [at(t / 8) for t in range(9)]
        if 0 < i < 5:
            for off, col in ((-1.9, (232, 220, 192)), (-1.2, (218, 204, 174)), (-0.55, (198, 182, 150))):
                p.path(col, [(x + off * (0.35 + 0.65 * j / 8), y) for j, (x, y) in enumerate(rib)][1:], 0.8)
            p.path((255, 252, 240), [(x + 0.5, y) for x, y in rib], 0.7)
        else:
            p.path((206, 190, 158), rib, 0.9)
    rnd = random.Random(5)
    for _ in range(16):                                   # folds running up from the ties
        i = rnd.randrange(5)
        t = rnd.uniform(0.15, 0.85)
        bx, by = lerp(feet[i][0], feet[i + 1][0], t), lerp(feet[i][1], feet[i + 1][1], t)
        p.path((204, 188, 156), [(bx, by), (bx + rnd.uniform(-0.8, 0.8), by - rnd.uniform(3, 7))], 0.35)
    p.path((150, 130, 100), feet, 0.7)
    for i in range(16):
        t = (i + 0.5) / 16 * 5
        a, b = feet[int(t)], feet[int(t) + 1]
        x, y = lerp(a[0], b[0], t % 1), lerp(a[1], b[1], t % 1)
        p.line((112, 88, 60), (x, y - 0.6), (x + 0.2, y + 1.7), 0.35)
    # patch
    p.poly((214, 196, 158), [(-23.6, -34.6), (-19.8, -35), (-19.6, -31.2), (-23.2, -30.8)])
    p.path((160, 138, 104), [(-23.6, -34.6), (-19.8, -35), (-19.6, -31.2), (-23.2, -30.8), (-23.6, -34.6)], 0.25)
    # driver on the seat in front of the cover
    coat, dark, light = f["coat"], shade(f["coat"], -42), lerpc(f["coat"], (255, 240, 214), 0.2)
    p.poly((104, 66, 36), [(16.4, -27.6), (24.6, -27.6), (24.6, -26.2), (16.4, -26.2)])
    p.line((74, 46, 26), (23, -26.4), (19.8, -20), 0.8)
    pants = f["pants"]
    _limb(p, shade(pants, -40), (20, -28.2), (25.6, -26.4), 1.6, 1.3)
    _limb(p, pants, (19.8, -28.4), (25.0, -27.0), 1.7, 1.35)
    _limb(p, pants, (25.0, -27.0), (24.4, -21.6), 1.3, 1.05)
    p.poly(HD_BOOT, _curve([(23.2, -22.8), (25.6, -22.8), (27.4, -19.6), (26.8, -18.7), (23.2, -18.9)]))
    _limb(p, dark, (20.8, -35.4), (25.6, -31.8), 1.2, 0.9)
    _grad_poly(p, _curve([(17.6, -27.6), (17.4, -32), (18.6, -36.2), (20.8, -37), (22.6, -35.6), (23, -31), (22.2, -27.6)]), light, dark)
    p.line(HD_BELT, (17.7, -29.0), (22.5, -29.0), 0.9)
    _limb(p, coat, (20.2, -35.2), (22.0, -31.4), 1.35, 1.1)
    _limb(p, light, (22.0, -31.4), (26.0, -31.0), 1.05, 0.8)
    p.circle(HD_SKIN, (26.7, -31.0), 0.95)
    p.line(SKIN_D, (20.4, -36.6), (20.8, -38.4), 1.4)
    draw_head(p, 21.2, -40.0, 2.5, fi, f)


CHASE_RIDER_BOX = (-35, -61, 33, 4)
CHASE_HORSE_BOX = (-35, -46, 33, 4)
WAGON_BODY_BOX = (-43, -50, 30, 0)
WHEELS = ((-21.0, 9.5, 12), (9.0, 7.5, 10))        # x, radius, number of spokes
TEAM = ((52.0, -2.2, (92, 56, 36), 0.22), (47.5, 0.0, (150, 94, 52), 0.0))    # x, y, coat, phase


def _obst_fence(pen):
    for x in (2.5, 21.5):
        pen.line((60, 40, 22), (x + 0.4, 0.5), (x + 0.4, 18), 2.6)
        pen.line((112, 76, 42), (x, 0.5), (x, 17.5), 2.0)
        pen.line((150, 110, 66), (x - 0.5, 1), (x - 0.5, 17), 0.5)
    for y, tilt in ((4.5, 0.8), (10.5, -0.6)):
        pen.line((70, 48, 26), (0.2, y + 0.6), (23.8, y + tilt + 0.6), 2.4)
        pen.line((140, 100, 58), (0.2, y), (23.8, y + tilt), 1.8)
        pen.line((182, 140, 92), (0.5, y - 0.5), (23.5, y + tilt - 0.5), 0.5)


def _obst_rock(pen):
    pen.poly((70, 66, 62), [(0.5, 14), (2, 6), (6, 1.5), (13, 0.5), (19, 3), (21.5, 9), (21, 14)])
    pen.poly((118, 114, 106), [(1.5, 13.4), (3, 6.4), (6.6, 2.4), (13, 1.4), (18.4, 3.8), (20.6, 9), (20.2, 13.4)])
    pen.poly((156, 152, 144), [(4, 6.5), (7, 3), (12.5, 2.3), (11, 5.5), (6, 8)])
    pen.poly((90, 86, 80), [(12, 13.4), (16, 8), (20.4, 9.5), (20.2, 13.4)])
    pen.ellipse((84, 112, 58), 8, 3.0, 3, 0.9)
    pen.line((80, 76, 70), (9, 6), (13, 10), 0.4)


def _obst_log(pen):
    pen.rect((66, 42, 22), 0, 1.6, 26, 8)
    pen.rect((108, 70, 36), 0, 1.0, 26, 7.6)
    for y in (2.8, 5.2, 7.2):
        pen.line((78, 50, 26), (0.5, y), (25, y + 0.3), 0.5)
    pen.line((150, 110, 70), (1, 1.6), (25, 1.6), 0.5)
    pen.ellipse((150, 112, 68), 25.6, 5, 2.4, 4.2)
    pen.ellipse((200, 162, 112), 25.6, 5, 1.9, 3.6)
    pen.ellipse((150, 112, 68), 25.6, 5, 1.1, 2.0, 0.3)
    pen.line((90, 62, 30), (8, 1.2), (6, -2), 0.9)
    pen.ellipse((90, 120, 60), 7, -2.4, 1.4, 0.9)


def _obst_barrel(pen):
    pen.poly((70, 44, 22), [(1, 0.5), (13, 0.5), (14, 8), (13, 15.5), (1, 15.5), (0, 8)])
    pen.poly((136, 90, 48), [(1.6, 1), (12.4, 1), (13.3, 8), (12.4, 15), (1.6, 15), (0.7, 8)])
    for x in (4.2, 7, 9.8):
        pen.line((100, 64, 32), (x, 1.2), (x, 14.8), 0.4)
    pen.poly((172, 124, 74), [(2.2, 1.5), (4, 1.5), (3.6, 14.5), (2.2, 14.5)])
    for y in (3, 13):
        pen.line(IRON, (1.2, y), (12.8, y), 1.0)
        pen.line(IRONL, (1.4, y - 0.4), (12.6, y - 0.4), 0.3)


OBST_DRAW = {"fence": (_obst_fence, (0, 0, 24, 18)), "rock": (_obst_rock, (0, 0, 22, 14)),
             "log": (_obst_log, (-1, -3, 28, 10)), "barrel": (_obst_barrel, (0, 0, 14, 16))}


def _periodic(L, fn):
    return [fn(x) * (1 - x / L) + fn(x - L) * (x / L) for x in range(L)]


def _fbm(x, seed, f, octaves=4):
    v, a, tot = 0.0, 1.0, 0.0
    for o in range(octaves):
        v += a * vnoise(x * f * (2 ** o), 0.5 + o * 3.1, seed + o)
        tot += a
        a *= 0.5
    return v / tot


def _mask_haze(surf, stops):
    """Atmospheric haze only on the painted pixels. stops: [(y, colour, alpha)] from top to bottom."""
    w, h = surf.get_size()
    haze = pygame.Surface((w, h), pygame.SRCALPHA)
    for y in range(h):
        for (y0, c0, a0), (y1, c1, a1) in zip(stops, stops[1:]):
            if y0 <= y <= y1:
                k = (y - y0) / max(1, y1 - y0)
                haze.fill((*lerpc(c0, c1, k), int(lerp(a0, a1, k))), (0, y, w, 1))
                break
    m = pygame.mask.from_surface(surf, 127).to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0))
    haze.blit(m, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surf.blit(haze, (0, 0))


def _chase_oak(pen, seed, pal):
    """Leafy tree lit from the right, about 40 units high."""
    rnd = random.Random(seed)
    dark, mid, light, hi = pal
    pen.poly((62, 44, 32), [(-2.4, 0), (2.6, 0), (1.5, -17), (-1.4, -17)])
    pen.poly((104, 76, 50), [(0.6, 0), (2.6, 0), (1.5, -17), (0.5, -17)])
    pen.line((62, 44, 32), (0, -13), (-6, -21), 1.4)
    pen.line((74, 52, 36), (0.6, -13), (6, -20), 1.3)
    wide = rnd.uniform(0.9, 1.15)
    blobs = [(0, -27, 9.5), (-8 * wide, -21, 6.4), (8.4 * wide, -20.5, 6.2), (-5.5 * wide, -30, 6.6), (6 * wide, -29.5, 6.8), (0.5, -35, 5.8),
             (-1, -19, 5.6)]
    blobs = [(x + rnd.uniform(-1, 1), y + rnd.uniform(-1, 1), r) for x, y, r in blobs]

    def dabs(col, n, dx, dy, spread, size):
        for x, y, r in blobs:
            for _ in range(n):
                a, d = rnd.uniform(0, 2 * math.pi), r * spread * math.sqrt(rnd.random())
                pen.circle(col, (x + dx * r + math.cos(a) * d, y + dy * r + math.sin(a) * d), rnd.uniform(*size))

    for x, y, r in blobs:
        pen.circle(dark, (x, y), r)
    dabs(dark, 16, 0, 0, 1.08, (0.8, 1.5))
    dabs(mid, 24, 0.10, -0.14, 0.86, (0.8, 1.7))
    dabs(light, 16, 0.26, -0.32, 0.60, (0.6, 1.3))
    dabs(hi, 8, 0.38, -0.46, 0.42, (0.45, 0.85))


def _chase_pine(pen, seed, pal):
    """Fir tree with drooping, ragged tiers of branches, about 48 units high."""
    rnd = random.Random(seed)
    dark, mid, light, hi = pal
    pen.poly((66, 46, 34), [(-1.5, 0), (1.5, 0), (0.8, -12), (-0.8, -12)])
    n, top = 8, -rnd.uniform(44, 49)
    wide = rnd.uniform(9.5, 12)
    for i in range(n):
        k = i / (n - 1)
        yb = lerp(-5, top + 7, k)
        yt = min(yb - 7.5, lerp(-17, top, k))
        hw = lerp(wide, 2.4, k ** 0.9) * rnd.uniform(0.92, 1.08)
        m = max(3, int(hw * 1.1))
        edge = []
        for j in range(2 * m + 1):
            u = j / (2 * m) * 2 - 1
            edge.append((u * hw, yb - (1 - abs(u)) * -1.3 + (0 if j % 2 == 0 else -2.0) - abs(u) * 0.6 + rnd.uniform(-0.4, 0.4)))
        pen.poly(dark, [(0, yt)] + edge)
        pen.poly(mid, [(0.2, yt + 0.6)] + [(x, y - 1.3) for x, y in edge if x > -hw * 0.25])
        for _ in range(int(3 + hw)):
            u = rnd.uniform(0.0, 0.85)
            x, y = u * hw, lerp(yt, yb, 0.25 + 0.72 * rnd.uniform(u, 1)) - 0.8
            pen.line(light, (x, y), (x + 1.7, y + 1.1), 0.55)
        for _ in range(int(1 + hw * 0.4)):
            u = rnd.uniform(0.25, 0.85)
            x, y = u * hw, lerp(yt, yb, 0.4 + 0.5 * u) - 0.8
            pen.line(hi, (x, y), (x + 1.3, y + 0.8), 0.45)


def _chase_bush(pen, seed):
    rnd = random.Random(seed)
    for col, n, dx, dy, size in (((38, 74, 36), 22, 0, 0, (1.2, 2.2)), ((62, 108, 48), 20, 0.5, -0.8, (0.8, 1.6)),
                                 ((104, 150, 66), 14, 1.4, -1.8, (0.5, 1.0)), ((156, 186, 88), 7, 2.0, -2.6, (0.3, 0.6))):
        for _ in range(n):
            u = rnd.uniform(-1, 1)
            pen.circle(col, (u * 5.5 + dx, -1.4 - rnd.random() * 4.2 * (1 - u * u) + dy * 0.6), rnd.uniform(*size))


def _tuft(surf, x, y, h, cols, rnd, lean=0.0, n=7):
    """Clump of tapering blades of grass."""
    for _ in range(n):
        bx = x + rnd.gauss(0, h * 0.22)
        bh = h * rnd.uniform(0.55, 1.0)
        tx = bx + (bx - x) * 0.7 + lean * bh + rnd.uniform(-0.15, 0.15) * bh
        w = max(1.0, h * 0.05)
        mx, my = (bx + tx) / 2 - (tx - bx) * 0.18, y - bh * 0.55
        pygame.draw.polygon(surf, rnd.choice(cols), [(bx - w, y), (mx - w * 0.7, my), (tx, y - bh), (mx + w * 0.7, my), (bx + w, y)])


class ChaseArt:
    """Layers of the painted wagon chase background (built once, then reused)."""
    SUN = (252, 62)

    def __init__(self, hd):
        self.L = L = 2 * W * CK
        self.sky = self._sky()
        self.glow = self._sun()
        self.clouds = self._clouds(L)
        self.far = self._mountains(L)
        self.hills = self._hills(L)
        self.mid = self._forest(L)
        self.meadow = self._meadow(L)
        self.TW = W * CK
        self.road = self._road(self.TW)
        self.fg = self._foreground(self.TW)
        self.near = self._near_grass(self.TW)
        self.puffs = self._puffs()

    @staticmethod
    def _crop(surf):
        r = surf.get_bounding_rect()
        return surf.subsurface((0, r.y, surf.get_width(), r.h)).copy(), r.y

    @staticmethod
    def _wrap(surf, img, x, y):
        L = surf.get_width()
        for xx in (x - L, x, x + L):
            if xx < L and xx + img.get_width() > 0:
                surf.blit(img, (xx, y))

    def _sky(self):
        sky = opaque_surface((8, 140 * CK))
        stops = [(0.0, (58, 104, 172)), (0.35, (112, 158, 206)), (0.62, (180, 204, 218)), (0.82, (246, 222, 184)), (1.0, (252, 206, 150))]
        n = sky.get_height()
        for y in range(n):
            k = y / (n - 1)
            for (k0, c0), (k1, c1) in zip(stops, stops[1:]):
                if k0 <= k <= k1:
                    sky.fill(lerpc(c0, c1, (k - k0) / (k1 - k0)), (0, y, 8, 1))
                    break
        return sky

    def _sun(self):
        R = 62 * CK
        q = 4
        s = pygame.Surface((2 * R // q, 2 * R // q), pygame.SRCALPHA)
        c = R // q
        for rr in range(c, 0, -1):
            k = 1 - rr / c
            pygame.draw.circle(s, (255, 238, 196, int(150 * k ** 2.4)), (c, c), rr)
        s = pygame.transform.smoothscale(s, (2 * R, 2 * R))
        disc = pygame.Surface((22 * CK, 22 * CK), pygame.SRCALPHA)
        m = 11 * CK
        for rr in range(m, 0, -1):
            k = clamp((m - rr) / (2.2 * CK), 0, 1)
            pygame.draw.circle(disc, (255, 250, 228, int(255 * k * k)), (m, m), rr)
        s.blit(disc, (R - m, R - m))
        return s

    def _clouds(self, L):
        rnd = random.Random(21)
        out = pygame.Surface((L, 112 * CK), pygame.SRCALPHA)
        out.fill((226, 230, 240, 0))
        q = 2
        for i in range(11):
            low = i % 3 == 2                                  # small, distant clouds near the horizon
            w = rnd.uniform(150, 260) if low else rnd.uniform(300, 560)
            h = w * (0.16 if low else 0.27)
            sw_, sh_ = int(w * 1.5 / q), int(h * 2.1 / q)
            s = pygame.Surface((sw_, sh_), pygame.SRCALPHA)
            s.fill((226, 230, 240, 0))                          # transparent, but light: no dark fringe after blurring
            base = sh_ * 0.80
            puffs = []
            for j in range(46):
                u = (j + rnd.random()) / 23 - 1
                env = (1 - abs(u) ** 1.7) * (0.65 + 0.35 * math.sin(u * 5 + i))
                r = h / q * rnd.uniform(0.16, 0.32) * (0.5 + 0.7 * env)
                puffs.append((sw_ / 2 + u * w * 0.5 / q, base - r * 0.8 - rnd.random() * env * h * 0.95 / q, r))
            puffs.sort(key=lambda p: p[1])
            for dx, dy, k, col in ((0, 0, 1.0, (188, 198, 220)), (0.10, -0.14, 0.90, (222, 226, 236)), (0.20, -0.26, 0.72, (246, 244, 242)),
                                   (0.30, -0.38, 0.46, (255, 253, 246))):
                for x, y, r in puffs:
                    pygame.draw.circle(s, (*col, 255), (x + dx * r, y + dy * r), r * k)
            s.fill((200, 208, 226, 0), (0, int(base), sw_, sh_))     # flat underside
            for _ in range(2):                                  # soft edges
                small = pygame.transform.smoothscale(s, (max(1, sw_ // 3), max(1, sh_ // 3)))
                s = pygame.transform.smoothscale(small, (sw_, sh_))
            s = pygame.transform.smoothscale(s, (sw_ * q, sh_ * q))
            s.fill((255, 255, 255, 165 if low else 215), special_flags=pygame.BLEND_RGBA_MULT)
            x = (i + rnd.uniform(0.1, 0.8)) * L / 11
            y = rnd.uniform(78, 90) * CK - s.get_height() if low else rnd.uniform(34, 66) * CK - s.get_height() * 0.5
            self._wrap(out, s, int(x), int(y))
        return out

    def _mountains(self, L):
        """Snow-capped peaks: the right side of every ridge is lit, the left one is in shadow."""
        q, rnd = 2, random.Random(77)
        Hh = 140 * CK
        big = pygame.Surface((L * q, Hh * q), pygame.SRCALPHA)
        U = CK * q                                       # world unit -> pixel of the large surface
        rows = 26

        def peak(cx, top, half, base, lit, shad, snow_t):
            hgt = base - top
            left, right, spur = [], [], []
            ox = 0.0
            jl = jr = 0.0
            for i in range(rows + 1):
                t = i / rows
                jl = jl * 0.55 + rnd.uniform(-1, 1) * half * 0.05
                jr = jr * 0.55 + rnd.uniform(-1, 1) * half * 0.05
                ox += rnd.uniform(-1.0, 0.86) * half * 0.045
                e = t ** 0.92
                y = top + hgt * t
                l, r = cx - half * e + jl * min(1, t * 6), cx + half * 1.05 * e + jr * min(1, t * 6)
                left.append((l, y))
                right.append((r, y))
                spur.append((clamp(cx + ox, l + (r - l) * 0.2, r - (r - l) * 0.2), y))
            polys = [(shad, left + spur[::-1]), (lit, spur + right[::-1])]
            # side ridges
            for _ in range(9):
                i = rnd.randint(3, rows - 9)
                n = rnd.randint(5, 9)
                sx_, sy_ = spur[i]
                k = rnd.uniform(0.25, 0.8)
                j = min(rows, i + n)
                rx, ry = right[j]
                polys.append((lerpc(lit, shad, rnd.uniform(0.45, 0.8)),
                              [(sx_, sy_), (lerp(spur[j][0], rx, k), ry), (lerp(spur[j][0], rx, k * 0.55), ry + hgt * 0.02), spur[min(rows, i + 3)]]))
                lx, ly = left[j]
                k = rnd.uniform(0.25, 0.8)
                polys.append((lerpc(shad, lit, rnd.uniform(0.18, 0.38)),
                              [(sx_, sy_), (lerp(spur[j][0], lx, k), ly), (lerp(spur[j][0], lx, k * 0.6), ly + hgt * 0.03), spur[min(rows, i + 2)]]))
            if snow_t > 0:
                m = max(2, int(rows * snow_t))

                def cap(edge, col):
                    a, b = edge[m], spur[m]
                    zig = []
                    for z in range(12):
                        u = z / 11
                        dip = 0.0 if z == 0 else hgt * rnd.choice((0.09, 0.05, 0.02, -0.02, -0.06, -0.09))
                        zig.append((lerp(a[0], b[0], u), lerp(a[1], b[1], u) + dip))
                    polys.append((col, edge[:m + 1] + zig[1:] + spur[:m + 1][::-1]))
                cap(left, (164, 178, 212))
                cap(right, (252, 248, 242))
                for _ in range(5):                      # folds in the snow
                    i = rnd.randint(2, max(3, m - 1))
                    u = rnd.uniform(0.2, 0.8)
                    x, y = lerp(spur[i][0], right[i][0], u), spur[i][1]
                    polys.append(((214, 216, 228), [(x, y), (x + half * 0.10, y + hgt * 0.10), (x + half * 0.05, y + hgt * 0.17), (x + half * 0.02, y + hgt * 0.08)]))
                    x = lerp(spur[i][0], left[i][0], u)
                    polys.append(((142, 156, 194), [(x, y), (x - half * 0.10, y + hgt * 0.10), (x - half * 0.05, y + hgt * 0.18), (x - half * 0.02, y + hgt * 0.08)]))
            for col, pts in polys:
                for wrap in (-2 * W, 0, 2 * W):
                    if -2 * half < cx + wrap < 2 * W + 2 * half:
                        pygame.draw.polygon(big, col, [((x + wrap) * U, y * U) for x, y in pts])

        for n, tops, halves, lit, shad, snow in ((9, (56, 80), (62, 88), (168, 166, 190), (112, 122, 164), (0.34, 0.46)),
                                                 (12, (88, 104), (44, 66), (150, 146, 164), (92, 104, 142), (0.0, 0.0))):
            order = list(range(n))
            rnd.shuffle(order)
            for i in order:
                peak((i + rnd.uniform(0.15, 0.85)) * 2 * W / n, rnd.uniform(*tops), rnd.uniform(*halves), 138, lit, shad, rnd.uniform(*snow))
        s = pygame.transform.smoothscale(big, (L, Hh))
        _mask_haze(s, [(0, (206, 212, 226), 20), (80 * CK, (206, 212, 226), 60), (126 * CK, (240, 220, 200), 215), (Hh, (240, 220, 200), 225)])
        return self._crop(s)

    def _hills(self, L):
        """Rolling, hazy hills with patches of woodland."""
        rnd = random.Random(9)
        s = pygame.Surface((L, 140 * CK), pygame.SRCALPHA)
        for seed, base, amp, f, top, bot in ((31, 126, 24, 0.0030, (134, 160, 164), (168, 184, 168)), (52, 133, 24, 0.0042, (104, 142, 118), (142, 168, 122))):
            hs = _periodic(L, lambda x: _fbm(x, seed, f, 3))
            tops = [(base - amp * h) * CK for h in hs]
            y0 = int(min(tops))
            g = pygame.Surface((L, 140 * CK), pygame.SRCALPHA)
            g.blit(pygame.transform.scale(vgrad((4, 140 * CK - y0), top, bot), (L, 140 * CK - y0)), (0, y0))
            m = pygame.Surface((L, 140 * CK), pygame.SRCALPHA)
            pygame.draw.polygon(m, (255, 255, 255, 255), [(0, 140 * CK)] + list(enumerate(tops)) + [(L, 140 * CK)])
            g.blit(m, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            for _ in range(26):
                cx = rnd.uniform(0, L)
                for _ in range(rnd.randint(8, 26)):
                    x = (cx + rnd.gauss(0, 60)) % L
                    y = tops[int(x) % L] + rnd.uniform(0, 26)
                    r = rnd.uniform(4, 8)
                    for xx in (x, x - L, x + L):
                        pygame.draw.ellipse(g, lerpc(top, (54, 88, 84), 0.42), (xx - r, y - r, 2 * r, 1.7 * r))
                        pygame.draw.ellipse(g, lerpc(top, (150, 176, 120), 0.35), (xx - r * 0.2, y - r, r, 0.8 * r))
            s.blit(g, (0, 0))
        return self._crop(s)

    def _forest(self, L):
        rnd = random.Random(3)
        F = CK
        oaks = [((34, 66, 40), (56, 98, 48), (98, 138, 62), (158, 180, 88)), ((38, 70, 38), (70, 106, 46), (120, 148, 62), (180, 188, 92)),
                ((30, 62, 46), (50, 94, 56), (88, 132, 70), (146, 174, 92)), ((74, 66, 36), (124, 104, 46), (172, 142, 62), (216, 186, 96))]
        pines = [((22, 52, 46), (36, 78, 60), (62, 108, 74), (118, 150, 92)), ((24, 58, 44), (42, 86, 54), (76, 118, 66), (134, 160, 88))]
        lib = {"oak": [build_sprite(lambda p, i=i: _chase_oak(p, 40 + i, oaks[(0, 1, 2, 0, 1, 2, 3)[i]]), (-19, -45, 19, 1), F, False)[0] for i in range(7)],
               "pine": [build_sprite(lambda p, i=i: _chase_pine(p, 70 + i, pines[i % 2]), (-14, -51, 14, 1), F, False)[0] for i in range(6)]}
        s = pygame.Surface((L, 146 * CK), pygame.SRCALPHA)
        ground = pygame.Surface((L, 16 * CK), pygame.SRCALPHA)
        ground.blit(pygame.transform.scale(vgrad((4, 16 * CK), (44, 76, 44), (92, 134, 66)), (L, 16 * CK)), (0, 0))
        for (yb, spread, step, k0, k1, tint, haze) in ((133, 2, (24, 60), 0.52, 0.72, (206, 218, 224), 96), (137.5, 2, (34, 104), 0.68, 0.98, (255, 255, 255), 0)):
            row = pygame.Surface(s.get_size(), pygame.SRCALPHA)
            x, items = 0.0, []
            while x < L - 20:
                dens = vnoise(x * 0.004, 4.4, 12)
                kind = "pine" if vnoise(x * 0.005, 9.1, 4) > 0.5 else "oak"
                if rnd.random() < 0.2:
                    kind = "oak" if kind == "pine" else "pine"
                items.append((yb * CK + rnd.uniform(-spread, spread) * CK, x, rnd.choice(lib[kind]), rnd.uniform(k0, k1)))
                x += rnd.uniform(*step) * (1.9 if haze == 0 and dens < 0.36 else 1.0)
            for y, x, tr, k in sorted(items, key=lambda i: i[0]):
                img = pygame.transform.smoothscale_by(tr, k)
                self._wrap(row, img, int(x - img.get_width() / 2), int(y - img.get_height()))
            row.fill((*tint, 255), special_flags=pygame.BLEND_RGBA_MULT)
            if haze:
                _mask_haze(row, [(0, (196, 206, 196), haze), (row.get_height(), (196, 206, 180), haze)])
                s.blit(row, (0, 0))
                self._wrap(s, ground, 0, 131 * CK)
            else:
                # undergrowth hides the foot of the trunks
                for _ in range(700):
                    x, y, r = rnd.uniform(0, L), rnd.uniform(134.5, 138.5) * CK, rnd.uniform(4, 10)
                    c = rnd.choice(((38, 70, 40), (50, 86, 44), (68, 106, 50)))
                    for xx in (x, x - L, x + L):
                        pygame.draw.ellipse(row, c, (xx - r, y - r, 2 * r, 1.6 * r))
                s.blit(row, (0, 0))
        return self._crop(s)

    def _meadow(self, L):
        """Meadow with a split-rail fence, bushes and telegraph poles. The first 138..160 band is opaque."""
        rnd = random.Random(6)
        y0, y1 = 96, 160
        s = pygame.Surface((L, (y1 - y0) * CK), pygame.SRCALPHA)

        def Y(y):
            return (y - y0) * CK
        s.blit(pygame.transform.scale(vgrad((4, 22 * CK), (98, 140, 68), (134, 168, 76)), (L, 22 * CK)), (0, Y(138)))
        for _ in range(260):                               # light and dark strips
            x, y, w = rnd.uniform(0, L), rnd.uniform(139, 157), rnd.uniform(60, 260)
            band = pygame.Surface((int(w), 5), pygame.SRCALPHA)
            pygame.draw.ellipse(band, (*rnd.choice(((176, 192, 92), (84, 128, 60), (112, 152, 70))), 70), band.get_rect())
            self._wrap(s, band, int(x), int(Y(y)))
        cols = ((92, 134, 60), (116, 156, 70), (150, 178, 84), (80, 120, 56))
        for i in range(1500):
            y = 139 + 20 * i / 1500
            x, h = rnd.uniform(0, L), lerp(5, 13, i / 1500)
            for xx in (x, x - L, x + L):
                if -30 < xx < L + 30:
                    _tuft(s, xx, Y(y), h, cols, random.Random(i), 0.1, 4)
        # telegraph line
        n = 4
        for i in range(n):
            x = (i + 0.35) * L / n
            pts = []
            for j in range(25):
                t = j / 24
                pts.append((x + t * L / n, 104 + 7.5 * (4 * t * (1 - t))))
            for wrap in (-L, 0, L):
                for off, hx in ((0, -4.4), (0, 4.4)):
                    pygame.draw.aalines(s, (62, 56, 60), False, [(px + wrap + hx * CK, Y(py)) for px, py in pts])
            pole = build_sprite(lambda p: (
                p.poly((74, 52, 36), [(-0.9, 0), (0.9, 0), (0.65, -49), (-0.65, -49)]),
                p.poly((138, 102, 68), [(0.25, 0), (0.9, 0), (0.65, -49), (0.2, -49)]),
                p.rect((92, 64, 42), -5.4, -45.6, 10.8, 1.2),
                p.rect((150, 112, 74), -5.4, -45.6, 10.8, 0.4),
                [p.rect((206, 226, 220), hx - 0.5, -47.2, 1.0, 1.7) for hx in (-4.4, 4.4)]), (-6, -50, 6, 1), CK, False)
            self._wrap(s, pole[0], int(x - pole[1][0]), int(Y(151) - pole[1][1]))
        bushes = [build_sprite(lambda p, i=i: _chase_bush(p, i), (-9, -10, 9, 1), CK, False)[0] for i in range(5)]
        for _ in range(16):
            b = pygame.transform.smoothscale_by(rnd.choice(bushes), rnd.uniform(0.7, 1.1))
            self._wrap(s, b, int(rnd.uniform(0, L)), int(Y(rnd.uniform(144, 150)) - b.get_height()))
        # split-rail fence
        step = 32 * CK
        rails, posts = [], []
        for i in range(L // step):
            x = i * step
            for yy in (143.6, 147.0, 150.4):
                rails.append((x - 8, yy + rnd.uniform(-0.5, 0.5), x + step + 8, yy + rnd.uniform(-0.5, 0.5), rnd.uniform(-10, 10)))
            posts.append((x, rnd.uniform(-2, 2), rnd.uniform(140.4, 141.4)))
        for wrap in (-L, 0, L):
            for xa, ya, xb, yb, dc in rails:
                a, b = (xa + wrap, Y(ya)), (xb + wrap, Y(yb))
                for off, w, c in ((2, 7, (62, 44, 32)), (0, 6, (138, 106, 74)), (-2, 2, (196, 164, 118))):
                    c = shade(c, int(dc))
                    pygame.draw.polygon(s, c, [(a[0], a[1] + off - w / 2), (b[0], b[1] + off - w / 2 + 1), (b[0], b[1] + off + w / 2), (a[0], a[1] + off + w / 2 - 1)])
            for x, lean, yt in posts:
                x += wrap
                yb = Y(154)
                pygame.draw.polygon(s, (58, 42, 30), [(x - 6, yb), (x + 7, yb), (x + 6 + lean, Y(yt)), (x - 5 + lean, Y(yt))])
                pygame.draw.polygon(s, (132, 100, 70), [(x - 4, yb), (x + 5, yb), (x + 4 + lean, Y(yt) + 2), (x - 3 + lean, Y(yt) + 2)])
                pygame.draw.polygon(s, (190, 156, 110), [(x + 2, yb), (x + 5, yb), (x + 4 + lean, Y(yt) + 2), (x + 1 + lean, Y(yt) + 2)])
                r2 = random.Random(int(x - wrap))
                for d in (-7, 0, 7):
                    _tuft(s, x + d, yb + 4, 17, cols, r2, 0.05, 6)
        return s, y0

    def _road(self, TW):
        rnd = random.Random(12)
        h = 18 * CK
        s = opaque_surface((TW, h))
        s.blit(pygame.transform.scale(vgrad((4, h), (194, 156, 108), (150, 110, 70)), (TW, h)), (0, 0))

        def wrapped(fn, x):
            for xx in (x, x - TW, x + TW):
                fn(xx)
        for _ in range(420):                                # soft patches of dust and damp earth
            y = rnd.uniform(0, h)
            w, hh = rnd.uniform(40, 190), rnd.uniform(3, 9)
            blob = pygame.Surface((int(w), int(hh)), pygame.SRCALPHA)
            pygame.draw.ellipse(blob, (*rnd.choice(((214, 178, 128), (128, 92, 58), (176, 136, 92))), 46), blob.get_rect())
            self._wrap(s, blob, int(rnd.uniform(0, TW)), int(y))
        for yy, w in ((5.6, 8), (11.6, 11)):                # wheel ruts: shadow above, light below
            for dy, ww, col in ((0, w, (132, 96, 60)), (-w * 0.3, w * 0.4, (104, 74, 46)), (w * 0.62, 2, (222, 188, 138))):
                pts = [(x, yy * CK + dy + 2.2 * math.sin(x / TW * 2 * math.pi * 2) + 1.2 * math.sin(x / TW * 2 * math.pi * 7)) for x in range(0, TW + 8, 8)]
                pygame.draw.polygon(s, col, [(x, y - ww / 2) for x, y in pts] + [(x, y + ww / 2) for x, y in reversed(pts)])
        for _ in range(46):                                 # hoof prints
            x, y = rnd.uniform(0, TW), rnd.uniform(7.5, 10) * CK
            wrapped(lambda xx: (pygame.draw.ellipse(s, (138, 100, 64), (xx, y, 10, 5)), pygame.draw.line(s, (212, 176, 128), (xx + 1, y + 5), (xx + 8, y + 5))), x)
        for _ in range(520):
            x, y, r = rnd.uniform(0, TW), rnd.uniform(2, h - 2), rnd.choice((1, 1, 1.6))
            c = rnd.choice(((124, 90, 58), (216, 184, 138), (160, 122, 82)))
            wrapped(lambda xx: pygame.draw.circle(s, c, (xx, y), r), x)
        for _ in range(64):                                 # stones, larger towards the viewer
            y = rnd.choice((rnd.uniform(1, 4), rnd.uniform(14, 17))) * CK
            x, r = rnd.uniform(0, TW), rnd.uniform(2.5, 4.5) + y / h * 3

            def stone(xx):
                pygame.draw.ellipse(s, (98, 70, 48), (xx - r, y - r * 0.3, 2.3 * r, 1.3 * r))
                pygame.draw.ellipse(s, (142, 134, 124), (xx - r, y - r * 0.7, 2 * r, 1.4 * r))
                pygame.draw.ellipse(s, (196, 188, 172), (xx - r * 0.3, y - r * 0.6, 1.1 * r, 0.6 * r))
            wrapped(stone, x)
        # grassy edges
        edge = pygame.Surface((TW, h + 6 * CK), pygame.SRCALPHA)
        edge.blit(s, (0, 6 * CK))
        cols = ((92, 134, 60), (122, 160, 72), (156, 182, 86), (78, 118, 54))
        for i in range(330):
            x, r2 = rnd.uniform(0, TW), rnd.randrange(10 ** 6)
            y, hgt = 6 * CK + rnd.uniform(-1, 4), rnd.uniform(9, 17)
            wrapped(lambda xx: _tuft(edge, xx, y, hgt, cols, random.Random(r2), 0.08, 5), x)
        return edge, 6 * CK

    def _foreground(self, TW):
        rnd = random.Random(4)
        up = 4 * CK
        h = H * CK - 173 * CK
        s = pygame.Surface((TW, h + up), pygame.SRCALPHA)
        s.blit(pygame.transform.scale(vgrad((4, h), (112, 154, 64), (44, 84, 38)), (TW, h)), (0, up))
        n = 1500
        for i in range(n):
            k = i / n
            y, hgt = up + 3 + k * (h + 10), lerp(12, 34, k)
            base = lerpc((128, 166, 70), (62, 108, 46), k)
            cols = (shade(base, -26), base, shade(base, 14), shade(base, -12), lerpc(base, (206, 210, 104), 0.35))
            x, seed = rnd.uniform(0, TW), rnd.randrange(10 ** 6)
            for xx in (x, x - TW, x + TW):
                if -50 < xx < TW + 50:
                    _tuft(s, xx, y, hgt, cols, random.Random(seed), 0.1, 6)
            if i % 13 == 0 and y < h:                        # wild flowers in loose groups
                c = rnd.choice(((250, 226, 110), (246, 244, 250), (226, 130, 170), (150, 140, 226)))
                r = lerp(1.6, 3.6, k)
                for _ in range(rnd.randint(1, 4)):
                    fx, fy = x + rnd.uniform(-30, 30), y - hgt * rnd.uniform(0.6, 1.0)
                    for xx in (fx, fx - TW, fx + TW):
                        pygame.draw.line(s, shade(base, -20), (xx, fy), (xx - 1, fy + hgt * 0.6), 1)
                        for a in range(5):
                            pygame.draw.circle(s, c, (xx + math.cos(a * 1.257) * r, fy + math.sin(a * 1.257) * r * 0.8), r * 0.72)
                        pygame.draw.circle(s, (236, 176, 60) if c[2] > 120 else (180, 110, 40), (xx, fy), r * 0.55)
        return s, up

    def _near_grass(self, TW):
        """Dark tufts right in front of the camera: they rush past faster than the ground."""
        rnd = random.Random(8)
        h = 22 * CK
        s = pygame.Surface((TW, h), pygame.SRCALPHA)
        s.fill((42, 80, 38, 0))
        for _ in range(6):
            cx = rnd.uniform(0, TW)
            for _ in range(6):
                x, hgt, seed = cx + rnd.gauss(0, 48), rnd.uniform(28, 74), rnd.randrange(10 ** 6)
                for xx in (x, x - TW, x + TW):
                    _tuft(s, xx, h + 6, hgt, ((34, 68, 34), (42, 80, 38), (54, 94, 44)), random.Random(seed), 0.14, 8)
        small = pygame.transform.smoothscale(s, (TW // 3, h // 3))      # slightly out of focus
        return pygame.transform.smoothscale(small, (TW, h))

    def _puffs(self):
        """Dust puffs: growing and fading stages."""
        out = []
        for v in range(3):
            rnd = random.Random(50 + v)
            blobs = [(rnd.gauss(0, 0.30), rnd.gauss(0, 0.22), rnd.uniform(0.28, 0.5)) for _ in range(9)]
            stages = []
            for i in range(10):
                k = i / 9
                r = int(lerp(3.0, 10.5, k ** 0.7) * CK)
                n = 40
                s = pygame.Surface((n, n), pygame.SRCALPHA)
                s.fill((206, 174, 130, 0))
                for dy, col in ((0.10, (168, 132, 92)), (-0.04, (222, 192, 148))):
                    for x, y, rr in blobs:
                        pygame.draw.circle(s, (*col, 255), (n / 2 + x * n * 0.42, n / 2 + (y + dy) * n * 0.42), rr * n * 0.40)
                s = pygame.transform.smoothscale(pygame.transform.smoothscale(s, (9, 9)), (2 * r, 2 * r))
                s.fill((255, 255, 255, int(150 * (1 - k) ** 1.2)), special_flags=pygame.BLEND_RGBA_MULT)
                stages.append(s)
            out.append(stages)
        return out


def _soft_shadow(w, h, a):
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    for i in range(6):
        k = i / 6
        pygame.draw.ellipse(s, (46, 28, 20, int(a * (i + 1) / 6)), (w * k * 0.16, h * k * 0.3, w * (1 - k * 0.32), h * (1 - k * 0.6)))
    return s


class HDChase(ModernChase):
    HS = 0.72           # rider and saddle horse: design unit -> world unit
    TS = 0.74           # draught horses
    LANE = 161          # the wagon runs on the far side of the road, the rider and the obstacles on the near side

    def __init__(self, game, pfac, efac, on_done):
        super().__init__(game, pfac, efac, on_done)
        self.pfac, self.efac = pfac, efac
        cache = game.__dict__.setdefault("_chase_cache", {})

        def cached(key, fn):
            if key not in cache:
                cache[key] = fn()
            return cache[key]

        if "art" not in cache:
            if hasattr(game, "loading"):
                game.loading("Saddling the horses…")
            cache["art"] = ChaseArt(game.hd)
        self.art = cache["art"]
        N, f, e = GALLOP_N, FACTIONS[pfac], FACTIONS[efac]
        self.rider_hd = cached(("rider", pfac), lambda: [
            build_sprite(lambda p, i=i: draw_chase_rider(p, f, pfac, i / N), CHASE_RIDER_BOX, self.HS * CK) for i in range(N)])
        self.rider_jump = cached(("jump", pfac), lambda: build_sprite(lambda p: draw_chase_rider(p, f, pfac, 0.2, True), CHASE_RIDER_BOX, self.HS * CK))
        self.team_hd = cached("team", lambda: [[
            build_sprite(lambda p, i=i, c=c: draw_horse_hd(p, i / N, c, False, True, k == 1), CHASE_HORSE_BOX, self.TS * CK) for i in range(N)]
            for k, (_, _, c, _) in enumerate(TEAM)])
        self.body_hd = cached(("wagon", efac), lambda: build_sprite(lambda p: draw_wagon_body(p, e, efac), WAGON_BODY_BOX, CK))
        self.wheel_hd = cached("wheels", lambda: [[
            build_sprite(lambda p, i=i, r=r, n=n: draw_wheel_hd(p, r, i / 6 * 2 * math.pi / n, n), (-r - 0.6, -r - 0.6, r + 0.6, r + 0.6), CK) for i in range(6)]
            for _, r, n in WHEELS])
        self.obst_hd = cached("obst", lambda: {k: build_sprite(fn, box, CK) for k, (fn, box) in OBST_DRAW.items()})
        self.shadows = cached("shadows", lambda: {"rider": _soft_shadow(46 * CK, 6 * CK, 120), "wagon": _soft_shadow(66 * CK, 8 * CK, 140),
                                                  "team": _soft_shadow(46 * CK, 6 * CK, 120), "obst": _soft_shadow(32 * CK, 5 * CK, 110)})
        self.icon_hd = cached(("icon", efac), self._make_icon)
        self.hi = None
        self.sky_hi = None
        self.rf = 0.0
        self.puffs = []             # [world x, y, vx, vy, age, life, variant]
        self.puff_t = 0.0
        self.air = False
        self.dropped = {}           # barrel -> time when it fell off the wagon

    def _make_icon(self):
        s = pygame.Surface((118 * CK, 54 * CK), pygame.SRCALPHA)
        self._draw_wagon(s, 44 * CK, 51 * CK, 0.0, 0.0, False)
        return s.subsurface(s.get_bounding_rect()).copy()

    def _puff(self, x, y, vx, vy, life):
        self.puffs.append([x, y, vx, vy, 0.0, life * random.uniform(0.8, 1.2), random.randrange(3)])

    def update(self, dt):
        super().update(dt)
        for p in self.puffs:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[4] += dt
        self.puffs = [p for p in self.puffs if p[4] < p[5]]
        if self.state != "run":
            return
        for o in self.obs:
            if o[1] == "barrel":
                self.dropped.setdefault(id(o), self.t)
        self.rf += dt * (6 + 16 * clamp(self.speed / 112, 0, 1.2))
        air = self.py > 0
        if self.air and not air:                                   # landing
            for _ in range(7):
                self._puff(self.px + random.uniform(-14, 16), 163, random.uniform(-6, 26), random.uniform(-9, -2), 0.7)
        self.air = air
        self.puff_t -= dt
        if self.puff_t <= 0:
            self.puff_t = 0.055
            if not air and random.random() < 0.35 + self.speed / 160:
                self._puff(self.px - 12 + random.uniform(-4, 4), 163, self.speed * 0.25, random.uniform(-9, -3), 0.65)
            if self.wx - self.px < 330:
                self._puff(self.wx - 24 + random.uniform(-5, 3), 160, self.wspeed * 0.3, random.uniform(-9, -3), 0.8)
                if random.random() < 0.5:
                    self._puff(self.wx + 36 + random.uniform(-4, 4), 160, self.wspeed * 0.3, random.uniform(-7, -2), 0.6)

    def _draw_wagon(self, hi, x, gy, t, dist, moving=True):
        """x, gy: ground point of the wagon in HD pixels."""
        N = GALLOP_N
        ph = t * 1.9
        jolt = int(round((math.sin(t * 17) * 0.35 + math.sin(t * 29 + 1) * 0.25) * CK)) if moving else 0
        if moving:
            hi.blit(self.shadows["wagon"], (x - 40 * CK, gy - 4 * CK))
            hi.blit(self.shadows["team"], (x + 27 * CK, gy - 3 * CK))
        body, (bx, by) = self.body_hd
        hand = (x + 26.7 * CK, gy - 31 * CK + jolt)
        for k, (hx, hy, _, off) in enumerate(TEAM):
            img, (ax, ay) = self.team_hd[k][int((ph + off) % 1 * N) % N]
            if k == 1:                                             # pole between the two horses
                pygame.draw.line(hi, (52, 34, 22), (x + 16 * CK, gy - 10 * CK), (x + 60 * CK, gy - 14 * CK), CK + 2)
                pygame.draw.line(hi, (112, 74, 42), (x + 16 * CK, gy - 10 * CK - 1), (x + 60 * CK, gy - 14 * CK - 1), CK - 2)
            hi.blit(img, (x + hx * CK - ax, gy + hy * CK - ay))
            back = (x + (hx + 5.6) * CK, gy + (hy - 21.4) * CK)     # reins, sagging a little
            mid = ((hand[0] + back[0]) / 2, (hand[1] + back[1]) / 2 + 2.2 * CK)
            pts = [tuple((1 - u) ** 2 * a + 2 * u * (1 - u) * b + u * u * c for a, b, c in zip(hand, mid, back)) for u in (i / 8 for i in range(9))]
            pygame.draw.lines(hi, (58, 36, 24), False, pts, 2)
            if k == 1:                                             # trace chain to the wagon
                pygame.draw.line(hi, (52, 40, 34), (x + (hx - 12.4) * CK, gy - 15 * CK), (x + 17 * CK, gy - 10 * CK), 3)
        # far wheels
        for (wx, r, n), sprs in zip(WHEELS, self.wheel_hd):
            img, (ax, ay) = sprs[int((dist / r + 0.3) / (2 * math.pi / n) % 1 * 6) % 6]
            far = self.__dict__.setdefault("_farw", {})
            key = id(img)
            if key not in far:
                d = img.copy()
                d.fill((110, 100, 100, 255), special_flags=pygame.BLEND_RGBA_MULT)
                far[key] = d
            hi.blit(far[key], (x + (wx + 3.2) * CK - ax, gy - (r + 1.8) * CK - ay))
        hi.blit(body, (x - bx, gy - by + jolt))
        for (wx, r, n), sprs in zip(WHEELS, self.wheel_hd):
            img, (ax, ay) = sprs[int((dist / r) / (2 * math.pi / n) % 1 * 6) % 6]
            hi.blit(img, (x + wx * CK - ax, gy - r * CK - ay))

    def _draw_obstacle(self, hi, o, ox, sx):
        img, _ = self.obst_hd[o[1]]
        fw, fh = self.osp[o[1]].get_size()
        x, y = int(ox * CK) + sx, (self.GROUND + 4) * CK
        shw = int((fw + 6) * CK)
        hi.blit(pygame.transform.scale(self.shadows["obst"], (shw, 5 * CK)), (x - 2 * CK, y - 3 * CK))
        lift = 0
        if o[1] == "barrel":                                        # tumbles off the tail of the wagon
            age = self.t - self.dropped.get(id(o), -9.0)
            if self.state == "run" and age < 0.75:
                u = age / 0.45
                lift = int((14 * (1 - u * u) if u < 1 else 3.2 * math.sin(math.pi * (age - 0.45) / 0.3)) * CK)
                img = pygame.transform.rotozoom(img, -90 * min(1.0, u) + 90 if u < 1 else 0, 1)
        if o[2]:                                                    # knocked over
            img = pygame.transform.rotozoom(img, -11, 1)
        hi.blit(img, (x + (fw * CK - img.get_width()) // 2, y - lift - img.get_height() + 1))

    def draw_hi(self, hi):
        art = self.art
        hw, hh = hi.get_size()
        cam = self.px
        sx = int(random.uniform(-2, 2) * CK) if self.shake > 0 else 0
        if self.sky_hi is None or self.sky_hi.get_width() != hw:
            self.sky_hi = pygame.transform.scale(art.sky, (hw, art.sky.get_height())).convert(hi)
            gw = art.glow.get_width() // 2
            self.sky_hi.blit(art.glow, (art.SUN[0] * CK - gw, art.SUN[1] * CK - gw))
        hi.blit(self.sky_hi, (0, 0))

        def tiled(img, speed, y, drift=0.0):
            P = img.get_width()
            x = -(int(cam * CK * speed + drift) % P)
            while x < hw:
                hi.blit(img, (x, y))
                x += P

        tiled(art.clouds, 0.04, 0, pygame.time.get_ticks() * 0.006)
        tiled(art.far[0], 0.08, art.far[1])
        tiled(art.hills[0], 0.18, art.hills[1])
        tiled(art.mid[0], 0.38, art.mid[1])
        tiled(art.meadow[0], 0.7, art.meadow[1] * CK)
        tiled(art.road[0], 1.0, (self.GROUND - 4) * CK - art.road[1])
        # wagon; a barrel that has just fallen off is still behind it
        gap = self.wx - self.px
        wxs = self.RX + gap
        shown = [(o, o[0] - cam + self.RX) for o in self.obs if -40 < o[0] - cam + self.RX < hw / CK + 40]
        late = []
        for o, ox in shown:
            if o[1] == "barrel" and ox > wxs - 44:
                self._draw_obstacle(hi, o, ox, sx)
            else:
                late.append((o, ox))
        if wxs < hw / CK + 60:
            self._draw_wagon(hi, int(wxs * CK) + sx, self.LANE * CK, self.t, self.wx)
        for o, ox in late:
            self._draw_obstacle(hi, o, ox, sx)
        # rider
        air = self.py > 0
        img, (ax, ay) = self.rider_jump if air else self.rider_hd[int(self.rf / 8 * GALLOP_N) % GALLOP_N]
        k = 1 - min(0.5, self.py / 90)
        shs = self.shadows["rider"]
        sh = pygame.transform.scale(shs, (int(shs.get_width() * k), int(shs.get_height() * k)))
        sh.set_alpha(int(255 * k))
        gy = (self.GROUND + 4) * CK
        hi.blit(sh, (self.RX * CK - sh.get_width() // 2 + sx, gy - sh.get_height() // 2))
        ang = 13 * clamp(self.vy / self.JUMP_V, -1, 1) if air else 0.0
        if self.stumble > 0:
            ang -= 11 * math.sin(math.pi * clamp(self.stumble / 0.8, 0, 1))
        x, y = self.RX * CK + sx, gy - int(self.py * CK)
        if abs(ang) > 0.5:                                          # rotated around the belly of the horse
            piv = pygame.Vector2(ax, ay - 20 * self.HS * CK)
            ctr = pygame.Vector2(img.get_rect().center)
            r = pygame.transform.rotozoom(img, ang, 1)
            c = pygame.Vector2(x, y - 20 * self.HS * CK) + (ctr - piv).rotate(-ang)
            hi.blit(r, r.get_rect(center=(int(c.x), int(c.y))))
        else:
            hi.blit(img, (int(x - ax), int(y - ay)))
        # dust
        for px, py, _, _, age, life, v in self.puffs:
            p = art.puffs[v][min(9, int(age / life * 10))]
            hi.blit(p, ((px - cam + self.RX) * CK - p.get_width() / 2 + sx, py * CK - p.get_height() * 0.62))
        fg, up = art.fg
        tiled(fg, 1.0, 173 * CK - up)
        tiled(art.near, 1.45, hh - art.near.get_height())
        if wxs >= hw / CK + 40:                                      # the wagon is out of sight
            t = (self.t * 3) % 1
            for k in range(3):
                x = hw - 24 * CK + k * 6 * CK + int(t * 2 * CK)
                for d, col in ((2, (60, 40, 20)), (0, (255, 214, 110))):
                    pygame.draw.polygon(hi, col, [(x + d, (self.GROUND - 40) * CK + d), (x + 4 * CK + d, (self.GROUND - 36) * CK + d), (x + d, (self.GROUND - 32) * CK + d)])

    def draw(self, screen):
        g = self.game
        s = g.s
        sw, sh = screen.get_size()
        HW, HH = W * CK, H * CK
        hw = max(HW, int(round(HH * sw / sh)))
        if self.hi is None or self.hi.get_width() != hw:
            self.hi = opaque_surface((hw, HH))
        self.draw_hi(self.hi)
        k = min(sw / hw, sh / HH)
        size = (int(hw * k), int(HH * k))
        img = self.hi if size == self.hi.get_size() else pygame.transform.smoothscale(self.hi, size)
        if img.get_height() < sh:
            screen.fill(self.art.sky.get_at((0, 0)), (0, 0, sw, sh // 2))
            screen.fill((26, 52, 28), (0, sh // 2, sw, sh - sh // 2))
        screen.blit(img, ((sw - img.get_width()) // 2, (sh - img.get_height()) // 2))
        mouse = pygame.mouse.get_pos()
        # HUD
        r = pygame.Rect(0, 0, int(780 * s), int(70 * s))
        r.midtop = (sw // 2, int(16 * s))
        gold_panel(g, screen, r, 230)
        serif_text(g, screen, "Wagon Chase", (r.x + int(24 * s), r.centery), 20, GOLD_LITE, True, "midleft")
        x = r.x + int(200 * s)
        g.text(screen, "Stamina", (x, r.y + int(14 * s)), 11, (200, 204, 216))
        br = pygame.Rect(x, r.y + int(34 * s), int(150 * s), int(12 * s))
        pygame.draw.rect(screen, (10, 14, 22), br.inflate(4, 4), border_radius=br.h)
        bar(screen, br, self.stam, (236, 196, 96) if self.stam > 0.3 else (210, 80, 60), (255, 255, 255, 18))
        pygame.draw.rect(screen, GOLD_EDGE, br.inflate(4, 4), 1, border_radius=br.h)
        x += int(178 * s)
        gap = self.wx - self.px
        g.text(screen, "Distance", (x, r.y + int(14 * s)), 11, (200, 204, 216))
        tr = pygame.Rect(x, r.y + int(46 * s), int(210 * s), int(4 * s))
        pygame.draw.rect(screen, (90, 74, 50), tr, border_radius=2)
        k2 = clamp((gap - 24) / 300, 0, 1)
        fl = flag_art(self.pfac, int(22 * s), int(15 * s), False)
        screen.blit(fl, (tr.x - fl.get_width() // 2, tr.centery - fl.get_height() // 2))
        wimg = self.icon_hd
        wi = g.__dict__.setdefault("_chase_icon", {}).get((self.efac, round(s, 2)))
        if wi is None:
            hgt = int(17 * s)
            wi = pygame.transform.smoothscale(wimg, (int(wimg.get_width() * hgt / wimg.get_height()), hgt))
            g._chase_icon[(self.efac, round(s, 2))] = wi
        screen.blit(wi, (int(tr.x + tr.w * k2) - wi.get_width() // 2, tr.centery - wi.get_height() + int(6 * s)))
        g.text(screen, f"{int(max(0, gap - 24))} m", (tr.right + int(30 * s), tr.centery), 15, PARCH, True, "midleft")
        left = max(0, 35 - self.t) if self.state == "run" else 35
        serif_text(g, screen, f"{int(left)} s", (r.right - int(24 * s), r.centery), 22, PARCH if left > 8 else (240, 110, 90), True, "midright")
        if self.state == "intro":
            c = pygame.Rect(0, 0, int(560 * s), int(210 * s))
            c.center = (sw // 2, int(sh * 0.45))
            gold_panel(g, screen, c, 236)
            tt = fancy_title(g, "GIVE CHASE!", 46)
            screen.blit(tt, tt.get_rect(midtop=(c.centerx, c.y + int(12 * s))))
            ornament_rule(g, screen, c.centerx, c.y + int(12 * s) + tt.get_height() + int(4 * s), int(150 * s))
            for i, (keys, desc) in enumerate(((("Right", "D", "Right mouse"), "gallop — uses the horse's stamina"),
                                              (("Space", "Up", "Left mouse"), "jump over obstacles"))):
                y = c.y + int(118 * s) + i * int(38 * s)
                xx = c.x + int(44 * s)
                for kk in keys:
                    xx += keycap(g, screen, kk, xx, y) + int(6 * s)
                g.text(screen, desc, (xx + int(10 * s), y), 14, PARCH, False, "midleft")
        if self.state == "end":
            c = pygame.Rect(0, 0, int(500 * s), int(210 * s))
            c.center = (sw // 2, int(sh * 0.45))
            gold_panel(g, screen, c, 236)
            tt = fancy_title(g, "CAUGHT IT!" if self.gold else "IT GOT AWAY…", 40)
            if not self.gold:
                tt = tt.copy()
                tt.fill((205, 210, 228, 255), special_flags=pygame.BLEND_RGBA_MULT)
            screen.blit(tt, tt.get_rect(midtop=(c.centerx, c.y + int(14 * s))))
            y = c.y + int(14 * s) + tt.get_height() + int(4 * s)
            ornament_rule(g, screen, c.centerx, y, int(140 * s))
            serif_text(g, screen, f"Loot: {self.gold} gold" if self.gold else "The wagon reached the hills.",
                       (c.centerx, y + int(14 * s)), 16, PARCH, False, "midtop", italic=True)
            if self.t > 1.5:
                self.cont.rect = pygame.Rect(0, 0, serif(g, 16).size(self.cont.label)[0] + int(60 * s), int(42 * s))
                self.cont.rect.midbottom = (c.centerx, c.bottom - int(26 * s))
                fancy_button(g, screen, self.cont, mouse, size=16)


# hooking in the HD classes (the modern module and the engine use these names)
BattleScene = HDBattle
ModernMap = HDMap
TitleScene = HDTitle
EndScene = HDEnd
ModernAudio = HDAudio
ChaseScene = HDChase


if __name__ == "__main__":
    HDGame().run()
    sys.exit(0)
