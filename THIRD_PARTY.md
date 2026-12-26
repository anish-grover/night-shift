# Licences

Night Shift's own code is under the [MIT licence](LICENSE). Everything else in this repository keeps its own licence.

## Included in this repository

| What | Where | Licence | Full text |
| --- | --- | --- | --- |
| City photo by [Matthias Cooper](https://unsplash.com/photos/tfEAXoEJCYU) | `web/src/photos/city.webp`, and in screenshots | [Unsplash licence](https://unsplash.com/license) | on their site |
| Road photo by [Zac Ong](https://unsplash.com/photos/t8XP7MBLxsw) | `web/src/photos/road.webp`, and in screenshots | [Unsplash licence](https://unsplash.com/license) | on their site |
| IBM Plex Sans and Sans Condensed | `web/dist/assets/*.woff2` | SIL Open Font License 1.1 | [ibm-plex.txt](web/public/licences/ibm-plex.txt) |
| IBM Carbon icons | in the built web app | Apache License 2.0 | [carbon-icons.txt](web/public/licences/carbon-icons.txt) |
| React, Motion, Lenis, Recharts, Radix UI, dnd kit, TanStack Query, cmdk, Sonner, React Router and the libraries they use | in the built web app | MIT, ISC, BSD-3-Clause, 0BSD | [libraries.txt](web/public/licences/libraries.txt) |

The MIT licence does not cover the two photos. You may use them under the Unsplash licence, which does not allow selling them unchanged or building a competing photo service. To leave them out, delete both files and build the web app again: a drawn skyline takes their place.

After changing a web dependency, run `python3 licences.py` in `web/` to refresh `libraries.txt`.

## Installed from PyPI, not included here

anthropic and requests (Apache 2.0), PyYAML (MIT), reportlab (BSD), pypdf (BSD-3-Clause) and playwright (Apache 2.0).

## Names

Claude, Gmail, LinkedIn, Greenhouse, Lever, Ashby and the other names here belong to their owners. Night Shift is not connected to or endorsed by any of them.
