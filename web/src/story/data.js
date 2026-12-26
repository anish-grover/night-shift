// Every company, person and job here is invented.
// role, company, place, fit, skills, terms, what the matcher wrote
export const JOBS = [
  ['Machine learning intern', 'Saffron Grid', 'Dubai', 86, ['PyTorch', 'Forecasting', 'Edge devices'], 'AED 5,000 a month, May to Aug', 'You built a demand forecaster for 40 campus meters and ran it on one small board.'],
  ['Data analyst intern', 'Falaj Water', 'Al Ain', 41, ['SQL', 'Power BI', 'Excel'], 'AED 3,000 a month, from Jan', 'Starts in January, during term'],
  ['Senior backend engineer', 'Kite & Dune', 'Dubai', 12, ['Go', 'Kafka', 'PostgreSQL'], 'Full time', 'Asks for six years of work'],
  ['AI product intern', 'Majlis Health', 'Abu Dhabi', 78, ['Language models', 'Arabic', 'Research'], 'AED 4,500 a month, May to Aug', 'You made a booking assistant that handles two languages in one chat.'],
  ['Marketing intern', 'Palmline', 'Sharjah', 23, ['Copywriting', 'Canva'], 'AED 2,500 a month, Jun to Aug', 'Not an engineering role'],
  ['Robotics research intern', 'Barjeel Labs', 'Abu Dhabi', 81, ['ROS 2', 'Sensors', 'Lab reports'], 'AED 6,000 a month, May to Aug', 'Your gripper senses slip with two microphones. Their group studies soft grasping.'],
  ['Sales associate', 'Souq Lane', 'Dubai', 9, ['Retail', 'Arabic'], 'Full time, weekends', 'Not an engineering role'],
  ['Computer vision intern', 'Oryx Mobility', 'Dubai', 74, ['Segmentation', 'Labelling', 'C++'], 'AED 4,000 a month, Jun to Aug', 'You trained a street-scene model on 3,000 photos you labelled yourself.'],
  ['Finance intern', 'Creek Capital', 'Dubai', 31, ['Excel', 'Valuation'], 'AED 4,000 a month, May to Jul', 'Wants a finance degree'],
  ['Site engineer', 'Hajar Build', 'Fujairah', 15, ['AutoCAD', 'Site safety'], 'Full time', 'Needs a civil engineering licence'],
  ['Quantum postdoc', 'Barjeel Labs', 'Abu Dhabi', 18, ['Qiskit', 'Cryogenics'], 'Two-year contract', 'Needs a finished PhD'],
  ['Web intern, unpaid', 'Tidepool', 'Remote', 38, ['React', 'CSS'], 'No pay, start any time', 'Unpaid, which you ruled out'],
]
export const LOG = [
  ['23:04', 'Web scout', 'Reading 38 job sites'], ['23:41', 'Careers', 'Robotics research intern, new at Barjeel Labs'], ['00:18', 'Web scout', 'Machine learning intern, new at Saffron Grid'],
  ['01:12', 'Matcher', 'Quantum postdoc, 18. Needs a finished PhD'], ['01:26', 'Matcher', 'Saffron Grid, 86. Your forecaster fits'], ['02:03', 'Matcher', 'Tidepool, 38. Unpaid, which you ruled out'],
  ['04:12', 'Writer', 'Note to Saffron Grid, 74 words'], ['04:15', 'Writer', 'Resume tailored, one page'], ['05:20', 'Checker', 'All four jobs are still open'], ['06:48', 'Inbox', 'One reply. Moved to the top of your desk'],
]
export const DRAFTS = [
  { id: 1, role: 'Machine learning intern', co: 'Saffron Grid', where: 'Dubai', fit: 86, by: 'Written at 04:12',
    note: ['Hello Saffron Grid team,', 'Your posting asks for someone who can forecast load on small solar sites. I spent last summer doing a version of that: a model that predicts next-hour demand for 40 campus meters, running on one small board.', 'I would like to spend May to August 2027 with you in Dubai, working on the same problem with real sites.'],
    asks: [['Python and PyTorch', 0], ['Time-series forecasting', 1], ['Runs on small hardware', 2], ['Kubernetes', null]],
    cv: ['Trained and shipped PyTorch models for three course projects', 'Forecast next-hour demand for 40 campus meters, 11% average error', 'Cut the model to 3 MB so it runs on a single-board computer', 'Led a team of four in the 2026 energy hackathon'] },
  { id: 2, role: 'Robotics research intern', co: 'Barjeel Labs', where: 'Abu Dhabi', fit: 81, by: 'Written at 04:26',
    note: ['Hello Barjeel Labs,', 'Your group published on grasping soft objects this autumn. I built a low-cost gripper that senses slip with two microphones, and wrote up what failed as well as what worked.', 'I am free from May to August 2027 and would be glad to help run experiments.'],
    asks: [['ROS 2', 0], ['Sensor processing', 1], ['Writes up results', 2], ['CAD experience', null]],
    cv: ['Wrote ROS 2 nodes for a two-finger gripper', 'Detected slip from microphone signals with 92% recall', 'Published a public write-up with data and failures', 'Teaching assistant, signals and systems'] },
  { id: 3, role: 'AI product intern', co: 'Majlis Health', where: 'Abu Dhabi', fit: 78, by: 'Written at 04:39',
    note: ['Hello Majlis Health,', 'You are building appointment tools in Arabic and English. I made a clinic booking assistant that handles two languages in one chat and hands anything medical to a person.', 'I would love to work on this with you next summer.'],
    asks: [['Language model tools', 0], ['Works in two languages', 1], ['Talks to users', 2]],
    cv: ['Built a booking assistant with a small language model', 'Handled mixed Hindi and English in a single chat', 'Interviewed 22 clinic visitors before writing any code', 'Ran the campus product club'] },
  { id: 4, role: 'Computer vision intern', co: 'Oryx Mobility', where: 'Dubai', fit: 74, by: 'Written at 04:51',
    note: ['Hello Oryx Mobility,', 'Your scooters need to know a pavement from a road. I trained a segmentation model on 3,000 street photos I labelled myself, and learned mostly that labels matter more than layers.', 'I am available in Dubai from May to August 2027.'],
    asks: [['Segmentation models', 0], ['Data labelling', 1], ['C++', null]],
    cv: ['Trained a street-scene segmentation model, 0.71 mean IoU', 'Labelled and audited 3,000 street photos', 'Built a labelling tool used by two other teams', 'Photography club lead'] },
]
export const AGENTS = [
  ['Web scout', 'Searches job sites and university pages', [0, 0, 2, 3, 3, 2, 1, 0, 0], ['Read 212 postings on 38 sites', 'Kept 12 it had not seen before']],
  ['Careers', 'Reads company job feeds directly', [1, 1, 1, 2, 1, 1, 2, 1, 1], ['Checked 30 company feeds', 'Found 3 roles the job sites did not have']],
  ['Matcher', 'Scores each job against your resume', [0, 0, 1, 3, 3, 1, 0, 1, 0], ['Scored 12 jobs', 'Dropped 8 and wrote down why']],
  ['Writer', 'Drafts the note and tailors the resume', [0, 0, 0, 0, 2, 3, 3, 0, 0], ['Wrote 4 notes and 4 resumes', 'Used only facts you have confirmed']],
  ['Inbox', 'Watches for replies', [1, 1, 1, 1, 1, 1, 1, 1, 2], ['Read 9 new emails', 'One is a reply. It is at the top of your desk']],
]
