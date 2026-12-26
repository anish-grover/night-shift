<div align="center">

# Night Shift

**You sleep. Your applications get written.**

AI agents that find internships, tailor your resume and draft every application, on your own computer.<br>
Nothing is sent or submitted without you.

![MIT licence](https://img.shields.io/badge/licence-MIT-2f6bff?style=flat-square) ![Python 3.12 or newer](https://img.shields.io/badge/python-3.12%2B-12161f?style=flat-square) ![Runs on macOS](https://img.shields.io/badge/runs%20on-macOS-12161f?style=flat-square) ![Uses Claude](https://img.shields.io/badge/uses-Claude-12161f?style=flat-square)

**[Open the live demo](https://anish-grover.github.io/night-shift/)**

[Try it](#try-it-in-two-minutes) · [Install](#install) · [Make it yours](#make-it-yours) · [Screens](#screens) · [How it works](#how-it-works) · [Problems](#when-something-goes-wrong) · [Licences](#licences)

<img src="docs/hero.jpg" alt="Night Shift on a laptop, showing the best four drafts of the day, and on a phone, showing one cover note" width="100%">

</div>

## One night, five steps

<img src="docs/how.png" alt="Five steps. Find: company job lists, web search, job alerts and founders. Score: each job from 0 to 100. Write: a resume and note for each good fit. You send: nothing leaves without your click. Track: see who answered." width="100%">

## Watch it

<img src="docs/tour.webp" alt="A short recording: the start page scrolls through one night, from finding jobs to good morning, then three drafts are opened on the Desk page" width="100%">

This is the real app, running on invented jobs and people. [Click through it in your browser.](https://anish-grover.github.io/night-shift/)

## What you get

- **Openings found for you**, from company job feeds, web searches and the job alerts in your Gmail.
- **A fit score** from 0 to 100 for each job, with the reason.
- **A tailored one-page resume** for each good match. It reorders your real experience and never adds a claim.
- **Drafts** of cover notes, founder emails and LinkedIn messages, ready to edit.
- **Application forms filled in** for you to check and submit.
- **A tracker and daily briefs**, so you know what was sent and who answered.

It looks for internships, placements and trainee roles, in any country and field you choose.

## What you need

| | Needed for |
| --- | --- |
| A Mac. Linux may work but has not been tested. On Windows, WSL is the likeliest route, also untested | Running it |
| [Python 3.12 or newer](https://www.python.org/downloads/) | Running it |
| [Claude Code](https://claude.com/claude-code), signed in, or an [Anthropic API key](https://platform.claude.com) | Searching, scoring and writing |
| Google Chrome | Filling in application forms |
| A Gmail account with 2-step verification | Reading job alerts, sending email you approve |

**Cost.** Night Shift is free. Claude is not: with Claude Code, use counts towards your plan's limits, and with an API key you pay per use. The agents pause for the day at an estimated $3, which you can change in Settings.

## Try it in two minutes

The [live demo](https://anish-grover.github.io/night-shift/) needs nothing at all. To run the same thing on your computer, with invented jobs and people and no Claude, Gmail or resume:

```sh
git clone https://github.com/anish-grover/night-shift.git
cd night-shift
./install.sh </dev/null
.venv/bin/python run.py demo
```

Open http://localhost:8080. Press Ctrl+C in the terminal to stop it.

## Install

### 1. Get the code and run the installer

```sh
git clone https://github.com/anish-grover/night-shift.git
cd night-shift
./install.sh
```

If you already did this for the demo, just run `./install.sh` again.

The installer checks your computer, then asks about 15 short questions: your name, what you study, the roles you want, and the country and cities you want to work in. Your answers become two files, `config.yaml` and `profile.yaml`. Files you already have are never replaced.

### 2. Add your resume

```sh
.venv/bin/python run.py import ~/Documents/resume.pdf
```

Claude copies your PDF into `resume.yaml`. **Read every line of that file.** Every application is built from it. The command lists the lines to check first.

No PDF? Copy `resume.example.yaml` to `resume.yaml` and fill it in by hand.

### 3. Connect Gmail

1. Turn on [2-step verification](https://myaccount.google.com/signinoptions/two-step-verification) if it is off.
2. Create an [app password](https://myaccount.google.com/apppasswords). Google shows 16 letters.
3. Run this, then enter your address and those 16 letters:

   ```sh
   .venv/bin/python run.py setup
   ```

Never enter your normal Google password. The app password is saved in `.env` on your computer.

You can skip this step. Night Shift will still find jobs and write applications, but it cannot read alerts or send email.

### 4. Start it

On a Mac, keep it running in the background, also after a restart:

```sh
.venv/bin/python run.py service on
```

Or run it in the terminal until you press Ctrl+C:

```sh
.venv/bin/python run.py
```

Open **http://localhost:8080**. First jobs usually appear within minutes and drafts follow.

### 5. Switch on job alerts

LinkedIn, Indeed and many others will not let programs read their sites, but they will email you. Create a **daily email alert** for your roles and cities on each site you use, sent to the same Gmail address. The Job alerts agent reads them every 15 minutes.

If you use a site that is not listed under `alert_senders` in `config.yaml`, add it there.

## Your day with it

1. **Morning.** A brief at 07:00 names the five best things waiting.
2. **Open your Desk.** Read each draft and change anything. Your version is what gets sent. Send before you leave the page, because unsent changes are not kept.
3. **Send.**
   - *Applications:* press "Fill in the form for me". A Chrome window opens with your answers and resume in place. Check it and press Submit there yourself.
   - *Founder emails:* press send. There is one follow-up at most, and it also needs your click.
   - *LinkedIn notes:* the note is copied and LinkedIn opens. You paste it.
4. **Track answers.** Drag cards on the Tracker as companies reply.
5. **Evening.** A second brief at 21:00 lists what everyone did. A weekly review comes on Sunday at 18:00.

Shortcuts: J and K move through your desk, and Cmd+K goes anywhere.

## Make it yours

Three files hold everything about you. Edit them in any text editor, and the agents pick up changes at their next run.

| To change | Edit | Look for |
| --- | --- | --- |
| Roles and dates | `config.yaml` | `roles`, `season`, `title_words` |
| Country and cities | `config.yaml` | `locations`, `country`, `country_code`, `city`, `timezone`, `founder_places` |
| Where the web search looks | `config.yaml` | `web_sources` |
| Companies to follow | `config.yaml` | `feeds` |
| Which startups to write to | `config.yaml` | `founder_themes` |
| Your target | `config.yaml` | `goal` |
| Brief times | `config.yaml` | `morning_hour`, `brief_hour` |
| Facts agents may use | `profile.yaml` | `facts`. Items marked `ok: false` stay hidden |
| Answers for forms | `profile.yaml` | `form` |
| Your resume | `resume.yaml` | then run `.venv/bin/python run.py resumes` |

Budget, lowest score, how often agents run and which are switched on can be changed in the app, under Settings and Agents. Those choices win over `config.yaml`.

**Add a company.** Open its careers page and click any job. If the address looks like one of these, add a line under `feeds`:

| Address | Line to add |
| --- | --- |
| `boards.greenhouse.io/acme/...` | `- {kind: greenhouse, token: acme}` |
| `jobs.lever.co/acme/...` | `- {kind: lever, token: acme}` |
| `jobs.ashbyhq.com/acme/...` | `- {kind: ashby, token: acme}` |
| `apply.workable.com/acme/...` | `- {kind: workable, token: acme}` |
| `jobs.smartrecruiters.com/acme/...` | `- {kind: smartrecruiters, token: acme}` |
| `acme.wd1.myworkdayjobs.com/Careers/...` | `- {kind: workday, token: acme.wd1.myworkdayjobs.com/Careers}` |

**Example: from software in London to design in Berlin.** In `config.yaml`:

```yaml
search:
  roles: [product design intern, UX research intern]
  title_words: [design, designer, ux, ui, product, research]
  locations: [Berlin, Munich, Germany]
  country: Germany
  country_code: DE
  city: Berlin
  timezone: Europe/Berlin
  founder_places: Berlin or Munich
```

## Screens

The numbers in each picture match the notes under it.

### Desk

Where you read and send. This is the page you will use most.

<img src="docs/screen-desk.jpg" alt="The Desk page on a laptop and a phone, with four numbered parts" width="100%">

1. Everything waiting for you.
2. The draft, which you can edit.
3. Send, submit or skip.
4. What they asked for, and the line of your resume that answers it.

### Today

<img src="docs/screen-today.jpg" alt="The Today page on a laptop and a phone, with five numbered parts" width="100%">

1. What is waiting.
2. Your best four drafts.
3. Agent activity over 24 hours.
4. Claude use against your limit.
5. The four steps, each a link.

### Jobs

<img src="docs/screen-jobs.jpg" alt="The Jobs page on a laptop and a phone, with four numbered parts" width="100%">

1. Search and filter.
2. Every job, best fit first.
3. Why it fits and what the post says.
4. Paste a link to have a job scored and drafted.

### Tracker

<img src="docs/screen-tracker.jpg" alt="The Tracker page on a laptop and a phone, with two numbered parts" width="100%">

1. One column for each stage.
2. Drag a card when a company answers.

### Start

<img src="docs/screen-start.jpg" alt="The start page on a laptop and a phone, with four numbered parts" width="100%">

1. The idea in one line.
2. What each agent does through the night.
3. Scroll to watch one night, step by step.
4. Straight to the app.

### People, Agents, Reports and Settings

<img src="docs/more.jpg" alt="Four more pages in browser windows: People, Agents, Reports and Settings" width="100%">

## Wireframes

The plan of each page, above the finished one. Contributors can use these to see what belongs where.

<img src="docs/wireframes-phone.jpg" alt="Five phones showing wireframes of Start, Today, Desk, a draft and Tracker, above five phones showing the finished pages" width="100%">

<img src="docs/wireframes-desktop.jpg" alt="The Desk page on a laptop, split down the middle: wireframe on the left, finished app on the right" width="100%">

The app answers only on the computer it runs on, so the phone layout is for narrow windows.

## How it works

Twelve agents share the work. Each one is a small job on a timer:

| Agent | Every | What it does |
| --- | --- | --- |
| Careers | 30 min | Reads company job feeds. No AI cost |
| Web scout | 90 min | Searches the web, one group of sites per run |
| Job alerts | 15 min | Reads alert emails in your Gmail |
| LinkedIn | 2 h | Finds recruiters through web search. Never opens LinkedIn |
| Founders | 3 h | Finds startup founders and the emails they publish |
| Contacts | 60 min | Finds emails those companies publish on their own sites |
| Matcher | 5 min | Scores every job against your profile |
| Writer | 10 min | Builds the resume PDF and writes the drafts |
| Forms | 10 min | Reads Greenhouse, Lever and Ashby forms and prepares your answers |
| Checker | 60 min | Removes jobs that have closed. No AI cost |
| Inbox | 15 min | Spots replies and drafts answers |
| Brief | set times | Writes the briefs and backs up the database each day |

It is one Python program with a SQLite database and a React web app. There is no account and no server of ours.

**About the resume match score.** No official ATS score exists, because each employer's system differs. This one reads the finished PDF: 80 points for the skills the job names, and 20 for readable contact details and headings on one page. It is advice and never blocks an application.

## Your data

- `profile.yaml`, `resume.yaml`, `config.yaml`, `.env`, `resume/` and `data/` stay on your computer. Git ignores them, so a normal commit leaves them out. Never force them in to a public copy.
- Your facts, resume and the job text go to Claude, because Claude does the scoring and writing.
- Job and company sites see ordinary page requests from your computer.
- The app has no login. It listens on this computer only. **Never open port 8080 to the internet.**
- Text from websites and emails is treated as information, never as instructions, and the agents that read it have no access to your files.

## What it will not do

- **Send without you.** Every email needs its own click. The only automatic emails are your own briefs, sent to your own address.
- **Press Submit**, solve a bot check, or guess answers about visas, identity, pay, grades or consent.
- **Touch LinkedIn.** Requests to linkedin.com are refused in the code.
- **Guess an email address.** It uses only addresses a company has published.
- **Send in bulk.** Ten founder emails a day at most.

AI makes mistakes. Read each draft before you send it. You are responsible for what you send, and for following each site's rules and your local law on contacting people.

## Commands

Put `.venv/bin/python run.py` in front of each.

| Command | What it does |
| --- | --- |
| `service on`, `off`, `restart`, `status` | Controls the background service (Mac) |
| *(nothing)* | Runs everything in this terminal |
| `new` | Asks the first questions again, for files you have deleted |
| `import FILE.pdf` | Makes `resume.yaml` from your resume |
| `setup` | Connects Gmail |
| `check` | Tests your setup and says what is missing |
| `resumes` | Remakes waiting resumes after you edit `resume.yaml` |
| `once careers` | Runs one agent now |
| `brief`, `morning`, `review` | Prints a brief |
| `demo 8090` | Opens the invented data on another port |

**Update to a new version:** `git pull`, then `./install.sh`, then `service restart`.

**Remove it:** `service off`, then delete the folder. Also delete the app password in your Google account.

## Run it on a server

Your computer has to be awake for the agents to work. To run them around the clock, use a small Linux server with Docker. **This route has not been tested yet**, so please report what you find.

1. Put your `ANTHROPIC_API_KEY` and your time zone (`TZ=Europe/London`) in `.env`. A server cannot use your Claude Code login.
2. Run `./deploy.sh you@your-server`. The first time, it moves your data and turns the Mac service off, so only one copy runs.
3. Open the app through a private tunnel: `ssh -L 8080:localhost:8080 you@your-server`, then http://localhost:8080.

"Fill in the form for me" does not work there, because a server has no screen. Open the form yourself instead.

## When something goes wrong

Start with `.venv/bin/python run.py check`. The log is `data/harness.log`.

| You see | Do this |
| --- | --- |
| `Python 3.12 or newer is needed` | Install it from [python.org](https://www.python.org/downloads/), open a new terminal and run `./install.sh` again |
| `Still to make: ...` | Run the command it shows |
| `Port 8080 is in use` | Night Shift is probably running already. Open http://localhost:8080 |
| "Waiting for Claude" on the Agents page | Run `claude` once and sign in. Then `service restart` |
| "Daily AI budget reached" | It carries on tomorrow. To raise the limit, open Settings |
| Gmail login fails | Use a new app password, made in the same Google account. Some work and school accounts do not allow them |
| Few or no jobs | Add `feeds` and job alerts, check the spelling in `locations`, and lower the score in Settings |
| Jobs are found but none are drafted | They score under your lowest fit. Lower it, or add missing skills to `resume.yaml` if they are true |
| The app is empty after an update | Run `service restart` and reload the page |

Still stuck? Open an issue with the message you see. Leave out your resume, email address and anything from `.env`.

## Work on the code

```
run.py               commands
harness/core.py      settings, database, web and Claude
harness/agents/      one function per agent
harness/resume.py    tailored PDFs and the match score
harness/begin.py     first questions and resume import
web/src/             the React app
web/dist/            its built copy, which is what you see
web/demo/            invented data for the online demo
tests/               no network, no Claude, about 10 seconds
```

```sh
.venv/bin/python -m pip install pytest && .venv/bin/python -m pytest
cd web && npm ci && npm run build      # after changing the web app
```

The online demo is published by `.github/workflows/demo.yml` whenever `web/` changes. After changing the sample data, run `.venv/bin/python web/demo.py`. In a fork, change `/night-shift/` in `web/vite.config.js` to your repository's name.

Suggestions and pull requests are welcome. Please add a test for a change in behaviour, and keep the rule that a person approves everything that is sent.

## Licences

- **The code:** [MIT](LICENSE). Use it, change it and share it, and keep the notice.
- **Photos:** Unsplash licence, by [Matthias Cooper](https://unsplash.com/photos/tfEAXoEJCYU) and [Zac Ong](https://unsplash.com/photos/t8XP7MBLxsw).
- **IBM Plex fonts:** SIL Open Font License 1.1.
- **IBM Carbon icons:** Apache License 2.0.
- **Web libraries:** MIT, ISC, BSD and 0BSD.

Every full text and where each part is used: [THIRD_PARTY.md](THIRD_PARTY.md).
