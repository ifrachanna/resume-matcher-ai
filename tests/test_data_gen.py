import json
import os
import subprocess
import sys
from collections import Counter

import pytest

from matcher import data_gen

FILES = ["candidates.jsonl", "jobs.jsonl", "outcomes.jsonl"]


def load(path):
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle]


def run_cli(out_dir, hash_seed):
    """Run the generator in a fresh process, like a teammate would."""
    env = {**os.environ, "PYTHONHASHSEED": hash_seed}
    subprocess.run(
        [sys.executable, "-m", "matcher.data_gen", "--seed", "42",
         "--out", str(out_dir)],
        check=True, env=env, capture_output=True)


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    out = tmp_path_factory.mktemp("data")
    data_gen.generate(out, seed=42)
    return {name.split(".")[0]: load(out / name) for name in FILES}


def test_two_runs_are_byte_identical(tmp_path):
    # Different hash seeds would expose any dependence on set ordering.
    run_cli(tmp_path / "a", hash_seed="1")
    run_cli(tmp_path / "b", hash_seed="2")
    for name in FILES:
        assert (tmp_path / "a" / name).read_bytes() == \
               (tmp_path / "b" / name).read_bytes(), name


def test_different_seed_gives_different_data(tmp_path):
    data_gen.generate(tmp_path / "a", seed=42)
    data_gen.generate(tmp_path / "b", seed=7)
    for name in FILES:
        assert (tmp_path / "a" / name).read_bytes() != \
               (tmp_path / "b" / name).read_bytes(), name


def test_counts_and_fields(data):
    expected = {
        "candidates": (300, {"candidate_id", "city", "years_exp",
                             "raw_skills", "resume_text"}),
        "jobs": (60, {"job_id", "title", "required_skills",
                      "preferred_skills", "created_at"}),
        "outcomes": (1200, {"candidate_id", "job_id", "applied_at",
                            "shortlisted"}),
    }
    for name, (count, fields) in expected.items():
        assert len(data[name]) == count
        assert all(set(row) == fields for row in data[name])


def test_ids_are_unique_and_references_valid(data):
    candidates = {c["candidate_id"] for c in data["candidates"]}
    jobs = {j["job_id"] for j in data["jobs"]}
    pairs = {(o["candidate_id"], o["job_id"]) for o in data["outcomes"]}
    assert len(candidates) == 300
    assert len(jobs) == 60
    assert len(pairs) == 1200
    assert all(c in candidates and j in jobs for c, j in pairs)


def test_timestamps_cover_six_months_without_time_travel(data):
    opened = {j["job_id"]: j["created_at"] for j in data["jobs"]}
    for row in data["outcomes"]:
        assert row["applied_at"] >= opened[row["job_id"]]
    months = {row["applied_at"][:7] for row in data["outcomes"]}
    assert months == {f"2026-{m:02d}" for m in range(1, 7)}


def test_data_is_messy(data):
    skills = [s for c in data["candidates"] for s in c["raw_skills"]]
    assert any(s != s.strip() for s in skills)          # stray spaces
    assert {"Python", "python"} <= {s.strip() for s in skills}  # casing
    assert {"Node.js", "NodeJS"} <= {s.strip() for s in skills}  # aliases
    sparse = [c for c in data["candidates"]
              if c["years_exp"] == 0 and len(c["raw_skills"]) <= 2]
    assert len(sparse) >= 30


def test_labels_follow_skill_overlap(data):
    lookup = {alias.lower(): canonical
              for canonical, aliases in data_gen.SKILL_ALIASES.items()
              for alias in aliases}
    canon = lambda items: {lookup[s.strip().lower()] for s in items}
    have = {c["candidate_id"]: canon(c["raw_skills"])
            for c in data["candidates"]}
    need = {j["job_id"]: canon(j["required_skills"]) for j in data["jobs"]}

    seen, hits = Counter(), Counter()
    for row in data["outcomes"]:
        overlap = len(have[row["candidate_id"]] & need[row["job_id"]])
        strong = overlap / len(need[row["job_id"]]) >= 0.5
        seen[strong] += 1
        hits[strong] += row["shortlisted"]
    assert {r["shortlisted"] for r in data["outcomes"]} == {0, 1}
    assert hits[True] / seen[True] > 2 * hits[False] / seen[False]
