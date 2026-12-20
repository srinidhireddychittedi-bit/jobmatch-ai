# Phase 4A: from a résumé to a candidate profile

The rules and limits are in [profiles.md](../profiles.md). This guide explains the ideas.

## The ideas

**A document is not text.** A PDF is a list of drawing commands: "put these letters at this
position". It has no paragraphs, tables or reading order, so a parser has to reconstruct
lines from positions. A scan has no letters at all, only a picture.
A DOCX is a zip file with XML inside. It does know paragraphs and tables:

```xml
<w:p><w:r><w:t>Python Developer</w:t></w:r></w:p>
```

**Text extraction** is getting the characters out. **Document parsing** is also understanding the
structure around them. We only need text in a sensible order.

**Structured extraction** turns free text into named fields. Three tools do different parts:

| Tool | Good at | Bad at |
|---|---|---|
| Rules | Known skills, phone numbers, "8 years of experience" | Telling a job title from a heading |
| LLM | Layouts and wordings nobody planned for | Arithmetic, admitting that something is missing |
| Code after the LLM | Checking and calculating | Understanding language |

**Schema validation** checks the *shape*: `years` is a number from 0 to 60. It can't tell whether the
number is true. **Grounding** checks the *source*: are the words in the résumé? Both are needed, and
the user has the last word.

**Two schemas.** The LLM's schema is lenient, so one odd value costs one value. The saved profile's schema
is strict, so a person's typing mistake gives an error, not a silent `null`.

## Three forms of one candidate

| Form | Example | Used for |
|---|---|---|
| JSON | The whole profile | Showing and editing |
| Rows and columns | `user_skills`: (kubernetes, expert) | Exact questions: which skills are missing for this job? |
| Vector | 384 numbers | Similar work, even in other words |

No form replaces the others. A vector can't say *why* a job fits, and rows don't know that
"server-side developer" is close to "backend engineer".

## One résumé, step by step

```text
Objective: looking for a remote position as Backend Engineer
Senior Python Developer, Beispiel Software GmbH, Mar 2021 - Present
Software Developer, Muster Labs, Jan 2018 - Feb 2021
Software Intern, Fiktiv AG, 2016 - 2017
Skills: Python (expert, 7 years), Docker, K8s
```

1. **The LLM copies.** `dates_quote: "Mar 2021 - Present"`, not "5.8 years".
2. **Code checks.** Is "Mar 2021 - Present" in the text? Is "K8s" a known name for a skill?
3. **Code calculates.** Today is 20 December 2026. January 2018 to February 2021 is 38 months, March 2021
   to December 2026 is 70. `108 / 12 = 9.0` years. The internship isn't counted.
4. **The user reviews** the draft and the list of removed values.
5. **The text for the vector is built.** Name, employers and places are left out, because they don't
   say which work fits:

   ```text
   Backend Engineer
   Skills: python, docker, kubernetes
   ```

6. **BGE turns it into 384 numbers of length 1.** Jobs were embedded by the same model, so cosine
   similarity can compare them. A vector from another model would be meaningless here, which is why the
   table stores the model's name.

A profile is embedded as a *document*, without the instruction that BGE puts before
short search queries: a profile and a posting are the same kind of text.

## What the original did, and what changed

| Original | Here |
|---|---|
| Trusted the LLM's headline, level, seniority and years | Each value needs support in the text |
| The LLM added up years | Code does, and it is tested |
| Logged the error message, which could quote the résumé | Logs only the error's type |
| Sent contact details to the LLM | Removes most of them, and the LLM is opt-in |
| Moved DOCX tables to the end, skipped text boxes and form fields | Reads everything in order |
| Some damaged files could cause a 500 | Any parser error becomes a clear 422 |
| Turned invalid saved values into `null` | Refuses them |
| Embedded the profile again for every recommendation | Stores the vector with a hash of its text |

Kept: the size limits, the draft-then-save flow, rules as a fallback, and leaving seniority out of the vector.

## A test that was too kind

The first injection test used a scripted model that ignored the attack, so it passed. The real model
obeyed: the draft said "Kubernetes, expert, 15 years". The grounding check couldn't help, because the
attack itself contained those words. Two lessons: a fake model tests *your code*, not the model's behaviour; and
"it is in the document" isn't enough when an attacker writes the document.

## Try it

```bash
uv run alembic upgrade head
uv run uvicorn jobmatch_ai.api.app:app
```

In a second terminal, make an invented résumé and upload it:

```bash
uv run python -c "from pathlib import Path; from tests.resume_files import *; Path('/tmp/cv.pdf').write_bytes(make_pdf(RESUME_LINES))"
curl -s -F file=@/tmp/cv.pdf localhost:8000/me/resume                    # rules only
curl -s -F file=@/tmp/cv.pdf -F use_ai=true localhost:8000/me/resume     # sends the text to Groq
curl -s -X PUT localhost:8000/me/profile -H 'content-type: application/json' \
  -d '{"target_titles": ["Backend Engineer"], "skills": [{"name": "K8s", "level": "expert"}]}'
curl -s localhost:8000/me/profile
curl -s -X DELETE localhost:8000/me/profile -w '%{http_code}\n'
```

Then try: the level `"wizard"`; a text file renamed to `.pdf`; `salary_floor` without a currency.

Read the code in this order: `profile/documents.py`, `models.py`, `extraction.py` (`ground`),
`dates.py`, `store.py`, `api/profile.py`, then `tests/test_profile_api.py`.

## Interview questions

1. **Why can text from a PDF come out in the wrong order?** A PDF stores positions, not reading order.
   Two columns can be mixed line by line.
2. **Why isn't a valid JSON answer enough?** The schema checks types and ranges. "15 years" is valid
   and can still be invented.
3. **Why does code calculate the years?** It is exact, testable and explainable. LLMs make mistakes in
   date arithmetic, and overlapping jobs must count once.
4. **How do you defend against a hostile file?** Limits on size, unpacked size, pages and text; the type is
   taken from the content; every parser error is caught. Missing: a time limit or a separate process.
5. **How do you handle prompt injection?** The résumé is sent as data, known phrases are removed, values are
   checked, the model has no tools, and a person reviews the draft. No single layer is enough.
6. **Why a draft first?** Extraction makes mistakes, and only the candidate knows the truth. It also means
   that nothing is stored without their consent.
7. **Why store JSON and rows?** JSON keeps everything for editing. Rows allow joins with job skills. They
   are written in one transaction so they can't disagree.
8. **Why is there no vector index for profiles?** We read one user's vector by its key and search
   *jobs* with it. The index belongs on the table being searched.
9. **What happens when the embedding model fails?** The profile is saved, and the old vector is removed
   because it would describe an outdated profile.
10. **Where can personal data leak?** Logs, error messages, SQL errors, the LLM provider, temporary files,
    test data. Each one is handled or documented.
