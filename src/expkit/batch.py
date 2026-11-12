import json
from pathlib import Path

from openai import OpenAI
from dotenv import load_dotenv

from src.expkit.build_requests import write_jsonl
from src.expkit.config import paths
from src.expkit.db import get_batch, insert_batch, update_batch, connect, insert_responses


def get_client():
    load_dotenv(override=True)
    return OpenAI()

def submit(cfg):
    conn = connect(cfg, must_exist=True)
    if get_batch(conn) is not None:
        raise Exception("Batch already submitted")

    client = get_client()

    batch_file = client.files.create(
        file=open(paths(cfg)["batch_input"], "rb"),
        purpose="batch",
    )

    batch = client.batches.create(
        input_file_id=batch_file.id,
        endpoint="/v1/responses",
        completion_window="24h",
        metadata={"description": cfg["experiment"]},
    )
    # Batch ID zur Sicherheit in der Konsole ausgeben
    print(f"Batch_id: {batch.id}")

    # In JSON-Datei speichern
    with open(paths(cfg)["batch_info"], "w", encoding="utf-8") as f:
        json.dump(batch.model_dump(), f, indent=2, ensure_ascii=False)
    print("Batch-Infos wurden in batch_info.json gespeichert.")

    # In DB speichern
    insert_batch(conn, batch.id, batch.status, cfg["params"], cfg["model"], batch.request_counts.total, batch.output_file_id, batch.error_file_id)

def _get_batch_id(conn):
    batch_db = get_batch(conn)
    if batch_db is None:
        raise Exception("Batch not found")
    return batch_db.get("batch_id")

def status(cfg):
    conn = connect(cfg, must_exist=True)
    client = get_client()
    batch_id = _get_batch_id(conn)
    batch = client.batches.retrieve(batch_id)
    print(f"Aktueller Status: {batch.status}")
    update_batch(conn, batch_id, batch.status, batch.output_file_id, batch.error_file_id)

def fetch(cfg):
    conn = connect(cfg, must_exist=True)
    client = get_client()
    batch_id = _get_batch_id(conn)
    batch = client.batches.retrieve(batch_id)
    output_file_id = batch.output_file_id
    error_file_id = batch.error_file_id
    if batch.status != "completed":
        print("Status is not completed")
        return
    if output_file_id is not None:
        file_response = client.files.content(output_file_id)
        print(file_response.text) # Debug
        batch_output_path = paths(cfg)["batch_output"]
        if file_response and not batch_output_path.exists():
            with open(batch_output_path, "wb") as f:
                f.write(file_response.content)
        rspns = parse_result_line(split_results(file_response.text))
        print(rspns)
        rspns = [{**r, "batch_id": batch_id} for r in rspns]
        insert_responses(conn, rspns)
    else:
        print("No output file found")
    if error_file_id is not None:
        error_file_response = client.files.content(error_file_id)
        print(error_file_response.text) # debug
        batch_error_output_path = paths(cfg)["batch_error_output"]
        if error_file_response and not batch_error_output_path.exists():
            with open(batch_error_output_path, "wb") as f:
                f.write(error_file_response.content)
        rspns = parse_result_line(split_results(error_file_response.text))
        print(rspns)
        rspns = [{**r, "batch_id": batch_id} for r in rspns]
        insert_responses(conn, rspns)
    else:
        print("No Error file found")

def split_results(response_text):
    split_response_text = response_text.splitlines()
    return [json.loads(line) for line in split_response_text]

def parse_result_line(full_rspns):
    rspns = []
    for fr in full_rspns:
        r = {
            "custom_id": fr["custom_id"],
            "text": get_text(fr),
            "api_status": dig(fr,"response", "body", "status"),
            "incomplete_reason": dig(fr,"response", "body", "incomplete_details", "reason"),
            "tokens_in": dig(fr, "response", "body", "usage", "input_tokens"),
            "tokens_out": dig(fr, "response", "body", "usage", "output_tokens"),
            "reasoning_tokens": dig(fr, "response", "body", "usage", "output_tokens_details", "reasoning_tokens"),
            "num_websearch": dig(fr, "response", "body", "tool_usage", "web_search", "num_requests"),
            "model_returned": dig(fr"response","body", "model"),
            "error_message": dig(fr, "response", "body", "error", "message"),
        }
        rspns.append(r)
    return rspns

def dig(data, *keys, default=None):
    current = data
    for key in keys:
        if isinstance(current, dict) and key in current:
            current = current[key]
        else:
            return default
    return current

def get_text(full_response):
    output_list = full_response["response"]["body"]["output"]
    message_contents = [output["content"] for output in output_list if output["type"] == "message"]
    texts = []
    for message in message_contents:
        for item in message:
            if item["type"] == "output_text":
                texts.append(item["text"])
    return "".join(texts)
