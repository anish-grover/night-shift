import { DndContext, DragOverlay, KeyboardSensor, PointerSensor, useDraggable, useDroppable, useSensor, useSensors } from '@dnd-kit/core'
import { useQueryClient } from '@tanstack/react-query'
import { GripVertical } from '../icons'
import { motion } from 'motion/react'
import { useState } from 'react'
import { ago, KINDS, split, useAct, useData } from '../data'
import { cx, EASE, Empty, Head, Wait } from '../ui'

const STAGES = { sent: 'Sent', reply: 'Replied', interview: 'Interview', offer: 'Offer', rejected: 'Turned down' }
const Face = ({ q }) => { const [role, co] = split(q.title); return <><b>{role}</b><span>{co}</span><small>{KINDS[q.kind]}, {ago(q.acted)}</small><GripVertical size={17} aria-hidden="true" /></> }

function Card({ q, move }) {
  const { setNodeRef, attributes, listeners, isDragging } = useDraggable({ id: q.id })
  return <motion.li ref={setNodeRef} layout layoutId={`t${q.id}`} transition={{ duration: .4, ease: EASE }} className={cx('card', isDragging && 'gone')}><div className="grab" data-grab {...listeners} {...attributes} aria-label={`Move ${q.title}`}><Face q={q} /></div><select aria-label={`Stage for ${q.title}`} value={q.stage} onChange={e => move(q.id, e.target.value)}>{Object.entries(STAGES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></motion.li>
}
function Column({ id, items, move }) {
  const { setNodeRef, isOver } = useDroppable({ id })
  return <section ref={setNodeRef} data-stage={id} className={cx(isOver && 'over')}><h2>{STAGES[id]}<small>{items.length}</small></h2><ul>{items.map(q => <Card key={q.id} q={q} move={move} />)}</ul></section>
}

export default function Tracker() {
  const { data = [], isLoading } = useData('pipeline'), run = useAct(), qc = useQueryClient(), [held, setHeld] = useState(null)
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }), useSensor(KeyboardSensor))
  const move = (id, stage) => { qc.setQueryData(['pipeline'], old => old.map(q => (q.id === id ? { ...q, stage } : q))); run({ do: 'stage', id, stage }, true) }
  if (isLoading) return <Wait />
  if (!data.length) return <Empty title="Nothing sent yet." text="What you send moves here, so you can follow each one to an answer." to="/desk" label="Go to your desk" />
  return (
    <>
      <Head title="Tracker" soft="Drag a card when a company answers." />
      <DndContext sensors={sensors} onDragStart={({ active }) => setHeld(active.id)} onDragCancel={() => setHeld(null)} onDragEnd={({ active, over }) => { setHeld(null); const q = data.find(x => x.id === active.id); if (over && q && q.stage !== over.id) move(active.id, over.id) }}>
        <div className="board">{Object.keys(STAGES).map(s => <Column key={s} id={s} items={data.filter(q => q.stage === s)} move={move} />)}</div>
        <DragOverlay dropAnimation={null}>{held && <motion.div className="card held" initial={{ rotate: 0, scale: 1 }} animate={{ rotate: 3, scale: 1.04 }} transition={{ duration: .2 }}><div className="grab"><Face q={data.find(q => q.id === held)} /></div></motion.div>}</DragOverlay>
      </DndContext>
    </>
  )
}
