# Night Shift

![The start page: a city at night with the headline "You sleep. Your applications get written."](docs/start.jpg)

An internship harness that runs on your own computer. Three teams of agents look for UAE internships all day and prepare every application and message. You approve each one.

| Team | Agent | Every | What it does |
| --- | --- | --- | --- |
| Web | careers | 30 min | Reads company job feeds (Greenhouse, Lever, Ashby, Workable, SmartRecruiters, and Workday every 3 hours). No AI cost |
| Web | webscout | 90 min | Searches the web, one group of platforms per run |
| Email | boards | 15 min | Reads job alerts from LinkedIn, Indeed, Bayt, Internshala and others in your Gmail |
| Email | founders | 3 h | Finds UAE founders and published business emails |
| Email | contacts | 60 min | Finds emails those companies publish on their own sites. If there is none, it switches to a LinkedIn note |
| Email | inbox | 15 min | Spots replies and drafts answers |
| LinkedIn | linkedin | 2 h | Finds recruiters and managers, starting with companies that have a matching job |
| Web | checker | 60 min | Re-checks saved jobs and removes closed ones. No AI cost. Sites with a security check stay marked as not checked |
| Shared | forms | 10 min | Reads Greenhouse, Lever and Ashby application forms and prepares your answers |
| Shared | matcher | 5 min | Scores each job from 0 to 100 for fit |
| Shared | writer | 10 min | Builds a tailored resume PDF, scores it for ATS, and drafts notes and emails |
| Shared | brief | 07:00, 21:00, Sunday 18:00 | Morning top five, end-of-day brief and weekly review: dashboard, a notification, and an email to you. Also backs up the database daily |

![The Today page with sample data](docs/today.jpg)

## Start

You need Python 3.12 or newer, Google Chrome, and Claude Code signed in (or an Anthropic API key).

    git clone https://github.com/anish-grover/night-shift.git && cd night-shift
    python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
    .venv/bin/python run.py demo          # look around first, with invented data

To run it for yourself:

    cp profile.example.yaml profile.yaml  # your facts and what you want
    cp resume.example.yaml resume.yaml    # your resume as data
    .venv/bin/python run.py setup         # connect your email and Claude
    .venv/bin/python run.py service on    # run in the background (macOS)

`profile.yaml`, `resume.yaml`, `.env` and `data/` hold private details. Git ignores them; keep it that way.

Then open http://localhost:8080. The service starts when you log in and restarts after a crash. Use `service off`, `service restart` and `service status` to control it. Its log is `data/harness.log`.

Claude runs through your Claude Code login, and that use counts towards your plan's limits. To use an API key instead, put `ANTHROPIC_API_KEY` in `.env`.

Other commands: `check`, `once AGENT`, `brief`, `morning`, `review`, `resumes`, `demo`.

Edits to `config.yaml`, `profile.yaml` and `resume.yaml` are picked up at the next agent run.

## Tailored resumes and the ATS score

`resume.yaml` is your resume as data. For each job the writer moves the closest skills and projects up and uses the job's own wording for skills you already have. It never adds a claim.

No official ATS score exists, because each employer's system differs. This one is measured on the finished PDF: 80 points for the job's named skills found in it, with required skills counting double, and 20 points for readable contact details and headings on one page.

The score is advice and never holds an application back. Missing skills are named. If you have one of those skills, add it to `resume.yaml` and run `run.py resumes`. If a site refuses automated readers, paste the job post under the draft.

## Application forms

On a draft marked "Form ready", answer the questions only you can answer, then press "Fill in the form for me". A Chrome window opens with your answers and resume filled in. Check it and press Submit there yourself. The harness never presses Submit, never solves a bot check, and never guesses visa, identity, pay, grade or consent questions. Closing the window, or restarting the service, loses what was typed in it.

## The dashboard

The front page (`/night`) tells how a night works, and "Open the app" leads to Today. Today, Desk, Jobs, People, Tracker, Agents and Reports are the daily pages, and the look is dark unless you choose day or to follow the clock. Press J and K to move through your desk, and Cmd+K to go anywhere.

The web app is in `web/` (React, Motion, Lenis, Recharts), with its own plain CSS. The built copy in `web/dist` is what the harness serves. After changing it: `cd web && npm install && npm run build`. To use city photos behind the pages, put `city.webp` and `road.webp` in `web/src/photos/` and build again; without them a drawn skyline is shown. Changes on the Settings page are stored in the database and win over `config.yaml`.

Searching agents stop at 70% of the daily budget, so scoring and applications can still run.

## Job alerts

The boards agent only sees alerts that reach your Gmail. Create daily alerts for "AI intern" and "software intern" in Dubai and Abu Dhabi on LinkedIn, Indeed UAE, Bayt, Naukrigulf, GulfTalent, Oliv and Internshala.

## Results and the weekly review

Record interviews, offers and rejections on the Tracker page. The Sunday review compares the week with the one before, shows your founder reply rate, and says when the founder email needs rewriting (40 sent with fewer than 2 replies).

## Running 24/7

The service keeps a plugged-in Mac from idling to sleep. Closing the lid or running on battery can still pause it, and it carries on when the Mac wakes. To run without your Mac, use a small Linux server with Docker and an `ANTHROPIC_API_KEY` in `.env`:

    ./deploy.sh you@your-server
    ssh -L 8080:localhost:8080 you@your-server

The first deploy moves your data and turns the Mac service off, so only one copy runs. Never publish port 8080: the dashboard has no login. Daily backups are in `data/backups` (the newest 14).

## What it will not do

- **Send without you.** Each email needs its own click. The one exception is your own briefs and reviews, which can only go to your own address.
- **Submit application forms.** It fills them in a window you can see, and you press Submit.
- **Touch LinkedIn.** Requests to linkedin.com are refused in `harness/core.py`. You paste the note yourself.
- **Invent facts.** Agents see only `resume.yaml` and the `ok: true` items in `profile.yaml`. Still read each draft.

Run the tests with `.venv/bin/python -m pytest`.

## Licence

The code is under the [MIT licence](LICENSE). These parts keep their own:

- **Photos** in `web/src/photos`, under the [Unsplash licence](https://unsplash.com/license): the city by [Matthias Cooper](https://unsplash.com/photos/tfEAXoEJCYU) and the road by [Zac Ong](https://unsplash.com/photos/t8XP7MBLxsw).
- **IBM Plex** fonts, under the SIL Open Font License 1.1.
- **IBM Carbon** icons, under the Apache License 2.0.
