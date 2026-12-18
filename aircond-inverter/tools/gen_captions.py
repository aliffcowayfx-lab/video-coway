#!/usr/bin/env python3
"""Writes compositions/captions.html from captions.json.

captions.json holds either {"lines": [{s, e, t}]} (draft: word times spread by length) or
{"words": [{w, s, e}]} (real word times from a transcript of the recorded voice)."""
import html
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
MAX_WORDS, MAX_CHARS = 4, 15


def words_from_lines(lines):
    out = []
    for ln in lines:
        ws = ln["t"].split()
        weights = [len(w.strip(".,?:!")) + 2 for w in ws]
        tot, t = sum(weights), ln["s"]
        span = ln["e"] - ln["s"]
        for i, (w, k) in enumerate(zip(ws, weights)):
            d = span * k / tot
            out.append({"w": w, "s": round(t, 3), "e": round(t + d, 3), "br": i == len(ws) - 1})
            t += d
    return out


def chunks(words):
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        txt = " ".join(x["w"] for x in cur)
        if (nxt is None or w.get("br") or len(cur) >= MAX_WORDS or w["w"][-1] in ".,?"
                or nxt["s"] - w["e"] > 0.35 or len(txt) + 1 + len(nxt["w"]) > MAX_CHARS):
            out.append(cur)
            cur = []
    return out


def main():
    data = json.load(open(os.path.join(PROJ, "captions.json")))
    words = data["words"] if "words" in data else words_from_lines(data["lines"])
    groups = chunks(words)
    clips, tweens = [], []
    for gi, g in enumerate(groups):
        s = g[0]["s"] - 0.05
        e = g[-1]["e"] + 0.35
        if gi + 1 < len(groups):
            e = min(e, groups[gi + 1][0]["s"] - 0.05)
        e = max(e, g[-1]["e"])
        cid = f"cap{gi:02d}"
        spans = []
        for wi, w in enumerate(g):
            wid = f"{cid}w{wi}"
            spans.append(f'<span id="{wid}" class="cw">{html.escape(w["w"].upper())}</span>')
            tweens.append(f'tl.to("#{wid}", {{ color: "#ffd23f", scale: 1.06, duration: {min(0.08, (w["e"] - w["s"]) * 0.6):.3f} }}, {w["s"]:.3f});')
            if wi < len(g) - 1:
                tweens.append(f'tl.to("#{wid}", {{ color: "#ffffff", scale: 1, duration: 0.1 }}, {w["e"]:.3f});')
        clips.append(
            f'      <div id="{cid}" class="clip cap" data-start="{s:.3f}" data-duration="{e - s:.3f}" data-track-index="0">'
            f'<div id="{cid}i" class="capi">{" ".join(spans)}</div></div>')
        tweens.append(f'tl.fromTo("#{cid}i", {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: {min(0.14, (e - s) * 0.4):.3f}, ease: "power3.out" }}, {s:.3f});')
        tweens.append(f'tl.to("#{cid}i", {{ opacity: 0, duration: 0.06 }}, {e - 0.07:.3f});')
    doc = f"""<template>
  <style>
    @font-face {{ font-family: "PoppinsHF"; src: url("assets/fonts/Poppins-Black.ttf"); font-weight: 900; }}
    #root {{ position: absolute; inset: 0; pointer-events: none; }}
    #root .cap {{ position: absolute; left: 0; top: 1150px; width: 1008px; height: 100px; display: flex; justify-content: center; align-items: center; }}
    #root .capi {{ display: flex; gap: 24px; white-space: nowrap; }}
    #root .cw {{
      display: inline-block; font-family: "PoppinsHF", sans-serif; font-weight: 900; font-size: 58px; line-height: 1;
      color: #ffffff; paint-order: stroke fill; -webkit-text-stroke: 12px #07101f;
      text-shadow: 0 6px 14px rgba(0, 0, 0, 0.45);
    }}
  </style>
  <div id="root" data-composition-id="captions" data-width="1080" data-height="1920">
{chr(10).join(clips)}
  </div>
  <script>
    (function () {{
      const tl = gsap.timeline({{ paused: true }});
      {(chr(10) + '      ').join(tweens)}
      window.__timelines["captions"] = tl;
    }})();
  </script>
</template>
"""
    open(os.path.join(PROJ, "compositions", "captions.html"), "w").write(doc)
    print(f"wrote compositions/captions.html ({len(groups)} groups, {len(words)} words)")


if __name__ == "__main__":
    main()
