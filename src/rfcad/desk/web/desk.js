import {sheet, solid} from '/view.js'

const $ = id => document.getElementById(id)
const el = (tag, props = {}, ...kids) => { const e = document.createElement(tag); for (const [k, v] of Object.entries(props)) k in e && k != 'role' ? e[k] = v : e.setAttribute(k, v); e.append(...kids.filter(x => x != null && x !== false)); return e }
const icon = n => { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), u = document.createElementNS('http://www.w3.org/2000/svg', 'use'); s.setAttribute('class', 'i'); s.setAttribute('aria-hidden', 'true'); u.setAttribute('href', '/icons.svg#' + n); s.append(u); return s }
const api = async (path, body) => {
  const r = await fetch('/api/' + path, body instanceof FormData ? {method: 'POST', body} : body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : {})
  const d = await r.json().catch(() => ({}))
  if (!r.ok) throw Error(typeof d.detail == 'string' ? d.detail : r.status == 429 ? 'Too many requests. Wait a moment and try again.' : 'That did not work. Try again.')
  return d
}
const count = (n, one, many = one + 's') => `${n} ${n == 1 ? one : many}`
const TABS = [['findings', 'Findings', 'warning-circle'], ['ask', 'Ask', 'chat-text'], ['docs', 'Documents', 'files'], ['log', 'Issue log', 'clipboard-text']]
let me, P, tab = 'findings', open = null, asked = null, change = null, panes = []
const at = p => `p/${P.id}/${p}`

// ---- stage -----------------------------------------------------------------
const stop = () => { for (const p of panes) p.view?.stop(); panes = [] }
function show(list) {
  stop()
  $('stage').replaceChildren(...list.map(s => {
    const view = el('div', {className: 'view'}), p = {view: null}
    const tool = (n, label, f) => el('button', {className: 'b', title: label, 'aria-label': label, onclick: () => p.view && f(p.view)}, icon(n))
    panes.push(p)
    const pane = el('section', {className: 'pane', 'aria-label': s.title}, el('div', {className: 'cap'}, el('div', {}, el('b', {}, s.title), el('span', {}, s.sub || '')),
      s.file && el('a', {className: 'b', href: '/api/' + at('file/' + s.file), download: s.file, title: 'Download ' + s.file, 'aria-label': 'Download ' + s.file}, icon('download-simple')),
      tool('magnifying-glass-plus', 'Zoom in', v => v.zoom(1.5)), tool('magnifying-glass-minus', 'Zoom out', v => v.zoom(1 / 1.5)), tool('corners-out', 'Show all', v => v.fit())), view)
    queueMicrotask(async () => {
      try {
        const v = s.model ? await solid(view, '/api/' + at('file/' + P.model), s.item) : sheet(view, '/api/' + at(`page/${s.file.replace(/\.pdf$/, '')}-${s.page}.webp`), s.size, s.boxes)
        if (!panes.includes(p)) return v.stop()
        p.view = v
        if (s.note) view.append(el('div', {className: 'note'}, s.note))
      } catch { view.replaceChildren(el('div', {className: 'note'}, 'This view could not be loaded. 3D needs WebGL in the browser.')) }
    })
    return pane
  }))
}
const size = (file, page) => { const d = [...P.docs, ...P.incoming].find(d => d.file == file); return d.pages.find(p => p.n == page) }
const paper = (d, page = 1, boxes = [], note) => ({title: `${d.number || d.doc} rev ${d.rev}`, sub: [d.title, `page ${page}`].filter(Boolean).join(', '), file: d.file, page, boxes, size: size(d.file, page), note})
const val = e => e.value == null ? 'not listed' : typeof e.value == 'number' ? `${e.value} ${e.unit || ''}`.trim() : e.value
function source(e) {
  if (e.item) return {title: '3D model', sub: `item ${e.item}: ${val(e)}`, model: true, item: e.item}
  if (!e.file) return null
  const d = P.docs.find(d => d.number == e.doc && d.status == 'current')
  return e.page ? {...paper(d, e.page, e.boxes), sub: `${d.title}: ${val(e)}`} : {...paper(d, 1), note: `The DXF ${e.text} measures ${val(e)}. The PDF of the same drawing is shown here.`}
}
const overview = () => show([P.model ? {title: P.name, sub: '3D model, drag to turn', model: true} : paper(P.docs[0])])

// ---- findings ---------------------------------------------------------------
const score = e => (e.boxes?.length ? 2 : 0) + (e.item ? 3 : 0) + (e.file ? 1 : 0)
function pick(f) {
  open = f.id
  const a = f.evidence.find(e => e.odd && e.page) || f.evidence[0], rest = f.evidence.filter(e => e != a && !e.odd && source(e)).sort((x, y) => score(y) - score(x))
  f.shown = [a, rest[0]].filter(Boolean)
  show(f.shown.map(source)); draw()
}
function finding(f) {
  const on = f.id == open
  const card = el('article', {className: `card${on ? ' on' : ''} st-${f.status == 'dismissed' ? 'dismissed' : 'x'}`}, el('button', {className: 'head', 'aria-expanded': on, onclick: () => on ? (open = null, overview(), draw()) : pick(f)},
    el('b', {}, f.subject), f.message, el('span', {className: 'meta'}, el('span', {}, f.owner), el('span', {className: 'st-' + f.status}, f.status == 'open' ? 'Open' : `${f.status[0].toUpperCase() + f.status.slice(1)} by ${f.by}`))))
  if (!on) return card
  const ev = el('div', {className: 'ev'}, ...f.evidence.map(e => { const s = source(e); return el('button', {disabled: !s, 'aria-pressed': f.shown?.includes(e) || false, onclick: () => { const other = f.shown.find(x => x != e && (!x.item || !e.item)) || f.shown[0]; f.shown = other == e ? [e] : [other, e]; show(f.shown.map(source)); draw() }},
    el('span', {}, e.source + (e.rev ? ` rev ${e.rev}` : '')), el('span', {className: 'v'}, val(e)), e.text && el('span', {className: 'q'}, e.text)) }))
  const note = el('textarea', {rows: 2, value: f.note || '', id: 'note'}), err = el('p', {className: 'err', role: 'alert'})
  const send = status => async () => { try { await api(at('findings/' + f.id), {status, note: note.value}); await refresh() } catch (e) { err.textContent = e.message } }
  card.append(el('div', {className: 'body'}, ev, !f.mine ? el('p', {className: 'dim'}, `${f.owner} or the lead engineer decides this one.`)
    : f.status == 'open' ? el('div', {className: 'body', style: 'padding:0'}, el('label', {htmlFor: 'note'}, 'Note'), note, el('div', {className: 'row'}, el('button', {className: 'b go', onclick: send('confirmed')}, icon('check'), 'Confirm'), el('button', {className: 'b', onclick: send('dismissed')}, icon('x'), 'Not a problem')), err)
    : el('div', {className: 'body', style: 'padding:0'}, f.note && el('p', {}, f.note), el('div', {className: 'row'}, el('button', {className: 'b', onclick: send('open')}, 'Open again')), err)))
  return card
}
function findings() {
  const out = [], n = P.findings.filter(f => f.status == 'open').length
  if (change) out.push(el('div', {className: 'card on', role: 'status'}, el('div', {className: 'body', style: 'padding:14px'}, el('b', {}, `${change.number} is now revision ${change.rev}`), ...change.cleared.map(t => el('p', {}, 'Cleared: ' + t)), ...change.new.map(t => el('p', {}, 'New: ' + t)), !change.cleared.length && !change.new.length && el('p', {}, 'The findings did not change.'))))
  if (P.checks) out.push(el('p', {className: 'dim'}, `${count(P.checks, 'check')} in ${P.check_ms} ms. ${count(n, 'open finding')}.`))
  out.push(...P.findings.map(finding))
  if (!P.findings.length) out.push(el('h2', {}, P.checks ? 'No differences found' : 'Nothing to compare yet'), el('p', {className: 'dim'}, P.checks ? 'These checks found no difference between the documents and the model.' : 'This project has one specification and no drawings or model.'))
  return out
}

// ---- ask ----------------------------------------------------------------------
const WORD = {answered: 'Answered from the documents', conflict: 'The documents disagree', missing: 'Not in the documents', unverified: 'Check this answer', pages: 'Closest pages'}
async function ask(q) {
  asked = {q}; draw()
  try { asked = {q, ...await api(at('ask'), {question: q})}; const s = cites(asked); s.length ? show(s.slice(0, asked.status == 'conflict' ? 2 : 1)) : overview() } catch (e) { asked = {q, error: e.message} }
  if (tab == 'ask') draw()
}
const cites = a => (a.citations || []).map(c => ({...paper(c, c.page, c.boxes), doc: c.doc}))
function answered(a) {
  if (a.error) return [el('p', {className: 'err', role: 'alert'}, a.error)]
  if (!a.status) return [el('div', {className: 'wait'}), el('div', {className: 'wait', style: 'width:70%'}), el('p', {className: 'dim', role: 'status'}, 'Reading the documents')]
  const s = cites(a), out = [el('h2', {className: 'st-' + a.status}, WORD[a.status])]
  if (a.answer) out.push(el('p', {className: 'said'}, a.answer))
  if (a.unsupported?.length) out.push(el('p', {className: 'err'}, 'No quote supports: ' + a.unsupported.join(', ')))
  if (a.stale?.length) out.push(el('p', {className: 'err'}, `You have changed ${a.stale.join(', ')} since this answer was recorded.`))
  if (a.mode == 'search') out.push(el('p', {className: 'dim'}, s.length ? 'Only the listed questions have a recorded answer on this public site. For yours, the search found these pages.' : 'No page in this project matches. Only the listed questions have a recorded answer on this public site.'))
  out.push(el('div', {className: 'ev'}, ...a.citations.map((c, i) => el('button', {onclick: () => show([s[i]])}, el('span', {}, `${c.doc} rev ${c.rev}, page ${c.page}`), el('span', {className: 'v'}, c.scan ? 'scan' : ''), el('span', {className: 'q'}, c.quote)))))
  if (a.mode == 'recorded') out.push(el('p', {className: 'dim'}, `Recorded answer from ${a.model}, ${a.date}, ${a.seconds} s. Every quote was found on its page by code.`))
  if (a.mode == 'live') out.push(el('p', {className: 'dim'}, `${a.model}, ${a.seconds} s. Every quote was found on its page by code.`))
  out.push(report(`Question: ${a.q}`))
  return out
}
function report(about) {
  const b = el('button', {className: 'b', onclick: () => { const t = el('input', {id: 'why', maxLength: 500}), err = el('p', {className: 'err', role: 'alert'})
    const f = el('form', {className: 'body', style: 'padding:0;display:grid;gap:8px', onsubmit: async e => { e.preventDefault(); try { P.issues = await api(at('issues'), {about, text: t.value}); f.replaceWith(el('p', {role: 'status'}, 'Saved to the issue log.')); tabs() } catch (x) { err.textContent = x.message } }}, el('label', {htmlFor: 'why'}, 'What is wrong?'), t, el('div', {}, el('button', {className: 'b go'}, 'Save')), err)
    b.replaceWith(f); t.focus() }}, icon('flag'), 'Report a problem')
  return el('div', {}, b)
}
function asking() {
  const q = el('textarea', {rows: 2, id: 'q', required: true, minLength: 3, maxLength: 300, value: asked?.q || ''})
  const form = el('form', {style: 'display:grid;gap:8px', onsubmit: e => { e.preventDefault(); ask(q.value) }}, el('label', {htmlFor: 'q'}, `Ask the ${P.id} documents`), q, el('div', {}, el('button', {className: 'b go'}, 'Ask')))
  q.onkeydown = e => { if (e.key == 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit() } }
  return [form, ...(asked ? answered(asked) : []), P.questions.length && el('h2', {}, 'Recorded questions'), el('div', {className: 'chips'}, ...P.questions.filter(x => x.question != asked?.q).map(x => el('button', {onclick: () => { $('panel').scrollTop = 0; ask(x.question) }}, x.question)))].filter(Boolean)
}

// ---- documents ------------------------------------------------------------------
function docs() {
  const out = []
  if (P.incoming.length) out.push(el('h2', {}, 'Waiting for approval'), ...P.incoming.map(d => { const err = el('p', {className: 'err', role: 'alert'}), n = d.read['DRAWING NO'], r = d.read.REV
    return el('div', {className: 'card'}, el('button', {className: 'head', onclick: () => show([...[P.docs.find(x => x.number == n && x.status == 'current')].filter(Boolean).map(x => paper(x)), {...paper({...d, number: n || 'New file', rev: r || '?'}), sub: 'waiting for approval'}])}, el('b', {}, n ? `${n} revision ${r}` : 'New file'), d.type ? `Read as ${d.type}, ${d.discipline}: ${d.title}.` : 'Number and revision were read from the title block.'),
      el('div', {className: 'body'}, el('div', {className: 'row'}, el('button', {className: 'b go', onclick: async e => { e.target.disabled = true; try { change = await api(at(`incoming/${d.file}/approve`), {}); tab = 'findings'; open = null; await refresh(); overview(); $('panel').scrollTop = 0 } catch (x) { err.textContent = x.message; e.target.disabled = false } }}, icon('check'), 'Approve and check')), err)) }))
  if (P.live) { const f = el('input', {type: 'file', accept: '.pdf,.dxf', multiple: true, id: 'up'}), err = el('p', {className: 'err', role: 'alert'})
    f.onchange = async () => { const b = new FormData(); for (const x of f.files) b.append(/\.dxf$/i.test(x.name) ? 'dxf' : 'pdf', x); err.textContent = 'Reading the file'; try { await api(at('upload'), b); await refresh() } catch (x) { err.textContent = x.message } }
    out.push(el('label', {htmlFor: 'up'}, 'Add a PDF, with its DXF if there is one'), f, err) }
  const list = s => el('div', {className: 'docs'}, ...P.docs.filter(d => d.status == s).map(d => el('button', {className: 'doc' + (s == 'current' ? '' : ' old'), onclick: () => show([paper(d), ...(d.pages.length > 1 ? [paper(d, 2)] : [])])}, el('b', {}, d.number), el('b', {}, 'Rev ' + d.rev), el('span', {}, d.title), el('span', {}, d.engineer))))
  out.push(el('h2', {}, 'Current'), list('current'))
  if (P.model) out.push(el('button', {className: 'doc', onclick: () => overview()}, el('b', {}, '3D model'), el('b', {}, 'STEP'), el('span', {}, P.name), el('span', {}, '')))
  if (P.docs.some(d => d.status == 'superseded')) out.push(el('h2', {}, 'Superseded, not used for answers'), list('superseded'))
  return out
}

const log = () => [el('h2', {}, 'Issue log'), ...(P.issues.length ? P.issues.map(i => el('div', {className: 'card'}, el('div', {className: 'body', style: 'padding:12px 14px;gap:4px'}, el('b', {}, i.text), el('span', {}, i.about), el('span', {className: 'dim'}, `${i.by}, ${i.at}`)))) : [el('p', {className: 'dim'}, 'No problems reported. Use Report a problem under an answer.')])]

// ---- frame ------------------------------------------------------------------------
function tabs() {
  const n = {findings: P.findings.filter(f => f.status == 'open').length, docs: P.docs.filter(d => d.status == 'current').length, log: P.issues.length}
  $('tabs').replaceChildren(...TABS.map(([k, name, i]) => el('button', {role: 'tab', id: 'tab-' + k, 'aria-selected': k == tab, 'aria-controls': 'panel', onclick: () => { tab = k; draw(); $('panel').scrollTop = 0 }}, icon(i), n[k] ? `${name} ${n[k]}` : name)))
}
function draw() {
  tabs()
  $('panel').setAttribute('aria-labelledby', 'tab-' + tab)
  $('panel').replaceChildren(...{findings, ask: asking, docs, log}[tab]())
}
async function refresh() { const shown = P.findings.find(f => f.id == open)?.shown?.map(e => e.source); P = await api('p/' + P.id); const f = P.findings.find(f => f.id == open); if (f && shown) f.shown = f.evidence.filter(e => shown.includes(e.source)); draw() }
async function enter(id) {
  P = await api('p/' + id); open = asked = change = null
  $('project').value = id; $('report').href = '/api/' + at('report.docx'); $('csv').href = '/api/' + at('findings.csv')
  overview(); draw()
}
async function frame(m, want) {
  me = m
  $('who').replaceChildren(...me.people.map(p => el('button', {onclick: () => sign(p.name)}, el('b', {}, p.name), el('span', {}, p.projects.join(', ')), el('span', {}, p.role))))
  if (!me.user) return $('signin').showModal()
  $('user').replaceChildren(...me.people.map(p => el('option', {value: p.name}, `${p.name}, ${p.role.toLowerCase()}`))); $('user').value = me.user
  $('project').replaceChildren(...me.projects.map(p => el('option', {value: p.id}, p.name)))
  await enter(me.projects.some(p => p.id == want) ? want : me.projects[0].id)
}
const sign = async name => { const m = await api('signin', {user: name}); $('signin').close(); await frame(m, P?.id) }
$('signin').addEventListener('cancel', e => e.preventDefault())
$('user').onchange = e => sign(e.target.value)
$('project').onchange = e => enter(e.target.value)
$('reset').onclick = async () => { await api('reset', {}); await enter(P.id) }
frame(await api('me')).catch(e => $('panel').replaceChildren(el('p', {className: 'err'}, e.message)))
