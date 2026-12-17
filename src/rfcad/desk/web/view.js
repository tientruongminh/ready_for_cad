// Two viewers: a page image with marks on it, and the 3D model with one item picked out.
const still = matchMedia('(prefers-reduced-motion: reduce)').matches
const clamp = (x, a, b) => Math.min(b, Math.max(a, x))

export function sheet(box, url, page, boxes = []) {
  const el = document.createElement('div'), img = new Image()
  el.className = 'sheet'; img.alt = ''; img.draggable = false; img.src = url; el.append(img)
  el.style.width = page.w + 'px'; el.style.height = page.h + 'px'
  for (const [x0, y0, x1, y1] of boxes) {
    const m = document.createElement('div'); m.className = 'hit'
    m.style.cssText = `left:${x0}px;top:${y0}px;width:${x1 - x0}px;height:${y1 - y0}px`; el.append(m)
  }
  box.replaceChildren(el)
  let k = 1, x = 0, y = 0, touched = false
  const put = ease => { el.classList.toggle('ease', !!ease); el.style.transform = `translate(${x}px,${y}px) scale(${k})` }
  const whole = () => { const w = box.clientWidth, h = box.clientHeight; k = Math.min((w - 24) / page.w, (h - 24) / page.h); x = (w - page.w * k) / 2; y = Math.max(12, (h - page.h * k) / 2); return k }
  const focus = () => {
    if (!boxes.length) return whole()
    const w = box.clientWidth, h = box.clientHeight, a = Math.min(...boxes.map(b => b[0])), b = Math.min(...boxes.map(b => b[1])), c = Math.max(...boxes.map(b => b[2])), d = Math.max(...boxes.map(b => b[3]))
    k = Math.max(whole(), Math.min(w / Math.max(330, (c - a) * 1.25), h / Math.max(150, (d - b) * 2)))
    x = w / 2 - (a + c) / 2 * k; y = h / 2 - (b + d) / 2 * k
  }
  const zoom = (f, px = box.clientWidth / 2, py = box.clientHeight / 2, ease) => { const n = clamp(k * f, .15, 8); x = px - (px - x) * n / k; y = py - (py - y) * n / k; k = n; touched = true; put(ease) }
  whole(); put()
  requestAnimationFrame(() => requestAnimationFrame(() => { focus(); put(!still) }))
  const on = new AbortController(), o = {signal: on.signal}, pts = new Map()
  box.addEventListener('wheel', e => { e.preventDefault(); const r = box.getBoundingClientRect(); zoom(Math.exp(-e.deltaY * .0015), e.clientX - r.left, e.clientY - r.top) }, {...o, passive: false})
  box.addEventListener('pointerdown', e => { pts.set(e.pointerId, e); box.setPointerCapture(e.pointerId) }, o)
  box.addEventListener('pointermove', e => {
    const p = pts.get(e.pointerId); if (!p) return
    const q = [...pts.values()].find(v => v.pointerId != e.pointerId)
    if (q) { const r = box.getBoundingClientRect(), d = v => Math.hypot(v.clientX - q.clientX, v.clientY - q.clientY); if (d(p) > 9) zoom(d(e) / d(p), (e.clientX + q.clientX) / 2 - r.left, (e.clientY + q.clientY) / 2 - r.top) }
    else { x += e.clientX - p.clientX; y += e.clientY - p.clientY; touched = true; put() }
    pts.set(e.pointerId, e)
  }, o)
  for (const t of ['pointerup', 'pointercancel']) box.addEventListener(t, e => pts.delete(e.pointerId), o)
  const ro = new ResizeObserver(() => { if (!touched) { focus(); put() } }); ro.observe(box)
  return {zoom: f => zoom(f, undefined, undefined, !still), fit: () => { whole(); touched = true; put(!still) }, stop: () => { on.abort(); ro.disconnect() }}
}

let one = null // the model is kept: one WebGL context for the whole page
export async function solid(box, url, item, close = 1) {
  one ??= make()
  const s = await one
  box.replaceChildren(s.canvas)
  await s.load(url)
  s.size(box)
  if (close == 1) s.pick(item); else s.start(close)
  const ro = new ResizeObserver(() => s.size(box)); ro.observe(box)
  s.size(box)
  return {zoom: s.zoom, fit: s.fit, stop: () => ro.disconnect()}
}

async function make() {
  const [T, {GLTFLoader}, {OrbitControls}] = await Promise.all([import('three'), import('/three/loaders/GLTFLoader.js'), import('/three/controls/OrbitControls.js')])
  const R = new T.WebGLRenderer({antialias: true, alpha: true}), S = new T.Scene(), C = new T.PerspectiveCamera(32, 1, 10, 60000), O = new OrbitControls(C, R.domElement)
  R.setPixelRatio(Math.min(2, devicePixelRatio)); R.toneMapping = T.ACESFilmicToneMapping
  S.add(new T.HemisphereLight(0xffffff, 0x8794a1, 2.6)); const sun = new T.DirectionalLight(0xffffff, 2.4); sun.position.set(.6, 1, .4); C.add(sun); S.add(C)
  const ink = new T.LineBasicMaterial({color: 0x14181d, transparent: true, opacity: .45}), faint = new T.LineBasicMaterial({color: 0x64707c, transparent: true, opacity: .22})
  const hot = new T.MeshStandardMaterial({color: 0xd9531e, metalness: .2, roughness: .5}), ghost = new T.MeshStandardMaterial({color: 0xa7b2bd, metalness: .1, roughness: .7, transparent: true, opacity: .2, depthWrite: false})
  let now = '', parts = [], root = null, run = 0
  const draw = () => R.render(S, C)
  O.addEventListener('change', draw)
  const look = (b, pad) => {
    const c = b.getCenter(new T.Vector3()), r = Math.max(b.getSize(new T.Vector3()).length() / 2, pad), to = new T.Vector3(.8, .5, 1).setLength(r / Math.sin(C.fov * Math.PI / 360) / Math.min(1, C.aspect)).add(c)
    const p0 = C.position.clone(), t0 = O.target.clone(), my = ++run, start = performance.now()
    const step = t => { if (my != run) return; const u = still ? 1 : clamp((t - start) / 900, 0, 1), e = 1 - (1 - u) ** 3; C.position.lerpVectors(p0, to, e); O.target.lerpVectors(t0, c, e); O.update(); draw(); if (u < 1) requestAnimationFrame(step) }
    requestAnimationFrame(step)
  }
  R.domElement.addEventListener('pointerdown', () => run++)
  const all = () => new T.Box3().setFromObject(root), fit = () => look(all(), 0)
  return {
    canvas: R.domElement, fit,
    start(close) { const b = all(), r = b.getSize(new T.Vector3()).length() / 2; b.getCenter(O.target); O.target.y -= r * .1; C.position.set(.8, .5, 1).setLength(r / Math.sin(C.fov * Math.PI / 360) / Math.min(1, C.aspect) / close).add(O.target); O.enableZoom = false; O.enablePan = false; O.update(); draw() },
    size(box) { const w = box.clientWidth, h = box.clientHeight; if (!w || !h) return; R.setSize(w, h, false); C.aspect = w / h; C.updateProjectionMatrix(); draw() },
    zoom(f) { run++; C.position.sub(O.target).divideScalar(f).add(O.target); O.update(); draw() },
    async load(url) {
      if (url == now) return
      const g = await new GLTFLoader().loadAsync(url)
      if (root) S.remove(root)
      root = g.scene; parts = []; now = url
      const list = []
      root.traverse(o => { if (o.isMesh) list.push(o) })
      for (const m of list) {
        let n = m; while (n && !(n.userData.name || '').includes('|')) n = n.parent
        const line = new T.LineSegments(new T.EdgesGeometry(m.geometry, 28), ink); m.add(line)
        m.material = m.material.clone(); m.material.metalness = .3; m.material.roughness = .5
        parts.push({m, line, plain: m.material, item: n ? n.userData.name.split('|')[0] : ''})
      }
      S.add(root)
      const b = all(), r = b.getSize(new T.Vector3()).length()
      b.getCenter(O.target); C.position.copy(O.target).add(new T.Vector3(.8, .5, 1).setLength(r * 2.4)); C.far = r * 12; C.near = r / 200; C.updateProjectionMatrix()
    },
    pick(item) {
      const b = new T.Box3(), any = item && parts.some(p => p.item == item)
      for (const p of parts) { const on = p.item == item; p.m.material = !any ? p.plain : on ? hot : ghost; p.line.material = !any || on ? ink : faint; if (any && on) b.expandByObject(p.m) }
      any ? look(b, all().getSize(new T.Vector3()).length() * .3) : fit()
    },
  }
}
