"""Seeded synthetic data: candidates, jobs and application outcomes.

Usage:  python -m matcher.data_gen [--seed 42] [--out data/synthetic]

The same seed always produces byte-identical files, because:
  * all randomness comes from one random.Random(seed) instance,
  * dates are counted from a fixed WINDOW_START (never "now"),
  * nothing iterates over a set (set order can change between runs),
  * files are written as UTF-8 with "\\n" line endings on every OS.
"""

import argparse
import json
import math
import random
from datetime import datetime, timedelta
from pathlib import Path

N_CANDIDATES = 300
N_JOBS = 60
N_OUTCOMES = 1200

# Six months: 1 Jan 2026 (inclusive) to 1 Jul 2026 (exclusive).
WINDOW_START = datetime(2026, 1, 1)
WINDOW_END = datetime(2026, 7, 1)

CITIES = ["Karachi", "Lahore", "Islamabad", "Rawalpindi",
          "Faisalabad", "Peshawar", "Multan", "Quetta"]

# Canonical skill -> ways people actually write it.
SKILL_ALIASES = {
    "python": ["Python", "python3"],
    "javascript": ["JavaScript", "JS"],
    "typescript": ["TypeScript", "TS"],
    "nodejs": ["Node.js", "NodeJS", "Node"],
    "react": ["React", "ReactJS", "React.js"],
    "vue": ["Vue3", "Vue.js", "Vue"],
    "html": ["HTML", "HTML5"],
    "css": ["CSS", "CSS3"],
    "sql": ["SQL"],
    "postgresql": ["PostgreSQL", "Postgres"],
    "mongodb": ["MongoDB", "Mongo"],
    "fastapi": ["FastAPI", "Fast API"],
    "django": ["Django"],
    "docker": ["Docker"],
    "kubernetes": ["Kubernetes", "K8s"],
    "aws": ["AWS", "Amazon Web Services"],
    "git": ["Git"],
    "pandas": ["Pandas"],
    "numpy": ["NumPy"],
    "scikit-learn": ["scikit-learn", "sklearn", "Scikit Learn"],
    "tensorflow": ["TensorFlow", "Tensor Flow"],
    "pytorch": ["PyTorch", "Torch"],
    "excel": ["Excel", "MS Excel"],
    "power-bi": ["Power BI", "PowerBI"],
    "linux": ["Linux"],
}

# Job title -> (core skills, extra skills).
ROLES = {
    "Backend Developer": (
        ["python", "fastapi", "django", "sql", "postgresql", "git"],
        ["docker", "aws", "linux", "mongodb"]),
    "Frontend Developer": (
        ["javascript", "typescript", "react", "vue", "html", "css"],
        ["git", "nodejs"]),
    "Full Stack Developer": (
        ["javascript", "nodejs", "react", "sql", "mongodb", "git"],
        ["typescript", "docker", "aws", "css"]),
    "Data Analyst": (
        ["sql", "excel", "power-bi", "python", "pandas"],
        ["numpy", "postgresql"]),
    "ML Engineer": (
        ["python", "scikit-learn", "pandas", "numpy", "pytorch", "tensorflow"],
        ["docker", "fastapi", "aws", "sql"]),
    "DevOps Engineer": (
        ["linux", "docker", "kubernetes", "aws", "git"],
        ["python", "postgresql"]),
}
ROLE_NAMES = list(ROLES)


def _messy(rng, skill):
    """Write a canonical skill the inconsistent way a real resume would."""
    text = rng.choice(SKILL_ALIASES[skill])
    style = rng.random()
    if style < 0.15:
        text = text.lower()
    elif style < 0.22:
        text = text.upper()
    if rng.random() < 0.10:
        text += " "
    if rng.random() < 0.04:
        text = " " + text
    return text


def _iso(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _random_time(rng, start, end):
    seconds = int((end - start).total_seconds())
    return start + timedelta(seconds=rng.randrange(seconds))


def generate_candidates(rng):
    """Return (public records, hidden profiles used to decide outcomes)."""
    records, profiles = [], {}
    for i in range(1, N_CANDIDATES + 1):
        candidate_id = f"C{i:04d}"
        role = rng.choice(ROLE_NAMES)
        core, extra = ROLES[role]

        fresh_grad = rng.random() < 0.22
        if fresh_grad:
            years = 0
            skills = rng.sample(core, rng.randint(1, 2))
        else:
            years = rng.randint(1, 12)
            skills = rng.sample(core, rng.randint(2, len(core)))
            skills += rng.sample(extra, rng.randint(0, min(2, len(extra))))
        # A few completely empty skill lists, to exercise edge cases later.
        if fresh_grad and rng.random() < 0.08:
            skills = []

        raw_skills = [_messy(rng, s) for s in skills]
        listed = ", ".join(s.strip() for s in raw_skills)
        article = "an" if role.startswith("ML") else "a"
        if fresh_grad:
            text = f"Fresh graduate looking for {article} {role} role."
            if listed:
                text += f" Coursework and projects: {listed}."
        else:
            unit = "year" if years == 1 else "years"
            text = (f"{role} with {years} {unit} of experience. "
                    f"Worked with {listed}.")

        records.append({
            "candidate_id": candidate_id,
            "city": rng.choice(CITIES),
            "years_exp": years,
            "raw_skills": raw_skills,
            "resume_text": text,
        })
        profiles[candidate_id] = {"role": role, "skills": skills, "years": years}
    return records, profiles


def generate_jobs(rng):
    """Return (public records, hidden profiles), ordered by creation time."""
    # The first job opens at the start of the window so that every later
    # application has at least one job it can point to.
    latest = WINDOW_END - timedelta(days=14)
    created = [WINDOW_START] + sorted(
        _random_time(rng, WINDOW_START, latest) for _ in range(N_JOBS - 1))

    records, profiles = [], {}
    for i, created_at in enumerate(created, start=1):
        job_id = f"J{i:03d}"
        role = ROLE_NAMES[(i - 1) % len(ROLE_NAMES)]
        core, extra = ROLES[role]
        required = rng.sample(core, rng.randint(3, 4))
        leftover = [s for s in core + extra if s not in required]
        preferred = rng.sample(leftover, rng.randint(1, 3))
        records.append({
            "job_id": job_id,
            "title": role,
            "required_skills": [_messy(rng, s) for s in required],
            "preferred_skills": [_messy(rng, s) for s in preferred],
            "created_at": _iso(created_at),
        })
        profiles[job_id] = {"role": role, "required": required,
                            "preferred": preferred, "created_at": created_at}
    return records, profiles


def _shortlist_probability(candidate, job):
    """Chance of being shortlisted. Depends on skills and experience only."""
    have = candidate["skills"]
    required = sum(s in have for s in job["required"]) / len(job["required"])
    preferred = sum(s in have for s in job["preferred"]) / len(job["preferred"])
    score = (-3.5 + 4.0 * required + 1.0 * preferred
             + 0.1 * min(candidate["years"], 8))
    return 1 / (1 + math.exp(-score))


def generate_outcomes(rng, candidates, jobs):
    """Unique (candidate, job) applications, each made after the job opened."""
    candidate_ids = list(candidates)
    job_ids = list(jobs)
    seen, records = set(), []  # `seen` is only used for lookups, never looped
    while len(records) < N_OUTCOMES:
        applied_at = _random_time(rng, WINDOW_START, WINDOW_END)
        candidate_id = rng.choice(candidate_ids)
        candidate = candidates[candidate_id]

        open_jobs = [j for j in job_ids if jobs[j]["created_at"] <= applied_at]
        same_role = [j for j in open_jobs
                     if jobs[j]["role"] == candidate["role"]]
        # People mostly apply within their own field, but not always.
        pool = same_role if same_role and rng.random() < 0.7 else open_jobs
        job_id = rng.choice(pool)

        if (candidate_id, job_id) in seen:
            continue
        seen.add((candidate_id, job_id))
        chance = _shortlist_probability(candidate, jobs[job_id])
        records.append({
            "candidate_id": candidate_id,
            "job_id": job_id,
            "applied_at": _iso(applied_at),
            "shortlisted": int(rng.random() < chance),
        })
    records.sort(key=lambda r: (r["applied_at"], r["candidate_id"], r["job_id"]))
    return records


def write_jsonl(path, records):
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def generate(out_dir, seed=42):
    """Generate all three files into out_dir and return their record counts."""
    rng = random.Random(seed)
    candidates, candidate_profiles = generate_candidates(rng)
    jobs, job_profiles = generate_jobs(rng)
    outcomes = generate_outcomes(rng, candidate_profiles, job_profiles)

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    datasets = {"candidates.jsonl": candidates,
                "jobs.jsonl": jobs,
                "outcomes.jsonl": outcomes}
    for name, records in datasets.items():
        write_jsonl(out_dir / name, records)
    return {name: len(records) for name, records in datasets.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", default="data/synthetic")
    args = parser.parse_args()
    for name, count in generate(args.out, args.seed).items():
        print(f"wrote {count:>5} records to {Path(args.out) / name}")


if __name__ == "__main__":
    main()
