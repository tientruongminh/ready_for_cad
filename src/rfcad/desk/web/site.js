// The evidence pairs behind the four findings, and the 3D model in the hero.
const PAIRS = [
  ['seat-table', '204-M-010 revision C, shaft table', 'Shaft table with 115 mm marked at the drive side bearing seat', 'seat-note', '204-M-010 revision C, revision note', 'Revision note: bearing seats 110 was 115'],
  ['tie-list', '204-G-001 revision C, parts list', 'Parts list, item 10 tie beam, quantity 4', 'tie-model', '3D model, item 10', '3D model with three tie beams marked'],
  ['plate-list', '204-G-001 revision C, parts list', 'Parts list, base plate PL20', 'plate-note', '204-S-001 revision B, note 1', 'Drawing note, base plate 25 thick'],
  ['guard-list', '204-G-001 revision C, parts list', 'Parts list ending at item 20', 'guard-model', '3D model, item 21', '3D model with the coupling guard marked'],
]
const tabs = [...document.querySelectorAll('[role=tab]')], pair = document.getElementById('pair')
const choose = n => {
  tabs.forEach((t, i) => { t.setAttribute('aria-selected', i == n); t.tabIndex = i == n ? 0 : -1 })
  pair.setAttribute('aria-labelledby', tabs[n].id)
  pair.querySelectorAll('figure').forEach((f, i) => { const [src, cap, alt] = PAIRS[n].slice(i * 3); f.firstChild.src = `/media/${src}.webp`; f.firstChild.alt = alt; f.lastChild.textContent = cap })
  pair.classList.remove('new'); void pair.offsetWidth; pair.classList.add('new')
}
tabs.forEach((t, i) => {
  t.onclick = () => choose(i)
  t.onkeydown = e => { const d = {ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1}[e.key]; if (d) { e.preventDefault(); const n = (i + d + tabs.length) % tabs.length; choose(n); tabs[n].focus() } }
})

// The picture stays until someone with a mouse reaches for the model, so nobody downloads 3 MB they do not use.
const box = document.getElementById('model')
if (matchMedia('(hover:hover) and (pointer:fine)').matches) box.addEventListener('pointerenter', async () => {
  try {
    const {solid} = await import('/view.js'), stage = document.createElement('div')
    stage.style.cssText = 'position:absolute;inset:0;visibility:hidden'; box.append(stage)
    await solid(stage, '/media/model.glb', '', 1.12)
    stage.style.visibility = ''; box.querySelector('img').remove()
  } catch { /* no WebGL: the picture is still right */ }
}, {once: true})
