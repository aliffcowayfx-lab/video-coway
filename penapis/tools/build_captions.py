"""tools/words.json -> compositions/captions.html: 2-4 word groups, the spoken word lights up gold.
Run from penapis/: python3 tools/build_captions.py   (re-run after editing words.json)"""
import json, html

words = json.load(open("tools/words.json"))
MAX_WORDS, MAX_CHARS = 4, 22
groups, cur = [], []
for i, w in enumerate(words):
    cur.append(w)
    nxt = words[i + 1] if i + 1 < len(words) else None
    chars = sum(len(x["text"]) + 1 for x in cur)
    brk = (nxt is None or w["text"][-1] in ".?!," or len(cur) >= MAX_WORDS
           or (nxt and nxt["start"] - w["end"] >= 0.15) or chars + len(nxt["text"]) > MAX_CHARS)
    # don't leave one word stranded before a sentence end ("... macam / tu.")
    if brk and nxt and w["text"][-1] not in ".?!," and nxt["text"][-1] in ".?!," \
            and len(cur) < 5 and chars + len(nxt["text"]) <= 26 and nxt["start"] - w["end"] < 0.15:
        brk = False
    if brk:
        groups.append(cur); cur = []

TOTAL = 58.7
rows, js = [], []
for g_i, g in enumerate(groups):
    start = max(0.1, g[0]["start"] - 0.06)
    nxt = groups[g_i + 1][0]["start"] - 0.06 if g_i + 1 < len(groups) else TOTAL
    end = min(nxt, g[-1]["end"] + 0.5)
    spans = " ".join(f'<span id="cw{w["id"][1:]}" class="cw">{html.escape(w["text"])}</span>' for w in g)
    rows.append(f'    <div id="cg{g_i}" class="cg">{spans}</div>')
    js.append(f'    G("#cg{g_i}", {start:.3f}, {end:.3f}, [{", ".join(f"[\"#cw{w["id"][1:]}\", {w["start"]:.3f}, {w["end"]:.3f}]" for w in g)}]);')

out = f'''<template>
  <style>
    #root {{ position: absolute; inset: 0; pointer-events: none; }}
    .cg {{
      position: absolute; left: 120px; width: 660px; top: 1080px; height: 168px;
      display: flex; flex-wrap: wrap; align-content: center; justify-content: center; gap: 0 20px;
      text-align: center; opacity: 0; overflow: visible;
    }}
    .cw {{
      display: inline-block; font-family: "Montserrat", sans-serif; font-weight: 900; font-size: 60px;
      line-height: 1.12; color: #ffffff; text-transform: uppercase; letter-spacing: -0.01em;
      -webkit-text-stroke: 10px #0a2540; paint-order: stroke fill;
      text-shadow: 0 6px 0 rgba(10, 37, 64, 0.55);
    }}
  </style>
  <div id="root" data-composition-id="captions" data-width="1080" data-height="1920" data-layout-allow-caption-zone>
{chr(10).join(rows)}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    function G(g, start, end, ws) {{
      tl.fromTo(g, {{ opacity: 0, y: 14 }}, {{ opacity: 1, y: 0, duration: 0.12, ease: "power3.out" }}, start);
      ws.forEach(([w, s, e]) => {{
        tl.fromTo(w, {{ color: "#ffffff", scale: 1 }}, {{ color: "#ffc23d", scale: 1.1, duration: 0.08, ease: "power2.out" }}, s);
        tl.to(w, {{ scale: 1, duration: 0.14, ease: "power2.out" }}, s + 0.08);
        tl.to(w, {{ color: "#ffffff", duration: 0.08 }}, Math.max(e, s + 0.22));
      }});
      tl.to(g, {{ opacity: 0, duration: 0.1, ease: "power2.in" }}, end - 0.1);
      tl.set(g, {{ opacity: 0, visibility: "hidden" }}, end);
    }}
{chr(10).join(js)}
    window.__timelines["captions"] = tl;
  </script>
</template>
'''
open("compositions/captions.html", "w").write(out)
print(len(groups), "caption groups")
for g in groups[:12]: print(" ", " ".join(w["text"] for w in g))
