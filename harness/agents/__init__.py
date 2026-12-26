from . import brief, find, forms, people, work

# Each agent is one function: it takes the shared context, returns how many
# new things it produced, and raises Skip if it has to wait for something.
AGENTS = {
    "careers": (find.careers, "Reads company job feeds directly"),
    "webscout": (find.webscout, "Searches the web across job platforms"),
    "boards": (find.boards, "Reads job alerts from Internshala, LinkedIn, Indeed and others"),
    "linkedin": (people.linkedin, "Finds recruiters and hiring managers for you to message"),
    "founders": (people.founders, "Finds startup founders and their published business emails"),
    "contacts": (people.contacts, "Finds emails that founders' companies publish on their own sites"),
    "matcher": (work.matcher, "Scores every job against your profile"),
    "writer": (work.writer, "Drafts applications, LinkedIn notes and emails"),
    "forms": (forms.plan, "Reads application forms and prepares your answers"),
    "checker": (find.checker, "Removes jobs that have closed"),
    "inbox": (work.inbox, "Watches for replies and drafts answers"),
    "brief": (brief.brief, "Morning list, end-of-day brief, Sunday review and backup"),
}
