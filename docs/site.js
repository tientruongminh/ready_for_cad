const $ = s => document.querySelector(s), still = matchMedia('(prefers-reduced-motion: reduce)'), narrow = matchMedia('(max-width: 767px)')
const seen = (el, f, o) => { const io = new IntersectionObserver(e => { if (e[0].isIntersecting) { io.disconnect(); f() } }, o); io.observe(el) }

// text blocks rise once when they come into view
for (const el of document.querySelectorAll('section:not(.story)>h2,section:not(.story)>p,.film video,.panel,.rail,.after,.chat dl,.grid')) { el.classList.add('rv'); seen(el, () => el.classList.add('in'), {threshold: .12}) }

// opening scene. scroll position p: 0 closed, 1 open, 2 gears, 3 bearings
const clamp = x => Math.max(0, Math.min(1, x)), ease = x => (x = clamp(x), x * x * (3 - 2 * x)), mix = (a, b, k) => a + (b - a) * k
function pose(p, turn) {
  const a = ease((p - .35) / .6), b = ease((p - 1.35) / .5), c = ease((p - 2.4) / .5), small = narrow.matches
  const d = {open: a + b * 8 + c * 5, inner: c, turn, yaw: .62 + a * .12 + b * .2 - c * .3, pitch: .42 - b * .12, dist: 1180 + a * 620 - b * 880 + c * 140,
    x: small ? 0 : .4, y: 0, glow: b * (1 - c) + c, hot: c > .5 ? ['brg_in', 'brg_out'] : ['wheel']}
  d.glow = c > .5 ? (c - .5) * 2 : b * (1 - c * 2)
  if (small) d.dist *= 1.15
  return d
}
async function opening() {
  const box = $('#story'), canvas = $('#gl'), {createStage} = await import('./stage.js'), s = await createStage(canvas)
  const beats = [...box.querySelectorAll('.beat')]
  let on = false, turn = 0, last = 0, shown = null, raf = 0
  const where = () => { // centre of the screen measured in text blocks
    const mid = innerHeight / 2 + 32
    let p = 0
    beats.forEach((b, i) => { const r = b.getBoundingClientRect(); if (i && r.top < mid + r.height / 2) p = i - 1 + clamp((mid + r.height / 2 - r.top) / r.height) })
    return p
  }
  const size = () => s.size(canvas.clientWidth, canvas.clientHeight)
  function frame(now) {
    raf = 0
    const dt = Math.min(.05, (now - last) / 1000), to = still.matches ? Math.round(where()) : where()
    last = now
    if (still.matches) { if (shown !== to) s.draw(pose(shown = to, 0)) }
    else { turn += dt * .5; shown = shown == null ? to : shown + (to - shown) * Math.min(1, dt * 9); s.draw(pose(shown, turn)) }
    if (on) raf = requestAnimationFrame(frame)
  }
  size(); s.draw(pose(0, 0)); box.classList.add('ready')
  new ResizeObserver(() => { size(); shown = null; if (!raf) raf = requestAnimationFrame(frame) }).observe(canvas)
  new IntersectionObserver(e => { on = e[0].isIntersecting; if (on && !raf) raf = requestAnimationFrame(frame) }).observe(box)
}
opening().catch(() => {}) // no WebGL: the still picture stays

// the real sheet: pick a part, see its numbers
async function sheet() {
  const [svg, parts] = await Promise.all([fetch('sample/truc-ra.svg').then(r => r.text()), fetch('sample/parts.json').then(r => r.json())])
  const V = $('#sheet'), chips = $('#chips'), facts = $('#facts')
  V.innerHTML = svg
  const groups = [...V.querySelectorAll('g[data-part]')], at = e => { const k = e.target.closest?.('g[data-part]')?.dataset.part; return parts[k] ? k : null }
  const mark = (c, k) => groups.forEach(g => g.classList.toggle(c, g.dataset.part == k))
  function pick(k) {
    mark('on', k)
    for (const b of chips.children) b.setAttribute('aria-pressed', b.dataset.k == k)
    const t = document.createElement('table')
    for (const [name, value, how, guess] of parts[k].rows) {
      const tr = t.insertRow()
      for (const x of [name, value]) tr.insertCell().textContent = x
      const td = tr.insertCell()
      if (guess) { const m = document.createElement('mark'); m.textContent = 'giả định'; td.append(m, ' ') }
      td.append(how)
    }
    t.setAttribute('aria-label', parts[k].name); facts.replaceChildren(t)
  }
  for (const [k, p] of Object.entries(parts)) { const b = document.createElement('button'); b.type = 'button'; b.dataset.k = k; b.textContent = p.name; b.onclick = () => pick(k); chips.append(b) }
  V.onclick = e => { const k = at(e); if (k) pick(k) }
  V.onpointermove = e => mark('over', at(e)); V.onpointerleave = () => mark('over', null)
  pick('coupling')
}
seen($('#thu'), () => sheet().catch(() => { $('#facts').textContent = 'Không tải được số liệu của bản vẽ. Tải lại trang để thử lại.' }), {rootMargin: '600px'})

// the same view before and after one message
seen($('#change'), async () => {
  const el = $('#change'), r = await fetch('sample/change.svg')
  if (!r.ok) return
  el.innerHTML = await r.text(); el.querySelectorAll('.new path').forEach(p => p.setAttribute('pathLength', 1))
  seen(el, () => requestAnimationFrame(() => el.classList.add('in')), {threshold: .4})
}, {rootMargin: '600px'})
