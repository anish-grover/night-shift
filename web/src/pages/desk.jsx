import { ArrowLeft, ArrowRight, Check, Copy, Ellipsis, ExternalLink, FileText } from '../icons'
import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useId, useMemo, useRef, useState } from 'react'
import { useSearchParams } from 'react-router'
import { toast } from 'sonner'
import { ago, KINDS, plural, resumeUrl, safe, split, useAct, useData } from '../data'
import { cx, EASE, Empty, Fit, Item, Live, Match, Menu, Modal, Score, Tabs, Tag, Wait } from '../ui'

const EMAIL = ['founder', 'followup', 'reply']
const HOW = { profile: 'From your profile', 'cover note': 'Your cover note', yours: 'You answered this', 'your earlier answer': 'Your earlier answer', 'drafted, please check': 'Drafted, please check' }
const FLY = { in: { opacity: 0, y: 26, scale: .97 }, on: { opacity: 1, y: 0, scale: 1 }, off: how => how === 'send' ? { opacity: 0, y: -460, x: 180, rotate: 7, scale: .55, pointerEvents: 'none' } : how === 'skip' ? { opacity: 0, y: 70, rotate: -2, scale: .94, pointerEvents: 'none' } : { opacity: 0, transition: { duration: .12 }, pointerEvents: 'none' } }

export default function Desk() {
  const { data: queue, isLoading } = useData('queue'), [params, setParams] = useSearchParams(), kind = params.get('kind') || 'all', drafts = useRef({})
  const [how, setHow] = useState(''), [away, setAway] = useState([])      // items leave at once, before the next refresh
  const pending = useMemo(() => (queue || []).filter(q => q.status === 'pending' && !away.includes(q.id)), [queue, away]), stuck = (queue || []).filter(q => q.status !== 'pending')
  const list = pending.filter(q => kind === 'all' || q.kind === kind), chosen = pending.find(q => q.id === Number(params.get('id'))), item = chosen || list[0]
  const put = o => setParams(Object.fromEntries(Object.entries({ kind, id: params.get('id'), ...o }).filter(([k, v]) => v && !(k === 'kind' && v === 'all'))), { replace: true })
  const open = q => { setHow(''); put({ id: q.id }) }
  useEffect(() => { if (queue) setAway(a => a.filter(id => !queue.some(q => q.id === id && q.status === 'pending') )) }, [queue])
  useEffect(() => {
    const key = e => {
      if (e.target.closest('input,textarea,select,[role=dialog],[role=menu]') || e.metaKey || e.ctrlKey || !['j', 'k'].includes(e.key)) return
      const to = list[list.findIndex(q => q.id === item?.id) + (e.key === 'j' ? 1 : -1)]
      if (to) { open(to); document.getElementById(`q${to.id}`)?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }) }
    }
    addEventListener('keydown', key); return () => removeEventListener('keydown', key)
  })
  if (isLoading) return <Wait />
  if (!item) return <Empty title="Your desk is clear." text="New drafts land here as the agents find matches." to="/agents" label="See the agents" />
  const n = k => pending.filter(q => q.kind === k).length, kinds = Object.entries(KINDS).filter(([k]) => n(k))
  const leave = what => { const i = list.findIndex(q => q.id === item.id), to = list[i + 1] || list[i - 1]; setHow(what); setAway(a => [...a, item.id]); put({ id: to && innerWidth >= 900 ? to.id : null }) }
  return (
    <>
      <div className={cx('desk-top', chosen && 'reading')}><h1>Your desk</h1><Tabs label="Type" value={kind} set={k => put({ kind: k, id: null })} items={[['all', 'All', pending.length], ...kinds.map(([k, v]) => [k, v, n(k)])]} /></div>
      {stuck.map(q => <p key={q.id} className="warn-note">Check your Gmail Sent folder: {q.title} may or may not have been sent.</p>)}
      <div className={cx('desk app-desk', chosen && 'reading')}>
        <aside aria-label="Drafts">
          <ul>{kinds.filter(([k]) => kind === 'all' || kind === k).map(([k, name]) => [<li key={k} className="group">{name}</li>, <AnimatePresence key={k + 'x'} initial={false}>{list.filter(q => q.kind === k).map(q => { const [role, co] = split(q.title); return (
            <motion.li key={q.id} id={`q${q.id}`} layout="position" exit={{ opacity: 0, x: -30, height: 0 }} transition={{ duration: .32, ease: EASE }}><button type="button" aria-current={q === item || undefined} onClick={() => open(q)}>{q === item && <motion.i layoutId="desk-at" transition={{ duration: .32, ease: EASE }} />}<b>{role}</b><span>{co}{q.form_state === 'ready' && <strong>Form ready</strong>}</span>{q.kind === 'application' && <Score n={q.score} />}</button></motion.li>) })}</AnimatePresence>])}</ul>
          <p className="keys"><kbd>J</kbd><kbd>K</kbd> move through the pile</p>
        </aside>
        <AnimatePresence mode="popLayout" custom={how} initial={false}><Letter key={item.id} q={item} how={how} drafts={drafts.current} back={() => put({ id: null })} leave={leave} /></AnimatePresence>
        <Why key={'w' + item.id} q={item} />
      </div>
    </>
  )
}

function Why({ q }) {
  const [role] = split(q.title), checks = (q.error || '').replace(/^Check before you submit:\s*/, '').split(/;\s*/).filter(Boolean)
  return (
    <motion.section className="why" aria-label="Why this one" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: .35 }}>
      {q.kind === 'application' ? <><Fit n={q.score} big /><div className="tags"><Live state={q.live} /><Tag>{q.ats == null ? 'Resume not scored' : `Resume match ${q.ats}`}</Tag></div>{q.why && <p>{q.why}</p>}<Match {...q.match} /></>
        : <><h3>Why {role.split(',')[0]}</h3><p>{q.person_note || 'You wrote to them before.'}</p>{safe(q.person_source) && <a className="link" href={q.person_source} target="_blank" rel="noopener noreferrer">See the source <ExternalLink size={15} /></a>}</>}
      {checks.length > 0 && <div className="checks"><h4>Check before you send</h4><ul>{checks.map(c => <li key={c}>{c}</li>)}</ul></div>}
      {q.kind === 'application' && !q.match.asks.length && q.gaps && <p className="soft">{q.gaps}</p>}
    </motion.section>
  )
}

function Letter({ q, how, drafts, leave, back, ref }) {
  const run = useAct(), [busy, setBusy] = useState(''), [pdf, setPdf] = useState(false), [scoring, setScoring] = useState(false)
  const [f, set] = useState(() => drafts[q.id] || { recipient: q.recipient, subject: q.subject, body: q.body, post: '', answers: {} })
  useEffect(() => { drafts[q.id] = f }, [f])
  const put = (k, v) => set(x => ({ ...x, [k]: v })), email = EMAIL.includes(q.kind), app = q.kind === 'application', [role, co] = split(q.title)
  const go = async (what, fly) => {
    setBusy(what)
    const r = await run({ do: what, id: q.id, ...f }); setBusy('')
    if (r.ok && what === 'answers') put('answers', {})
    if (r.ok && fly) { delete drafts[q.id]; leave(fly) }
  }
  const copy = async () => { try { await navigator.clipboard.writeText(f.body); toast.success('Copied.') } catch { toast.error('Select the text and press Cmd+C.') } }
  const li = safe(q.link)?.includes('linkedin.com/') ? q.link : `https://www.linkedin.com/search/results/people/?keywords=${encodeURIComponent(`${role.split(',')[0]} ${co}`)}`
  const canFill = app && ['ready', 'filled'].includes(q.form_state), unsaved = Object.keys(f.answers).length > 0
  const left = canFill ? q.fields.filter((x, i) => x.required && x.type !== 'file' && !(f.answers[i] ?? x.answer)).length : 0
  const todo = canFill ? left ? `Answer the ${plural(left, 'question')} below, or leave them for the form itself.` : unsaved ? 'Save your answers, then let the harness fill in the form.' : 'Chrome opens with the form filled in. Check it and press Submit there.'
    : app ? 'Apply on their page with this resume and note, then tell us you did.' : q.kind === 'linkedin' ? 'Paste this note on their profile, then tell us you did.' : f.recipient ? 'It goes from your Gmail when you press send.' : 'No address was published. Add one you trust, or skip.'
  return (
    <motion.article ref={ref} className="letter" custom={how} variants={FLY} initial="in" animate="on" exit="off" transition={{ duration: .5, ease: EASE }} data-item>
      <button type="button" className="btn plain back" onClick={back}><ArrowLeft size={17} /> All drafts</button>
      <div className="letter-in">
        <header><div><h2>{role}</h2><p>{[co, app && q.location].filter(Boolean).join(', ')}</p></div><p className="by">Written {ago(q.created)}</p></header>
        {email && <div className="lines"><label>To<input type="email" value={f.recipient} onChange={e => put('recipient', e.target.value)} placeholder="No published address found" /></label><label>Subject<input value={f.subject} onChange={e => put('subject', e.target.value)} /></label></div>}
        {app && <Form q={q} answers={f.answers} put={(i, v) => put('answers', { ...f.answers, [i]: v })} />}
        <div className="body"><label htmlFor="body">{app ? 'Cover note' : q.kind === 'linkedin' ? 'Connection note' : 'Message'}<small>{q.kind === 'linkedin' ? `${f.body.length} of 200 characters` : plural(f.body.trim().split(/\s+/).filter(Boolean).length, 'word')}</small></label><textarea id="body" className="note" value={f.body} onChange={e => put('body', e.target.value)} /></div>
        {app && q.ats == null && (scoring ? <div className="stack"><label className="field">Full job post<textarea rows="5" value={f.post} onChange={e => put('post', e.target.value)} /></label><button className="btn line" disabled={!!busy} onClick={() => go('rescore')}>{busy === 'rescore' ? 'Building, about 20 seconds' : 'Rebuild and score the resume'}</button></div> : <button type="button" className="link" onClick={() => setScoring(true)}>Paste the job post to score the resume</button>)}
      </div>
      <footer>
        <p>{todo}</p>
        <div className="row">
          {canFill && unsaved && <button className="btn dark" disabled={!!busy} onClick={() => go('answers')}>Save answers</button>}
          {canFill && !unsaved && <button className="btn dark" disabled={!!busy || q.window} onClick={() => go('fill')}>{q.window ? 'Open in Chrome now' : 'Fill in the form for me'}</button>}
          {email && <button className="btn dark" disabled={!!busy || !f.recipient} onClick={() => go('send', 'send')}>{busy === 'send' ? 'Sending' : 'Approve and send'} <ArrowRight size={17} /></button>}
          {q.kind === 'linkedin' && <a className="btn dark" href={li} target="_blank" rel="noopener noreferrer" onClick={copy}>Copy and open LinkedIn</a>}
          {app && !canFill && safe(q.link) && <a className="btn dark" href={q.link} target="_blank" rel="noopener noreferrer">Open their page <ExternalLink size={16} /></a>}
          {app && q.has_resume && <button className="btn line" onClick={() => setPdf(true)}><FileText size={16} /> Resume</button>}
          {!email && <button className="btn line" disabled={!!busy} onClick={() => go('done', 'send')}><Check size={16} /> {app ? 'I submitted it' : 'I sent it'}</button>}
          <button className="btn plain push" disabled={!!busy} onClick={() => go('reject', 'skip')}>Skip</button>
          {q.kind !== 'linkedin' && <Menu trigger={<button className="icon" aria-label="More"><Ellipsis size={19} /></button>}><Item onSelect={copy}><Copy size={17} /> Copy text</Item>{canFill && safe(q.link) && <Item asChild><a href={q.link} target="_blank" rel="noopener noreferrer"><ExternalLink size={17} /> Open their page</a></Item>}</Menu>}
        </div>
      </footer>
      <Modal open={pdf} close={() => setPdf(false)} title="Tailored resume" side wide><p><a className="link" href={resumeUrl(q.id)} target="_blank" rel="noopener noreferrer">Open in a new tab to download <ExternalLink size={15} /></a></p>
        <iframe title="Tailored resume" src={resumeUrl(q.id)} onLoad={e => { const box = e.target.closest('[role=dialog]'); setTimeout(() => document.activeElement?.tagName === 'IFRAME' && box?.querySelector('a')?.focus(), 400) }} /></Modal>
    </motion.article>
  )
}

function Form({ q, answers, put }) {
  const [all, setAll] = useState(false)
  if (!['ready', 'filled'].includes(q.form_state)) return <p className="soft">{q.form_note || 'Their application form has not been read yet.'}</p>
  const fields = q.fields.map((f, i) => [i, f]), need = fields.filter(([, f]) => f.required && !f.answer && f.type !== 'file'), rest = fields.filter(x => !need.includes(x)), show = ([i, f]) => <Field key={i} f={f} value={answers[i] ?? f.answer} set={v => put(i, v)} />
  return (
    <section className="form" aria-label="Application form">
      {q.form_note && <p className="soft">{q.form_note}</p>}
      {need.length ? <><h3>{plural(need.length, 'question')} only you can answer</h3><p className="soft">Legal, personal and pay questions are never guessed.</p><div className="fields">{need.map(show)}</div></> : <p className="ok"><Check size={17} /> Every required question has an answer.</p>}
      {rest.length > 0 && <button type="button" className="link" aria-expanded={all} onClick={() => setAll(!all)}>{all ? 'Hide' : 'Check'} the other {plural(rest.length, 'answer')}</button>}
      <div className={cx('fold', all && 'open')}><div inert={!all}><div className="fields">{rest.map(show)}</div></div></div>
    </section>
  )
}

function Field({ f, value, set }) {
  const id = useId(), name = <span>{f.label}{f.required && <small> required</small>}</span>
  if (f.type === 'file') return <p className="soft wide">{f.label}: {f.answer ? 'your tailored resume' : 'attach it yourself if you want one'}</p>
  if (f.type === 'checkbox') {
    const on = value.split(';').map(s => s.trim()).filter(Boolean)
    return <fieldset className="wide"><legend>{name}</legend><div className="ticks">{f.options.map((o, n) => <label key={n}><input type="checkbox" checked={on.includes(o)} onChange={() => set((on.includes(o) ? on.filter(x => x !== o) : [...on, o]).join('; '))} /><span>{o}</span></label>)}</div></fieldset>
  }
  return (
    <div className={cx('field', (f.type === 'long' || f.label.length > 80) && 'wide')}><label htmlFor={id}>{name}</label>
      {f.type === 'long' ? <textarea id={id} rows="4" value={value} onChange={e => set(e.target.value)} /> : f.options.length && f.options.length <= 120 ? <select id={id} value={value} onChange={e => set(e.target.value)}><option value="">Choose</option>{[...new Set([...f.options, ...(value ? [value] : [])])].map(o => <option key={o}>{o}</option>)}</select> : <input id={id} value={value} onChange={e => set(e.target.value)} />}
      {f.answer && HOW[f.how] && <small>{HOW[f.how]}</small>}</div>
  )
}
