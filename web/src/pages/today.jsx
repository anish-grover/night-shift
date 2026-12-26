import { ArrowRight, Play } from '../icons'
import { motion } from 'motion/react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { ago, KINDS, NAMES, plainly, plural, split, useData, useNow } from '../data'
import { Scene } from '../scene'
import { Photo } from '../photo'
import { Count, cx, EASE, JobCard, lastHours } from '../ui'

const FAN = [[0, -137, -79], [0, 137, -79], [0, -137, 79], [0, 137, 79]]

const FLAT = [0, 0, 0], phone = matchMedia('(max-width:600px)')

export default function Today({ add }) {
  const { data: live } = useData('live'), { data: queue } = useData('queue'), { data: ins } = useData('insights'), now = useNow(1000), go = useNavigate()
  const w = live?.waiting || {}, msgs = (w.founder || 0) + (w.followup || 0) + (w.linkedin || 0), total = msgs + (w.application || 0) + (w.reply || 0)
  const parts = [w.reply && plural(w.reply, 'reply', 'replies'), w.application && plural(w.application, 'application'), msgs && plural(msgs, 'message')].filter(Boolean)
  const said = parts.length > 1 ? `${parts.slice(0, -1).join(', ')} and ${parts.at(-1)}` : parts[0]
  const d = new Date(now * 1000), h = d.getHours(), hello = h < 5 ? 'Still up?' : h < 12 ? 'Good morning.' : h < 18 ? 'Good afternoon.' : 'Good evening.'
  const pile = (queue || []).filter(q => q.status === 'pending').slice(0, 4), f = ins?.funnel
  const steps = [['/jobs', 'Agents find jobs', f?.[1].n, f && `good of ${f[0].n} found`, 'They search all day and draft for each good one.'], ['/desk', 'You read the drafts', live && total, 'on your desk', 'Change what you like, or skip.'],
    ['/tracker', 'You send', f?.[2].n, 'sent so far', 'Emails go when you press send. On job forms, you press Submit.'], ['/tracker', 'You track the answers', f?.[3].n, f?.[3].n === 1 ? 'interview' : 'interviews', 'Move a card when a company replies.']]
  const on = live?.agents.filter(a => !a.paused).length
  return (
    <>
      <section className="morning" data-theme="night" data-sky={h < 5 || h >= 20 ? 'night' : h < 9 ? 'dawn' : h < 17 ? 'day' : 'dusk'}>
        <Photo name={h < 6 || h >= 18 ? 'road' : 'city'}><Scene /></Photo>
        <div className="morning-say">
          <p className="clock">{String(h).padStart(2, '0')}:{String(d.getMinutes()).padStart(2, '0')}</p>
          <h1>{hello} <span>{!live ? '' : total ? `${said} on your desk.` : 'Your desk is clear.'}</span></h1>
          <div className="row"><Link className="btn dark" to={pile[0] ? `/desk?id=${pile[0].id}` : '/desk'}>{total ? 'Start with the best one' : 'Open the desk'} <ArrowRight size={17} /></Link><Link className="btn line" to="/night"><Play size={15} /> See how a night works</Link></div>
        </div>
        <div className="pile">{pile.map((q, i) => { const [role, co] = split(q.title), flat = phone.matches, at = flat ? FLAT : FAN[i]; return (
          <motion.button key={q.id} type="button" className="paper" style={{ zIndex: 9 - i }} onClick={() => go(`/desk?id=${q.id}`)} aria-label={`Open ${q.title}`}
            initial={{ opacity: 0, y: at[2] + 40, rotate: 0, x: at[1] }} animate={{ opacity: 1, rotate: at[0], x: at[1], y: at[2] }} whileHover={flat ? {} : { y: at[2] - 6, zIndex: 20 }} whileFocus={flat ? {} : { y: at[2] - 6, zIndex: 20 }} transition={{ type: 'spring', stiffness: 170, damping: 20, delay: 0 }}>
            <JobCard role={role} co={co} place={q.location} score={q.kind === 'application' ? q.score : undefined} foot={q.kind === 'application' ? q.form_state === 'ready' ? 'Form ready for your answers' : 'Resume and note written' : KINDS[q.kind]}>{(q.match?.asks || []).filter(a => a.line != null).slice(0, 3).map(a => <em key={a.text}>{a.text}</em>)}{!q.match?.asks?.some(a => a.line != null) && <small>{q.why || q.person_note}</small>}</JobCard>
          </motion.button>) })}</div>
        {ins && <Day hours={ins.hours} />}
      </section>
      {live && <div className="panels">
        <section><h2>Quick actions</h2><div className="quick"><Link to="/desk">Read drafts <ArrowRight size={16} /></Link><button type="button" onClick={add}>Add a job <ArrowRight size={16} /></button><Link to="/tracker">Record a reply <ArrowRight size={16} /></Link><Link to="/agents">Start an agent <ArrowRight size={16} /></Link></div></section>
        <Use title="Claude use today" n={live.spent} of={live.budget} show={v => `$${v.toFixed(2)}`} />
        <Use title="Agents switched on" n={on} of={live.agents.length} show={v => v} />
      </div>}
      <ol className="steps4" aria-label="How it works">{steps.map(([to, t, n, unit, help]) => <li key={t}><Link to={to}><b>{t}</b><strong>{n == null ? '–' : <Count n={n} />}<small>{unit}</small></strong><span>{help}</span><ArrowRight size={16} aria-hidden="true" /></Link></li>)}</ol>
      <div className="two">
        <section><h2>Working now</h2><Now live={live} now={now} /></section>
        <section><h2>What came in</h2><ul className="log">{(live?.activity || []).slice(0, 7).map((r, i) => <motion.li key={r.id} layout="position" initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: .4, delay: i * .03, ease: EASE }}><b>{NAMES[r.agent] || r.agent}</b><span className={cx(r.ok === 0 && 'bad')}>{r.ok === 0 ? plainly(r.note) : plural(r.found, 'result')}</span><time>{ago(r.ended, now)}</time></motion.li>)}</ul>{live && !live.activity.length && <p className="soft">Nothing yet. The first results land within an hour.</p>}</section>
      </div>
    </>
  )
}

/** How much of something is used, with its share marked on the bar. */
function Use({ title, n, of, show }) {
  const share = Math.min(1, of ? n / of : 0), pc = Math.round(share * 100)
  return <section className="use"><h2>{title}</h2><p>{show(n)} <span>/ {show(of)}</span></p><div><em>{pc}%</em><i><motion.i initial={{ scaleX: 0 }} animate={{ scaleX: share }} transition={{ duration: .9, ease: EASE }} /></i></div></section>
}

/** The last 24 hours. Point at an hour to see who worked in it. */
function Day({ hours }) {
  const list = lastHours(), [at, set] = useState(null), by = list.map(h => hours.filter(x => x.hour === h)), sum = by.map(b => b.reduce((a, x) => a + x.n, 0)), top = Math.max(1, ...sum)
  const text = at == null ? `${plural(sum.reduce((a, b) => a + b, 0), 'agent run')} in the last 24 hours` : `${String(list[at]).padStart(2, '0')}:00  ${by[at].length ? by[at].map(x => `${NAMES[x.agent] || x.agent} ${x.n}`).join(', ') : 'Nobody was working. The Mac may have been asleep.'}`
  return (
    <div className="day24" onMouseLeave={() => set(null)}><p aria-live="polite">{text}</p>
      <div>{sum.map((n, i) => <button key={i} type="button" className={cx(at === i && 'at')} onMouseEnter={() => set(i)} onFocus={() => set(i)} onClick={() => set(i)} aria-label={`${list[i]}:00, ${n} runs`}><motion.i initial={{ scaleY: 0 }} animate={{ scaleY: 1 }} transition={{ duration: .6, delay: .2 + i * .02, ease: EASE }} style={{ height: `${n ? 14 + 86 * n / top : 5}%` }} className={n ? 'on' : ''} />{i % 3 === 0 && <small>{String(list[i]).padStart(2, '0')}</small>}</button>)}</div></div>
  )
}

function Now({ live, now }) {
  if (!live) return null
  const busy = live.agents.filter(a => a.running), next = live.agents.filter(a => !a.running && !a.paused && a.next).sort((a, b) => a.next - b.next).slice(0, Math.max(2, 6 - busy.length))
  return <ul className="log">{busy.map(a => <li key={a.name} className="working"><b><i className="pulse" />{NAMES[a.name]}</b><span>{a.doing || a.what}</span><time>{Math.max(0, Math.round(now - a.since))} s</time></li>)}{next.map(a => <li key={a.name}><b>{NAMES[a.name]}</b><span>{a.what}</span><time>{a.next - now < 60 ? 'any moment' : `in ${Math.round((a.next - now) / 60)} min`}</time></li>)}{!busy.length && !next.length && <li><span>Every agent is paused.</span></li>}</ul>
}
