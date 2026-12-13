#!/usr/bin/env python3
"""Generate the SVG panels used by the profile README.

All copy lives in CONTENT below. Edit it, then run:

    pip install -r scripts/requirements.txt
    python scripts/build.py

Text is converted to vector outlines (Space Grotesk, Inter, IBM Plex Mono),
so the SVGs render identically everywhere without web fonts. Fonts are
downloaded once into scripts/.fonts (git-ignored). Output goes to assets/.
Nothing here runs on GitHub; the generated SVGs are committed.
"""
from __future__ import annotations

import io
import re
import sys
import urllib.request
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
ICONS = ASSETS / "icons"
FONT_DIR = Path(__file__).resolve().parent / ".fonts"

# Pinned, OFL-licensed font sources.
FONTS = {
    "d": ("SpaceGrotesk-Bold.woff2",
          "https://cdn.jsdelivr.net/npm/@fontsource/space-grotesk@5.2.10/files/space-grotesk-latin-700-normal.woff2"),
    "r": ("Inter-Regular.woff2", "https://cdn.jsdelivr.net/gh/rsms/inter@v4.1/docs/font-files/Inter-Regular.woff2"),
    "s": ("Inter-SemiBold.woff2", "https://cdn.jsdelivr.net/gh/rsms/inter@v4.1/docs/font-files/Inter-SemiBold.woff2"),
    "m": ("IBMPlexMono-Medium.woff2",
          "https://cdn.jsdelivr.net/npm/@ibm/plex-mono@2.5.0/fonts/complete/woff2/IBMPlexMono-Medium.woff2"),
    "M": ("IBMPlexMono-SemiBold.woff2",
          "https://cdn.jsdelivr.net/npm/@ibm/plex-mono@2.5.0/fonts/complete/woff2/IBMPlexMono-SemiBold.woff2"),
}

# --------------------------------------------------------------------------
# Design tokens
# --------------------------------------------------------------------------
LAVENDER, LIME, PEACH = "#A9A0FF", "#D4EF83", "#FFB996"
SKY, BUTTER, PINK = "#8ECAF4", "#F7D96B", "#F4A9CA"
OFFWHITE, INK, GRAY = "#F5F0E6", "#141414", "#B7B7B7"

THEMES = {
    # Section panels are transparent and sit on GitHub's own page background.
    "dark": dict(text=OFFWHITE, muted=GRAY, rule="#4A4A4A", shadow=OFFWHITE),
    # #B7B7B7 is too light for text on white, so light mode uses a darker neutral.
    "light": dict(text=INK, muted="#55524C", rule="#D6D0C4", shadow=INK),
}
INK_SOFT = "#2E2B27"  # secondary text on pastel / off-white surfaces

LAYOUTS = {"desktop": 880, "mobile": 440}

# --------------------------------------------------------------------------
# Content
# --------------------------------------------------------------------------
CONTENT = {
    "role": "SOFTWARE ENGINEER",
    "name": ["Imam", "Albana."],
    "subtitle": "Software Development & Infrastructure",
    "status": "Open to Work",
    "location": "Indonesia",
    "linkedin": ("LinkedIn", "linkedin.com/in/imamalbana"),
    "email": ("Email", "imamalbana123@gmail.com"),
    "about": {
        "label": ("01", "ABOUT"), "accent": LAVENDER, "heading": "About Me.",
        "lead": "Informatics Engineering graduate interested in full-stack development, backend "
                "systems, and cloud infrastructure. Experienced in building web and mobile "
                "applications, developing REST APIs, and deploying applications.",
        "cards": [
            ("Full-Stack Development", "layers", LAVENDER),
            ("Software Architecture", "network", BUTTER),
            ("Cloud & DevOps", "cloud", SKY),
            ("Application Security", "shield-check", LIME),
        ],
    },
    "stack": {
        "label": ("02", "TECHNOLOGIES"), "accent": BUTTER, "heading": "Tech Stack.",
        "primary": [
            ("Languages", "code", LAVENDER, ["TypeScript", "JavaScript", "Python", "Dart", "SQL"]),
            ("Frontend", "app-window", PEACH, ["React", "Next.js", "Vite", "Tailwind CSS", "TanStack Query"]),
            ("Backend", "server", LIME, ["Node.js", "NestJS", "Express.js", "REST API", "OpenAPI"]),
            ("Database", "database", SKY, ["PostgreSQL", "MySQL", "Prisma"]),
            ("Cloud & DevOps", "cloud", BUTTER,
             ["Linux", "Docker", "Docker Compose", "Caddy", "Google Cloud", "Cloudflare"]),
            ("Testing & CI/CD", "flask-conical", PINK, ["Jest", "Vitest", "Supertest", "GitHub Actions", "GHCR"]),
        ],
        "secondary": [
            ("Development Tools", "wrench", GRAY, ["Git", "GitHub", "VS Code", "pnpm"]),
            ("Additional Experience", "puzzle", GRAY,
             ["Flutter", "TensorFlow", "Scikit-learn", "XGBoost", "Streamlit"]),
        ],
    },
    "practices": {
        "label": ("03", "METHODOLOGY"), "accent": LIME, "heading": "Engineering Practices.",
        "lead": "Practices I apply in my personal projects.",
        "items": [
            ("Software Architecture", "blocks", LAVENDER,
             "Modular architecture, REST API design, and database modelling."),
            ("Application Security", "lock", LIME,
             "Authentication, authorization, session management, and data protection."),
            ("Software Testing", "list-checks", SKY, "Unit testing, integration testing, and automated testing."),
            ("DevOps & Deployment", "container", BUTTER,
             "Containerization, CI/CD pipelines, and application deployment."),
            ("System Maintenance", "activity", PEACH,
             "Application health monitoring, encrypted backups, and recovery."),
        ],
    },
    "ai": {
        "label": ("04", "AI-ASSISTED DEVELOPMENT"), "accent": PEACH, "heading": "AI-Assisted Development.",
        "lead": "Using AI tools to support software development, code review, testing, and technical "
                "documentation while maintaining human oversight.",
        "cards": [
            ("Context Engineering", "file-text", LAVENDER, "Project context, documentation, and agent instructions."),
            ("Spec-Driven Development", "clipboard-list", PEACH,
             "Requirements, technical specifications, and acceptance criteria."),
            ("Agentic Workflows", "bot", BUTTER,
             "AI-assisted implementation, debugging, and independent code review."),
            ("Human-in-the-Loop", "user-check", LIME, "Technical decisions, manual review, testing, and validation."),
        ],
        "workflow": [("Plan", LAVENDER), ("Implement", PEACH), ("Review", BUTTER), ("Test", SKY), ("Deploy", LIME)],
        "oversight": "HUMAN REVIEW AT EVERY STEP",
        "tools": [("Claude Code", "claudecode", PEACH), ("ChatGPT", "openai", LIME), ("Codex", "codex", LAVENDER)],
    },
    "contact": {
        "label": ("05", "CONTACT"), "accent": SKY, "heading": "Contact.",
        "lead": "Open to software engineering opportunities and collaboration.",
    },
}


# --------------------------------------------------------------------------
# Fonts and text outlines
# --------------------------------------------------------------------------
def n(v: float) -> str:
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


class Font:
    def __init__(self, key: str, path: Path):
        tt = TTFont(path)
        tt.flavor = None
        buf = io.BytesIO()
        tt.save(buf)
        data = buf.getvalue()
        self.key = key
        self.tt = TTFont(io.BytesIO(data))
        self.upem = self.tt["head"].unitsPerEm
        self.glyphs = self.tt.getGlyphSet()
        self.order = self.tt.getGlyphOrder()
        self.hb = hb.Font(hb.Face(data))
        self.cmap = self.tt.getBestCmap()

    def shape(self, text: str):
        missing = [c for c in text if ord(c) not in self.cmap]
        if missing:
            raise ValueError(f"font {self.key} lacks glyphs {missing!r} in {text!r}")
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.hb, buf, {"kern": True, "liga": True, "calt": True})
        return [(i.codepoint, p.x_advance, p.x_offset, p.y_offset)
                for i, p in zip(buf.glyph_infos, buf.glyph_positions)]

    def width(self, text: str, size: float, track: float = 0.0) -> float:
        run = self.shape(text)
        units = sum(a for _, a, _, _ in run) + track * self.upem * max(len(run) - 1, 0)
        return units * size / self.upem


def load_fonts() -> dict[str, Font]:
    FONT_DIR.mkdir(exist_ok=True)
    fonts = {}
    for key, (fname, url) in FONTS.items():
        path = FONT_DIR / fname
        if not path.exists():
            print(f"downloading {fname}")
            with urllib.request.urlopen(url, timeout=60) as r:
                path.write_bytes(r.read())
        fonts[key] = Font(key, path)
    return fonts


F: dict[str, Font] = {}


def wrap(text: str, font: str, size: float, maxw: float, track: float = 0.0) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        cand = f"{cur} {word}".strip()
        if cur and F[font].width(cand, size, track) > maxw:
            lines.append(cur)
            cur = word
        else:
            cur = cand
    if cur:
        lines.append(cur)
    return lines


def wrap_items(items: list[str], font: str, size: float, maxw: float, sep: str = "  ·  ") -> list[str]:
    """Wrap a list joined by separators, breaking only between items."""
    lines, cur = [], ""
    for item in items:
        cand = f"{cur}{sep}{item}" if cur else item
        if cur and F[font].width(cand, size) > maxw:
            lines.append(cur)
            cur = item
        else:
            cur = cand
    if cur:
        lines.append(cur)
    return lines


# --------------------------------------------------------------------------
# Icons
# --------------------------------------------------------------------------
def icon_markup(name: str) -> tuple[str, bool]:
    for folder, filled in (("lucide", False), ("brands", True)):
        p = ICONS / folder / f"{name}.svg"
        if p.exists():
            src = re.sub(r"<!--.*?-->", "", p.read_text(encoding="utf-8"), flags=re.S)
            body = re.search(r"<svg[^>]*>(.*)</svg>", src, re.S).group(1)
            body = re.sub(r"<title>.*?</title>", "", body)
            body = re.sub(r"\s+", " ", body).replace("> <", "><").strip()
            return body, filled
    raise FileNotFoundError(name)


# --------------------------------------------------------------------------
# SVG document
# --------------------------------------------------------------------------
STYLE = """
@keyframes rise{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:translateY(0)}}
.rise{animation:rise .9s cubic-bezier(.2,.7,.2,1) both}
@keyframes spin{to{transform:rotate(360deg)}}
.spin{transform-box:view-box;animation:spin 70s linear infinite}
@keyframes bob{0%,100%{transform:translate(0,0)}50%{transform:translate(0,-7px)}}
.bob{animation:bob 9s ease-in-out infinite}
@keyframes nudge{0%,100%{transform:translate(0,0)}50%{transform:translate(-3px,-3px)}}
.nudge{animation:nudge 6s ease-in-out infinite}
@keyframes breathe{0%,100%{opacity:.55;transform:scale(1)}60%{opacity:0;transform:scale(2.3)}}
.halo{transform-box:fill-box;transform-origin:center;animation:breathe 3.6s ease-in-out infinite}
@keyframes flow{to{stroke-dashoffset:-22}}
.flow{animation:flow 2.2s linear infinite}
@keyframes lift{0%,24%,100%{transform:translate(0,0)}8%,16%{transform:translate(-3px,-3px)}}
.lift{animation:lift 8s ease-in-out infinite}
@media (prefers-reduced-motion:reduce){.rise,.spin,.bob,.nudge,.halo,.flow,.lift{animation:none}}
"""


class Doc:
    def __init__(self, w: float, theme: str, title: str, desc: str):
        self.w, self.theme, self.t = w, theme, THEMES[theme]
        self.title, self.desc = title, desc
        self.parts: list[str] = []
        self.defs: dict[str, str] = {}
        self.animated = False

    def add(self, s: str):
        self.parts.append(s)

    def glyph(self, font: Font, gid: int) -> str | None:
        key = f"{font.key}{gid}"
        if key not in self.defs:
            pen = SVGPathPen(font.glyphs, ntos=lambda v: str(round(v)))
            font.glyphs[font.order[gid]].draw(pen)
            self.defs[key] = pen.getCommands()
        return key if self.defs[key] else None

    def text(self, s: str, font: str, size: float, x: float, y: float, fill: str,
             track: float = 0.0, anchor: str = "start") -> float:
        """Draw text with its baseline at y. Returns the advance width."""
        f = F[font]
        k = size / f.upem
        run = f.shape(s)
        tu = track * f.upem
        px, uses = 0.0, []
        for i, (gid, adv, xo, yo) in enumerate(run):
            g = self.glyph(f, gid)
            if g:
                yattr = f' y="{yo}"' if yo else ""
                uses.append(f'<use href="#{g}" x="{n(px + xo)}"{yattr}/>')
            px += adv + (tu if i < len(run) - 1 else 0)
        width = px * k
        if anchor == "middle":
            x -= width / 2
        elif anchor == "end":
            x -= width
        self.add(f'<g fill="{fill}" transform="translate({n(x)} {n(y)}) scale({k:.6f} {-k:.6f})">'
                 + "".join(uses) + "</g>")
        return width

    def rect(self, x, y, w, h, fill, stroke=None, sw=2.5, r=3, extra=""):
        st = f' stroke="{stroke}" stroke-width="{n(sw)}"' if stroke else ""
        inset = sw / 2 if stroke else 0
        self.add(f'<rect x="{n(x + inset)}" y="{n(y + inset)}" width="{n(w - 2 * inset)}" '
                 f'height="{n(h - 2 * inset)}" rx="{n(r)}" fill="{fill}"{st}{extra}/>')

    def block(self, x, y, w, h, fill, shadow, off=6, sw=2.5, r=3, border=INK):
        """Neobrutalist block: hard offset shadow + bordered surface."""
        self.rect(x + off, y + off, w, h, shadow, r=r)
        self.rect(x, y, w, h, fill, border, sw, r)

    def icon(self, name: str, x, y, size, color, sw=1.75):
        body, filled = icon_markup(name)
        s = size / 24
        if filled:
            self.add(f'<g transform="translate({n(x)} {n(y)}) scale({n(s)})" fill="{color}">{body}</g>')
        else:
            self.add(f'<g transform="translate({n(x)} {n(y)}) scale({n(s)})" fill="none" stroke="{color}" '
                     f'stroke-width="{n(sw / s)}" stroke-linecap="round" stroke-linejoin="round">{body}</g>')

    def open(self, cls: str = "", style: str = "", transform: str = ""):
        if cls:
            self.animated = True
        attrs = (f' class="{cls}"' if cls else "") + (f' style="{style}"' if style else "") + \
                (f' transform="{transform}"' if transform else "")
        self.add(f"<g{attrs}>")

    def close(self):
        self.add("</g>")

    def render(self, h: float) -> str:
        esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;")
        defs = "".join(f'<path id="{k}" d="{d}"/>' for k, d in self.defs.items() if d)
        style = f"<style>{STYLE.strip()}</style>" if self.animated else ""
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{n(self.w)}" height="{n(h)}" '
                f'viewBox="0 0 {n(self.w)} {n(h)}" role="img" aria-labelledby="t d">'
                f'<title id="t">{esc(self.title)}</title><desc id="d">{esc(self.desc)}</desc>'
                f"{style}<defs>{defs}</defs>" + "".join(self.parts) + "</svg>\n")


# --------------------------------------------------------------------------
# Components
# --------------------------------------------------------------------------
SH = 6  # hard shadow offset used by cards


def section_head(d: Doc, sec: dict, mobile: bool) -> float:
    """Numbered label, large heading with highlighted last word, optional lead. Returns next y."""
    t, W = d.t, d.w
    num, name = sec["label"]
    ls = 12 if mobile else 14
    d.rect(0, 14, ls, ls, sec["accent"], INK, 2, 1)
    lx = ls + 10
    lw = d.text(f"{num} / {name}", "m", 12 if mobile else 14, lx, 14 + ls - 1, t["text"], track=0.08)
    d.add(f'<line x1="{n(lx + lw + 16)}" y1="{n(14 + ls / 2)}" x2="{n(W - SH)}" y2="{n(14 + ls / 2)}" '
          f'stroke="{t["rule"]}" stroke-width="1"/>')

    size = 40 if mobile else 60
    track = -0.03
    words = sec["heading"].split()
    lines = wrap(sec["heading"], "d", size, W - SH - 30, track)
    lh = size * 1.08
    y = 14 + ls + (24 if mobile else 30) + size * 0.72
    pad = 0.16 * size
    for i, line in enumerate(lines):
        last = i == len(lines) - 1
        if last:
            head, tail = (line.rsplit(" ", 1) + [""])[:2] if " " in line else ("", line)
            x = 0.0
            if head:
                x += d.text(head, "d", size, 0, y, t["text"], track) + F["d"].width(" ", size)
            tw = F["d"].width(tail, size, track)
            bx, by = (x - pad * 0.2) if head else 0.0, y - size * 0.80
            bw, bh = tw + pad * 1.9, size * 1.02
            d.block(bx, by, bw, bh, sec["accent"], t["shadow"], off=4 if mobile else 5, sw=2.5, r=2)
            d.text(tail, "d", size, bx + pad * 0.8, y, INK, track)
        else:
            d.text(line, "d", size, 0, y, t["text"], track)
            y += lh
    y += size * 0.30
    if sec.get("lead"):
        fs, lh2 = (15.5, 24) if mobile else (19, 30)
        y += 18 if mobile else 26
        for line in wrap(sec["lead"], "r", fs, min(W - SH, 720)):
            y += fs
            d.text(line, "r", fs, 0, y, t["muted"])
            y += lh2 - fs
    return y


def header(theme: str, mobile: bool) -> str:
    c = CONTENT
    W = LAYOUTS["mobile" if mobile else "desktop"]
    d = Doc(W, theme, "Imam Albana — Software Engineer",
            f"{c['role'].title()}. {' '.join(c['name'])} {c['subtitle']}. "
            f"Status: {c['status']}. Location: {c['location']}.")
    off = 6 if mobile else 8
    cw = W - off - 2
    pad = 24 if mobile else 44

    if mobile:  # two-line name, artwork top-right
        name_size, nl1 = 62, 138
        nl2 = nl1 + name_size * 0.9
        art = dict(cx=340, cy=86, k=0.41)
    else:  # single-line name, artwork vertically centred on the right
        name_size, nl1 = 84, 170
        nl2 = nl1
        art = dict(cx=662, cy=158, k=0.82)
    sub_y = nl2 + (40 if mobile else 52)
    chip_y = sub_y + (22 if mobile else 30)
    chip_h = 32 if mobile else 38
    ch = chip_y + chip_h + pad

    # card + moving hard shadow
    d.open("nudge")
    d.rect(off, off, cw, ch, LAVENDER, r=3)
    d.close()
    d.rect(0, 0, cw, ch, OFFWHITE, INK, 3, 3)
    d.add(f'<clipPath id="cc"><rect x="3" y="3" width="{n(cw - 6)}" height="{n(ch - 6)}"/></clipPath>')

    # artwork
    k, cx, cy = art["k"], art["cx"], art["cy"]
    d.open(transform="")
    d.add('<g clip-path="url(#cc)">')
    s_off = max(4.0, 6 * k)
    # yellow semicircle (static, back)
    sx, sy, sr = cx + 92 * k, cy + 128 * k, 84 * k
    semi = f"M{n(sx - sr)} {n(sy)}A{n(sr)} {n(sr)} 0 0 1 {n(sx + sr)} {n(sy)}Z"
    d.add(f'<path d="{semi}" transform="translate({n(s_off)} {n(s_off)})" fill="{INK}"/>')
    d.add(f'<path d="{semi}" fill="{BUTTER}" stroke="{INK}" stroke-width="3" stroke-linejoin="round"/>')
    d.add(f'<line x1="{n(sx - sr - 30 * k)}" y1="{n(sy)}" x2="{n(sx + sr + 40 * k)}" y2="{n(sy)}" '
          f'stroke="{INK}" stroke-width="3"/>')
    # lavender circle (bobbing)
    cr = 92 * k
    d.open("bob")
    d.add(f'<circle cx="{n(cx + s_off)}" cy="{n(cy - 30 * k + s_off)}" r="{n(cr)}" fill="{INK}"/>')
    d.add(f'<circle cx="{n(cx)}" cy="{n(cy - 30 * k)}" r="{n(cr)}" fill="{LAVENDER}" stroke="{INK}" stroke-width="3"/>')
    d.add(f'<circle cx="{n(cx)}" cy="{n(cy - 30 * k)}" r="{n(cr * 0.55)}" fill="none" stroke="{INK}" '
          f'stroke-width="2" stroke-dasharray="3 7"/>')
    d.close()
    # peach square (slow rotation, shadow rotates in place)
    qs, qx, qy = 118 * k, cx - 70 * k, cy + 92 * k
    for dx, fill, stroke in ((s_off, INK, None), (0, PEACH, INK)):
        d.open("spin", style=f"transform-origin:{n(qx + dx)}px {n(qy + dx)}px")
        st = f' stroke="{stroke}" stroke-width="3"' if stroke else ""
        d.add(f'<rect x="{n(qx - qs / 2 + dx)}" y="{n(qy - qs / 2 + dx)}" width="{n(qs)}" height="{n(qs)}" '
              f'transform="rotate(14 {n(qx + dx)} {n(qy + dx)})" fill="{fill}"{st}/>')
        d.close()
    d.add(f'<circle cx="{n(qx)}" cy="{n(qy)}" r="{n(9 * k + 1)}" fill="{INK}"/>')
    d.add("</g>")
    d.close()

    # text
    d.open("rise")
    rs = 11.5 if mobile else 13
    rw = F["m"].width(c["role"], rs, 0.12)
    rh = 28 if mobile else 34
    d.rect(pad, pad, rw + 26, rh, LIME, INK, 2, 2)
    d.text(c["role"], "m", rs, pad + 13, pad + rh / 2 + rs * 0.36, INK, 0.12)
    d.close()
    if mobile:
        for i, (part, base) in enumerate(zip(c["name"], (nl1, nl2))):
            d.open("rise", style=f"animation-delay:{.12 * (i + 1):.2f}s")
            d.text(part, "d", name_size, pad - name_size * 0.04, base, INK, -0.04)
            d.close()
    else:
        d.open("rise", style="animation-delay:.15s")
        d.text(" ".join(c["name"]), "d", name_size, pad - name_size * 0.04, nl1, INK, -0.04)
        d.close()
    d.open("rise", style="animation-delay:.36s")
    d.text(c["subtitle"], "r", 15.5 if mobile else 21, pad, sub_y, INK_SOFT)
    d.close()

    d.open("rise", style="animation-delay:.48s")
    fs = 13.5 if mobile else 15
    tw = F["s"].width(c["status"], fs)
    dot_x = pad + (16 if mobile else 19)
    cyc = chip_y + chip_h / 2
    cwid = tw + (42 if mobile else 50)
    d.rect(pad, chip_y, cwid, chip_h, "#FFFFFF", INK, 2, 2)
    d.add(f'<circle class="halo" opacity="0" cx="{n(dot_x)}" cy="{n(cyc)}" r="5" fill="{LIME}" stroke="{INK}" stroke-width="1.5"/>')
    d.add(f'<circle cx="{n(dot_x)}" cy="{n(cyc)}" r="5" fill="{LIME}" stroke="{INK}" stroke-width="2"/>')
    d.text(c["status"], "s", fs, dot_x + 13, cyc + fs * 0.36, INK)
    lx = pad + cwid + (14 if mobile else 20)
    isz = 16 if mobile else 18
    d.icon("map-pin", lx, cyc - isz / 2, isz, INK, 1.8)
    d.text(c["location"], "r", fs, lx + isz + 6, cyc + fs * 0.36, INK)
    d.close()
    return d.render(ch + off + 14)


def button(theme: str, kind: str, big: bool, scale: float = 1.0) -> str:
    label, detail = CONTENT[kind]
    fill = SKY if kind == "linkedin" else PEACH
    t = THEMES[theme]
    d = Doc(0, theme, f"{label}: {detail}", f"Open {label} — {detail}")
    off = 5
    if big:
        w, h = 340, 76
        d.block(0, 0, w, h, fill, t["shadow"], off)
        d.text(label, "s", 18, 20, 33, INK)
        d.text(detail, "m", 13, 20, 56, INK_SOFT)
        d.icon("arrow-up-right", w - 42, 20, 22, INK, 2)
    else:
        tw = F["s"].width(label, 16)
        w, h = tw + 66, 46
        d.block(0, 0, w, h, fill, t["shadow"], off)
        icon = "mail" if kind == "email" else "arrow-up-right"
        d.text(label, "s", 16, 18, 29, INK)
        d.icon(icon, w - 36, 14, 18, INK, 2)
    d.w = w + off + 1
    svg = d.render(h + off + 1)
    if scale != 1.0:  # same drawing, smaller intrinsic size (viewBox unchanged)
        vw, vh = w + off + 1, h + off + 1
        svg = svg.replace(f'width="{n(vw)}" height="{n(vh)}"', f'width="{n(vw * scale)}" height="{n(vh * scale)}"', 1)
    return svg


def about(theme: str, mobile: bool) -> str:
    sec = CONTENT["about"]
    W = LAYOUTS["mobile" if mobile else "desktop"]
    d = Doc(W, theme, "01 / About — About Me",
            sec["lead"] + " Focus areas: " + ", ".join(x[0] for x in sec["cards"]) + ".")
    y = section_head(d, sec, mobile) + (26 if mobile else 36)
    gap = 16 if mobile else 24
    cw = (W - SH - gap) / 2
    chh = 112 if mobile else 124
    for i, (title, icon, color) in enumerate(sec["cards"]):
        x = (i % 2) * (cw + gap)
        cy = y + (i // 2) * (chh + gap)
        d.block(x, cy, cw, chh, color, d.t["shadow"], SH)
        d.icon(icon, x + 18, cy + 18, 22 if mobile else 26, INK, 1.8)
        d.text(f"0{i + 1}", "m", 12 if mobile else 13, x + cw - 16, cy + 32, INK_SOFT, 0.06, "end")
        fs = 15.5 if mobile else 20
        lines = wrap(title, "s", fs, cw - 36)
        by = cy + chh - (18 if mobile else 22)
        for j, line in enumerate(reversed(lines)):
            d.text(line, "s", fs, x + 18, by - j * fs * 1.25, INK)
    y += 2 * chh + gap + SH + (34 if mobile else 44)
    return d.render(y)


def stack(theme: str, mobile: bool) -> str:
    sec = CONTENT["stack"]
    W = LAYOUTS["mobile" if mobile else "desktop"]
    allcats = sec["primary"] + sec["secondary"]
    d = Doc(W, theme, "02 / Technologies — Tech Stack",
            " ".join(f"{c[0]}: {', '.join(c[3])}." for c in allcats))
    t = d.t
    y = section_head(d, sec, mobile) + (28 if mobile else 40)
    cols = 1 if mobile else 2
    gap = 48
    colw = (W - SH) if mobile else (W - SH - gap) / 2
    sq = 30 if mobile else 34
    tx = sq + (14 if mobile else 16)
    fs_t, fs_b, lh = (16.5, 15.5, 24) if mobile else (18, 16, 26)
    sep = "\u2002·\u2002"  # en spaces around a middle dot

    def items_line(line, x, y):
        # technology names in primary text colour, separators in neutral gray
        for k, item in enumerate(line.split(sep)):
            if k:
                x += d.text(sep, "r", fs_b, x, y, GRAY)
            x += d.text(item, "r", fs_b, x, y, t["text"])

    def grid(cats, y, muted_titles=False):
        wrapped = [wrap_items(c[3], "r", fs_b, colw - tx, sep) for c in cats]
        # two columns share a uniform row height; the single mobile column fits each row to its content
        def row_h(lines):
            return (sq + 14) + (lines - 1) * lh + (26 if mobile else 30)
        uniform = row_h(max(len(w) for w in wrapped))
        heights = [row_h(len(w)) if mobile else uniform for w in wrapped]
        for i, ((title, icon, color, _), lines) in enumerate(zip(cats, wrapped)):
            x = (i % cols) * (colw + gap)
            ry = y + (sum(heights[:i]) if mobile else (i // cols) * uniform)
            rh = heights[i]
            d.rect(x, ry, sq, sq, color, INK, 2, 2)
            d.icon(icon, x + (sq - 18) / 2, ry + (sq - 18) / 2, 18, INK, 1.9)
            d.text(title, "s", fs_t, x + tx, ry + fs_t * 0.95, t["muted"] if muted_titles else t["text"])
            for j, line in enumerate(lines):
                items_line(line, x + tx, ry + sq + 10 + j * lh)
            ly = ry + rh - 14
            d.add(f'<line x1="{n(x)}" y1="{n(ly)}" x2="{n(x + colw)}" y2="{n(ly)}" stroke="{color}" '
                  f'stroke-width="2"/>')
        return y + (sum(heights) if mobile else ((len(cats) + cols - 1) // cols) * uniform)

    y = grid(sec["primary"], y)
    y += 18 if mobile else 26
    d.text("ALSO", "m", 11.5 if mobile else 12.5, 0, y, t["muted"], 0.12)
    y += 22 if mobile else 26
    y = grid(sec["secondary"], y)
    return d.render(y + (20 if mobile else 30))


def practices(theme: str, mobile: bool) -> str:
    sec = CONTENT["practices"]
    W = LAYOUTS["mobile" if mobile else "desktop"]
    d = Doc(W, theme, "03 / Methodology — Engineering Practices",
            sec["lead"] + " " + " ".join(f"{a}: {c}" for a, _, _, c in sec["items"]))
    t = d.t
    y = section_head(d, sec, mobile) + (22 if mobile else 32)
    sq = 40 if mobile else 46
    if mobile:
        tx, dx, dw, fs_t, fs_b, lh = sq + 16, sq + 16, W - SH - sq - 16, 16, 14.5, 22
    else:
        tx, dx, fs_t, fs_b, lh = sq + 20, 318, 18.5, 16, 25
        dw = W - SH - dx
    wrapped = [wrap(c, "r", fs_b, dw) for *_, c in sec["items"]]
    rows = max(len(w) for w in wrapped)
    top = 14
    if mobile:
        heights = [top + fs_t + 8 + len(w) * lh + 10 for w in wrapped]
    else:
        heights = [max(top * 2 + sq, top + 30 + (rows - 1) * lh + 20)] * len(wrapped)
    ys = [y + sum(heights[:i]) for i in range(len(heights))]
    d.add(f'<line x1="0" y1="{n(y)}" x2="{n(W - SH)}" y2="{n(y)}" stroke="{t["rule"]}" stroke-width="1"/>')
    for i, ((title, icon, color, _), lines) in enumerate(zip(sec["items"], wrapped)):
        ry, rh = ys[i], heights[i]
        d.block(0, ry + top, sq, sq, color, t["shadow"], 3, 2, 2)
        d.icon(icon, (sq - 22) / 2, ry + top + (sq - 22) / 2, 22, INK, 1.9)
        if mobile:
            d.text(title, "s", fs_t, tx, ry + top + fs_t, t["text"])
            for j, line in enumerate(lines):
                d.text(line, "r", fs_b, dx, ry + top + fs_t + 8 + fs_b + j * lh, t["muted"])
        else:
            base = ry + top + sq / 2 + 6
            d.text(title, "s", fs_t, tx, base, t["text"])
            for j, line in enumerate(lines):
                d.text(line, "r", fs_b, dx, base + j * lh, t["muted"])
        ly = ry + rh
        d.add(f'<line x1="0" y1="{n(ly)}" x2="{n(W - SH)}" y2="{n(ly)}" stroke="{t["rule"]}" stroke-width="1"/>')
    return d.render(y + sum(heights) + (30 if mobile else 40))


def ai(theme: str, mobile: bool) -> str:
    sec = CONTENT["ai"]
    W = LAYOUTS["mobile" if mobile else "desktop"]
    d = Doc(W, theme, "04 / AI-Assisted Development",
            sec["lead"] + " " + " ".join(f"{a}: {c}" for a, _, _, c in sec["cards"]))
    y = section_head(d, sec, mobile) + (26 if mobile else 36)
    gap = 16 if mobile else 24
    cols = 1 if mobile else 2
    cw = (W - SH) if mobile else (W - SH - gap) / 2
    fs_t, fs_b, lh = (16, 14.5, 21) if mobile else (18, 15, 22)
    wrapped = [wrap(c, "r", fs_b, cw - 40) for *_, c in sec["cards"]]
    rows = max(len(w) for w in wrapped)
    chh = 62 + rows * lh + 4
    for i, ((title, icon, color, _), lines) in enumerate(zip(sec["cards"], wrapped)):
        x = (i % cols) * (cw + gap)
        cy = y + (i // cols) * (chh + gap)
        d.block(x, cy, cw, chh, color, d.t["shadow"], SH)
        d.icon(icon, x + 20, cy + 20, 22, INK, 1.9)
        d.text(title, "s", fs_t, x + 52, cy + 37, INK)
        for j, line in enumerate(lines):
            d.text(line, "r", fs_b, x + 20, cy + 68 + j * lh, INK_SOFT)
    nrows = (len(sec["cards"]) + cols - 1) // cols
    y += nrows * chh + (nrows - 1) * gap + SH + (24 if mobile else 30)
    return d.render(y)


def workflow(theme: str, mobile: bool) -> str:
    sec = CONTENT["ai"]
    W = LAYOUTS["mobile" if mobile else "desktop"]
    steps = sec["workflow"]
    d = Doc(W, theme, "Development workflow: " + " → ".join(s for s, _ in steps),
            "Plan, Implement, Review, Test, Deploy, with human review at every step.")
    t = d.t
    off = 6
    pw = W - off - 2
    pad = 18 if mobile else 30
    ns = 52 if mobile else 58
    top = 56 if mobile else 70
    lab_y = top + ns + (28 if mobile else 32)
    br_y = lab_y + (26 if mobile else 30)
    ph = br_y + (46 if mobile else 54)
    d.block(0, 0, pw, ph, OFFWHITE, PEACH, off, 3, 3)
    d.text("DEVELOPMENT WORKFLOW", "m", 13, pad, pad + 14, INK, 0.1)

    span = pw - 2 * pad - ns
    xs = [pad + ns / 2 + i * span / (len(steps) - 1) for i in range(len(steps))]
    cy = top + ns / 2
    # connectors: solid base + animated dashes + arrowhead
    for a, b in zip(xs, xs[1:]):
        x1, x2 = a + ns / 2 + (4 if mobile else 6), b - ns / 2 - (9 if mobile else 10)
        d.add(f'<line x1="{n(x1)}" y1="{n(cy)}" x2="{n(x2)}" y2="{n(cy)}" stroke="{INK}" stroke-width="2" '
              f'stroke-dasharray="6 5" class="flow"/>')
        d.animated = True
        d.add(f'<path d="M{n(x2 - 1)} {n(cy - 5)}L{n(x2 + 6)} {n(cy)}L{n(x2 - 1)} {n(cy + 5)}Z" fill="{INK}"/>')
    for i, ((label, color), x) in enumerate(zip(steps, xs)):
        nx, ny = x - ns / 2, top
        d.rect(nx + 4, ny + 4, ns, ns, INK, r=2)
        d.open("lift", style=f"animation-delay:{i * 1.6:.1f}s")
        d.rect(nx, ny, ns, ns, color, INK, 2.5, 2)
        d.text(f"0{i + 1}", "M", 18 if mobile else 19, x, cy + (6.5 if mobile else 7), INK, 0, "middle")
        d.close()
        d.text(label, "s", 14.5 if mobile else 15.5, x, lab_y, INK, 0, "middle")
    # human oversight bracket
    x0, x1 = xs[0], xs[-1]
    lbl = sec["oversight"]
    fs = 12 if mobile else 12.5
    isz = 16
    lw = F["m"].width(lbl, fs, 0.08) + isz + 8
    mid = (x0 + x1) / 2
    g0, g1 = mid - lw / 2 - 12, mid + lw / 2 + 12
    path = (f"M{n(x0)} {n(br_y - 8)}V{n(br_y)}H{n(g0)}M{n(g1)} {n(br_y)}H{n(x1)}V{n(br_y - 8)}")
    d.add(f'<path d="{path}" fill="none" stroke="{INK}" stroke-width="2"/>')
    d.icon("user-check", mid - lw / 2, br_y - isz / 2, isz, INK, 2)
    d.text(lbl, "m", fs, mid - lw / 2 + isz + 8, br_y + fs * 0.36, INK, 0.08)
    return d.render(ph + off + 2)


def tools(theme: str, mobile: bool) -> str:
    sec = CONTENT["ai"]
    W = LAYOUTS["mobile" if mobile else "desktop"]
    d = Doc(W, theme, "AI tools", "AI tools: " + ", ".join(x[0] for x in sec["tools"]) + ".")
    t = d.t
    d.text("AI TOOLS", "m", 13 if mobile else 12.5, 0, 34, t["muted"], 0.12)
    y = 50 if mobile else 54
    gap = 12 if mobile else 20
    tw = (W - SH - gap * (len(sec["tools"]) - 1)) / len(sec["tools"])
    th = 88 if mobile else 64
    for i, (name, icon, color) in enumerate(sec["tools"]):
        x = i * (tw + gap)
        d.block(x, y, tw, th, color, t["shadow"], 5)
        if mobile:
            d.icon(icon, x + 14, y + 14, 26, INK)
            d.text(name, "s", 16, x + 14, y + th - 17, INK)
        else:
            d.icon(icon, x + 20, y + (th - 24) / 2, 24, INK)
            d.text(name, "s", 17, x + 56, y + th / 2 + 6, INK)
    return d.render(y + th + 5 + (30 if mobile else 36))


def contact(theme: str, mobile: bool) -> str:
    sec = CONTENT["contact"]
    W = LAYOUTS["mobile" if mobile else "desktop"]
    d = Doc(W, theme, "05 / Contact", sec["lead"])
    y = section_head(d, sec, mobile)
    return d.render(y + (12 if mobile else 16))


# --------------------------------------------------------------------------
def content_strings() -> list[str]:
    """Every user-visible string drawn into the SVGs (used to check README alt text)."""
    c = CONTENT
    out = [c["subtitle"], c["status"], c["location"], *c["linkedin"], *c["email"]]
    for key in ("about", "stack", "practices", "ai", "contact"):
        sec = c[key]
        out += [sec["heading"].rstrip("."), sec.get("lead", "")]
    out += [t for t, *_ in c["about"]["cards"]]
    for cat in c["stack"]["primary"] + c["stack"]["secondary"]:
        out += [cat[0], *cat[3]]
    out += [x for t, _, _, desc in c["practices"]["items"] for x in (t, desc.rstrip("."))]
    out += [x for t, _, _, desc in c["ai"]["cards"] for x in (t, desc.rstrip("."))]
    out += [w for w, _ in c["ai"]["workflow"]] + [t for t, *_ in c["ai"]["tools"]]
    return [x for x in out if x]


def check_readme_alt() -> list[str]:
    """Report content that is drawn in an SVG but missing from README alt text."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8").replace("&amp;", "&").lower()
    return [x for x in content_strings() if x.lower() not in readme]


def write(rel: str, svg: str):
    p = ASSETS / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(svg, encoding="utf-8", newline="\n")
    return p


def main():
    F.update(load_fonts())
    out = []
    for theme in THEMES:
        for layout in LAYOUTS:
            m = layout == "mobile"
            sfx = f"-{theme}" + ("-mobile" if m else "")
            out.append(write(f"header/header{sfx}.svg", header(theme, m)))
            out.append(write(f"sections/about{sfx}.svg", about(theme, m)))
            out.append(write(f"sections/stack{sfx}.svg", stack(theme, m)))
            out.append(write(f"sections/practices{sfx}.svg", practices(theme, m)))
            out.append(write(f"sections/ai{sfx}.svg", ai(theme, m)))
            out.append(write(f"workflow/workflow{sfx}.svg", workflow(theme, m)))
            out.append(write(f"workflow/tools{sfx}.svg", tools(theme, m)))
            out.append(write(f"sections/contact{sfx}.svg", contact(theme, m)))
        for kind in ("linkedin", "email"):
            out.append(write(f"header/button-{kind}-{theme}.svg", button(theme, kind, False)))
            out.append(write(f"sections/contact-{kind}-{theme}.svg", button(theme, kind, True)))
            out.append(write(f"header/button-{kind}-{theme}-mobile.svg", button(theme, kind, False, 0.82)))
            out.append(write(f"sections/contact-{kind}-{theme}-mobile.svg", button(theme, kind, True, 0.82)))
    for p in out:
        print(f"{p.relative_to(ROOT).as_posix():48s} {p.stat().st_size / 1024:6.1f} KB")
    missing = check_readme_alt()
    if missing:
        print("\nREADME alt text is out of date; add these strings:", *missing, sep="\n  ")
        return 1
    print("README alt text covers all panel content.")


if __name__ == "__main__":
    sys.exit(main())
