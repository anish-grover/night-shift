// The front page: one night, told by scrolling. Everything named here is invented.
import Lenis from 'lenis'
import { ArrowDown, ArrowRight, Check, Copy, Undo2, X } from '../icons'
import { AnimatePresence, motion, useMotionTemplate, useMotionValueEvent, useReducedMotion, useScroll, useSpring, useTransform } from 'motion/react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { cx, Fit, JobCard, Match, Moon, Score } from '../ui'
import { AGENTS, DRAFTS, JOBS, LOG } from './data'
import { hasPhotos, Photo } from '../photo'
import { Scene } from '../scene'
import './story.css'

const OUT = [0.22, 1, 0.36, 1]
const seg = (v, a, b) => Math.min(1, Math.max(0, (v - a) / (b - a)))
const out = t => 1 - (1 - t) ** 3, inOut = t => t < .5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2, mix = (a, b, t) => a + (b - a) * t
const clock = v => { const m = Math.round(23 * 60 + v * 510) % 1440; return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}` }

function Nav({ day, stuck }) {
  return <header className={cx('nav', day && 'day', stuck && 'stuck')}><a href="#top" className="brand"><Moon day={day} />Night Shift</a><nav aria-label="Sections"><a href="#night">How it works</a><a href="#desk">Your desk</a><a href="#crew">The agents</a><a href="#run">Run it yourself</a></nav><Link className="btn small" to="/today">Open the app</Link></header>
}
// Fixed places, so the sky is the same every visit.
const STARS = [...Array(90)].map((_, i) => { const r = n => { const x = Math.sin(i * 127.1 + n * 311.7) * 43758.5; return x - Math.floor(x) }; return [r(1) * 100, r(2) ** 1.4 * 78, .5 + r(3) ** 3 * 1.1, .2 + r(4) * .6, r(5) * 5] }).filter(([x, y]) => x > 46 || y < 22)      // none behind the words
const Stars = () => <svg className="stars" aria-hidden="true">{STARS.map(([x, y, r, o, d], i) => <circle key={i} cx={`${x}%`} cy={`${y}%`} r={r} opacity={o} className={i % 6 ? undefined : 'tw'} style={i % 6 ? undefined : { animationDelay: `${d}s` }} />)}</svg>

/** The crew's log, a line at a time. */
function Log() {
  const still = useReducedMotion(), [n, set] = useState(6)
  useEffect(() => { if (still) return; const t = setInterval(() => set(x => x + 1), 2200); return () => clearInterval(t) }, [still])
  const rows = [...Array(6)].map((_, i) => n - 6 + i)
  return (
    <div className="log-panel" aria-hidden="true">
      <p><i className="pulse" />Tonight<span>5 agents</span></p>
      <ul><AnimatePresence initial={false} mode="popLayout">{rows.map(k => { const [t, who, what] = LOG[k % LOG.length]; return <motion.li key={k} layout initial={{ opacity: 0, y: 26 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -22 }} transition={{ duration: .55, ease: OUT }}><time>{t}</time><div><b>{who}</b><span>{what}</span></div></motion.li> })}</AnimatePresence></ul>
    </div>
  )
}

function Hero() {
  const ref = useRef(null), { scrollYProgress: p } = useScroll({ target: ref, offset: ['start start', 'end start'] })
  const y = useTransform(p, [0, 1], [0, 110]), o = useTransform(p, [0, .75], [1, 0]), rise = useTransform(p, [0, 1], [0, -70])
  return (
    <section className="hero" id="top" data-theme="night" ref={ref}>
      <Photo name="city"><Stars /><Scene water /></Photo>
      <motion.div className="hero-say" style={{ y, opacity: o }}>
        <h1>{['You sleep.', 'Your applications', 'get written.'].map((l, n) => <span className="mask" key={l}><motion.span initial={{ y: '105%' }} animate={{ y: 0 }} transition={{ duration: .9, delay: .05 + n * .08, ease: OUT }} className={n ? 'quiet' : ''}>{l}</motion.span></span>)}</h1>
        <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: .4, duration: .7, ease: OUT }}>
          <p className="lead">A small crew of agents looks for internships all night, drops the poor fits and drafts the rest. In the morning you read, change and send. Nothing leaves without you.</p>
          <div className="row"><a className="btn lamp" href="#night">Watch one night <ArrowDown /></a><a className="btn line" href="#desk">Skip to the desk</a></div>
        </motion.div>
      </motion.div>
      <motion.div style={{ y: rise }}><motion.div initial={{ opacity: 0, y: 40 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: .3, duration: 1, ease: OUT }}><Log /></motion.div></motion.div>
    </section>
  )
}

const STEPS = [
  [0, .27, 'They look everywhere.', 'Job sites, company pages, your alert emails. Twelve new openings by one o’clock.'],
  [.27, .5, 'Most of it is wrong for you.', 'Each job is scored against your resume. Eight drop out, and each keeps a written reason.'],
  [.5, .77, 'The rest get written.', 'One note and one tailored resume per job, using only facts you have confirmed.'],
  [.77, 1.01, 'Good morning.', 'Four drafts on your desk. Everything else is out of your way.'],
]
const KEEP = JOBS.map((j, i) => [j[3], i]).filter(x => x[0] >= 65).sort((a, b) => b[0] - a[0]).map(x => x[1])

const FEW = [0, 1, 5, 3, 7, 10]      // on a phone, six cards you can read beat twelve you cannot
const CW = 264, CH = 148
const jig = (i, n) => Math.sin(i * 12.9 + n * 7.3)

function Paper({ j, i, p, box }) {
  const k = KEEP.indexOf(i), kept = k >= 0, [role, co, place, fit, tags, terms, why] = j
  const transform = useTransform(p, v => {
    const { w, h } = box.current, few = w < 560, cols = few ? 2 : 3, rows = few ? 3 : 4, at = few ? FEW.indexOf(i) : i
    if (at < 0) return 'translate(-300vw,0)'
    const s = Math.min(1.12, (w - 14) / (cols * (CW + 12)), (h - 14) / (rows * (CH + 14))), a = out(seg(v, .005 + at * .013, .1 + at * .013))
    const gx = (at % cols - (cols - 1) / 2) * (CW + 12) * s + 0, gy = (Math.floor(at / cols) - (rows - 1) / 2) * (CH + 14) * s + 0
    let x = mix(w * .8, gx, a), y = mix(gy + h * .25, gy, a), r = 0, z = s
    if (!kept) { const f = seg(v, .39 + at * .006, .52 + at * .006); y += f * f * h * 1.1; r += f * jig(i, 4) * 5 }
    else {
      const g = inOut(seg(v, .42, .54)), m = inOut(seg(v, .77 + k * .012, .89 + k * .012)), big = Math.min(1.5, (w - 20) / (2 * CW + 18), (h - 20) / (2 * CH + 18)), top = Math.min(1.7, (w - 40) / CW)
      x = mix(mix(x, (k % 2 ? .5 : -.5) * (CW + 16) * big, g), k * 9, m); y = mix(mix(y, (k < 2 ? -.5 : .5) * (CH + 16) * big, g), k * 11 - 16, m); r = mix(mix(r, 0, g), 0, m); z = mix(mix(z, big, g), top - k * .02, m)
    }
    return `translate(-50%,-50%) translate(${x.toFixed(2)}px,${y.toFixed(2)}px) rotate(${r.toFixed(3)}deg) scale(${z.toFixed(4)})`
  })
  const s0 = .27 + i * .008, ring = useTransform(p, [s0, s0 + .05], [0, fit / 100]), dim = useTransform(p, [.42, .53], [1, kept ? 1 : 0]), t0 = .55 + k * .03
  const before = useTransform(p, kept ? [t0 - .02, t0] : [s0 + .02, s0 + .035], [1, 0]), after = useTransform(p, kept ? [t0, t0 + .05] : [s0 + .037, s0 + .055], [0, 1])
  const wipe = useTransform(p, [t0, t0 + .09], [100, 0]), clipPath = useMotionTemplate`inset(0 ${wipe}% 0 0)`, done = useTransform(p, [t0 + .1, t0 + .12], [0, 1]), undone = useTransform(p, [t0 + .075, t0 + .095], [1, 0])
  return (
    <motion.div className="paper" style={{ transform, opacity: dim, zIndex: kept ? 10 - k : 1 }}>
      <JobCard role={role} co={co} place={place} score={fit} p={ring}
        foot={kept ? <><motion.span style={{ opacity: undone }}>{terms}</motion.span><motion.span className="over yes" style={{ opacity: done }}><Check /> Resume and note written</motion.span></> : <><motion.span style={{ opacity: before }}>{terms}</motion.span><motion.span className="over no" style={{ opacity: after }}><X /> {why}</motion.span></>}>
        <motion.span className="tags-in" style={{ opacity: kept ? before : 1 }}>{tags.map(t => <em key={t}>{t}</em>)}</motion.span>
        {kept && <motion.small className="wrote" style={{ opacity: after, clipPath }}>{why}</motion.small>}
      </JobCard>
    </motion.div>
  )
}

function Night({ onDay }) {
  const ref = useRef(null), stage = useRef(null), box = useRef({ w: 760, h: 600 }), still = useReducedMotion()
  const { scrollYProgress: raw } = useScroll({ target: ref, offset: ['start start', 'end end'] })
  const sprung = useSpring(raw, { stiffness: 140, damping: 30, mass: .4 }), p = still ? raw : sprung
  const dawn = useTransform(p, [.5, .76], [.004, 1]), morning = useTransform(p, [.76, .86], [0, 1]), ink = useTransform(p, [.785, .825], ['#eceff5', '#0d1526']), soft = useTransform(p, [.785, .825], ['#b9c2d3', '#4d576b'])
  const time = useTransform(p, clock), [step, set] = useState(0)
  useMotionValueEvent(p, 'change', v => { set(STEPS.findIndex(s => v < s[1])); onDay(v > .81) })
  useEffect(() => { const r = new ResizeObserver(([e]) => { box.current = { w: e.contentRect.width, h: e.contentRect.height } }); r.observe(stage.current); return () => r.disconnect() }, [])
  return (
    <section className="night" id="night" ref={ref}>
      <motion.div className="pin" style={{ '--ink': ink, '--soft': soft }}>
        <div className="sky"><Photo name="city"><Stars /><Scene water /></Photo></div><motion.div className="sky dawn-sky" style={{ opacity: dawn }}><Photo name="road"><Scene water /></Photo></motion.div><motion.div className="sky day-sky" style={{ opacity: morning }}>{!hasPhotos && <Scene water />}</motion.div>
        <div className="told">
          <motion.p className="time">{time}</motion.p>
          <div className="steps">{STEPS.map(([, , t, d], i) => <motion.div key={t} aria-hidden={i !== step} initial={false} animate={{ opacity: i === step ? 1 : 0, y: i === step ? 0 : i < step ? -16 : 16 }} transition={{ duration: .5, ease: OUT }}><h2>{t}</h2><p>{d}</p></motion.div>)}</div>
        </div>
        <div className="stage" ref={stage} aria-hidden="true">{JOBS.map((j, i) => <Paper key={i} j={j} i={i} p={p} box={box} />)}</div>
        <div className="hours" aria-hidden="true"><motion.i style={{ scaleX: p }} />{[['23:00', 0], ['01:00', 120], ['03:00', 240], ['05:00', 360], ['07:30', 510]].map(([h, m]) => <span key={h} style={{ left: `${m / 5.1}%`, translate: `-${m / 5.1}%` }}>{h}</span>)}</div>
      </motion.div>
    </section>
  )
}

function Words({ children }) {
  const ref = useRef(null), { scrollYProgress: p } = useScroll({ target: ref, offset: ['start .85', 'end .5'] }), all = children.split(' ')
  return <section className="words" id="words" ref={ref}><p>{all.map((w, i) => <Word key={i} p={p} a={i / all.length} b={(i + 2) / all.length}>{w}</Word>)}</p></section>
}
const Word = ({ p, a, b, children }) => <motion.span style={{ opacity: useTransform(p, [a, b], [.18, 1]) }}>{children} </motion.span>

function Desk() {
  const ref = useRef(null), { scrollYProgress: p } = useScroll({ target: ref, offset: ['start end', 'start .12'] }), scale = useTransform(p, [0, 1], [.9, 1]), r = useTransform(p, [0, 1], [7, 0]), transform = useMotionTemplate`perspective(1400px) rotateX(${r}deg) scale(${scale})`
  const [left, setLeft] = useState(DRAFTS), [id, setId] = useState(1), [gone, setGone] = useState(null), [sent, setSent] = useState(0), [exit, setExit] = useState('send')
  const d = left.find(x => x.id === id) || left[0], i = left.indexOf(d)
  const go = how => { if (!d) return; setExit(how); setGone({ d, how, at: i }); if (how === 'send') setSent(n => n + 1); setId((left[i + 1] || left[i - 1])?.id); setLeft(left.filter(x => x !== d)) }
  const undo = () => { setLeft(l => { const n = [...l]; n.splice(gone.at, 0, gone.d); return n }); setId(gone.d.id); if (gone.how === 'send') setSent(n => n - 1); setGone(null) }
  useEffect(() => {
    const key = e => {
      const b = ref.current.getBoundingClientRect(); if (b.top > innerHeight * .6 || b.bottom < 200 || e.metaKey || e.ctrlKey || e.target.closest('input,textarea,[contenteditable]')) return
      if (e.key === 'j' && left[i + 1]) setId(left[i + 1].id); if (e.key === 'k' && left[i - 1]) setId(left[i - 1].id); if (e.key === 's') go('skip'); if (e.key === 'z' && gone) undo()
    }
    addEventListener('keydown', key); return () => removeEventListener('keydown', key)
  })
  return (
    <section className="desk-wrap" id="desk" data-theme="day">
      <motion.div className="intro" initial={{ opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: '-80px' }} transition={{ duration: .8, ease: OUT }}><h2>Your desk. <span>One draft at a time.</span></h2><p>Try it: point at something the company asked for, and see which line of the resume answers it.</p></motion.div>
      <motion.div className="desk" ref={ref} style={{ transform }}>
        <aside>
          <p className="count"><b>{left.length}</b> to read<span>{sent} sent</span></p>
          <ul><AnimatePresence initial={false}>{left.map(x => <motion.li key={x.id} layout exit={{ opacity: 0, x: -30, height: 0 }} transition={{ duration: .35, ease: OUT }}><button aria-current={x === d || undefined} onClick={() => { setId(x.id) }}>{x === d && <motion.i layoutId="at" transition={{ duration: .35, ease: OUT }} />}<b>{x.role}</b><span>{x.co}</span><Score n={x.fit} /></button></motion.li>)}</AnimatePresence></ul>
          <p className="keys"><kbd>J</kbd><kbd>K</kbd> move <kbd>S</kbd> skip <kbd>Z</kbd> undo</p>
        </aside>
        <div className="sheet-area">
          <AnimatePresence mode="popLayout" custom={exit}>
            {d ? <motion.article key={d.id} className="letter" custom={exit} variants={{ in: { opacity: 0, y: 26, scale: .97 }, on: { opacity: 1, y: 0, scale: 1 }, off: how => how === 'send' ? { opacity: 0, y: -420, x: 160, rotate: 7, scale: .55, pointerEvents: 'none' } : { opacity: 0, y: 60, scale: .95, pointerEvents: 'none' } }} initial="in" animate="on" exit="off" transition={{ duration: .5, ease: OUT }}>
              <header><div><h2>{d.role}</h2><p>{d.co}, {d.where}</p></div><p className="by">{d.by}</p></header>
              <div className="note" contentEditable suppressContentEditableWarning spellCheck={false} role="textbox" aria-label="Cover note, click to edit" aria-multiline="true">{d.note.map(t => <p key={t}>{t}</p>)}</div>
              <footer><button className="btn dark" onClick={() => go('send')}>Approve and send <ArrowRight /></button><button className="btn plain" onClick={() => go('skip')}>Skip</button></footer>
            </motion.article> : <motion.div key="done" className="done" initial={{ opacity: 0, scale: .96 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: .25, duration: .5, ease: OUT }}><h3>Your desk is clear.</h3><p>The crew starts again at 23:00.</p><button className="btn dark" onClick={() => { setLeft(DRAFTS); setId(1); setSent(0); setGone(null) }}>Put them back</button></motion.div>}
          </AnimatePresence>
          <AnimatePresence>{gone && <motion.div className="toast" role="status" initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 12 }} transition={{ duration: .3, ease: OUT }}>{gone.how === 'send' ? 'Sent to' : 'Skipped'} {gone.d.co}<button onClick={undo}><Undo2 /> Undo</button></motion.div>}</AnimatePresence>
        </div>
        {d && <div className="why" key={d.id}><Fit n={d.fit} big /><Match asks={d.asks.map(([text, line]) => ({ text, line }))} lines={d.cv.map(text => ({ text }))} /></div>}
      </motion.div>
    </section>
  )
}
function Crew() {
  const [open, set] = useState(0), H = ['23', '00', '01', '02', '03', '04', '05', '06', '07']
  return (
    <section className="crew" id="crew" data-theme="night">
      <h2>Five on the night crew. <span>Each keeps a log you can read.</span></h2>
      <div className="rows">{AGENTS.map(([name, what, hrs, did], i) => (
        <motion.div key={name} className={`agent ${open === i ? 'open' : ''}`} onMouseEnter={() => set(i)} initial={{ opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: '-60px' }} transition={{ duration: .6, delay: i * .06, ease: OUT }}>
          <button aria-expanded={open === i} onClick={() => set(i)}><b>{name}</b><span>{what}</span>
            <span className="strip" aria-hidden="true">{hrs.map((n, h) => <motion.i key={h} style={{ '--n': n }} initial={{ scaleY: 0 }} whileInView={{ scaleY: 1 }} viewport={{ once: true }} transition={{ duration: .5, delay: .2 + h * .04, ease: OUT }}><small>{H[h]}</small></motion.i>)}</span></button>
          <div className="did"><div><ul>{did.map(x => <li key={x}>{x}</li>)}</ul></div></div>
        </motion.div>))}</div>
    </section>
  )
}

const SETUP = ['python3 -m venv .venv && .venv/bin/pip install -r requirements.txt', 'cp profile.example.yaml profile.yaml && cp resume.example.yaml resume.yaml', '.venv/bin/python run.py setup', '.venv/bin/python run.py service on']
const SAID = ['Install it', 'Add your own facts and resume', 'Connect your email and Claude', 'Start the night']
function Run() {
  const [done, set] = useState(-1)
  const copy = async i => { try { await navigator.clipboard.writeText(SETUP[i]); set(i); setTimeout(() => set(-1), 1600) } catch { /* the text can still be selected */ } }
  return (
    <section className="run" id="run" data-theme="day">
      <div><h2>It runs on your computer. <span>So does everything it knows about you.</span></h2><p>Your resume, contacts and drafts stay in a folder on your machine. Agents see only the facts you mark as true, and never press send or submit.</p><p>Only curious? <code>run.py demo</code> opens it with invented data.</p></div>
      <ol>{SETUP.map((c, i) => <motion.li key={c} initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: '-40px' }} transition={{ duration: .5, delay: i * .07, ease: OUT }}><b>{SAID[i]}</b><button type="button" onClick={() => copy(i)} aria-label={`Copy: ${c}`}><code>{c}</code>{done === i ? <Check /> : <Copy />}</button></motion.li>)}</ol>
    </section>
  )
}

export default function Story() {
  const [day, setDay] = useState(false), [stuck, setStuck] = useState(false), [zone, setZone] = useState('')
  useEffect(() => {
    document.title = 'Night Shift'
    const calm = matchMedia('(prefers-reduced-motion: reduce)').matches, l = calm ? null : new Lenis({ anchors: { offset: -40 }, autoRaf: true, lerp: .12 })
    const o = new IntersectionObserver(es => es.forEach(e => e.isIntersecting && setZone(e.target.id)), { rootMargin: '0px 0px -94% 0px' })
    document.querySelectorAll('.story section').forEach(e => o.observe(e))
    const on = () => setStuck(scrollY > 20); addEventListener('scroll', on, { passive: true })
    return () => { l?.destroy(); o.disconnect(); removeEventListener('scroll', on) }
  }, [])
  const dark = zone === 'crew' || zone === 'top', light = ['words', 'desk', 'run'].includes(zone)
  return <div className="story" data-theme="day"><Nav day={!dark && (light || day)} stuck={stuck} /><main><Hero /><Night onDay={setDay} /><Words>You wrote none of it, and you still get the last word. Read a draft, fix a sentence, press send. Or skip it, and it is gone.</Words><Desk /><Crew /><Run /></main><footer className="foot"><p>The companies, jobs and people on this page are invented.</p><Link to="/today">Open the app <ArrowRight /></Link></footer></div>
}
