// Music box: "O Tannenbaum" (traditional), synthesised in the browser. Shared by the tree and the gift page.
// On by default. Browsers may hold sound back until the first tap or key press; it then fades in by itself.
const Box = (() => {
  let ctx, music, fx, timer, next = 0, bar = 0, want = false, playing = false, woke = -1e9;
  const LEVEL = .46, hz = m => 440 * 2 ** ((m - 69) / 12), listeners = [];
  const store = (s, k, v) => { try { return v === undefined ? s.getItem(k) : s.setItem(k, v); } catch { return null; } };
  const tell = () => listeners.forEach(f => f({ on: want, playing, blocked: want && !playing }));

  function init() {
    ctx = new (window.AudioContext || window.webkitAudioContext)();
    music = ctx.createGain(); music.gain.value = 0; fx = ctx.createGain(); fx.gain.value = .5;
    const len = ctx.sampleRate * 3.4 | 0, ir = ctx.createBuffer(2, len, ctx.sampleRate);
    for (let c = 0; c < 2; c++) { const d = ir.getChannelData(c); for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / len) ** 3.2; }
    const rev = ctx.createConvolver(); rev.buffer = ir; const wet = ctx.createGain(); wet.gain.value = .55;
    for (const b of [music, fx]) { b.connect(ctx.destination); b.connect(rev); } rev.connect(wet); wet.connect(ctx.destination);
    ctx.onstatechange = () => { if (ctx.state === 'running' && want) play(); };
  }
  function note(m, t, v = .2, len = 2.4, out = music) {
    for (const [k, a, d] of [[1, 1, 1], [2, .28, .6], [3.01, .16, .34], [5.43, .07, .14]]) {
      if (hz(m) * k > 15000) continue; const o = ctx.createOscillator(), g = ctx.createGain(); o.frequency.value = hz(m) * k;
      g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(v * a, t + .004); g.gain.exponentialRampToValueAtTime(1e-4, t + len * d);
      o.connect(g); g.connect(out); o.start(t); o.stop(t + len * d + .05);
    }
  }
  // [midi, start beat] per 3/4 bar; the upbeat sits at 2.5 of the bar before
  const F = [41, 57, 60], C7 = [48, 58, 64], Gm = [43, 58, 62];
  const A = [[[65, 0], [65, .75], [65, 1], [67, 2]], [[69, 0], [69, .75], [69, 1], [69, 2.5]], [[67, 0], [69, .5], [70, 1], [64, 2]], [[67, 0], [65, 1]]], Ah = [[F, F, F], [F, F, F], [Gm, Gm, C7], [C7, F, F]];
  const B = [[[72, 0], [69, .5], [74, 1], [72, 2.5]], [[72, 0], [70, .75], [70, 1], [70, 2.5]], [[70, 0], [67, .5], [72, 1], [70, 2.5]], [[70, 0], [69, .75], [69, 1]]], Bh = [[F, F, F], [C7, C7, C7], [C7, C7, C7], [F, F, F]];
  const up = m => [m, 2.5], bars = [[[up(60)], null]], push = (P, H, last) => P.forEach((b, i) => bars.push([i === 3 ? [...b, up(last)] : b, H[i]]));
  push(A, Ah, 60); push(A, Ah, 72); push(B, Bh, 60); push(A, Ah, 60);
  const beat = .66;
  function schedule() {
    while (next < ctx.currentTime + 1.2) {
      const [mel, h] = bars[bar];
      for (const [m, b] of mel) note(m + 12, next + b * beat, .17);
      if (h) h.forEach((c, i) => i && c[0] === h[0][0] ? (note(c[1] + 12, next + i * beat, .035, 1.5), note(c[2] + 12, next + i * beat, .035, 1.5)) : note(c[0] + 12, next + i * beat, .09, 2.6));
      next += 3 * beat; bar = bar + 1 < bars.length ? bar + 1 : 1;
    }
  }
  function play() {
    if (playing) return; playing = true; const t = ctx.currentTime;
    music.gain.cancelScheduledValues(t); music.gain.setValueAtTime(.0001, t); music.gain.linearRampToValueAtTime(LEVEL * .35, t + 2.2); music.gain.linearRampToValueAtTime(LEVEL, t + 5.5);
    next = t + .15; schedule(); clearInterval(timer); timer = setInterval(schedule, 400); tell();
  }
  function start() { want = true; if (!ctx) init(); if (ctx.state === 'running') play(); else { ctx.resume().catch(() => {}); setTimeout(tell, 600); } tell(); }
  function stop() { want = false; playing = false; clearInterval(timer); if (ctx) { const t = ctx.currentTime; music.gain.cancelScheduledValues(t); music.gain.setTargetAtTime(0, t, .25); } tell(); }
  // the first gesture anywhere lets the browser play
  for (const e of ['pointerdown', 'pointerup', 'touchend', 'keydown', 'click']) addEventListener(e, () => { if (want && ctx && ctx.state !== 'running') { woke = performance.now(); ctx.resume().catch(() => {}); } }, { capture: true, passive: true });
  document.addEventListener('visibilitychange', () => { if (!ctx) return; if (document.hidden) ctx.suspend(); else if (want) ctx.resume().catch(() => {}); });
  addEventListener('pagehide', () => store(sessionStorage, 'tree-bar', bar));
  const live = () => want && ctx && ctx.state === 'running';
  const strew = (ns, gap, v, len) => { if (live()) ns.forEach((n, i) => note(n, ctx.currentTime + .02 + i * gap, v * (1 - .3 * i / ns.length), len, fx)); };
  return {
    // on unless this visitor switched it off before
    auto() { bar = +store(sessionStorage, 'tree-bar') || 0; if (store(localStorage, 'tree-music') !== 'off') start(); else tell(); },
    toggle() { if (want && performance.now() - woke < 700) return; if (want) stop(); else { bar = 0; start(); } store(localStorage, 'tree-music', want ? 'on' : 'off'); },
    listen(f) { listeners.push(f); tell(); },
    chime(i) { const s = [77, 79, 81, 84, 86, 89]; strew([s[i % 6], s[(i + 2) % 6] + 12], .12, .15, 3); },
    // a harp climbing with the spiral, the star's bright chord, and the light bursting from a gift
    rise(sec) { const s = [0, 2, 4, 7, 9], n = 26; strew(Array.from({ length: n }, (_, i) => 53 + 12 * Math.floor(i / 5) - (i / 5 > 4 ? 12 : 0) + s[i % 5]), sec / n, .055, 2.2); },
    star() { strew([65, 77, 81, 84], .01, .16, 5); strew([89, 93, 96, 101, 105, 108], .06, .13, 4); },
    burst() { strew([65, 77], .01, .13, 2.6); strew([84, 89, 93, 96, 101, 105], .045, .12, 2.4); },
    shimmer(k = 0) { strew([89, 93, 96, 101, 105].map(n => n + (k % 3) * 2 - 2), .07, .06, 1.8); },
    ribbon() { strew([96, 93, 89, 86, 84, 81], .09, .05, 1.2); },
    reveal() { strew([65, 69, 72, 77, 81, 84, 89, 93, 96], .085, .12, 3.4); }
  };
})();
