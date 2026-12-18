#!/usr/bin/env python3
"""Writes compositions/bilik.html (the two-bedroom stage). The two rooms share one drawing,
so it is generated here; edit this file and re-run rather than editing the two copies by hand.
Beat times (seconds, local to the scene) are in the BEATS object of the scene script."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "compositions", "bilik.html")


def room(p, blanket):
    return f"""
        <svg class="bk-svg" viewBox="0 0 880 330" width="880" height="330">
          <defs>
            <clipPath id="{p}-clip"><rect x="0" y="0" width="880" height="330" rx="28" /></clipPath>
            <linearGradient id="{p}-wallg" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stop-color="#2b4373" /><stop offset="1" stop-color="#1e3258" />
            </linearGradient>
          </defs>
          <g clip-path="url(#{p}-clip)">
            <rect x="0" y="0" width="750" height="330" fill="url(#{p}-wallg)" />
            <rect x="0" y="284" width="750" height="46" fill="#17274a" />
            <rect x="750" y="0" width="130" height="330" fill="#0a1426" />
            <rect x="758" y="288" width="122" height="42" fill="#0d1830" />
            <rect x="744" y="0" width="14" height="330" fill="#0d1830" />
            <!-- window, night -->
            <rect x="40" y="40" width="164" height="128" rx="10" fill="#0d1830" />
            <rect x="50" y="50" width="144" height="108" rx="6" fill="#0a1636" />
            <circle cx="160" cy="88" r="20" fill="#ffe9a8" /><circle cx="170" cy="82" r="18" fill="#0a1636" />
            <circle cx="78" cy="76" r="3" fill="#ffffff" /><circle cx="104" cy="132" r="2.5" fill="#ffffff" />
            <circle cx="178" cy="140" r="2" fill="#ffffff" />
            <rect x="119" y="50" width="6" height="108" fill="#0d1830" />
            <!-- bed + sleeper -->
            <rect x="290" y="238" width="420" height="50" rx="8" fill="#33476f" />
            <rect x="694" y="170" width="26" height="118" rx="8" fill="#273859" />
            <rect x="290" y="208" width="410" height="40" rx="16" fill="#e8edf5" />
            <rect x="604" y="188" width="84" height="30" rx="14" fill="#ffffff" />
            <circle cx="636" cy="190" r="27" fill="#f2c49b" />
            <path d="M609 190 A27 27 0 0 1 662 182 L 640 178 Z" fill="#1c1c1c" />
            <path d="M622 196 q6 5 12 0" fill="none" stroke="#2a1a12" stroke-width="3" stroke-linecap="round" />
            <path d="M300 216 C 380 188, 520 188, 616 208 L 616 248 L 300 248 Z" fill="{blanket}" />
            <path id="{p}-sweat" d="M676 146 q 9 13 0 20 q -9 -7 0 -20 Z" fill="#8fd3ff" opacity="0" />
            <text id="{p}-zzz" x="672" y="156" font-family="Anton" font-size="34" fill="#bfe9ff" opacity="0" data-layout-ignore>z z</text>
            <!-- indoor unit -->
            <rect x="378" y="34" width="300" height="80" rx="20" fill="#000000" opacity="0.3" />
            <rect x="372" y="28" width="300" height="80" rx="20" fill="#f4f7fb" />
            <rect x="392" y="88" width="260" height="10" rx="5" fill="#c4cfdd" />
            <rect x="594" y="42" width="60" height="32" rx="6" fill="#0d1830" />
            <text x="624" y="67" text-anchor="middle" font-family="Anton" font-size="24" fill="#3fd0ff" data-layout-ignore>24</text>
            <g id="{p}-airpre" opacity="0"><g id="{p}-air">
              <g fill="none" stroke="#7fe3ff" stroke-width="7" stroke-linecap="round" stroke-dasharray="18 16">
                <path id="{p}-af1" d="M425 114 C 410 140, 445 162, 425 196" />
                <path id="{p}-af2" d="M522 114 C 507 140, 542 162, 522 196" />
                <path id="{p}-af3" d="M619 114 C 604 140, 639 162, 619 196" />
              </g>
            </g></g>
            <!-- pipe, meter, outdoor unit -->
            <path d="M672 52 H 768 V 206" fill="none" stroke="#b9c3d3" stroke-width="7" />
            <rect x="780" y="66" width="80" height="100" rx="10" fill="#e9edf3" />
            <circle cx="820" cy="104" r="25" fill="#ffffff" stroke="#9aa8bd" stroke-width="3" />
            <line id="{p}-disc" x1="820" y1="104" x2="820" y2="83" stroke="#ff4d5a" stroke-width="5" stroke-linecap="round" />
            <rect x="802" y="140" width="36" height="12" rx="3" fill="#c6cfdb" />
            <rect x="776" y="200" width="100" height="88" rx="10" fill="#dde3ec" />
            <circle cx="816" cy="244" r="32" fill="#8fa0b8" />
            <g id="{p}-fanpre"><g id="{p}-fan">
              <ellipse cx="816" cy="228" rx="9" ry="17" fill="#eef2f7" />
              <ellipse cx="816" cy="228" rx="9" ry="17" fill="#eef2f7" transform="rotate(120 816 244)" />
              <ellipse cx="816" cy="228" rx="9" ry="17" fill="#eef2f7" transform="rotate(240 816 244)" />
              <circle cx="816" cy="244" r="6" fill="#5a6478" />
            </g></g>
            <circle id="{p}-lamp" cx="862" cy="214" r="7" fill="#5a6478" />
            <circle id="{p}-lamppre" cx="862" cy="214" r="7" fill="#2ee6a6" opacity="0" />
            <!-- room temperature -->
            <rect x="40" y="196" width="204" height="74" rx="37" fill="#0d1830" />
            <rect x="64" y="210" width="14" height="34" rx="7" fill="none" stroke="#ffffff" stroke-width="3" />
            <circle cx="71" cy="250" r="9" fill="#ff8a3d" />
            <text id="{p}-temp" x="160" y="250" text-anchor="middle" font-family="Anton" font-size="46" fill="#ffffff">29.0°</text>
          </g>
        </svg>"""


def graph(p, colr):
    return f"""
          <svg id="{p}-g" class="bk-graph" viewBox="0 0 880 360" width="880" height="360">
            <defs><clipPath id="{p}-gclip"><rect id="{p}-gclipr" x="20" y="0" width="0" height="360" /></clipPath></defs>
            <text x="60" y="50" font-family="PoppinsHF" font-weight="900" font-size="28" fill="#9fb3d1">SUHU BILIK</text>
            <line x1="30" y1="159" x2="850" y2="159" stroke="#3fd0ff" stroke-width="3" stroke-dasharray="10 10" opacity="0.7" />
            <text x="60" y="200" font-family="PoppinsHF" font-weight="900" font-size="28" fill="#3fd0ff">24°</text>
            <text x="60" y="244" font-family="PoppinsHF" font-weight="900" font-size="28" fill="#9fb3d1">KUASA KOMPRESOR</text>
            <line x1="30" y1="340" x2="850" y2="340" stroke="#ffffff" stroke-width="2" opacity="0.18" />
            <g clip-path="url(#{p}-gclip)">
              <path id="{p}-parea" d="" fill="{colr}" opacity="0.22" />
              <path id="{p}-pline" d="" fill="none" stroke="{colr}" stroke-width="5" stroke-linejoin="round" />
              <path id="{p}-tline" d="" fill="none" stroke="{colr}" stroke-width="7" stroke-linejoin="round" stroke-linecap="round" />
            </g>
            <line id="{p}-head" x1="30" y1="62" x2="30" y2="344" stroke="#ffffff" stroke-width="3" opacity="0.55" />
          </svg>"""


HTML = r"""<template>
  <style>
    @font-face { font-family: "Anton"; src: url("assets/fonts/Anton-Regular.ttf"); }
    @font-face { font-family: "PoppinsHF"; src: url("assets/fonts/Poppins-Black.ttf"); font-weight: 900; }
    #root { position: absolute; inset: 0; overflow: hidden; }
    #bk-all { position: absolute; inset: 0; }
    #root .bk-room { position: absolute; left: 64px; width: 880px; height: 330px; }
    #root .bk-svg { position: absolute; left: 0; top: 0; }
    #bk-A { top: 410px; }
    #bk-B { top: 760px; }
    #root .bk-tag {
      position: absolute; left: 60px; top: -36px; padding: 2px 22px 4px; border-radius: 14px;
      font-family: "Anton", sans-serif; font-size: 48px; line-height: 1.15; color: #07101f; white-space: nowrap;
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
    }
    #bk-tagA { background: #ff8a3d; transform-origin: 20% 50%; }
    #bk-tagB { background: #2ee6a6; transform-origin: 20% 50%; }
    #root .bk-set {
      position: absolute; left: 418px; top: 128px; padding: 6px 22px; border-radius: 999px;
      background: #3fd0ff; color: #07101f; font-family: "PoppinsHF", sans-serif; font-weight: 900; font-size: 36px;
      white-space: nowrap; box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
    }
    #root .bk-panel {
      position: absolute; left: 64px; top: 760px; width: 880px; height: 360px; border-radius: 28px;
      background: #0d1830; border: 2px solid rgba(255, 255, 255, 0.08);
    }
    #root .bk-graph { position: absolute; left: 0; top: 0; }
    #root .bk-chip {
      position: absolute; right: 80px; top: 18px; padding: 4px 18px; border-radius: 12px;
      font-family: "PoppinsHF", sans-serif; font-weight: 900; font-size: 30px; color: #07101f; white-space: nowrap;
    }
    #bk-chipA { background: #ff8a3d; }
    #bk-chipB1 { background: #ffd23f; }
    #bk-chipB2 { background: #2ee6a6; }
    #bk-henti {
      position: absolute; left: 470px; top: 196px; padding: 4px 20px 6px; border-radius: 14px;
      background: #2ee6a6; color: #07101f; font-family: "Anton", sans-serif; font-size: 44px; white-space: nowrap;
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4);
    }
    #bk-tog { position: absolute; inset: 0; }
    #bk-mod {
      position: absolute; left: 0; top: 20px; width: 880px; text-align: center; line-height: 1;
      font-family: "Anton", sans-serif; font-size: 76px; color: #ffffff; white-space: nowrap;
    }
    #bk-track { position: absolute; left: 240px; top: 150px; width: 340px; height: 140px; border-radius: 70px; background: #3a4660; }
    #bk-knob { position: absolute; left: 14px; top: 14px; width: 112px; height: 112px; border-radius: 56px; background: #ffffff;
      box-shadow: 0 6px 16px rgba(0, 0, 0, 0.35); }
    #root .bk-opt { position: absolute; top: 172px; width: 200px; text-align: center; font-family: "PoppinsHF", sans-serif; font-weight: 900; color: #ffffff; }
    #root .bk-opt b { display: block; font-size: 44px; line-height: 1.1; }
    #root .bk-opt i { display: block; font-style: normal; font-size: 30px; line-height: 1.3; opacity: 0.75; }
    #bk-mati { left: 40px; }
    #bk-hidup { left: 580px; color: #ff8a3d; }
    #bk-clock-wrap { position: absolute; left: 0; top: 300px; width: 1008px; display: flex; justify-content: center; }
    #bk-clock {
      height: 76px; padding: 0 30px 0 22px;
      display: flex; align-items: center; gap: 14px; border-radius: 38px; background: rgba(13, 24, 48, 0.92);
      border: 2px solid rgba(255, 255, 255, 0.1); white-space: nowrap;
    }
    #bk-clock-t { font-family: "Anton", sans-serif; font-size: 50px; color: #ffffff; line-height: 1; }
  </style>
  <div id="root" data-composition-id="bilik" data-width="1080" data-height="1920">
    <div id="bk-all">
      <div id="bk-clock-wrap"><div id="bk-clock">
        <svg width="40" height="40" viewBox="0 0 40 40"><circle cx="20" cy="20" r="16" fill="#ffe9a8" /><circle cx="28" cy="14" r="14" fill="#0d1830" /></svg>
        <span id="bk-clock-t">10:00 MLM</span>
      </div></div>

      <div id="bk-B" class="bk-room">__ROOM_B__
        <div id="bk-tagB" class="bk-tag">INVERTER</div>
        <div id="bk-setB" class="bk-set">SET 24°C</div>
      </div>
      <div id="bk-A" class="bk-room">__ROOM_A__
        <div id="bk-tagA" class="bk-tag">NON-INVERTER</div>
        <div id="bk-setA" class="bk-set">SET 24°C</div>
      </div>

      <div id="bk-PA" class="bk-panel">
        <div id="bk-tog">
          <div id="bk-mod">2 MOD JE</div>
          <div id="bk-mati" class="bk-opt"><b>MATI</b><i>0%</i></div>
          <div id="bk-track"><div id="bk-knob"></div></div>
          <div id="bk-hidup" class="bk-opt"><b>HIDUP</b><i>100%</i></div>
        </div>
        <div id="bk-gA-wrap">__GRAPH_A__
          <div id="bk-chipA" class="bk-chip">HIDUP</div>
        </div>
      </div>

      <div id="bk-PB" class="bk-panel">__GRAPH_B__
        <div id="bk-chipB1" class="bk-chip">LAJU</div>
        <div id="bk-chipB2" class="bk-chip">PERLAHAN</div>
        <div id="bk-henti">TAK BERHENTI ✓</div>
      </div>
    </div>
  </div>
  <script>
    (function () {
      // Beat times in seconds from the start of this scene (scene starts at 3.6 s in the film).
      const BEATS = {
        roomsIn: 0, setTemp: 3.5, focusA: 5.0, twoModes: 7.9, on: 8.6, off: 9.82, graphsA: 10.45,
        runA: [10.55, 17.35], swap: 17.4, tagB: 17.65, runB: [18.0, 24.5], laju: 19.74, perlahan: 22.43,
        henti: 24.03, exit: 24.65,
      };

      // ---------- the two thermostats, simulated once (deterministic) ----------
      const N = 600, X0 = 30, XW = 820;
      const tY = (T) => 176 - (T - 23) * (110 / 6.5);
      const pY = (p) => 340 - p * 78;
      function simulate(kind) {
        const T = [], P = [], ON = [], FAN = [], FLOW = [];
        let t = 29, on = true, p = 1, fan = 0, flow = 0;
        for (let i = 0; i <= N; i++) {
          const u = i / N, du = 1 / N;
          let target;
          if (kind === "non") {
            if (on && t <= 24) on = false;
            if (!on && t >= 26) on = true;
            target = on ? 1 : 0;
          } else {
            const k = Math.min(1, Math.max(0, (u - 0.36) / 0.28));
            const e = k * k * (3 - 2 * k);
            target = u < 0.36 ? 1 : 1 - 0.65 * e + (u > 0.64 ? 0.02 * Math.sin(u * 20) : 0);
          }
          if (i > 0) {
            p += (target - p) * Math.min(1, du * 70);
            if (kind === "non") {
              t += on ? -5.4 * (t - 21) * du : 2.67 * (31 - t) * du;
            } else {
              const k = Math.min(1, u / 0.3);
              t = u < 0.3 ? 29 - 5 * (1 - Math.pow(1 - k, 2.2)) : 24 + 0.06 * Math.sin(u * 25);
            }
            fan += p * 4200 * du;
            flow += p * 900 * du;
          }
          T.push(t); P.push(p); ON.push(kind === "non" ? on : true); FAN.push(fan); FLOW.push(flow);
        }
        return { T, P, ON, FAN, FLOW };
      }
      const SIM = { A: simulate("non"), B: simulate("inv") };

      function paths(s) {
        let tl = "", pl = "";
        for (let i = 0; i <= N; i++) {
          const x = (X0 + (XW * i) / N).toFixed(1);
          tl += (i ? " L" : "M") + x + " " + tY(s.T[i]).toFixed(1);
          pl += (i ? " L" : "M") + x + " " + pY(s.P[i]).toFixed(1);
        }
        return { tl, pl, area: pl + ` L${X0 + XW} 340 L${X0} 340 Z` };
      }
      const root = document.querySelector('[data-composition-id="bilik"]');
      const $ = (id) => root.querySelector("#" + id);
      for (const k of ["A", "B"]) {
        const ps = paths(SIM[k]);
        $(k + "-tline").setAttribute("d", ps.tl);
        $(k + "-pline").setAttribute("d", ps.pl);
        $(k + "-parea").setAttribute("d", ps.area);
      }

      function clockText(u) {
        const mins = 22 * 60 + Math.round((u * 540) / 10) * 10;
        let h = Math.floor(mins / 60) % 24;
        const m = mins % 60;
        const suffix = h >= 22 || h < 0 ? "MLM" : "PG";
        h = h % 12 === 0 ? 12 : h % 12;
        return `${h}:${String(m).padStart(2, "0")} ${suffix}`;
      }
      const lerp = (arr, f) => {
        const i = Math.min(N - 1, Math.floor(f));
        const r = f - i;
        return arr[i] + (arr[i + 1] - arr[i]) * r;
      };
      function draw(k, u) {
        const s = SIM[k], f = u * N, i = Math.round(f);
        const T = lerp(s.T, f), P = lerp(s.P, f);
        const x = X0 + XW * u;
        $(k + "-gclipr").setAttribute("width", (x - 20 + 4).toFixed(1));
        $(k + "-head").setAttribute("x1", x.toFixed(1));
        $(k + "-head").setAttribute("x2", x.toFixed(1));
        $(k + "-temp").textContent = T.toFixed(1) + "°";
        $(k + "-fan").setAttribute("transform", `rotate(${lerp(s.FAN, f).toFixed(1)} 816 244)`);
        $(k + "-disc").setAttribute("transform", `rotate(${(lerp(s.FAN, f) * 0.6).toFixed(1)} 820 104)`);
        $(k + "-air").setAttribute("opacity", Math.min(1, P * 1.2).toFixed(3));
        const off = (-lerp(s.FLOW, f)).toFixed(1);
        for (const n of [1, 2, 3]) $(`${k}-af${n}`).setAttribute("stroke-dashoffset", off);
        $(k + "-lamp").setAttribute("fill", s.ON[i] ? "#2ee6a6" : "#ff4d5a");
        $("bk-clock-t").textContent = clockText(u);
        if (k === "A") {
          $("A-sweat").setAttribute("opacity", Math.max(0, Math.min(1, (T - 25.2) / 0.6)).toFixed(3));
          const chip = $("bk-chipA");
          chip.textContent = s.ON[i] ? "HIDUP" : "MATI";
          chip.style.background = s.ON[i] ? "#ff8a3d" : "#9fb3d1";
        } else {
          const z = $("B-zzz");
          z.setAttribute("opacity", u > 0.45 ? "0.9" : "0");
          z.setAttribute("transform", `translate(0 ${(-6 * Math.sin(u * 30)).toFixed(1)})`);
        }
      }

      const B = BEATS;
      const tl = gsap.timeline({ paused: true });
      // --- two identical rooms ---
      tl.fromTo("#bk-A", { y: -70, opacity: 0, filter: "blur(10px)" }, { y: 0, opacity: 1, filter: "blur(0px)", duration: 0.7, ease: "expo.out" }, B.roomsIn);
      tl.fromTo("#bk-B", { y: 70, opacity: 0, filter: "blur(10px)" }, { y: 0, opacity: 1, filter: "blur(0px)", duration: 0.7, ease: "expo.out" }, B.roomsIn + 0.15);
      tl.fromTo(["#bk-setA", "#bk-setB"], { scale: 0, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.4, ease: "back.out(2)", stagger: 0.15 }, B.setTemp);
      // --- focus on the non-inverter room ---
      tl.to("#bk-B", { y: 160, opacity: 0, filter: "blur(8px)", duration: 0.35, ease: "power3.in" }, B.focusA);
      tl.to("#bk-setA", { scale: 0.6, opacity: 0, duration: 0.2, ease: "power3.in" }, B.focusA + 0.05);
      tl.fromTo("#bk-PA", { y: 180, opacity: 0 }, { y: 0, opacity: 1, duration: 0.6, ease: "expo.out" }, B.focusA + 0.2);
      tl.fromTo("#bk-tagA", { scale: 1.8, opacity: 0, rotation: -6, filter: "blur(8px)" }, { scale: 1, opacity: 1, rotation: -3, filter: "blur(0px)", duration: 0.3, ease: "power4.out" }, B.focusA + 0.3);
      tl.fromTo("#bk-gA-wrap", { opacity: 0 }, { opacity: 0, duration: 0.01 }, 0);
      tl.fromTo("#bk-mod", { opacity: 0, filter: "blur(8px)" }, { opacity: 1, filter: "blur(0px)", duration: 0.2, ease: "power4.out" }, B.twoModes);
      tl.fromTo(["#bk-mati", "#bk-hidup"], { opacity: 0.4 }, { opacity: 0.4, duration: 0.01 }, B.focusA);
      // ON
      tl.to("#bk-knob", { x: 200, duration: 0.22, ease: "back.out(1.6)" }, B.on);
      tl.to("#bk-track", { backgroundColor: "#ff8a3d", duration: 0.15 }, B.on);
      tl.to("#bk-hidup", { opacity: 1, scale: 1.08, duration: 0.2, ease: "power2.out" }, B.on);
      tl.to("#A-airpre", { opacity: 1, duration: 0.2 }, B.on);
      tl.to("#A-lamppre", { opacity: 1, duration: 0.05 }, B.on);
      tl.fromTo("#A-fanpre", { rotation: 0, svgOrigin: "816 244" }, { rotation: 420, svgOrigin: "816 244", duration: B.off - B.on, ease: "power1.in" }, B.on);
      // OFF
      tl.to("#bk-knob", { x: 0, duration: 0.22, ease: "back.out(1.6)" }, B.off);
      tl.to("#bk-track", { backgroundColor: "#3a4660", duration: 0.15 }, B.off);
      tl.to("#bk-hidup", { opacity: 0.4, scale: 1, duration: 0.2 }, B.off);
      tl.to("#bk-mati", { opacity: 1, scale: 1.08, duration: 0.2, ease: "power2.out" }, B.off);
      tl.to("#A-airpre", { opacity: 0, duration: 0.25 }, B.off);
      tl.to("#A-lamppre", { opacity: 0, duration: 0.05 }, B.off);
      tl.to("#A-fanpre", { rotation: 520, svgOrigin: "816 244", duration: 0.45, ease: "power2.out" }, B.off);
      // graphs take over
      tl.to("#bk-tog", { opacity: 0, filter: "blur(8px)", duration: 0.15, ease: "power2.in" }, B.graphsA - 0.08);
      tl.fromTo("#bk-gA-wrap", { opacity: 0, filter: "blur(8px)" }, { opacity: 1, filter: "blur(0px)", duration: 0.2, ease: "power4.out", immediateRender: false }, B.graphsA + 0.05);
      tl.set("#A-airpre", { opacity: 1 }, B.graphsA + 0.05);
      tl.fromTo("#bk-clock", { opacity: 0, y: -20 }, { opacity: 1, y: 0, duration: 0.4, ease: "expo.out" }, B.graphsA);
      const pa = { u: 0 };
      tl.fromTo(pa, { u: 0 }, { u: 1, duration: B.runA[1] - B.runA[0], ease: "none", immediateRender: false, onUpdate: () => draw("A", pa.u) }, B.runA[0]);
      // --- swap to the inverter room ---
      tl.to(["#bk-A", "#bk-PA"], { x: -1100, filter: "blur(16px)", duration: 0.4, ease: "power3.in" }, B.swap);
      tl.fromTo("#bk-B", { x: 1100, y: -360, opacity: 1, filter: "blur(16px)" }, { x: 0, y: -360, opacity: 1, filter: "blur(0px)", duration: 0.55, ease: "expo.out", immediateRender: false }, B.swap + 0.15);
      tl.fromTo("#bk-PB", { x: 1100, filter: "blur(16px)" }, { x: 0, filter: "blur(0px)", duration: 0.55, ease: "expo.out" }, B.swap + 0.2);
      tl.set("#bk-setB", { opacity: 0 }, B.swap);
      tl.set("#B-airpre", { opacity: 1 }, B.swap);
      tl.fromTo("#bk-tagB", { scale: 1.8, opacity: 0, rotation: -6, filter: "blur(8px)" }, { scale: 1, opacity: 1, rotation: -3, filter: "blur(0px)", duration: 0.3, ease: "power4.out" }, B.tagB);
      const pb = { u: 0 };
      tl.fromTo(pb, { u: 0 }, { u: 1, duration: B.runB[1] - B.runB[0], ease: "none", immediateRender: false, onUpdate: () => draw("B", pb.u) }, B.runB[0]);
      tl.fromTo("#bk-chipB1", { scale: 0, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.35, ease: "back.out(2)" }, B.laju);
      tl.to("#bk-chipB1", { scale: 0.6, opacity: 0, duration: 0.15, ease: "power3.in" }, B.perlahan - 0.12);
      tl.fromTo("#bk-chipB2", { scale: 0, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.35, ease: "back.out(2)" }, B.perlahan);
      tl.fromTo("#bk-henti", { scale: 1.8, opacity: 0, rotation: 4, filter: "blur(8px)" }, { scale: 1, opacity: 1, rotation: -2, filter: "blur(0px)", duration: 0.3, ease: "power4.out" }, B.henti);
      // --- exit ---
      tl.to("#bk-all", { scale: 0.92, opacity: 0, filter: "blur(12px)", duration: 0.28, ease: "power3.in" }, B.exit);
      window.__timelines["bilik"] = tl;
    })();
  </script>
</template>
"""

html = (HTML.replace("__ROOM_A__", room("A", "#e2885a"))
        .replace("__ROOM_B__", room("B", "#4fb99a"))
        .replace("__GRAPH_A__", graph("A", "#ff8a3d"))
        .replace("__GRAPH_B__", graph("B", "#2ee6a6")))
open(OUT, "w").write(html)
print("wrote", os.path.normpath(OUT))
