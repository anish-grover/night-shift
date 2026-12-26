import { ArrowDownUp, ArrowRight, ExternalLink, Plus } from '../icons'
import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { ago, plural, safe, useAct, useData } from '../data'
import { Photo } from '../photo'
import { Scene } from '../scene'
import { cx, EASE, Empty, Find, Fit, Head, Live, Mark, Modal, Score, Tabs, Tag, Wait } from '../ui'

const has = (q, ...s) => q.toLowerCase().split(/\s+/).every(w => s.join(' ').toLowerCase().includes(w))
const STATUS = { new: ['', 'Waiting for a score'], scored: ['', 'Scored'], drafted: ['lamp', 'On your desk'], applied: ['good', 'Applied'], closed: ['', 'Closed'], dismissed: ['', 'Dismissed'], sent: ['good', 'Sent'] }
const Status = ({ s, person }) => <Tag tone={(STATUS[s] || [''])[0]}>{person && s === 'new' ? 'Waiting for a draft' : (STATUS[s] || [0, s])[1]}</Tag>
const useWide = () => { const m = matchMedia('(min-width: 1000px)'), [w, set] = useState(m.matches); useEffect(() => { const f = e => set(e.matches); m.addEventListener('change', f); return () => m.removeEventListener('change', f) }, []); return w }

/** A list beside an open paper. On a phone the paper slides over the list. */
function Split({ rows, row, paper, title, label, cover }) {
  const [params, setParams] = useSearchParams(), wide = useWide(), [max, setMax] = useState(40), id = Number(params.get('id')), chosen = rows.find(r => r.id === id), at = chosen || (wide ? rows[0] : null)
  const open = i => setParams(i ? { id: i } : {}, { replace: true })
  return (
    <div className="split">
      <div><ul className="rows" aria-label={label}>{rows.slice(0, max).map((r, i) => <motion.li key={r.id} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .4, delay: Math.min(i, 10) * .025, ease: EASE }}><button type="button" aria-current={at === r || undefined} onClick={() => open(r.id)}>{row(r)}</button></motion.li>)}</ul>
        {rows.length > max && <button className="btn line" onClick={() => setMax(max + 40)}>Show more</button>}</div>
      {wide ? <div className="split-paper"><AnimatePresence mode="wait" initial={false}>{at && <motion.article key={at.id} className="letter" initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, transition: { duration: .09 } }} transition={{ duration: .32, ease: EASE }}>{cover ? <div className="cover"><Photo name={['city', 'road'][at.id % 2]}><Scene /></Photo><h2>{title(at)}</h2></div> : <h2>{title(at)}</h2>}{paper(at)}</motion.article>}</AnimatePresence></div>
        : <Modal open={!!at} close={() => open(null)} title={at ? title(at) : ''} side>{at && paper(at)}</Modal>}
    </div>
  )
}

export function Jobs({ add }) {
  const { data, isLoading } = useData('jobs'), { data: queue = [] } = useData('queue'), run = useAct(), jobs = data || [], [params] = useSearchParams()
  const [q, setQ] = useState(''), [view, setView] = useState('active'), [sort, setSort] = useState('score')
  const views = { active: j => !['closed', 'dismissed', 'applied'].includes(j.status), applied: j => j.status === 'applied', closed: j => ['closed', 'dismissed'].includes(j.status) }, n = k => jobs.filter(views[k]).length
  useEffect(() => { const j = jobs.find(x => x.id === Number(params.get('id'))); if (j && !views[view](j)) setView(Object.keys(views).find(k => views[k](j))) }, [params, !!data])
  const rows = useMemo(() => jobs.filter(j => views[view](j) && has(q, j.title, j.company, j.location, j.source)).sort((a, b) => sort === 'score' ? (b.score ?? -1) - (a.score ?? -1) : b.found - a.found), [data, view, q, sort])
  return (
    <>
      <Head title="Jobs" soft={data && `${jobs.length} found, ${plural(jobs.filter(j => j.score >= 65).length, 'good fit')}.`}><button className="btn dark" onClick={add}><Plus size={17} /> Add a job by link</button></Head>
      <div className="filters"><Find label="Search role, company or place" value={q} set={setQ} /><Tabs label="Status" value={view} set={setView} items={[['active', 'Active', n('active')], ['applied', 'Applied', n('applied')], ['closed', 'Closed', n('closed')]]} /><button className="btn plain" onClick={() => setSort(sort === 'score' ? 'found' : 'score')}><ArrowDownUp size={16} /> {sort === 'score' ? 'Best fit first' : 'Newest first'}</button></div>
      {isLoading ? <Wait /> : !rows.length ? <Empty title={q ? 'No job matches that.' : 'No jobs here yet.'} label={q ? 'Clear search' : undefined} onClick={() => setQ('')} /> : <Split cover label="Jobs" rows={rows} title={j => j.title}
        row={j => <><Mark name={j.company || j.title} /><span><b>{j.title}</b><small>{[j.company, j.location].filter(Boolean).join(', ')}</small></span><Status s={j.status} /><Score n={j.score} /></>}
        paper={j => { const d = queue.find(x => x.kind === 'application' && x.status === 'pending' && x.link === j.url), listed = j.wanted && j.status !== 'dismissed'; return <>
          <p className="soft">{[j.company, j.location].filter(Boolean).join(', ')}</p><Fit n={j.score} big /><div className="tags"><Status s={j.status} />{j.status !== 'closed' && <Live state={j.live} />}</div>{j.why && <p className="quote">{j.why}</p>}
          <div className="row">{d && <Link className="btn dark" to={`/desk?id=${d.id}`}>Open the draft <ArrowRight size={17} /></Link>}{safe(j.url) && <a className={cx('btn', d ? 'line' : 'dark')} href={j.url} target="_blank" rel="noopener noreferrer">Open their page <ExternalLink size={16} /></a>}
            {['scored', 'new', 'dismissed'].includes(j.status) && <button className="btn line" disabled={!!listed} onClick={() => run({ do: 'want', id: j.id })}>{listed ? 'Next for the writer' : 'Draft this one'}</button>}{['scored', 'new'].includes(j.status) && <button className="btn plain" onClick={() => run({ do: 'dismiss', id: j.id })}>Dismiss</button>}</div>
          <h4>What the post says</h4><p className="post">{j.description || 'Only the title was available.'}</p><p className="soft">Found {ago(j.found)} through {j.source}</p></> }} />}
    </>
  )
}

export function People() {
  const { data, isLoading } = useData('people'), { data: queue = [] } = useData('queue'), all = data || [], [q, setQ] = useState(''), [kind, setKind] = useState('all')
  const rows = all.filter(p => (kind === 'all' || p.kind === kind) && has(q, p.name, p.role, p.company, p.note)), n = k => all.filter(p => p.kind === k).length
  return (
    <>
      <Head title="People" soft="Who is worth a message, and why." />
      <div className="filters"><Find label="Search name, company or reason" value={q} set={setQ} /><Tabs label="Type" value={kind} set={setKind} items={[['all', 'All', all.length], ['founder', 'Founders', n('founder')], ['recruiter', 'Recruiters', n('recruiter')]]} /></div>
      {isLoading ? <Wait /> : !rows.length ? <Empty title={q ? 'Nobody matches that.' : 'No people found yet.'} label={q ? 'Clear search' : undefined} onClick={() => setQ('')} /> : <Split label="People" rows={rows} title={p => p.name}
        row={p => <><Mark name={p.name} round /><span><b>{p.name}</b><small>{[p.role, p.company].filter(Boolean).join(', ')}</small></span><Status s={p.status} person /></>}
        paper={p => { const d = queue.find(x => x.status === 'pending' && x.title.startsWith(p.name)); return <>
          <p className="soft">{[p.role, p.company].filter(Boolean).join(', ')}</p><div className="tags"><Status s={p.status} person />{p.email && <Tag tone="good">Published email</Tag>}</div><p className="quote">{p.note}</p>
          <div className="row">{d && <Link className="btn dark" to={`/desk?id=${d.id}`}>Open the draft <ArrowRight size={17} /></Link>}{safe(p.evidence) && <a className={cx('btn', d ? 'line' : 'dark')} href={p.evidence} target="_blank" rel="noopener noreferrer">See the source <ExternalLink size={16} /></a>}</div>
          <p className="soft">Found {ago(p.found)}</p></> }} />}
    </>
  )
}
