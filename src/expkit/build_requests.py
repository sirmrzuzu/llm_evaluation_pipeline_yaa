import json
import random
from collections import Counter
from src.expkit.config import paths
from src.expkit.db import connect, init_schema, insert_requests


def build_custom_id(condition, prompt_id, rep):
    return f"{condition}__{prompt_id}__{rep}"

def parse_custom_id(cid):
    return cid.split("__")

def build_requests(cfg):
    # builds a list[dict], each dict is one condition*prompt*repetition combination
    # each combination gets a unique custom_id "{condition}__{prompt_id}__{rep}"
    # returns list[dict]
    reps = cfg["repetitions"]
    rqsts = []
    for rep in range(1,reps + 1):
        for condition, cdict in cfg["conditions"].items():
            for prompt_id, prompt in cdict["prompts"].items():
                rqsts.append(
                    {"custom_id": build_custom_id(condition, prompt_id, rep),
                     "condition": condition,
                     "prompt_id": prompt_id,
                     "repetition": rep,
                     "prompt_text": prompt,
                     })
    return rqsts

def assign_blind_ids(rqsts, seed):
    # each request gets a random blind_id for rater blindness within the coder app
    # returns list[dict]
    rng = random.Random(seed)
    blind_ids = list(range(1,len(rqsts)+1))
    rng.shuffle(blind_ids)
    rqsts_sorted = sorted(rqsts, key=lambda rqst: rqst["custom_id"])
    mapping = {r["custom_id"]: blind_id for r,blind_id in list(zip(rqsts_sorted, blind_ids))}
    return [{**r, "blind_id":mapping[r["custom_id"]]} for r in rqsts]

def build_batch_line(rqst, cfg):
    # enhances a request with Batch Api required parameters from config into a batch_line
    # returns dict
    model = cfg["model"]
    max_tokens = cfg["params"]["max_tokens"]
    effort = cfg["params"]["effort"]
    cid = rqst["custom_id"]
    prompt_text = rqst["prompt_text"]

    batch_line = {
        "custom_id": cid,
        "method": "POST",
        "url": "/v1/responses",
        "body": {
            "model": model,
            "input": [{"role": "user", "content": prompt_text}],
            "reasoning": {"effort": effort},
            "max_output_tokens": max_tokens
        },
    }
    return batch_line

def write_jsonl(lines, path):
    with open(path, "w", encoding="utf-8") as f:
        for batch_line in lines:
            f.write(json.dumps(batch_line, ensure_ascii=False) + "\n")

def find_duplicate_ids(rqsts):
    cnt = Counter([r["custom_id"] for r in rqsts])
    return [id_ for id_, n in cnt.items() if n > 1]

def prepare(cfg):
    # build list[dict], each dict is a requests:
    rqsts = build_requests(cfg)
    dups = find_duplicate_ids(rqsts)
    if dups:
        raise ValueError(f"repeating custom_ids: {dups}")
    rqsts = assign_blind_ids(rqsts, cfg["seed"])

    # tailors a ready api Batch line from each request
    batch_lines = []
    for rqst in rqsts:
        batch_line = build_batch_line(rqst, cfg)
        batch_lines.append(batch_line)

    all_paths = paths(cfg)
    all_paths["dir"].mkdir(parents=True, exist_ok=True)

    # Als Batch API input_file speichern
    write_jsonl(batch_lines, all_paths["batch_input"])
    print(f"Wrote Batch API input_file in {all_paths['batch_input']}")

    # In DB speichern
    conn = connect(cfg, must_exist=False)
    init_schema(conn)
    rows = insert_requests(conn, rqsts)
    print(f"Inserted {len(rows)} requests into {all_paths['db']}")

