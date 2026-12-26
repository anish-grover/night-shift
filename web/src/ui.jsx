// The shared parts. Every page is built from these, so the app keeps one language.
import { AlertCircle, Check, FileText, Minus, Search as SearchIcon, X } from './icons'
import { AnimatePresence, motion, useSpring, useTransform } from 'motion/react'
import { Dialog as D, DropdownMenu as M, Switch as S } from 'radix-ui'
import { useEffect, useId, useState } from 'react'
import { Link } from 'react-router'

export const EASE = [0.22, 1, 0.36, 1]
export const cx = (...c) => c.filter(Boolean).join(' ')

/** A crescent at night that fills to a full disc by day. */
export function Moon({ day, size = 24 }) {
  const id = useId()
  return <svg viewBox="0 0 24 24" width={size} height={size} aria-hidden="true"><defs><mask id={id}><rect width="24" height="24" fill="#fff" /><motion.circle r="9" cy="9" fill="#000" initial={false} animate={{ cx: day ? 34 : 16 }} transition={{ duration: .9, ease: EASE }} /></mask></defs><circle cx="12" cy="12" r="10" fill="var(--moon)" mask={`url(#${id})`} /></svg>
}

export const Head = ({ title, soft, children }) => <header className="head"><h1>{title} {soft && <span>{soft}</span>}</h1>{children && <div className="head-side">{children}</div>}</header>

/** A company's or person's initials. */
export function Mark({ name = '' }) {
  const w = name.replace(/[^\p{L}\p{N} ]/gu, '').split(' ').filter(Boolean)
  return <span className="mark" aria-hidden="true">{((w[0]?.[0] || '') + (w[1]?.[0] || w[0]?.[1] || '')).toUpperCase()}</span>
}

const Seen = ({ p, children }) => <motion.b style={{ opacity: useTransform(p, [0, .06], [0, 1]) }}>{children}</motion.b>

/** A fit score: the number over a short rule. `p` lets scrolling draw it. */
export function Score({ n, p }) {
  return <span className={cx('score', n >= 65 && 'hit')}>{p ? <Seen p={p}>{n}</Seen> : <b>{n ?? '–'}</b>}<i>{n != null && (p ? <motion.i style={{ scaleX: p }} /> : <motion.i initial={{ scaleX: 0 }} animate={{ scaleX: n / 100 }} transition={{ duration: .7, ease: EASE }} />)}</i></span>
}

/** One job on one card: who, what they want, and the terms. */
export const JobCard = ({ role, co, place, score, p, children, foot }) => <><span className="jc-top"><Mark name={co} /><span><b>{role}</b><small>{[co, place].filter(Boolean).join(', ')}</small></span><Score n={score} p={p} /></span><span className="jc-mid">{children}</span><span className="jc-foot">{foot}</span></>

/** Filters with one marker that slides between them. */
export function Tabs({ items, value, set, label }) {
  const id = useId()
  return <div className="tabs" role="group" aria-label={label}>{items.map(([k, name, n]) => <button key={k} type="button" aria-pressed={value === k} onClick={() => set(k)}>{value === k && <motion.i layoutId={id} transition={{ duration: .35, ease: EASE }} />}<span>{name}{n != null && <small>{n}</small>}</span></button>)}</div>
}

export const Find = ({ label, value, set }) => <label className="find"><SearchIcon size={18} aria-hidden="true" /><input type="search" aria-label={label} placeholder={label} value={value} onChange={e => set(e.target.value)} />{value && <button type="button" onClick={() => set('')} aria-label="Clear search"><X size={16} /></button>}</label>

export const Tag = ({ tone, children }) => <span className={cx('tag', tone)}>{children}</span>
const LIVE = { open: ['good', 'Still open'], closed: ['', 'Closed'], unknown: ['warn', 'Could not check if open'], '': ['', 'Not checked if open'] }
export const Live = ({ state }) => <Tag tone={LIVE[state || ''][0]}>{LIVE[state || ''][1]}</Tag>

export function Count({ n = 0, to = v => v }) {
  const s = useSpring(0, { stiffness: 90, damping: 20 }), t = useTransform(s, v => to(Math.round(v)))
  useEffect(() => { s.set(n) }, [n])
  return <motion.span>{t}</motion.span>
}

export const Fit = ({ n, big }) => n == null ? <p className="fit"><span>Not scored yet</span></p> : <p className={cx('fit', big && 'big')}><b><Count n={n} /></b><span>of 100 fit</span>{big && <i><motion.i initial={{ scaleX: 0 }} animate={{ scaleX: n / 100 }} transition={{ duration: .9, ease: EASE }} /></i>}</p>

/** What the company asked for, and the line of your resume that answers each point. */
export function Match({ asks, lines }) {
  const [hot, setHot] = useState(null), on = hot == null ? null : asks[hot]
  if (!asks.length) return null
  const order = asks.map((a, i) => [a, i]).sort(([a], [b]) => (a.line == null) - (b.line == null)), have = asks.filter(a => a.line != null).length
  return (
    <div className="match" onMouseLeave={() => setHot(null)}>
      <h4>They asked for<small>you show {have} of {asks.length}</small></h4>
      <ul>{order.map(([a, i]) => <li key={a.text}><button type="button" className={cx(hot === i && 'hot', a.line == null && 'miss')} onMouseEnter={() => setHot(i)} onFocus={() => setHot(i)} onClick={() => setHot(i)}>{a.line == null ? <Minus size={15} aria-label="Not on your resume:" /> : <Check size={15} aria-label="On your resume:" />}{a.text}</button></li>)}</ul>
      {lines.length > 0 && <h4><FileText size={15} aria-hidden="true" /> Your resume says</h4>}
      <ol>{lines.map((l, i) => <li key={i} className={on ? on.line === i ? 'on' : 'off' : ''}>{l.where && <small>{l.where}</small>}<mark>{l.text}</mark></li>)}</ol>
      <p className="gap" aria-live="polite">{on ? on.line == null ? 'Not on your resume, so your draft should not claim it.' : '' : 'Point at a request to see which line answers it.'}</p>
    </div>
  )
}

export const Note = ({ children }) => <p className="warn-note"><AlertCircle size={17} aria-hidden="true" /><span>{children}</span></p>

export const Empty = ({ title, text, to, label, onClick }) => (
  <motion.div className="empty" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .5, ease: EASE }}><h2>{title}</h2>{text && <p>{text}</p>}{label && (to ? <Link className="btn dark" to={to}>{label}</Link> : <button className="btn dark" onClick={onClick}>{label}</button>)}</motion.div>
)
export const Wait = () => <div className="wait" aria-busy="true"><span className="sr">Loading</span><i /><i /><i /></div>

export const Switch = ({ on, set, label }) => <S.Root className="switch" checked={on} onCheckedChange={set} aria-label={label}><S.Thumb /></S.Root>

export function Modal({ open, close, title, text, side, wide, children }) {
  return (
    <D.Root open={open} onOpenChange={o => !o && close()}>
      <AnimatePresence>{open && <D.Portal forceMount>
        <D.Overlay asChild forceMount><motion.div className="veil" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: .2 }} /></D.Overlay>
        <D.Content asChild forceMount {...(text ? {} : { 'aria-describedby': undefined })}>
          <motion.div className={cx(side ? 'side' : 'modal', wide && 'wide')} initial={side ? { x: '100%' } : { opacity: 0, y: 18, scale: .97 }} animate={side ? { x: 0 } : { opacity: 1, y: 0, scale: 1 }} exit={side ? { x: '100%' } : { opacity: 0, y: 10, scale: .98 }} transition={{ duration: side ? .42 : .28, ease: side ? [.32, .72, 0, 1] : EASE }}>
            <D.Title asChild><h2>{title}</h2></D.Title>{text && <D.Description asChild><p className="soft">{text}</p></D.Description>}
            {children}<D.Close className="icon x" aria-label="Close"><X size={19} /></D.Close>
          </motion.div>
        </D.Content>
      </D.Portal>}</AnimatePresence>
    </D.Root>
  )
}

export const Menu = ({ trigger, children }) => <M.Root><M.Trigger asChild>{trigger}</M.Trigger><M.Portal><M.Content className="menu" align="end" sideOffset={8} collisionPadding={12}>{children}</M.Content></M.Portal></M.Root>
export const Item = ({ onSelect, children, asChild }) => <M.Item className="menu-item" onSelect={onSelect} asChild={asChild}>{children}</M.Item>

/** Runs in each of the last 24 hours, one bar an hour. */
export function Strip({ counts, hours, labels }) {
  const top = Math.max(1, ...counts)
  return <span className="strip" aria-hidden="true">{counts.map((n, i) => <motion.i key={i} title={`${String(hours[i]).padStart(2, '0')}:00, ${n} ${n === 1 ? 'run' : 'runs'}`} style={{ '--h': n / top }} initial={{ scaleY: 0 }} animate={{ scaleY: 1 }} transition={{ duration: .5, delay: i * .015, ease: EASE }}>{labels !== false && i % 4 === 0 && <small>{String(hours[i]).padStart(2, '0')}</small>}</motion.i>)}</span>
}
export const lastHours = () => { const h = new Date().getHours(); return [...Array(24)].map((_, i) => (h + 1 + i) % 24) }
