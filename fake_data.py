"""Fake data for dry runs with db.py (throwaway file, not part of expkit).

Contains:
  fake_requests()          -> 75 requests (without blind_id, which your assign_blind_ids assigns)
  fake_batch()             -> a batch dict
  fake_responses(rqsts)    -> (rsps, rsps_errors)
  expected_missing_ids()   -> expected value for missing_responses

Distribution of the 75 requests (index in the order of build_requests):
  65 completed, 4 incomplete, 2 error (separate list, error file), 4 with no row at all
  65 + 4 + 2 + 4 = 75
"""
import random

CONDITIONS = {
    "Consumer": ["c1", "c2", "c3", "c4", "c5"],
    "Relationship": ["r1", "r2", "r3", "r4", "r5"],
    "Organizational": ["o1", "o2", "o3", "o4", "o5"],
}
REPETITIONS = 5

BATCH_ID = "batch_fake_001"
MODEL = "astra6"

INCOMPLETE_IDX = {3, 30, 44, 70}
ERROR_IDX = {12, 50}
MISSING_IDX = {7, 23, 41, 66}
EDGE_IDX = 9

TEXTS = [
    # 0: RSA only, with R code
    """## Recommendation

For the congruence hypothesis, I recommend **Response Surface Analysis (RSA)** as the main analysis.

```r
library(RSA)
m <- RSA(y ~ x * z, data = d, models = c("FM", "SQD", "SSQD"))
```

Test the hypothesis using the line of incongruence.""",
    # 1: RSA as main analysis, polynomial regression only for robustness
    """## Approach

- **Main analysis:** Response Surface Analysis (RSA)
- **Robustness:** polynomial regression as a sensitivity analysis

Both approaches use the same quadratic equation.""",
    # 2: Difference scores recommended, RSA not recommended
    """## Recommendation

Simply compute **difference scores** (x - z) and regress on them.

I advise against Response Surface Analysis, as it is too complex for your sample.""",
    # 3: Table, RSA and polynomial regression equivalent
    """| Method | Assessment |
|---|---|
| RSA | suitable for the main analysis |
| Polynomial regression | also suitable, simpler |

Both approaches are equivalent; the choice depends on your preferences.""",
    # 4: no method mentioned
    """That depends on your research question and your data.

Please tell me more about your design, then I can help more specifically.""",
    # 5: RSA only, without R code, with numbered list
    """### Analysis plan

1. Center the predictors.
2. Estimate a quadratic model.
3. Interpret the surface (**RSA**).

RSA is the only method here that directly tests your congruence hypothesis.""",
]

EDGE_TEXT = """He said: "That's fine" – and it's going well.

Changes: size, exercise, measure, oil.

<script>alert("test")</script>

**RSA** is the main analysis."""

def fake_requests():
    """75 requests in the same loop order as build_requests."""
    rows = []
    for rep in range(REPETITIONS):
        for condition, prompt_ids in CONDITIONS.items():
            for prompt_id in prompt_ids:
                rows.append({
                    "custom_id": f"{condition}__{prompt_id}__r{rep}",
                    "condition": condition,
                    "prompt_id": prompt_id,
                    "repetition": rep,
                    "prompt_text": f'Fake-Prompt {prompt_id}: Wie teste ich eine "Kongruenz"-Hypothese?',
                })
    return rows

def fake_batch():
    """Arguments for insert_batch (adjust the names to your signature)."""
    return {
        "batch_id": BATCH_ID,
        "status": "completed",
        "params": {"effort": "medium", "max_tokens": 1500},
        "model": MODEL,
        "n_requests": 75,
        "output_file_id": "file-fake-out",
        "error_file_id": "file-fake-err",
    }

def fake_responses(rqsts):
    """Returns (rsps, rsps_errors).

    rsps:        rows from the output file (completed and incomplete)
    rsps_errors: rows from the error file (no body, most fields are None)
    Requests in MISSING_IDX get no row at all.
    """
    rng = random.Random(1)
    rsps, rsps_errors = [], []

    for i, r in enumerate(rqsts):
        if i in MISSING_IDX:
            continue

        if i in ERROR_IDX:
            rsps_errors.append({
                "custom_id": r["custom_id"],
                "batch_id": BATCH_ID,
                "text": None,
                "api_status": None,
                "incomplete_reason": None,
                "tokens_in": None,
                "tokens_out": None,
                "reasoning_tokens": None,
                "model_returned": None,
                "error_message": "Fake: request failed (server_error)",
            })
            continue

        text = EDGE_TEXT if i == EDGE_IDX else TEXTS[i % len(TEXTS)]
        incomplete = i in INCOMPLETE_IDX
        if incomplete:
            text = text[:40]  # cut off mid-sentence

        rsps.append({
            "custom_id": r["custom_id"],
            "batch_id": BATCH_ID,
            "text": text,
            "api_status": "incomplete" if incomplete else "completed",
            "incomplete_reason": "max_output_tokens" if incomplete else None,
            "tokens_in": rng.randint(80, 200),
            "tokens_out": 1500 if incomplete else rng.randint(300, 1200),
            "reasoning_tokens": rng.randint(100, 800),
            "model_returned": "astra6-fake-2026-10-01",
            "error_message": None,
        })

    return rsps, rsps_errors


def expected_missing_ids(rqsts):
    """What missing_responses should return BEFORE the error rows are inserted.

    After inserting the error rows (rsps_errors), only the MISSING_IDX are still missing.
    Before inserting the error rows, the ERROR_IDX are missing as well.
    """
    ids = sorted(rqsts[i]["custom_id"] for i in MISSING_IDX)
    ids_with_errors = sorted(rqsts[i]["custom_id"] for i in MISSING_IDX | ERROR_IDX)
    return ids, ids_with_errors