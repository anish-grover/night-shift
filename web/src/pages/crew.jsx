import { Minus, Play, Plus } from '../icons'
import { motion } from 'motion/react'
import { useEffect, useState } from 'react'
import { ago, NAMES, plainly, plural, useAct, useData, useNow } from '../data'
import { cx, EASE, Find, Head, lastHours, Strip, Switch, Tabs, Tag, Wait } from '../ui'

export function Agents() {
  const { data } = useData('live'), { data: ins } = useData('insights'), run = useAct(), now = useNow(), [open, setOpen] = useState(null), hours = lastHours()
  if (!data) return <Wait />
  const share = Math.min(1, data.spent / (data.budget || 1)), next = a => a.next ? a.next - now < 60 ? 'Starts any moment' : `Starts in ${Math.round((a.next - now) / 60)} min` : 'Not started'
  return (
    <>
      <Head title="The crew" soft="Each agent has one job."><div className="budget"><p><b>${data.spent.toFixed(2)}</b> of ${data.budget.toFixed(2)} Claude use today</p><div><motion.i initial={{ scaleX: 0 }} animate={{ scaleX: share }} transition={{ duration: .8, ease: EASE }} /></div></div></Head>
      <div className="crew-rows">{data.agents.map((a, i) => { const mine = open === a.name, counts = hours.map(h => ins?.hours.find(x => x.agent === a.name && x.hour === h)?.n || 0); return (
        <motion.section key={a.name} className={cx('agent', mine && 'open', a.running && 'running', a.paused && 'paused')} initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .45, delay: i * .03, ease: EASE }}>
          <div className="agent-row">
            <button type="button" className="agent-name" aria-expanded={mine} onClick={() => setOpen(mine ? null : a.name)}><b>{a.running && <i className="pulse" />}{NAMES[a.name]}</b><span>{a.running ? a.doing || 'Starting' : a.what}</span></button>
            <Strip counts={counts} hours={hours} />
            <p className={cx('agent-state', a.ok === 0 && !a.running && 'bad')}>{a.paused ? 'Off' : a.running ? `Working, ${Math.max(0, Math.round(now - a.since))} s` : a.ok === 0 ? 'Had a problem' : next(a)}</p>
            <div className="row"><button className="icon" disabled={a.running} onClick={() => run({ do: 'run', agent: a.name })} aria-label={`Run ${NAMES[a.name]} now`} title="Run now"><Play size={17} /></button><Switch on={!a.paused} set={on => run({ do: 'set', key: `paused.${a.name}`, value: on ? 0 : 1 }, true)} label={`${NAMES[a.name]} on`} /></div>
          </div>
          <div className={cx('fold', mine && 'open')}><div inert={!mine}><dl><div><dt>Last 24 hours</dt><dd>{plural(a.runs, 'run')}, {plural(a.found, 'result')}{a.errors > 0 && `, ${plural(a.errors, 'problem')}`}</dd></div><div><dt>Last run</dt><dd>{ago(a.last, now)}{a.note && `: ${plainly(a.note)}`}</dd></div><div><dt>Runs every</dt><dd>{a.every ? a.every < 60 ? `${a.every} minutes` : plural(a.every / 60, 'hour') : 'Set times'}</dd></div><div><dt>Claude use today</dt><dd>{a.calls ? `${plural(a.calls, 'call')}, about $${a.usd.toFixed(2)}` : 'None'}</dd></div></dl></div></div>
        </motion.section>) })}</div>
    </>
  )
}

const LIMITS = {
  daily_budget_usd: ['Claude budget a day', 'In dollars at list prices. Agents pause when it is reached.', 0.5], min_score: ['Lowest fit to draft', 'Jobs under this are listed, not drafted.', 5], max_pending_per_type: ['Most drafts waiting', 'Agents stop once this many of a type wait for you.', 5],
  founder_emails_per_day: ['Founder emails a day', 'At most 10, so your address is not marked as spam.', 1], follow_up_after_days: ['Days before a follow-up', 'One per person, only if they have not replied.', 1],
}
function Limit({ name, conf }) {
  const run = useAct(), [v, set] = useState(conf.value), [title, help, step] = LIMITS[name], n = Number(v), nudge = d => set(Math.min(conf.max, Math.max(conf.min, n + d)))
  useEffect(() => set(conf.value), [conf.value])
  return <li><label htmlFor={name}><b>{title}</b><span>{help}</span></label><form className="stepper" onSubmit={e => { e.preventDefault(); run({ do: 'set', key: `limits.${name}`, value: v }) }}><button type="button" className="icon" onClick={() => nudge(-step)} aria-label={`Less: ${title}`}><Minus size={16} /></button><input id={name} type="number" min={conf.min} max={conf.max} step={step} value={v} onChange={e => set(e.target.value)} /><button type="button" className="icon" onClick={() => nudge(step)} aria-label={`More: ${title}`}><Plus size={16} /></button><button className="btn dark" disabled={n === conf.value}>Save</button></form></li>
}

export function Settings() {
  const { data } = useData('settings'), { data: live } = useData('live'), run = useAct(), [tab, set] = useState('limits'), [q, setQ] = useState('')
  if (!data) return <Wait />
  return (
    <>
      <Head title="Settings" soft="Changes apply from the next run." />
      <Tabs label="Section" value={tab} set={set} items={[['limits', 'Limits'], ['speed', 'How often'], ['facts', 'Your facts'], ['feeds', 'Company feeds', data.feeds.length]]} />
      <motion.div key={tab} className="sheet" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .3, ease: EASE }}>
        {tab === 'limits' && <ul className="set" data-limits>{Object.entries(data.limits).map(([k, c]) => <Limit key={k} name={k} conf={c} />)}</ul>}
        {tab === 'speed' && <><p className="soft">Agents that use Claude cost more when they run more often.</p><ul className="set">{live?.agents.map(a => <li key={a.name}><label htmlFor={a.name}><b>{NAMES[a.name]}</b><span>{a.what}</span></label><select id={a.name} value={a.every} onChange={e => run({ do: 'set', key: `every.${a.name}`, value: e.target.value })}>{[...new Set([5, 10, 15, 30, 60, 90, 120, 180, 360, 720, 1440, a.every])].sort((x, y) => x - y).map(m => <option key={m} value={m}>{m < 60 ? `${m} min` : `${m / 60} h`}</option>)}</select></li>)}</ul></>}
        {tab === 'facts' && <><p className="soft">Agents may only use the facts marked In use. Change them in profile.yaml.</p><ul className="set">{data.facts.map(f => <li key={f.text}><span>{f.text}</span><Tag tone={f.ok ? 'good' : ''}>{f.ok ? 'In use' : 'Hidden'}</Tag></li>)}</ul></>}
        {tab === 'feeds' && <><p className="soft">Read straight from each company, with no Claude use.</p><Find label="Search companies" value={q} set={setQ} /><ul className="set feeds">{data.feeds.filter(f => f.token.toLowerCase().includes(q.toLowerCase())).map(f => <li key={f.kind + f.token}><span>{f.token}</span><Tag tone={f.fails ? 'warn' : ''}>{f.fails ? plural(f.fails, 'failed read') : f.kind}</Tag></li>)}</ul></>}
      </motion.div>
    </>
  )
}
