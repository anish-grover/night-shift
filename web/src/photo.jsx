// City photos are optional: put city.webp and road.webp in src/photos.
// Without them the drawn skyline is shown instead.
const files = import.meta.glob('./photos/*.webp', { eager: true, query: '?url', import: 'default' })
const url = name => files[`./photos/${name}.webp`]

export const Photo = ({ name, children }) => url(name)
  ? <div className={`photo ${name}`} aria-hidden="true"><img src={url(name)} alt="" decoding="sync" fetchPriority="low" /></div>
  : children
export const hasPhotos = !!url('city')
