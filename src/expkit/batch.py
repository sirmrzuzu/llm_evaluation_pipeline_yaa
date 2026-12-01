import json

from openai import OpenAI
from dotenv import load_dotenv

from src.expkit.config import paths
from src.expkit.db import get_batch, insert_batch, update_batch, connect, insert_responses


def get_client():
    load_dotenv(override=True)
    return OpenAI()

def submit(cfg):
    conn = connect(cfg, must_exist=True)
    try:
        if get_batch(conn) is not None:
            raise Exception("Batch already submitted")

        client = get_client()

        with open(paths(cfg)["batch_input"],"rb") as f:
            batch_file = client.files.create(
                file=f,
                purpose="batch",
            )

        batch = client.batches.create(
            input_file_id=batch_file.id,
            endpoint="/v1/responses",
            completion_window="24h",
            metadata={"description": cfg["experiment"]},
        )
        # Print batch ID to the console as a precaution
        print(f"Batch_id: {batch.id}")

        # Save to JSON file
        with open(paths(cfg)["batch_info"], "w", encoding="utf-8") as f:
            json.dump(batch.model_dump(), f, indent=2, ensure_ascii=False)
        print("Batch info was saved to batch_info.json.")

        # Save to DB
        insert_batch(conn, batch.id, batch.status, cfg["params"], cfg["model"], batch.request_counts.total, batch.output_file_id, batch.error_file_id)
    finally:
        conn.close()


def _get_batch_id(conn):
    batch_db = get_batch(conn)
    if batch_db is None:
        raise Exception("Batch not found")
    return batch_db.get("batch_id")

def status(cfg):
    conn = connect(cfg, must_exist=True)
    try:
        client = get_client()
        batch_id = _get_batch_id(conn)
        batch = client.batches.retrieve(batch_id)
        print(f"Current status: {batch.status}")
        update_batch(conn, batch_id, batch.status, batch.output_file_id, batch.error_file_id)
    finally:
        conn.close()

def fetch(cfg):
    conn = connect(cfg, must_exist=True)
    try:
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
            print("No error file found")
    finally:
        conn.close()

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
            "model_returned": dig(fr,"response","body", "model"),
            "error_message": dig(fr, "error", "message") or dig(fr, "response", "body", "error", "message"),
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
    # extracts the response text from a full response
    output_list = dig(full_response, "response", "body", "output")
    if not output_list:
        return None
    message_contents = [output["content"] for output in output_list if output["type"] == "message"]
    texts = []
    for message in message_contents:
        for item in message:
            if item["type"] == "output_text":
                texts.append(item["text"])
    return "".join(texts) or None