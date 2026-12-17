"""Build writeup/writeup.pdf. Scores are read from results/, never typed in."""
import base64
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

R = Path(__file__).resolve().parents[1]
S = json.loads((R / "video" / "scores.json").read_text())
T = json.loads((R / "writeup" / "tables.json").read_text())
img = lambda p: "data:image/%s;base64," % ("png" if p.suffix == ".png" else "jpeg") + base64.b64encode(p.read_bytes()).decode()
rows = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in T["scores"])
tasks = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in T["tasks"])
html = f"""<!doctype html><meta charset=utf-8><title>One Agent, Any Microscope</title>
<link href="https://fonts.googleapis.com/css2?family=Familjen+Grotesk:wght@700&family=Inter:wght@400;600&display=block" rel=stylesheet>
<style>@page{{size:A4;margin:15mm 17mm}}body{{font:9.6pt/1.42 Inter;color:#1b1412;margin:0}}h1{{font:700 25pt/1 "Familjen Grotesk";margin:0 0 5pt}}
h2{{font:700 13pt/1.1 "Familjen Grotesk";margin:11pt 0 3pt;break-after:avoid}}p{{margin:0 0 5pt}}table{{border-collapse:collapse;width:100%;font-size:9pt;margin:4pt 0 6pt}}
td,th{{text-align:left;padding:2.6pt 6pt 2.6pt 0;border-bottom:.6pt solid #e3d7d2}}th{{font-weight:600;border-color:#1b1412}}figure{{margin:6pt 0 7pt;break-inside:avoid}}figcaption,.s{{font-size:8.2pt;color:#5f524d}}
img{{width:100%;display:block;border-radius:3pt}}.two{{display:grid;grid-template-columns:1.5fr 1fr;gap:12pt;align-items:center}}a{{color:inherit}}.l{{color:#0b57d0;text-decoration:underline}}</style>
<h1>One Agent, Any Microscope</h1>
<p class=s>Riya Bisht, team CogworksRSI. Machine Learning for Microscopy Hackathon 3, challenge 3.12, December 2026.<br>Code: <a class=l href="https://github.com/x-biocomputing/one-agent-any-microscope">github.com/x-biocomputing/one-agent-any-microscope</a></p>
<h2>The problem</h2>
<p>Many lab instruments can only be operated through their own software. Every maker names and arranges that software differently, so a script written for one instrument rarely works on another. We built an agent that operates electron microscopes the way a person does: it looks at the screen and uses the mouse and keyboard. It does not read the page behind the screen or call an instrument API.</p>
<h2>How it works</h2>
<p><b>Look.</b> It takes a screenshot, reads the text (RapidOCR) and finds the outline of each control with edge detection (OpenCV). <b>Understand.</b> It matches labels to functions using a word list: “Photo”, “Grab”, “Capture” and “Acquire” all take a picture. If a panel is missing, it opens it from the menu. <b>Act.</b> It clicks, types or scrolls. <b>Check.</b> It reads the value again. It does not assume which arrow means “up” or how large a step is. It presses once, sees what changed, then works out the remaining presses.</p>
<figure><img src="{img(R / 'writeup' / 'seen.jpg')}"><figcaption>What the agent finds in one screenshot. Orange: buttons. Blue: text fields. Yellow: menus. Green: the image and the particles in it.</figcaption></figure>
<h2>Focusing without autofocus</h2>
<div class=two><p>The simulated SEM's autofocus did not run, because it asks for a manual calibration first. The agent instead zooms to 60,000×, tries nine working distances, measures how sharp each image is, then tries nine more around the best one. In the recorded run it started 40,003 nm out of focus and finished at 98 nm. The test requires under 5,000 nm.</p>
<figure><img src="{img(R / 'writeup' / 'focus.png')}"><figcaption>Sharpness at each setting, measured from the recording of that run.</figcaption></figure></div>
<h2>Results</h2>
<p>We ran the organizers' practice bench on our own computer. It shuffles the panels of several makers' layouts and scores eight tasks on the SEM and nine on each TEM. 1.00 is perfect. These are not the judges' scores.</p>
<table><tr>{"".join(f"<th>{c}</th>" for c in T["scores_head"])}</tr>{rows}</table>
<table><tr>{"".join(f"<th>{c}</th>" for c in T["tasks_head"])}</tr>{tasks}</table>
<p class=s>{T["note"]}</p>
<h2>What it cannot do yet</h2>
{"".join(f"<p>{x}</p>" for x in T["limits"])}
<h2>Why we care</h2>
<p>At Cogworks we want AI to do useful work in real biology labs. Much of the equipment there has no usable API, but nearly all of it has a screen. An agent that reads its own results back, and can tell when a click went wrong, is a first step towards using that equipment safely. The next test should be on a real instrument, with a person watching.</p>
<h2>Credits and disclosure</h2>
<p class=s>All project code was written during the hackathon, with substantial help from Claude (Anthropic), which also helped edit the video and this document. The video's voice-over is an AI version of Riya's own voice, made from a recording with Chatterbox (Resemble AI, MIT licence). The running agent uses no language model. Simulators: EDMORE (Apache-2.0). Challenge and bench: christophys/MLM3_Challenges (Apache-2.0). Text recognition: RapidOCR with PaddleOCR models. We collected the makers' button names by reading the simulators' interface files. We used the bench's own answers to measure the agent during development; the agent never sees them.</p>"""
with sync_playwright() as p:
    b = p.chromium.launch()
    g = b.new_page()
    g.set_content(html, wait_until="networkidle")
    g.evaluate("document.fonts.ready")
    g.pdf(path=str(R / "writeup" / "writeup.pdf"), prefer_css_page_size=True, print_background=True)
    b.close()
