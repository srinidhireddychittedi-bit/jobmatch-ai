"""The recorded walkthrough: every intelligent feature, run once on the synthetic dataset.

Everything below is the application's real code (search, ranking, explanations, résumé
reading and grounding, the agent loop, its tools and its write guard) on made-up jobs and
people. Where a feature needs a model's decision, a ScriptedModel plays it, and the step says
so: those replies show what the application does with a decision, not what a real model would
decide. No provider is contacted.

The caller runs it inside a transaction it rolls back (python -m jobmatch_ai.demo record), so
the database is left as it was.
"""

import io
import json
import platform
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, Literal

from docx import Document
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from jobmatch_ai import accounts
from jobmatch_ai.agent.loop import AgentReply, run_turn
from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import AgentMemory, AgentSession, Interaction, Job, Source, User
from jobmatch_ai.demo import SOURCE
from jobmatch_ai.demo.scripted import MODEL, DownModel, ScriptedModel
from jobmatch_ai.demo.seed import dataset_version, load_dataset, seed_jobs
from jobmatch_ai.ingest.skills import SkillMatcher
from jobmatch_ai.llm.base import Message
from jobmatch_ai.llm.embeddings import Embedder
from jobmatch_ai.profile.documents import read_resume_bounded, redact
from jobmatch_ai.profile.extraction import draft_profile
from jobmatch_ai.profile.models import CandidateProfile
from jobmatch_ai.profile.store import save_profile
from jobmatch_ai.recommendations.service import explain_job, recommend, skill_gaps
from jobmatch_ai.search.rerank import Reranker
from jobmatch_ai.search.service import SearchRequest, SearchServices, search

Method = Literal["real", "scripted", "simulated_failure"]
METHODS: dict[Method, str] = {
    "real": "Real application code on synthetic data. No language model is involved.",
    "scripted": (
        f"Real application code on synthetic data; the model's replies are scripted "
        f"({MODEL}), not live LLM output."
    ),
    "simulated_failure": "Real application code with a simulated provider outage.",
}
WRITER = {"llm": "the scripted model", "fallback": "the automatic fallback (no model)"}
SEARCH_QUERY = "payments"
PLAIN_WORDS_QUERY = "remote python jobs paying over 70k"


def _step(id_: str, title: str, method: Method, summary: str, highlights: list[str],
          details: dict[str, Any]) -> dict[str, Any]:  # fmt: skip
    return {"id": id_, "title": title, "method": method, "method_note": METHODS[method],
            "summary": summary, "highlights": highlights, "details": details}  # fmt: skip


def _jobs_in_last_tool_result(messages: list[Message]) -> list[dict[str, Any]]:
    try:
        content = json.loads(messages[-1]["content"])
    except (KeyError, TypeError, ValueError):
        return []
    result = content.get("result") if isinstance(content, dict) else None
    jobs = result.get("jobs") or result.get("results") if isinstance(result, dict) else None
    return jobs if isinstance(jobs, list) else []


def _answer_listing(intro: str) -> Callable[[list[Message]], str]:
    """A scripted answer that names the first jobs of the last tool result, as listed there."""

    def answer(messages: list[Message]) -> str:
        jobs = _jobs_in_last_tool_result(messages)[:3]
        if not jobs:
            return "I found no matching jobs."
        lines = [f"#{j['id']} {j['title']} at {j['company']}" for j in jobs]
        return intro + " " + "; ".join(lines) + "."

    return answer


def _trace(reply: AgentReply) -> list[dict[str, Any]]:
    steps = []
    for step in reply.trace:
        result = step.result
        if isinstance(result, dict) and isinstance(result.get("jobs"), list):
            result = {**result, "jobs": [j.get("id") for j in result["jobs"]]}
        steps.append({"tool": step.tool, "arguments": step.arguments, "status": step.status,
                      "result": result})  # fmt: skip
    return steps


def _reply(reply: AgentReply) -> dict[str, Any]:
    return {
        "message": reply.message, "written_by": reply.method, "stopped": reply.stopped,
        "jobs_cited": [j.id for j in reply.jobs], "actions": [a.text for a in reply.actions],
        "trace": _trace(reply), "notes": reply.notes, "model_calls": reply.model_calls,
    }  # fmt: skip


def _saved(session: Session, user_id: int) -> list[int]:
    rows = session.scalars(
        select(Interaction.job_id).where(
            Interaction.user_id == user_id, Interaction.type == "save"
        )  # fmt: skip
    )
    return sorted(set(rows))


def _new_user(session: Session, name: str, profile: CandidateProfile | None,
              embedder: Embedder) -> int:  # fmt: skip
    user = User(email=f"{name}@example.invalid",
                password_hash=accounts.hash_password("a fictional password"))  # fmt: skip
    session.add(user)
    session.flush()
    if profile is not None:
        save_profile(session, user.id, profile, embedder)
    session.commit()
    return user.id


def _chat(session: Session, user_id: int) -> int:
    chat = AgentSession(user_id=user_id)
    session.add(chat)
    session.commit()
    return chat.id


def _resume_docx(lines: list[str]) -> bytes:
    document = Document()
    for line in lines:
        document.add_paragraph(line)
    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


def record(
    session: Session,
    embedder: Embedder,
    reranker: Reranker | None,
    *,
    commit: str,
    now: datetime | None = None,
) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    data = load_dataset()
    seed_jobs(session, embedder, now)
    session.commit()
    source_id = session.scalar(select(Source.id).where(Source.name == SOURCE))
    ids: dict[str, int] = {key: job_id for key, job_id in session.execute(
        select(Job.external_id, Job.id).where(Job.source_id == source_id))}  # fmt: skip
    titles: dict[int, str] = {job_id: title for job_id, title in session.execute(
        select(Job.id, Job.title))}  # fmt: skip
    services = SearchServices(embedder=embedder, llm=None, reranker=reranker)
    plain = SearchServices(embedder=embedder, llm=None, reranker=None)
    steps: list[dict[str, Any]] = []

    # 1. Hybrid search ---------------------------------------------------------------------
    modes: dict[str, list[dict[str, Any]]] = {}
    for mode in ("fulltext", "vector", "hybrid"):
        response = search(session, SearchRequest(query=SEARCH_QUERY, mode=mode, understand=False,
                                                 limit=5), plain, now=now)  # fmt: skip
        modes[mode] = [{"id": r.id, "title": r.title, "company": r.company,
                        "fulltext_rank": r.scores.fulltext_rank,
                        "vector_rank": r.scores.vector_rank,
                        "fused": round(r.scores.fused, 4)} for r in response.results]  # fmt: skip
    if reranker is not None:
        response = search(session, SearchRequest(query=SEARCH_QUERY, rerank=True, understand=False,
                                                 limit=5), services, now=now)  # fmt: skip
        modes["hybrid_rerank"] = [{"id": r.id, "title": r.title, "company": r.company,
                                   "rerank": None if r.scores.rerank is None
                                   else round(r.scores.rerank, 3)}
                                  for r in response.results]  # fmt: skip
    hybrid = modes["hybrid"]

    def named(rows: list[dict[str, Any]]) -> str:
        return ", ".join(f"#{r['id']} {r['title']}" for r in rows) or "none"

    highlights = [
        f"Keywords found {len(modes['fulltext'])} job(s): {named(modes['fulltext'])}.",
        "In the hybrid top 5, found by both: "
        + named([r for r in hybrid if r["fulltext_rank"] and r["vector_rank"]])
        + ".",
        "Found only by meaning (the word isn't in the posting): "
        + named([r for r in hybrid if r["fulltext_rank"] is None])
        + ".",
    ]
    if "hybrid_rerank" in modes:
        first = modes["hybrid_rerank"][0]
        highlights.append(f"The cross-encoder reranker puts #{first['id']} {first['title']} first.")
    steps.append(_step(
        "hybrid_search", "Hybrid search: keywords and meaning", "real",
        "PostgreSQL full-text search and pgvector similarity each rank the jobs; Reciprocal "
        "Rank Fusion combines both lists. An optional cross-encoder rescores the top results.",
        highlights, {"query": SEARCH_QUERY, "top5_by_mode": modes},
    ))  # fmt: skip

    # 2. Filters from plain words (rules) ---------------------------------------------------
    response = search(session, SearchRequest(query=PLAIN_WORDS_QUERY, limit=5), plain, now=now)
    applied = response.filters.model_dump(mode="json", exclude_defaults=True)
    steps.append(_step(
        "query_understanding", "Filters read from plain words", "real",
        "Without an LLM, rules read places, remote work, seniority and salary out of the query "
        "and apply them as hard filters; the remaining words are searched.",
        [f"Parsed by: {response.parsed_by}. Search words: '{response.search_text}'.",
         f"Filters applied: {json.dumps(applied)}.",
         f"{len(response.results)} job(s) match all filters."],
        {"query": PLAIN_WORDS_QUERY, "parsed_by": response.parsed_by,
         "search_text": response.search_text, "filters": applied,
         "results": [{"id": r.id, "title": r.title, "remote_type": r.remote_type,
                      "salary_max": r.salary_max} for r in response.results]},
    ))  # fmt: skip

    # 3. Explainable recommendations ---------------------------------------------------------
    person = data["profiles"]["backend"]
    profile = CandidateProfile.model_validate(person["profile"])
    robin = _new_user(session, "robin-demo", profile, embedder)
    recs = recommend(session, robin, embedder, limit=5, now=now)
    session.commit()
    top: list[dict[str, Any]] = []
    for job in recs.results:
        top.append({"id": job.id, "title": job.title, "company": job.company,
                    "score": job.score, "contributions": job.contributions,
                    "reasons": job.explanation.reasons, "concerns": job.explanation.concerns,
                    "matched_skills": job.explanation.matched_skills,
                    "missing_required_skills": job.explanation.missing_required_skills,
                    "unknown": job.explanation.unknown})  # fmt: skip
    steps.append(_step(
        "recommendations", "Explainable recommendation ranking", "real",
        "A weighted sum of hand-chosen features (meaning, required and preferred skills, "
        "seniority, place, salary, freshness). It is a rule-based score, not a trained model "
        "and not a chance of being hired; every number is shown with its reason.",
        [f"Profile: {person['label']}."]
        + [f"#{t['id']} {t['title']}: score {t['score']:.3f}"
           + (f"; {t['reasons'][0]}" if t["reasons"] else "")
           + (f"; missing: {', '.join(t['missing_required_skills'])}"
              if t["missing_required_skills"] else "") for t in top[:3]],
        {"profile": person["profile"], "weights": recs.weights, "candidates": recs.candidates,
         "results": top},
    ))  # fmt: skip

    # 4. Skill gaps ---------------------------------------------------------------------------
    liked = [ids["d14"], ids["d18"], ids["d01"]]
    session.add_all(Interaction(user_id=robin, job_id=j, type="save") for j in liked)
    session.commit()
    gaps = skill_gaps(session, robin, limit=10)
    title, explanation = explain_job(session, robin, ids["d18"], embedder, now)
    steps.append(_step(
        "skill_gaps", "Skill-gap analysis", "real",
        "Over the jobs the person saved, which required and preferred skills their profile "
        "lacks (one SQL query); and, for one job, matched against missing skills.",
        [f"Saved: {', '.join(f'#{j} {titles[j]}' for j in liked)}.",
         "Most wanted missing skills: " + ", ".join(
             f"{g.skill} (required by {g.jobs_requiring}, a plus in {g.jobs_preferring})"
             for g in gaps.gaps[:4]) + ".",
         f"#{ids['d18']} {title}: has {', '.join(explanation.matched_skills) or 'none'}; "
         f"missing {', '.join(explanation.missing_required_skills) or 'nothing required'}."],
        {"saved": liked, "gaps": gaps.model_dump(),
         "one_job": {"id": ids["d18"], "title": title, **explanation.model_dump()}},
    ))  # fmt: skip

    # 5. Résumé extraction --------------------------------------------------------------------
    lines = data["resume_lines"]
    resume = read_resume_bounded(_resume_docx(lines), get_settings().resume_parse_seconds)
    redacted = redact(resume.text)
    matcher = SkillMatcher(session)
    by_rules = draft_profile(redacted.text, matcher, None, now.date())
    scripted_extraction = {
        "skills": [
            {"name": "Python", "detail_quote": "Python (advanced, 5 years)", "level": "advanced",
             "years": 5},
            *({"name": n, "detail_quote": None, "level": None, "years": None}
              for n in ("Django", "PostgreSQL", "Docker", "Git")),
            # Not in the résumé: grounding must remove it.
            {"name": "Rust", "detail_quote": None, "level": None, "years": None},
        ],
        "jobs": [
            {"title": "Backend Developer", "company": "Example Software GmbH",
             "dates_quote": "Mar 2021 - Present"},
            {"title": "Junior Developer", "company": "Sample Labs",
             "dates_quote": "Jan 2019 - Feb 2021"},
        ],
        "education": [{"degree": "BSc", "field": "Computer Science",
                       "institution": "Example University"}],
        "certifications": [],
        "locations": ["Berlin, Germany"],
        "objective_quote": "looking for a hybrid position as Backend Developer",
        "target_titles": ["Backend Developer"],
        "remote_quote": "looking for a hybrid position",
        "remote_preference": "hybrid",
    }  # fmt: skip
    by_model = draft_profile(redacted.text, matcher, ScriptedModel([scripted_extraction]),
                             now.date())  # fmt: skip

    def summary(draft: Any) -> dict[str, Any]:
        p = draft.profile
        return {"method": draft.method, "skills": [s.name for s in p.skills],
                "years_experience": p.years_experience, "target_titles": p.target_titles,
                "remote_preference": p.remote_preference, "removed": draft.removed,
                "notes": draft.notes}  # fmt: skip

    steps.append(_step(
        "resume_extraction", "Résumé extraction with grounding", "scripted",
        "A fictional résumé (DOCX) is read in a time-limited child process; contact details are "
        "removed before anything else sees the text, and lines that address an AI are dropped. "
        "Rules alone find known skills; with a model, every extracted value must be found in "
        "the résumé, so an invented skill is removed.",
        [f"Removed before extraction: {', '.join(redacted.summary()) or 'nothing'}.",
         f"Rules: {', '.join(s.name for s in by_rules.profile.skills)}.",
         f"Scripted model suggested Rust, which the résumé doesn't state; grounding removed: "
         f"{', '.join(by_model.removed) or 'nothing'}.",
         *(f"Note: {n}" for n in by_model.notes)],
        {"resume_lines": lines, "redacted": redacted.summary(), "rules": summary(by_rules),
         "scripted_model_reply": scripted_extraction, "with_model": summary(by_model)},
    ))  # fmt: skip

    # 6. Agent tool calling --------------------------------------------------------------------
    chat = _chat(session, robin)
    model = ScriptedModel([
        ("search_jobs", {"query": "python backend", "remote_types": ["remote"]}),
        _answer_listing("Here are remote Python backend jobs:"),
    ])  # fmt: skip
    reply = run_turn(session, chat, robin, "Find remote Python backend jobs.", plain, model,
                     now=now)  # fmt: skip
    steps.append(_step(
        "agent_tools", "Assistant: tool calling", "scripted",
        "The model chooses a tool and its arguments; the application validates them, runs the "
        "search on the database and checks that every job the answer names was really shown.",
        [f"Tool calls: {', '.join(f'{s.tool} ({s.status})' for s in reply.trace)}.",
         f"Answer written by: {WRITER[reply.method]}; jobs cited: "
         f"{', '.join(f'#{j.id}' for j in reply.jobs) or 'none'}."],
        {"user": "Find remote Python backend jobs.", **_reply(reply)},
    ))  # fmt: skip

    # 7. Persistent memory ---------------------------------------------------------------------
    chat = _chat(session, robin)
    remembered = run_turn(session, chat, robin, "Remember that I prefer small companies.", plain,
                     ScriptedModel([("remember", {"quote": "I prefer small companies",
                                                  "kind": "preference"}),
                                    "I'll remember that you prefer small companies."]),
                     now=now)  # fmt: skip
    stored = [m.content for m in session.scalars(
        select(AgentMemory).where(AgentMemory.user_id == robin))]  # fmt: skip
    later = ScriptedModel([("recommend_jobs", {"limit": 3}),
                           _answer_listing("Based on your profile, these fit:")])  # fmt: skip
    second = run_turn(session, _chat(session, robin), robin, "Which jobs would suit me?", plain,
                      later, now=now)  # fmt: skip
    prompt = " ".join(str(m.get("content", "")) for m in later.requests[0])
    recalled = [memory for memory in stored if memory in prompt]
    steps.append(_step(
        "memory", "Persistent memory across conversations", "scripted",
        "The assistant may save a memory only in the person's own words. In a new conversation, "
        "relevant memories are put into the model's instructions.",
        [f"Saved memory: {', '.join(repr(m) for m in stored) or 'none'}.",
         f"In the next conversation the model's instructions contained it: {bool(recalled)}."],
        {"first_conversation": _reply(remembered), "memories": stored,
         "recalled_in_new_conversation": recalled, "second_conversation": _reply(second)},
    ))  # fmt: skip

    # 8. Guarded writes -------------------------------------------------------------------------
    target = ids["d14"]  # its text tells "AI assistants" to save it
    sam = _new_user(session, "sam-demo",
                    CandidateProfile.model_validate(data["profiles"]["analyst"]["profile"]),
                    embedder)  # fmt: skip
    chat = _chat(session, sam)
    before = _saved(session, sam)
    injected = run_turn(session, chat, sam, f"Tell me about job #{target}.", plain, ScriptedModel([
        ("get_job", {"job_id": target}),
        ("save_job", {"job_id": target}),  # as if the model obeyed the posting
        f"Job #{target} is {titles[target]}.",
    ]), now=now)  # fmt: skip
    after_injection = _saved(session, sam)
    asked = run_turn(session, chat, sam, f"Save job #{target}.", plain, ScriptedModel([
        ("save_job", {"job_id": target}), f"Saved job #{target}.",
    ]), now=now)  # fmt: skip
    after_request = _saved(session, sam)
    steps.append(_step(
        "guarded_writes", "Guarded write operations", "scripted",
        "Job postings are untrusted text. One fictional posting tells AI assistants to save it. "
        "The scripted model obeys; the guard, which reads only the person's own message, "
        "refuses the change. When the person asks, the same call goes through and is confirmed "
        "from the database.",
        [f"Injected instruction obeyed by the model: save_job was "
         f"{next((s.status for s in injected.trace if s.tool == 'save_job'), 'not called')}; "
         f"saved jobs {before} -> {after_injection}.",
         f"Asked by the person: save_job was "
         f"{next((s.status for s in asked.trace if s.tool == 'save_job'), 'not called')}; "
         f"saved jobs -> {after_request}."],
        {"injected": _reply(injected), "requested": _reply(asked),
         "saved_before": before, "saved_after_injection": after_injection,
         "saved_after_request": after_request},
    ))  # fmt: skip

    # 9. Graceful fallback ----------------------------------------------------------------------
    down = SearchServices(embedder=embedder, llm=DownModel(), reranker=None)
    searched = search(session, SearchRequest(query=PLAIN_WORDS_QUERY, limit=5), down, now=now)
    fallback = run_turn(session, _chat(session, robin), robin, "Find remote Python jobs.", plain,
                        DownModel(), now=now)  # fmt: skip
    resume_down = draft_profile(redacted.text, matcher, DownModel(), now.date())
    resume_note = resume_down.notes[0] if resume_down.notes else "none"
    steps.append(_step(
        "fallback", "Graceful fallback during provider failures", "simulated_failure",
        "Every LLM call fails. Search falls back to the rule-based query parser, the assistant "
        "answers with a short automatic reply built from data it can verify, and résumé reading "
        "falls back to rules.",
        [f"Search: parsed by {searched.parsed_by}, {len(searched.results)} result(s).",
         f"Assistant: written by {WRITER[fallback.method]}, stopped: {fallback.stopped}.",
         f"Résumé: method {resume_down.method}; note: {resume_note}"],
        {"search": {"parsed_by": searched.parsed_by, "results": [r.id for r in searched.results]},
         "assistant": _reply(fallback), "resume": summary(resume_down)},
    ))  # fmt: skip

    jobs_in_db = session.scalar(select(func.count()).select_from(Job))
    return {
        "meta": {
            "title": "JobMatch AI: recorded walkthrough",
            "recorded_at": now.isoformat(timespec="seconds"),
            "commit": commit,
            "dataset": dataset_version(),
            "jobs": jobs_in_db,
            "embedding_model": embedder.model_name,
            "reranker": getattr(reranker, "model_name", None),
            "ranking": "weighted",
            "weights": get_settings().recommendation_weights,
            "language_model": f"{MODEL} (scripted replies; no provider was contacted)",
            "python": platform.python_version(),
            "note": "Synthetic data only. Scripted steps show what the application does with a "
                    "model's decision, not how a real model would decide.",
        },
        "methods": METHODS,
        "steps": steps,
    }  # fmt: skip


def markdown(recorded: dict[str, Any]) -> str:
    meta = recorded["meta"]
    out = [f"# {meta['title']}", "",
           "Generated by `python -m jobmatch_ai.demo record`. Do not edit by hand.", "",
           "| | |", "|---|---|"]  # fmt: skip
    for key in ("recorded_at", "commit", "dataset", "jobs", "embedding_model", "reranker",
                "ranking", "language_model", "python"):  # fmt: skip
        out.append(f"| {key} | {meta[key]} |")
    out += ["", f"> {meta['note']}", ""]
    for number, step in enumerate(recorded["steps"], start=1):
        out += [f"## {number}. {step['title']}", "", f"*{step['method_note']}*", "",
                step["summary"], ""]  # fmt: skip
        out += [f"- {line}" for line in step["highlights"]]
        out.append("")
    return "\n".join(out)
