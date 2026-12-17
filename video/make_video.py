"""Cut the demo video from the recordings made by agent/record.py. Everything on screen is real output of the agent:
the pointer and the typed values come from the action log, the chart is measured from the recorded image.
Usage: make_video.py [draft]"""
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
V = ROOT / "runs" / "video"
FPS, W, H, LAG = 30, 1920, 1080, 0.55                    # LAG: the recording's clock starts this much after the log's
BX, BY, BW, BH = 520, 90, 1360, 850                      # where the footage goes
HOT = (0x2e, 0x4f, 0xff)                                 # orange, BGR
RES = json.loads((ROOT / "video" / "scores.json").read_text())

CSS = """<link href="https://fonts.googleapis.com/css2?family=Familjen+Grotesk:wght@600;700&family=Inter:wght@400;500;600&display=block" rel=stylesheet>
<style>*{box-sizing:border-box;margin:0}body{width:1920px;height:1080px;background:#fff;color:#1b1412;font:500 30px/1.4 Inter;position:relative;overflow:hidden}
h1,h2{font-family:"Familjen Grotesk";font-weight:700;line-height:1.04;letter-spacing:-.01em;text-wrap:balance}
.side{position:absolute;left:48px;top:90px;width:430px;height:850px;display:flex;flex-direction:column}
.side h2{font-size:54px;margin-bottom:26px}.side p{margin-bottom:18px}.foot{position:absolute;left:520px;top:962px;font-size:24px;color:#6a5c57}
.ok{color:#12734a;font-weight:600}.hot{background:#c4efc9;color:#0d2417}code{font:500 22px/1.45 Menlo,monospace;display:block;overflow-wrap:anywhere;padding:14px 16px;background:#fff0ec;border-radius:8px;margin-bottom:12px}
code.done{background:#e2f3ea}td,th{text-align:left;padding:15px 0;border-bottom:2px solid #eadfdb}table{border-collapse:collapse;width:100%;font-size:36px}</style>"""


def side(title, body, foot=""):
    return CSS + f'<div class=side><h2>{title}</h2>{body}</div><div class=foot>{foot}</div>'


_pages = {}


def page(html):
    if html not in _pages:
        pg.set_content(html, wait_until="networkidle")
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(120)
        _pages[html] = cv2.imdecode(np.frombuffer(pg.screenshot(), np.uint8), 1)
    return _pages[html]


ARROW = (np.array([[0, 0], [0, 25], [6, 19.5], [10.2, 29], [14.4, 27.2], [10.3, 18], [18.5, 17.5]]) * 1.35)


def pointer(im, x, y, since):
    """The arrow, and a ring that opens on a click."""
    if 0 <= since < 0.45:
        k = since / 0.45
        ov = im.copy()
        cv2.circle(ov, (int(x), int(y)), int(10 + 34 * k), HOT, 6, cv2.LINE_AA)
        cv2.addWeighted(ov, 1 - k, im, k, 0, im)
    p = ((ARROW + [x, y]) * 16).astype(np.int32)
    cv2.fillPoly(im, [p], (255, 255, 255), cv2.LINE_AA, 4)
    cv2.polylines(im, [p], True, (20, 12, 10), 2, cv2.LINE_AA, 4)


class Clip:
    """Footage between log times, in pieces, at one speed; waits are cut by leaving them out of the pieces."""

    def __init__(self, gui, pieces, speed, html, zoom=1240, start=(800, 500), extra=None, fixed_y=None):
        self.gui, self.pieces, self.speed, self.html, self.zoom, self.extra, self.fixed_y = gui, pieces, speed, html, zoom, extra, fixed_y
        self.len = sum(b - a for a, b in pieces) / speed
        self.acts = [(self.out(a[0]), a[2], a[3]) for a in LOG[gui]["actions"] if a[1] in ("click", "double") and self.out(a[0]) is not None]
        self.start = start

    def out(self, t):
        s = 0
        for a, b in self.pieces:
            if a <= t < b:
                return s + (t - a) / self.speed
            s += (b - a) / self.speed
        return None

    def src(self, o):
        for a, b in self.pieces:
            if o < (b - a) / self.speed:
                return a + o * self.speed
            o -= (b - a) / self.speed
        return self.pieces[-1][1] - 0.05

    def frame(self, o):
        t = self.src(o)
        f = grab(self.gui, t - LAG)
        x, y, since, px, py = *self.start, 9, *self.start
        for i, (ta, ax, ay) in enumerate(self.acts):
            if ta <= o:
                x, y, px, py, since = ax, ay, ax, ay, o - ta
            elif ta - o < 0.4:
                k = 1 - (ta - o) / 0.4
                k = k * k * (3 - 2 * k)
                x, y = px + (ax - px) * k, py + (ay - py) * k
                break
            else:
                break
        zh = self.zoom * BH / BW
        ty = self.fixed_y if self.fixed_y is not None else float(np.clip(np.mean([self.track(o + d) for d in np.linspace(-0.6, 0.6, 13)]), 0, 1000 - zh))
        M = np.float32([[BW / self.zoom, 0, 0], [0, BW / self.zoom, -ty * BW / self.zoom]])
        g = cv2.warpAffine(f, M, (BW, BH), flags=cv2.INTER_AREA if self.zoom >= BW else cv2.INTER_CUBIC)
        pointer(g, x * BW / self.zoom, (y - ty) * BW / self.zoom, since)
        html = self.html(o, t) if callable(self.html) else self.html
        im = page(html).copy()
        im[BY:BY + BH, BX:BX + BW] = g
        if self.extra:
            self.extra(im, o, t)
        return im

    def track(self, o):
        """The camera's top edge: far enough down to keep the latest click in view."""
        zh, y = self.zoom * BH / BW, 0.0
        for ta, _, ay in self.acts:
            if ta - 0.4 <= o:
                y = 0.0 if ay < zh - 90 else 1000 - zh
        return y


class Still:
    def __init__(self, length, html=None, draw=None):
        self.len, self.html, self.draw = length, html, draw

    def frame(self, o):
        return self.draw(o) if self.draw else page(self.html(o) if callable(self.html) else self.html).copy()


_cap = {}


def grab(gui, t):
    """The frame at this time; reads on from the last one, which is much faster than seeking."""
    c, pos, last = _cap.get(gui, (None, -1, None))
    n = max(0, int(t * 25))
    if c is None:
        c = cv2.VideoCapture(str(V / f"{gui}.mp4"))
    if n < pos or n > pos + 80:
        c.set(cv2.CAP_PROP_POS_FRAMES, n)
        pos = n - 1
    while pos < n:
        ok, f = c.read()
        if not ok:
            break
        last, pos = f, pos + 1
    _cap[gui] = (c, pos, last)
    return last.copy()


LOG = {g: json.loads((ROOT / "runs" / "rec" / g / "log.json").read_text()) for g in ("tem", "sem")}
MARK = {g: {m["task"]: m for m in LOG[g]["marks"]} for g in LOG}
TYPED = [(a[0], float(a[2])) for a in LOG["sem"]["actions"] if a[1] == "type" and 238 < a[0] < 304]


def sharpness():
    out = []
    for i, (t, v) in enumerate(TYPED):
        e = TYPED[i + 1][0] if i + 1 < len(TYPED) else t + 3.4
        g = cv2.cvtColor(grab("sem", e - LAG - 0.4), cv2.COLOR_BGR2GRAY)[200:800, 480:1440].astype(np.float32)
        b = cv2.GaussianBlur(g, (0, 0), 2)
        out.append((t, v, float((cv2.Sobel(b, cv2.CV_32F, 1, 0) ** 2 + cv2.Sobel(b, cv2.CV_32F, 0, 1) ** 2).mean())))
    return out


def chart(im, o, t):
    x0, y0, w, h = 52, 560, 410, 300
    top = max(q[2] for q in SHARP) * 1.08
    X = lambda v: int(x0 + (v - 5.73) / 0.27 * w)
    Y = lambda s: int(y0 + h - s / top * h)
    cv2.line(im, (x0, y0 + h), (x0 + w, y0 + h), (87, 92, 106), 2, cv2.LINE_AA)
    done = [q for q in SHARP if q[0] + 1.6 < t]
    for q in done[:-1] if len(done) < len(SHARP) else done:
        cv2.circle(im, (X(q[1]), Y(q[2])), 8, (170, 180, 190), -1, cv2.LINE_AA)
    if done:
        q = done[-1]
        cv2.circle(im, (X(q[1]), Y(q[2])), 13, HOT, -1, cv2.LINE_AA)


def build():
    tag = lambda m: f'<p class=ok>Passed the check.</p>'
    s = []
    # 1 the hook
    s.append(Clip("sem", [(249.2, 260.2), (267.0, 290.0)], 4.2, side("An agent is focusing this microscope.", "<p>It can only see the screen.</p><p>It has a mouse and a keyboard, like you.</p>", "Simulated electron microscope. 4× speed."), zoom=1240, start=(152, 552), fixed_y=0))
    # 2 the makers
    crops = [("sem_2_max", (561, 64, 610, 87)), ("sem_1_max", (945, 63, 985, 89)), ("sem_1_max", (466, 968, 536, 992)), ("tem300_1_max", (1407, 186, 1493, 206)), ("sem_0_max", (312, 885, 376, 915))]

    def makers(o):
        im = page(CSS + '<h1 style="position:absolute;left:96px;top:110px;width:1500px;font-size:92px">These five buttons all do the same thing.</h1><p style="position:absolute;left:96px;top:800px;width:1500px;font-size:40px;line-height:1.35">They take a picture. Every maker names and places its controls differently. For many instruments, the screen is the only way in.</p>').copy()
        x = 96
        for i, (n, (a, b, c, d)) in enumerate(crops):
            q = cv2.imread(str(ROOT / "runs/screens" / f"{n}.png"))[b:d, a:c]
            k = min(130 / q.shape[0], 330 / q.shape[1])
            q = cv2.resize(q, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
            if o > 0.5 + 0.45 * i:
                y = 560 - q.shape[0] // 2
                im[y:y + q.shape[0], x:x + q.shape[1]] = q
            x += q.shape[1] + 44
        return im
    s.append(Still(8.5, draw=makers))
    # 3 what it sees
    raw, seen = cv2.imread(str(V / "seen_raw.png")), cv2.imread(str(V / "seen.png"))

    def sees(o):
        im = page(side("First, it reads the screen.", '<p>It reads the text and outlines every control.</p><p><b style="color:#d93a1b">Orange</b> buttons<br><b style="color:#0b87b3">Blue</b> text fields<br><b style="color:#a57d00">Yellow</b> menus<br><b style="color:#12734a">Green</b> image and particles</p><p>No access to the code behind the screen.</p>', "Real output of the agent.")).copy()
        k = float(np.clip((o - 1.2) / 2.2, 0, 1))
        a, b = [cv2.resize(q, (BW, BH), interpolation=cv2.INTER_AREA) for q in (raw, seen)]
        e = int(k * BW)
        a[:, :e] = b[:, :e]
        if 0 < k < 1:
            cv2.line(a, (e, 0), (e, BH), HOT, 4)
        im[BY:BY + BH, BX:BX + BW] = a
        return im
    s.append(Still(8.5, draw=sees))
    # 4 the TEM
    T = MARK["tem"]
    foot = "Simulated 300 kV electron microscope. 2× speed, waits cut."

    def task(title, text, ok, after):
        return lambda o, t: side(title, f"<p>{text}</p>" + (f"<p class=ok>{ok}</p>" if t > after else ""), foot)
    s += [
        Clip("tem", [(21.9, 24.3), (26.5, 30.3)], 1.6, task("Open the beam valve.", "The window starts half off the screen, so it enlarges it first. Then it finds the valve.", "Beam is on.", 28.7), start=(820, 400)),
        Clip("tem", [(42.6, 46.2), (48.6, 55.4)], 1.9, task("Double the magnification.", "The control is hidden in a menu. It opens the panel and steps up, reading the value after each press.", "36,000× to 74,000×", 53.3), start=(400, 300)),
        Clip("tem", [(63.6, 73.4)], 1.8, task("Double the beam size.", "The first press made the beam smaller. It noticed, and used the other button.", "Beam is 2.2 times wider.", 71.2), start=(267, 700)),
        Clip("tem", [(81.2, 84.6), (85.9, 89.5)], 1.6, task("Focus.", "It opens the focus panel and resets to the standard focus.", "2,003 nm off, now 3 nm.", 87.4), start=(400, 300)),
        Clip("tem", [(96.2, 99.6), (101.3, 102.6), (105.6, 110.9)], 2.0, task("Take a picture.", "Same agent, next task.", "Image saved.", 108.5), start=(400, 300)),
    ]
    # 5 the SEM particle
    foot2 = "Simulated scanning electron microscope. 4× speed, waits cut."
    s.append(Clip("sem", [(17.0, 20.0), (35.6, 41.0), (59.4, 64.0), (77.9, 83.2), (104.4, 109.0), (117.3, 122.5), (137.6, 145.0)], 2.9,
                  side("Now a different machine.", "<p>Task: find a particle.</p><p>It picks a large one, centres it, zooms in, and looks again.</p>", foot2.replace("4×", "3×")), start=(820, 200), fixed_y=0))
    # 6 the focus
    s.append(Clip("sem", [(224.9, 227.6), (237.9, 310.2)], 4.8, lambda o, t: side("Its autofocus refused to start.", "<p>So the agent does it by hand: try a setting, measure how sharp the image is, try the next.</p>" + ("<p class=ok>40,003 nm off, now 98 nm.</p>" if t > 304.8 else ""), "Dots: image sharpness at each focus setting. 5× speed."), extra=chart, start=(152, 400), fixed_y=0))
    # 7 the script
    calls = ["sem.MoveStage(0.0649514, 0.0650328, …)", 'sem.Set("AP_WD", 0.005703)', 'sem.Grab(0, 0, 1024, 768, …)']
    when = [346.5, 367.8, 377.5]
    s.append(Clip("sem", [(336.4, 347.0), (357.4, 361.0), (366.2, 369.0), (373.9, 380.5)], 2.1,
                  lambda o, t: side("It can follow a script.", "<p>These are commands in the maker's own language. It carries them out by clicking.</p>" + "".join(f'<code class="{"done" if t > w else ""}">{"✓ " if t > w else ""}{c.replace("<", "&lt;")}</code>' for c, w in zip(calls, when)), "The script sets this focus value itself, so the image ends up blurred. 2× speed, waits cut." if t > when[1] else "2× speed, waits cut."), start=(152, 300), fixed_y=0))
    # 8 the score
    rows = "".join(f"<tr><td>{a}</td><td style='width:230px;font:700 52px Familjen Grotesk'>{b}</td></tr>" for a, b in RES["rows"])
    s.append(Still(RES.get("seconds", 11), CSS + f'<h1 style="position:absolute;left:96px;top:96px;width:1500px;font-size:84px">{RES["title"]}</h1><div style="position:absolute;left:96px;top:330px;width:1050px;font-size:36px"><table>{rows}</table></div><div style="position:absolute;left:1270px;top:345px;width:550px;font-size:32px"><b>What still fails</b><p style="margin-top:14px">{RES["fails"]}</p></div><p style="position:absolute;left:96px;top:965px;font-size:24px;color:#6a5c57">{RES["foot"]}</p>'))
    # 9 the end
    s.append(Still(7, CSS + '<body class=hot><h1 style="position:absolute;left:96px;top:300px;font-size:150px;width:1500px">One agent,<br>any microscope</h1><p style="position:absolute;left:96px;top:690px;font-size:38px;width:1500px">Riya Bisht, team CogworksRSI<br>github.com/x-biocomputing/one-agent-any-microscope</p><p style="position:absolute;left:96px;top:950px;font-size:26px">Machine Learning for Microscopy Hackathon 3, challenge 3.12. Simulators: EDMORE, by the challenge organizers.' + ("<br>Voice-over: an AI version of Riya's own voice." if (ROOT / 'runs/voice/parts.json').exists() else '') + '</p>'))
    return s


with sync_playwright() as p:
    br = p.chromium.launch()
    pg = br.new_page(viewport={"width": W, "height": H})
    SHARP = sharpness()
    scenes = build()
    # with a voice-over (video/voice.py): a picture stays until its words are finished
    VO, starts = ROOT / "runs/voice/parts.json", []
    if VO.exists():
        groups, at = [[0], [1], [2], [3, 4], [5], [6, 7], [8], [9], [10], [11], [12]], 0.0
        for g, q in zip(groups, json.loads(VO.read_text()), strict=True):
            need = q["seconds"] + 1.0 - sum(scenes[i].len for i in g)
            if need > 0:
                scenes[g[-1]].len += need
            starts.append(at + 0.4)
            at += sum(round(scenes[i].len * FPS) for i in g) / FPS
    t = 0
    for i, c in enumerate(scenes):
        print(f"scene {i + 1}: {t:5.1f} to {t + c.len:5.1f}")
        t += c.len
    print("total", round(t, 1), [(q[1], round(q[2])) for q in SHARP])
    draft = len(sys.argv) > 1
    if draft:
        tiles = []
        for c in scenes:
            for k in (0.35, 0.97):
                tiles.append(cv2.resize(c.frame(c.len * k), (960, 540), interpolation=cv2.INTER_AREA))
        for n in range(0, len(tiles), 8):
            q = tiles[n:n + 8] + [np.zeros_like(tiles[0])] * (8 - len(tiles[n:n + 8]))
            cv2.imwrite(str(V / f"draft{n // 8}.png"), np.vstack([np.hstack(q[i:i + 2]) for i in range(0, 8, 2)]))
    else:
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(V / "demo.mp4")], stdin=subprocess.PIPE)
        last = None
        for c in scenes:
            n = round(c.len * FPS)
            for i in range(n):
                im = c.frame(i / FPS)
                if last is not None and i < 8:
                    im = cv2.addWeighted(im, (i + 1) / 9, last, 1 - (i + 1) / 9, 0)
                ff.stdin.write(im.tobytes())
            last = im
        ff.stdin.close(); ff.wait()
        if starts:
            v, n = str(V / "demo.mp4"), len(starts)
            ins = [x for i in range(n) for x in ("-i", str(VO.parent / f"part{i:02d}.wav"))]
            f = "".join(f"[{i + 1}]aresample=48000,adelay={int(a * 1000)}[a{i}];" for i, a in enumerate(starts))
            f += "".join(f"[a{i}]" for i in range(n)) + f"amix=inputs={n}:normalize=0,highpass=f=70,loudnorm=I=-16:TP=-1.5,aresample=48000,apad[a]"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", v, *ins, "-filter_complex", f, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(V / "voiced.mp4")], check=True)
    br.close()
