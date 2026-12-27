# Pre-build decisions

Companion to ARCHITECTURE.md. Nothing here is implemented yet.
Prepared: 13 September 2026

---

## 1. LLM decision

### The position

The RuleEngine is the product. The LlmEngine is an accessory that can be unplugged without the system stopping. That is your stated preference and it is also the right call, because a demo that fails when the campus wifi drops is a demo that fails.

Scope the LLM to two jobs and nothing else:

1. Turning free text into symptom codes that already exist in your database.
2. Rewriting a template generated rationale into smoother English.

It does not choose questions. It does not rank conditions. It does not decide emergencies. Those come from the classifier and from deterministic Python, for the reasons in ARCHITECTURE.md section 2.

### Options compared

| Option | Cost | Signup friction | Python integration | Reliability for a viva | Output constraining |
|---|---|---|---|---|---|
| Gemini Flash, free tier | Free within rate limits | Google account, no card | Plain HTTPS POST, or OpenAI compatible endpoint | Network dependent | JSON schema constrained responses, native |
| OpenAI or Anthropic, paid | Pay per token, small for this workload | International card required | Mature SDKs | Network dependent | JSON schema and tool calling |
| Groq, free tier | Free within rate limits | Account only | OpenAI compatible | Network dependent, service is newer | JSON mode |
| Ollama, local (Llama 3.1 8B or Qwen 2.5 7B) | Free, needs a machine with roughly 8 GB VRAM or 16 GB RAM | None | HTTP on localhost | Works offline, fully under your control | JSON mode and grammar constraints |
| No LLM | Free | None | Nothing to integrate | Perfect | Not applicable |

### Recommendation

Gemini Flash on the free tier as the primary LlmEngine, with Ollama as the demo day insurance and the RuleEngine underneath both.

Three reasons specific to your situation. Signup needs a Google account and no payment card, which removes the failure mode that usually blocks students in Pakistan from OpenAI. Structured output against a JSON schema is a first class feature, which is exactly what you need to force the model to return only codes you recognise. And the free Flash tier runs at roughly 10 to 15 requests per minute with a daily cap in the low thousands, which is far above what one demo and one test suite consume. Those numbers move, so check Google's rate limit page on the day you build rather than trusting this table.

Sources to check before you commit: https://ai.google.dev/gemini-api/docs/rate-limits and https://ai.google.dev/pricing

### How to constrain the output

Two layers, because one is not enough.

At call time, build the JSON schema from the `symptoms` table so the `code` field is an enum of the codes that currently exist. The model is then structurally unable to return a code you do not have.

After the call, validate again in Python. Drop anything not in the table. Log what was dropped. That log is useful material for your report, because it measures how often extraction goes wrong and on what kind of phrasing.

The prompt asks for extraction only. It does not mention conditions, diagnoses or advice. If the model returns anything outside the schema, the turn falls back to the RuleEngine and `engine_type` on the result records that it happened.

### Demo day rule

Set `DIAGNOSIS_ENGINE=rule` for the viva unless you have tested the network in that room on that day. A slightly less fluent question is better than a spinner.

---

## 2. Dataset comparison

Five realistic options. Read the limitations before the advantages, because the limitations are what the examiner will ask about.

### Option A: DDXPlus

Source: Mila, Fansi Tchango et al., NeurIPS 2022 Datasets and Benchmarks. Hosted on figshare, code and documentation at https://github.com/mila-iqia/ddxplus

- Conditions: 49 pathologies
- Features: 223 evidences, made up of 110 symptoms and 113 antecedents (medical history)
- Size: roughly 1.3 million synthetic patient records
- Real or synthetic: synthetic. The authors state plainly that patients were generated using a proprietary medical knowledge base and a commercial rule-based diagnosis system
- Licence: CC BY 4.0, so free to use with attribution. The dataset card adds a research-use-only condition, no clinical decision making
- Advantages: evidences can be binary, categorical or multi-choice, and some are organised in a hierarchy, which is what lets a system ask logical follow-up questions instead of 200 yes/no questions. Each patient carries a ground truth differential diagnosis as a list of conditions with probabilities, plus age and sex. Pathology severity is included
- Limitations: synthetic, so a model trained on it learns the generating system's rules rather than clinical reality. The authors note the data was built for acute care and is biased toward high mortality and morbidity pathologies, and that a small subset of diseases was chosen, so the differentials are smaller than a physician's would be. Originally French, with an English release published later. 1.3M rows is more than you need and awkward on a laptop
- Fit with information gain: the best of the five by some distance. Sequential evidence collection is the task the dataset was built for, the non-binary evidences give your question policy real choices to make, and the ground truth differential gives you a target distribution rather than a single label
- Fit with the FYP: high. Peer reviewed, cited by later published work, and honest about its own provenance
- Viva questions to expect: "Your data is synthetic, so what does your accuracy mean?" Answer: it measures how well the model recovers the differential the generating system produced, which is a retrieval task, not a claim about patients. "Why 49 diseases?" Answer: acute care subset, stated by the authors, and the system tells the user when nothing fits well. "Could this be used clinically?" Answer: no, and the licence says so

### Option B: Kaggle disease symptom prediction (itachi9604)

Source: https://www.kaggle.com/datasets/itachi9604/disease-symptom-description-dataset

- Conditions: 41
- Features: 132 binary symptom columns
- Size: 4920 rows
- Real or synthetic: generated. 4920 divided by 41 is exactly 120 rows per disease, a perfectly balanced split that does not occur in collected data. Rows for a disease are drawn from a fixed symptom list for that disease
- Licence: Kaggle listing, check the licence field on the page before use. Provenance beyond "compiled" is not documented, which is itself a problem for a report
- Advantages: tiny, loads instantly, and ships three extra files that are genuinely useful as content: symptom descriptions, precautions per disease, and a symptom severity weighting. Almost every published FYP on this topic uses it, so comparison is easy
- Limitations: classifiers reach near perfect test accuracy on it. Published papers report single digit misclassification counts on the 4920 row version. That number measures the generator. No duration, no severity per patient, no demographics, no negative evidence
- Fit with information gain: poor. With deterministic symptom sets per disease, the entropy collapses after two or three questions and the policy has nothing interesting to do
- Fit with the FYP: weak as a training set, decent as content
- Viva questions to expect: "You report 99 percent accuracy. Explain why." If you cannot answer that in one sentence, this dataset sinks you

### Option C: Kaggle diseases and symptoms dataset (dhivyeshrk)

Source: https://www.kaggle.com/datasets/dhivyeshrk/diseases-and-symptoms-dataset

- Conditions: 773
- Features: 377 one-hot encoded symptoms
- Size: about 246,000 samples
- Real or synthetic: generated. The generation method is not clearly documented on the listing
- Licence: check the listing
- Advantages: wide condition coverage, large enough to train on, and the breadth makes the ranking task harder in a way that looks less trivial
- Limitations: undocumented provenance is the deciding problem. You cannot write a defensible data chapter about a dataset whose construction nobody has described. 773 conditions with no severity or urgency information also gives you nothing to build the red flag logic from
- Fit with information gain: workable in principle, 377 binary features is a reasonable search space
- Fit with the FYP: medium, held back by the provenance gap
- Viva questions to expect: "Where did this data come from?" There is no good answer

### Option D: SymCAT derived simulated patients

Source: used in Peng et al. 2018 and in the automatic diagnosis literature since. Patients are simulated from symptom-disease co-occurrence probabilities scraped from a symptom checker website. Variants exist at roughly 200, 300 and 400 diseases

- Real or synthetic: simulated from co-occurrence statistics
- Advantages: the standard baseline in the reinforcement learning symptom checking literature, so there are published numbers to compare against
- Limitations: the DDXPlus authors and others state that SymCAT simulated patients are not realistic enough for testing automatic diagnosis systems. No differential diagnosis. Assembling a usable version takes work that the released DDXPlus files save you
- Fit with information gain: reasonable, this is what the literature used before DDXPlus
- Fit with the FYP: medium. More setup cost than DDXPlus for a weaker dataset
- Viva questions to expect: "Why did you use the older benchmark when a better one exists?"

### Option E: real dialogue datasets (Muzhi, Dxy, MedDialog)

Source: Chinese online health consultation platforms, released by Wei et al. 2018 and Xu et al. 2019

- Real or synthetic: real patient and doctor dialogue, which is the one thing the others do not have
- Size and coverage: small. On the order of a few hundred annotated dialogues covering a handful of diseases each. Verify the exact figures against the papers before citing them
- Advantages: genuine language, genuine ambiguity, genuine incomplete answers. Good material for testing the extraction stage
- Limitations: Chinese source text, and the disease coverage is too narrow to build a general assessment system on. Too small to train a classifier that ranks meaningfully
- Fit with information gain: not enough conditions for the policy to be interesting
- Fit with the FYP: not as the primary dataset. Possible as a small qualitative evaluation of the extraction stage if someone on the team reads Chinese
- Viva questions to expect: "Why did you use Chinese data for a Pakistani platform?"

### Note on real clinical data

MIMIC-IV and similar require credentialed access, a signed data use agreement and CITI human subjects training, which takes weeks and is normally granted to supervised researchers. They are also diagnosis coded EHR records, not symptom dialogue, so they do not fit the task even if you got access. Say this in your report rather than leaving the examiner wondering whether you considered real data.

---

## 3. Recommended dataset

**DDXPlus as the primary dataset, used for both training and for seeding the knowledge base.**

The argument in four points.

It matches the architecture. Your system asks questions one at a time and produces a ranked list. DDXPlus was built for exactly that task, ships evidences suited to sequential collection, and gives you a ground truth differential with probabilities as the target. The other four force you to invent the sequential structure yourself.

It makes the information gain policy defensible. Categorical and multi-choice evidences mean your next-question decision is choosing between meaningfully different questions, and the hierarchy means follow-ups can be nested naturally. On the 41 disease Kaggle set the same policy would be a toy.

Its synthetic nature is stated, not discovered. The authors say in the dataset description that the patients were generated by a commercial rule-based system. Reviewers at a NeurIPS datasets track accepted it on those terms. That is a very different position from defending a Kaggle CSV with no documented origin. Your report says "we used a peer reviewed synthetic benchmark and here is what that constrains our claims to", and the examiner has nowhere to go.

The licence is clean. CC BY 4.0 with attribution, plus a research-use condition you are already complying with because nothing is deployed.

### How to use it

Seed `conditions` and `symptoms` from the release JSON files that ship with the dataset, so the database vocabulary and the model's feature space are the same thing by construction. Do not mix in a second dataset's symptom names. One vocabulary.

Subsample. Take a stratified 100,000 to 200,000 rows for training and keep the official validation and test splits intact. The full 1.3M gains you nothing on a laptop and costs you an hour per experiment.

Use the pathology severity field as one input to the red flag list, then have a human check the list by hand against standard emergency warning signs. Do not generate the red flag list from the data alone.

Report top-1 and top-3 recovery of the ground truth pathology, and separately the overlap between your ranked output and the ground truth differential. Do not report a single accuracy number.

### What to do with the Kaggle 41 disease set

Keep it out of training. It is a candidate source of patient facing text (symptom descriptions and precaution lists) if its licence permits, and it is useful as a second small held out sanity check. If using it creates a licence question or a vocabulary mismatch, drop it. Writing your own short descriptions for 49 conditions is a few hours of work and removes the problem.

---

## 4. Working plan for one developer

With a single developer the question is not who does what. It is what order, and what gets cut.

### Order inside every phase

Model, then endpoint, then screen, then it works end to end. Finish one vertical slice before starting the next.

Building all the models, then all the endpoints, then all the screens is the failure mode. It produces months of work that cannot be demonstrated or tested until the very end, and it hides integration problems until there is no time left to fix them.

### Rough time budget

Assuming an academic year with exam periods and report writing removed, call it 20 usable working weeks.

| Phase | Estimate |
|---|---|
| 0, skeleton | 1 week |
| Dataset inspection (see adjustment two below) | 3 days |
| 1, authentication | 1 to 2 weeks |
| 2, rule engine and chat UI | 3 to 4 weeks |
| 3, ML, evaluation, information gain | 4 to 5 weeks |
| 4, doctor directory | 2 weeks |
| 5, appointments | 2 to 3 weeks |
| 6, video | 1 week, hard cap |
| 7, records, admin, polish, demo | 2 to 3 weeks |
| Report writing, no code | 3 to 4 weeks |

That total exceeds 20 weeks. It is supposed to. The estimates are honest and the scope is too large for one person, which is why the cut list below exists and why deciding it now rather than in March is the whole point.

### Cut list, in the order things go

1. Notifications. Drop entirely. Appointment status on the dashboard does the same job.
2. Admin area. One read-only statistics page plus doctor verification through a single endpoint. No admin screens for patients or appointments.
3. Medical records. Upload, list and download with metadata. No viewer, no sharing, no categories.
4. Health information articles. Three static markdown pages, or drop them.
5. Doctor availability editing. Seed the availability, let doctors view it, add editing only if time remains.

Never cut: the diagnosis engine, the evaluation, the deterministic red flag path, and the Consult a Doctor handoff that carries the session into booking. Those four are the project.

### Keeping yourself honest

The discipline that a second developer would have enforced now has to be self-imposed. Two habits carry most of it.

Build the chat UI in Phase 2 against the RuleEngine, before any model exists. That fixes the message contract early and keeps the UI from being shaped around whatever the model happens to output.

Write decisions into `docs/` when you make them. The report is assembled from those files. You will not remember in March why you chose something in November.

The specific temptation to watch for is polishing the interface instead of doing the ML. The UI gives immediate visible progress and the model does not. The model is what is graded.

## 5. Final phase order

Your order is right. Three adjustments.

```
Phase 0   Environment and skeleton
Phase 1   Authentication, roles, and the doctor/specialization tables
Phase 2   Rule-based diagnosis engine and the full chat UI
Phase 3   Model, evaluation, and the information gain policy
Phase 4   Doctor directory and search
Phase 5   Appointments
Phase 6   Video consultation (hard timebox)
Phase 7   Records, notifications, admin, polish, demo script
```

**Adjustment one.** Pull the `doctors` and `specializations` tables plus seed data forward into Phase 1. Phase 2 ends with a Consult a Doctor button on the assessment result, and without any doctors in the database that button goes nowhere. The tables and three seeded doctors cost an hour. The full directory UI stays in Phase 4.

**Adjustment two.** The earlier plan had the ML track running in parallel from Phase 0. With one developer there is no parallel track, so that saving disappears. Replace it with something more useful: spend three days at the end of Phase 0 downloading DDXPlus and reading it, before Phase 1 starts.

The reason is not to get ahead on the model. It is that the dataset decides your schema. The `symptoms`, `conditions` and `condition_symptoms` tables are seeded from DDXPlus's own evidence and condition vocabulary, and DDXPlus evidences are binary, categorical and multi-choice with some nested in a hierarchy. If you design those tables in Phase 2 assuming binary symptoms and then meet the real data in Phase 3, you rewrite the schema, the seed scripts, the RuleEngine and parts of the chat UI. Looking at the data first costs three days and removes that risk.

**Adjustment three.** Timebox Phase 6 to one week and agree in advance what happens if it overruns. Video is the most likely thing to eat a month for a feature that takes ninety seconds of the demo. If it slips past the box, ship the room with a static join screen and move on.

---

## 6. Risks to settle before Phase 0

**You are the single point of failure.** Two weeks lost to illness or an exam period has no slack behind it. The mitigation is the phase order: RuleEngine in Phase 2 means a working, demonstrable assessment feature exists early, so a bad month later costs you polish rather than the contribution. Keep the RuleEngine working for the life of the project instead of deleting it once the classifier lands.

**No one else will catch your mistakes.** No reviewer, no second pair of eyes on a migration, nobody to notice that an endpoint is missing its ownership check. The substitutes are the test suite, reading your own diffs before merging, and a phase tag in git so there is always a known good state to return to.

**Scope is still the main threat.** Write `docs/demo-script.md` before Phase 0, as the exact click path you will perform for the examiner. Anything not on that path is optional. This is the cheapest scope control available and it takes an afternoon.

**No real patient data at any point.** Not real reports as test uploads, not a family member's prescriptions, not a screenshot from a real clinic. Seeded fake data only. Once real health data is in a student project's database and that database is on four laptops and a GitHub repo, you have a problem that is not fixable afterwards.

**Attribution from day one.** Put the DDXPlus citation and the CC BY notice in `ml/README.md` in the first commit, not the week before submission.

**Explainability of your own code.** You will be asked to explain the information gain calculation at the whiteboard. Whoever writes it must be able to derive it, not just call it. Same for the JWT flow and the slot computation. Agree that each member can explain the other three areas at a high level.

**Deadline.** I do not know your submission date. Phases 6 and 7 are what gets cut if the calendar tightens, so decide the cut order now while it is a calm decision rather than a panicked one.
