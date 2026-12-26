/* The online demo has no server. This stands in for it, with invented data kept in this tab only.
   It is part of the demo build and not of the app you install. */
import saved from '../demo/data.json'

const now = () => Date.now() / 1000, TIMES = ['found', 'created', 'acted', 'checked', 'last', 'ended'], shift = now() - saved.at
const fresh = x => Array.isArray(x) ? x.map(fresh) : x && typeof x === 'object'
  ? Object.fromEntries(Object.entries(x).map(([k, v]) => [k, TIMES.includes(k) && v > 1e9 ? v + shift : fresh(v)])) : x
const db = Object.fromEntries(['live', 'queue', 'jobs', 'people', 'pipeline', 'settings', 'briefs'].map(k => [k, fresh(saved[k])]))
const skipped = {}, iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
const count = f => db.pipeline.filter(f).length

const long = d => d.toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }).replace(',', '')
db.briefs.forEach(b => {       // headings carry the day the sample was saved, so give them today's
  const end = new Date(), start = new Date(end - 7 * 864e5), short = d => d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short' })
  b.text = b.text.replace(/^# Internship brief, .*/, `# Internship brief, ${long(end)}`).replace(/^# Weekly review, .*/, `# Weekly review, ${short(start)} to ${short(end)} ${end.getFullYear()}`)
})

const reads = {
  live() {
    const t = now(), waiting = {}
    db.queue.forEach(q => { waiting[q.kind] = (waiting[q.kind] || 0) + 1 })
    return { ...db.live, waiting, now: t, budget: db.settings.limits.daily_budget_usd.value, sample: true, agents: db.live.agents.map(a => ({ ...a, next: t + a.every * 60 - t % (a.every * 60) })) }
  },
  insights() {
    const days = saved.insights.days.map((d, i) => { const at = new Date(); at.setDate(at.getDate() - 13 + i); return { ...d, day: iso(at), sent: count(p => iso(new Date(p.acted * 1000)) === iso(at)) } })
    const steps = { Sent: count(() => true), Interviews: count(p => ['interview', 'offer'].includes(p.stage)), Offers: count(p => p.stage === 'offer') }
    return { ...saved.insights, days, hours: saved.insights.hours.map(h => ({ ...h, hour: (((h.hour + new Date().getHours() - new Date(saved.at * 1000).getHours()) % 24) + 24) % 24 })), funnel: saved.insights.funnel.map(f => ({ ...f, n: steps[f.step] ?? f.n })) }
  },
}

function finish(q, f) {
  db.queue = db.queue.filter(x => x !== q)
  db.pipeline.unshift({ id: q.id, kind: q.kind, title: q.title, link: q.link, acted: now(), recipient: f.recipient || q.recipient, body: f.body || q.body, stage: 'sent' })
  db.jobs.forEach(j => { if (j.url === q.link) j.status = 'applied' })
}

const does = {
  visit: () => [true, ''],
  send(f, q) { finish(q, f); return [true, 'Marked as sent. This is the demo, so no email left.'] },
  done(f, q) { finish(q, f); return [true, 'Marked as done.'] },
  reject(f, q) { skipped[q.id] = q; db.queue = db.queue.filter(x => x !== q); return [true, 'Skipped.'] },
  restore(f) { const q = skipped[f.id]; if (!q) return [false, 'That item cannot be restored.']; delete skipped[f.id]; db.queue.push(q); db.queue.sort((a, b) => a.kind.localeCompare(b.kind) || (b.score || 0) - (a.score || 0)); return [true, 'Back in your queue.'] },
  answers(f, q) { q.body = f.body; Object.entries(f.answers || {}).forEach(([k, v]) => { if (q.fields[k]) q.fields[k] = { ...q.fields[k], answer: String(v) } }); return [true, 'Answers saved.'] },
  fill: () => [false, 'In your own copy, a Chrome window opens here with the form filled in.'],
  rescore: () => [false, 'In your own copy, Claude reads the post and rebuilds the resume.'],
  run: () => [false, 'Agents do not run in the demo. Install your own copy to start them.'],
  stage(f) { const p = db.pipeline.find(x => x.id === f.id); if (!p) return [false, 'Unknown stage.']; p.stage = f.stage; return [true, 'Moved.'] },
  want(f) { const j = db.jobs.find(x => x.id === f.id); j.wanted = 1; j.status = 'scored'; return [true, 'In your own copy, the writer prepares this one next.'] },
  dismiss(f) { db.jobs.find(x => x.id === f.id).status = 'dismissed'; return [true, 'Dismissed.'] },
  addjob(f) {
    if (!f.title?.trim() || !/^https?:\/\//.test(f.url || '')) return [false, 'Add a title and a full link starting with https://.']
    db.jobs.unshift({ id: Date.now(), title: f.title, company: f.company || '', location: '', url: f.url, source: 'added by you', description: f.description || '', found: now(), score: null, why: 'You added this one', status: 'scored', live: '', checked: 0, wanted: 1 })
    return [true, 'Added, in this tab only.']
  },
  set(f) {
    const [group, name] = f.key.split('.'), v = Number(f.value), l = db.settings.limits[name]
    if (group === 'limits') { if (!(v >= l.min && v <= l.max)) return [false, `Choose a value from ${l.min} to ${l.max}.`]; l.value = v }
    else { const a = db.live.agents.find(x => x.name === name); if (group === 'every') a.every = v; else a.paused = !!v }
    return [true, 'Saved, in this tab only.']
  },
}

export const read = async name => structuredClone(reads[name] ? reads[name]() : db[name])
export async function change(f) {
  const q = db.queue.find(x => x.id === f.id)
  if (['send', 'done', 'reject', 'answers'].includes(f.do) && !q) return { ok: false, message: 'That item was already handled.' }
  const [ok, message] = does[f.do] ? does[f.do](f, q) : [false, 'Nothing to do.']
  return { ok, message }
}
