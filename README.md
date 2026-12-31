# resume-matcher-ai

Smart Resume-to-Job Matching Assistant. Week 1: repository bootstrap and a
seeded synthetic data generator. Runs on a laptop CPU with no API keys.

**Requirement:** Python 3.12 or newer.

## Setup (3 steps)

Run these from the repository root.

**1. Create and activate a virtual environment**

```bash
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
```

**2. Install pinned dependencies**

```bash
pip install -r requirements.txt
```

**3. Generate the data and run the tests**

```bash
python -m matcher.data_gen
pytest
```

## Output (`data/synthetic/`)

| File | Records | Fields |
|---|---|---|
| `candidates.jsonl` | 300 | `candidate_id`, `city`, `years_exp`, `raw_skills`, `resume_text` |
| `jobs.jsonl` | 60 | `job_id`, `title`, `required_skills`, `preferred_skills`, `created_at` |
| `outcomes.jsonl` | 1200 | `candidate_id`, `job_id`, `applied_at`, `shortlisted` |

The files are not committed; the command above recreates them.

## Design notes

- **Reproducible:** one `random.Random(seed)`, fixed dates, no set iteration,
  `\n` line endings. Same seed and Python version give byte-identical files.
- **Messy on purpose:** mixed casing, stray spaces, skill aliases, sparse
  fresh-grad profiles and a few empty skill lists.
- **Labels carry signal:** `shortlisted` is drawn from a probability based on
  skill overlap and experience. City is never used.
- **Time-safe:** every application is dated after its job was created, between
  January and June 2026.
