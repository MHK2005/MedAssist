# AI safety principles

These rules constrain the diagnosis feature. They are decided now, before
any of it is built, so that no implementation shortcut quietly changes
them later. Nothing in this document is implemented yet.

## What the system is

An educational decision-support tool that helps a person decide whether
and how urgently to see a doctor. It is a final year project, tested with
seeded data, and is not a medical service.

## The ten rules

1. The system is decision support and education. It is not a doctor and
   never presents itself as one.
2. It does not give a definitive diagnosis. Output language stays at
   "possible condition", "preliminary assessment", "based on the
   information provided", and always recommends consulting a qualified
   healthcare professional.
3. It does not prescribe medication or give personalised treatment
   instructions. General safe guidance only.
4. Emergency and red-flag detection is deterministic Python against a
   reviewed list held in the database. It runs before any model output is
   generated and can halt the assessment on its own.
5. No language model participates in the emergency decision.
6. No language model selects or ranks conditions. Ranking comes from the
   classifier, question selection from the information gain policy.
7. Any evidence code a language model returns that does not exist in the
   database is discarded. The request schema constrains the output, and
   Python validates it again afterwards.
8. RuleEngine stays available as the fallback for the life of the
   project. It is not deleted once the classifier works. Any LLM failure
   or timeout falls back to it for that turn and records that it happened.
9. Development and testing use seeded, fabricated patient data only.
10. No real patient medical information enters the development database,
    the repository, or any development machine. Not real reports as test
    uploads, not a family member's prescriptions, not a clinic screenshot.

## How the rules are enforced in code

Rule 4 and 5: `app/diagnosis/red_flags.py` runs inside the turn loop
before any scoring. Both engines inherit the same loop, so neither can skip
it. Red-flag rows are preserved when DDXPlus is imported.

Rule 6: the LLM module never receives the condition list. Ranking comes
from `_score_conditions`, question choice from `_select_question`.

Rule 7: `app/diagnosis/llm_extract.py` sends the allowed codes as a schema
enum, then validates the response again and drops unknown codes.

A further rule the code enforces: the LLM can add evidence but never
remove evidence the rule extractor found. So it cannot suppress a red flag
that plain keyword matching caught.

Rule 8: `engine.py` returns RuleEngine whenever the model is missing, fails
to load, or predicts conditions the database does not hold.

Model probabilities are labelled in the interface as relative to the
conditions the model knows, not as the chance a person has a condition.

## Traceability

Every stored result carries the model version, the engine type, and the
disclaimer version. Given any output in the database it must be possible
to say which code and which model produced it.

The disclaimer is part of the API response body, not only the UI, so it
cannot be lost if a result is rendered somewhere else.

## What we will not claim

The primary dataset is synthetic. Evaluation numbers describe how well
the model recovers the labels of the generating system, which is a
retrieval result, not a measure of diagnostic accuracy in patients. The
project report states this before reporting any number.
