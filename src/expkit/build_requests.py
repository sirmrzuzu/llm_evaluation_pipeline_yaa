import json
import random
from collections import Counter
import hashlib

from src.expkit.batch import get_client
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
    attach = cfg.get("attachments", {})
    papers_dir = paths(cfg)["papers"]
    rqsts = []
    for rep in range(1,reps + 1):
        for condition, cdict in cfg["conditions"].items():
            for prompt_id, prompt in cdict["prompts"].items():
                pdf_name = attach.get(condition, {}).get(prompt_id[0])
                rqsts.append(
                    {"custom_id": build_custom_id(condition, prompt_id, rep),
                     "condition": condition,
                     "prompt_id": prompt_id,
                     "repetition": rep,
                     "prompt_text": prompt,
                     "pdf_path": papers_dir / pdf_name if pdf_name is not None else None,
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

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def upload_pdfs(rqsts, cfg, client):
    # uploads each used PDF once (purpose="user_data") and caches {path: file_id, sha256}
    # returns dict {Path: file_id}
    cache_path = paths(cfg)["pdf_files"]
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    file_ids = {}
    for pdf in sorted({r["pdf_path"] for r in rqsts if r["pdf_path"] is not None}):
        digest = sha256_file(pdf)
        entry = cache.get(str(pdf))
        if entry and entry["sha256"] == digest:      # unverändert -> nicht erneut hochladen
            file_ids[pdf] = entry["file_id"]
            continue
        with open(pdf, "rb") as f:
            uploaded = client.files.create(file=f, purpose="user_data")
        cache[str(pdf)] = {"file_id": uploaded.id, "sha256": digest}
        file_ids[pdf] = uploaded.id
        print(f"Uploaded {pdf.name} -> {uploaded.id}")
    cache_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")
    return file_ids

def build_batch_line(rqst, cfg, file_ids):
    # enhances a request with Batch Api required parameters from config into a batch_line
    # returns dict
    model = cfg["model"]
    max_tokens = cfg["params"]["max_tokens"]
    effort = cfg["params"]["effort"]
    cid = rqst["custom_id"]
    prompt_text = rqst["prompt_text"]
    pdf = rqst.get("pdf_path")

    if pdf is None:
        content = prompt_text                      # NI, R, TO: unverändert
    else:
        content = [                                # RM: PDF + Prompt
            {"type": "input_file", "file_id": file_ids[pdf]},
            {"type": "input_text", "text": prompt_text},
        ]

    return {
        "custom_id": cid,
        "method": "POST",
        "url": "/v1/responses",
        "body": {
            "model": model,
            "input": [{"role": "user", "content": content}],
            "reasoning": {"effort": effort},
            "max_output_tokens": max_tokens,
        },
    }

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

    for r in rqsts:
        if r["condition"] == "DS_RM":
            print(r["prompt_id"], "->", r["pdf_path"].name)
    print(sum(r["pdf_path"] is not None for r in rqsts), "Requests mit PDF")

    all_paths = paths(cfg)
    all_paths["dir"].mkdir(parents=True, exist_ok=True)

    file_ids = {}
    if any(r["pdf_path"] is not None for r in rqsts):
        file_ids = upload_pdfs(rqsts, cfg, get_client())

    # tailors a ready api Batch line from each request
    batch_lines = [build_batch_line(rqst, cfg, file_ids) for rqst in rqsts]

    # Als Batch API input_file speichern
    write_jsonl(batch_lines, all_paths["batch_input"])
    print(f"Wrote Batch API input_file in {all_paths['batch_input']}")

    # In DB speichern
    conn = connect(cfg, must_exist=False)
    init_schema(conn)
    rows = insert_requests(conn, rqsts)
    print(f"Inserted {rows} requests into {all_paths['db']}")

