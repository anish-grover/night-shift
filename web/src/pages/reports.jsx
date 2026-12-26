import { motion } from 'motion/react'
import { useState } from 'react'
import { useSearchParams } from 'react-router'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useData } from '../data'
import { Count, cx, EASE, Head, Tabs, Wait } from '../ui'

const day = d => new Date(d + 'T12:00').toLocaleDateString([], { day: 'numeric', month: 'short' }), axis = { stroke: 'var(--soft)', fontSize: 13, tickLine: false, axisLine: false }
const Tip = ({ active, payload, label }) => active && payload?.length ? <div className="tip"><b>{day(label)}</b>{payload.map(p => <span key={p.name}><i style={{ background: p.color }} />{p.name} {p.unit === '$' ? `$${p.value.toFixed(2)}` : p.value}</span>)}</div> : null
const Chart = ({ data, children, height = 220, tick }) => <ResponsiveContainer width="100%" height={height}><BarChart data={data} barGap={2} margin={{ left: -18, right: 4, top: 8 }}><CartesianGrid vertical={false} stroke="var(--line)" /><XAxis dataKey="day" tickFormatter={day} minTickGap={30} {...axis} /><YAxis allowDecimals={!!tick} tickFormatter={tick} {...axis} /><Tooltip cursor={{ fill: 'var(--hover)' }} content={<Tip />} />{children}</BarChart></ResponsiveContainer>
const bar = { radius: 0, maxBarSize: 22, animationDuration: 700 }

export default function Reports() {
  const [params, setParams] = useSearchParams(), show = params.get('show') || 'charts'
  return <><Head title="Reports" soft={show === 'charts' ? 'Two weeks at a glance.' : 'Each day, written up.'}><Tabs label="Report" value={show} set={v => setParams(v === 'charts' ? {} : { show: v }, { replace: true })} items={[['charts', 'Charts'], ['briefs', 'Daily briefs']]} /></Head>{show === 'charts' ? <Charts /> : <Briefs />}</>
}

function Charts() {
  const { data: d } = useData('insights')
  if (!d) return <Wait />
  const top = Math.max(1, d.funnel[0].n), most = Math.max(1, ...d.sources.map(s => s.n))
  return (
    <div className="charts">
      <section className="wide funnel"><h2>From found to offer</h2><ol>{d.funnel.map((s, i) => <li key={s.step}><motion.i initial={{ scaleY: 0 }} animate={{ scaleY: 1 }} transition={{ duration: .7, delay: i * .08, ease: EASE }} style={{ height: `${Math.max(2, s.n / top * 100)}%` }} /><b><Count n={s.n} /></b><span>{s.step}</span></li>)}</ol></section>
      <section className="wide"><h2>Jobs found each day</h2><p className="legend"><span><i style={{ background: 'var(--quiet)' }} />All jobs</span><span><i style={{ background: 'var(--lamp)' }} />Good fit</span></p><Chart data={d.days} height={250}><Bar dataKey="found" name="All jobs" fill="var(--quiet)" {...bar} /><Bar dataKey="good" name="Good fit" fill="var(--lamp)" {...bar} /></Chart></section>
      <section><h2>Sent by you</h2><p className="soft">{d.emails ? `${d.replies} of ${d.emails} founder emails got a reply.` : 'No founder emails sent yet.'}</p><Chart data={d.days}><Bar dataKey="sent" name="Sent" fill="var(--lamp)" {...bar} /></Chart></section>
      <section><h2>Claude use</h2><p className="soft">An estimate at list prices. It counts against your plan.</p><Chart data={d.days} tick={v => `$${v}`}><Bar dataKey="usd" name="About" unit="$" fill="var(--quiet)" {...bar} /></Chart></section>
      <section className="wide"><h2>Where jobs came from</h2><ul className="sources">{d.sources.map((s, i) => <li key={s.source}><span>{s.source || 'Unknown'}</span><div><motion.i initial={{ scaleX: 0 }} animate={{ scaleX: s.n / most }} transition={{ duration: .7, delay: i * .05, ease: EASE }} /><motion.i className="good" initial={{ scaleX: 0 }} animate={{ scaleX: s.good / most }} transition={{ duration: .7, delay: .1 + i * .05, ease: EASE }} /></div><b>{s.n}<small>{s.good} good</small></b></li>)}</ul></section>
    </div>
  )
}

function Briefs() {
  const { data } = useData('briefs'), [i, set] = useState(0), b = data?.[i]
  const inline = s => s.split(/(\*\*[^*]+\*\*|https?:\/\/[^\s)]+)/).map((x, n) => x.startsWith('**') ? <b key={n}>{x.slice(2, -2)}</b> : /^https?:/.test(x) ? <a key={n} className="link" href={x} target="_blank" rel="noopener noreferrer">{new URL(x).hostname.replace('www.', '')}</a> : x)
  if (!b) return <Wait />
  const name = x => /^\d{4}-\d\d-\d\d/.test(x) ? new Date(x.slice(0, 10) + 'T12:00').toLocaleDateString([], { weekday: 'short', day: 'numeric', month: 'short' }) + (x.length > 10 ? `, ${x.slice(11)}` : '') : x
  return <div className="briefs"><nav aria-label="Briefs">{data.map((x, n) => <button key={x.name} type="button" className={cx(n === i && 'on')} aria-current={n === i || undefined} onClick={() => set(n)}>{n === i && <motion.i layoutId="brief" transition={{ duration: .3, ease: EASE }} />}{name(x.name)}</button>)}</nav>
    <motion.article key={i} className="letter" initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .35, ease: EASE }}>{b.text.split('\n').map((l, n) => l.startsWith('## ') ? <h3 key={n}>{l.slice(3)}</h3> : l.startsWith('# ') ? <h2 key={n}>{l.slice(2)}</h2> : l.startsWith('- ') ? <p key={n} className="li">{inline(l.slice(2))}</p> : l ? <p key={n}>{inline(l)}</p> : null)}</motion.article></div>
}
