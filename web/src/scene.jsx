// A city across the water, drawn in code. The same seed gives the same city every time.
// Colours come from CSS (--far --mid --near --water --win), so the hour of the day can change them.
const random = seed => () => { seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296 }
const W = 1600, H = 300      // the shoreline is y = 300

function row(seed, wide, tall, gap) {
  const r = random(seed); let d = '', win = '', x = -20
  while (x < W + 20) {
    const w = Math.round(wide * (.55 + r() * .9)), centre = Math.exp(-(((x - 800) / 400) ** 2)), h = Math.round(tall * (.28 + r() * .42 + centre * .5)), top = H - h, kind = r()
    if (kind < .2) d += `M${x} ${H}V${top + 12}H${x + w * .3 | 0}V${top}H${x + w * .7 | 0}V${top + 12}H${x + w}V${H}z`                      // stepped roof
    else if (kind < .34) d += `M${x} ${H}V${top + 16}L${x + w} ${top}V${H}z`                                                               // sloped roof
    else if (kind < .46) d += `M${x} ${H}V${top}H${x + w}V${H}zM${(x + w / 2 | 0) - 1} ${top}v-${14 + r() * 18 | 0}h2v40z`                    // mast
    else d += `M${x} ${H}V${top}H${x + w}V${H}z`
    if (w > 13) for (let wy = top + 20; wy < H - 8; wy += 7) { const floor = r(); for (let wx = x + 4; wx < x + w - 4; wx += 5) if (r() < (floor > .86 ? .7 : .13)) win += `M${wx} ${wy}h2v3h-2z` }
    x += w + (r() < .3 ? Math.round(gap * r() * 3) : 1)
  }
  return [d, win]
}
const FAR = row(7, 26, 120, 6), MID = row(23, 34, 150, 12), NEAR = row(58, 44, 84, 26)
// One slim tower above the rest, stepping in as it climbs.
const TOWER = `M762 ${H}V168h4V120h4V84h4V52h3V22h1V-14h2V22h1V52h3V84h4V120h4V168h4V${H}z`
const TOWER_WIN = [...Array(26)].map((_, i) => `M${770 + (i * 7) % 12} ${100 + i * 7}h2v3h-2z`).join('')
const BLINK = [[402, 284], [676, 278], [871, 281], [1002, 276], [1231, 283], [1330, 279]]
const City = () => <><path d={FAR[0]} fill="var(--far)" /><path d={TOWER} fill="var(--mid)" /><path d={MID[0]} fill="var(--mid)" /><path d={MID[1] + TOWER_WIN} fill="#f3cf8e" opacity="var(--win)" /><path d={NEAR[0]} fill="var(--near)" /><path d={NEAR[1]} fill="#ffe2ad" opacity="var(--win)" /></>

export const Scene = ({ water }) => (
  <svg className={water ? 'scene water' : 'scene'} viewBox={`0 -24 ${W} ${water ? 444 : 324}`} preserveAspectRatio="xMidYMax slice" shapeRendering="crispEdges" aria-hidden="true">
    <City />{BLINK.map(([x, y], i) => <rect key={i} className="blink" x={x} y={y} width="2" height="3" style={{ animationDelay: `${i * -3.7}s` }} />)}
    <rect className="beacon" x="777" y="-16" width="3" height="3" />
    {water && <><rect y={H} width={W} height="140" fill="var(--water)" /><g transform={`translate(0 ${H * 1.42}) scale(1 -.42)`} opacity=".34"><City /></g>{[...Array(15)].map((_, i) => <rect key={i} y={H + 3 + i * i * .58} width={W} height={1 + i * .22} fill="var(--water)" opacity=".8" />)}<rect y={H} width={W} height="1" fill="var(--far)" /></>}
  </svg>
)
