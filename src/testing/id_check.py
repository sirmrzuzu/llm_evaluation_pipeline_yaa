"""
Check for duplicate request ids.
"""
from pathlib import Path

from src.expkit import config
from src.expkit.batch import get_client, _get_batch_id, split_results, parse_result_line, dig
from src.expkit.config import paths
from src.expkit.db import connect

def print_unique_request_ids(cfg):
    conn = connect(cfg, must_exist=True)
    try:
        client = get_client()
        batch_id = _get_batch_id(conn)
        batch = client.batches.retrieve(batch_id)
        output_file_id = batch.output_file_id
        if batch.status != "completed":
            print("Status is not completed")
            return
        if output_file_id is not None:
            file_response = client.files.content(output_file_id)
            batch_output_path = paths(cfg)["batch_output"]
            with open(batch_output_path, "wb") as f:
                f.write(file_response.content)
                rl = split_results(file_response.text)
            request_ids = parse_result_ids(rl)
            print(*request_ids, sep="\n")
            print(f"Anzahl unique request_ids: {len(set(request_ids))}")
    finally:
        conn.close()

def parse_result_ids(full_rspns):
    request_ids = []
    for fr in full_rspns:
        request_ids.append(dig(fr,"response", "request_id"))
    return request_ids

if __name__ == "__main__":
    PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
    experiment = "exp1"
    cfg = config.load_cfg(f"{PROJECT_ROOT}/experiments/{experiment}.yaml")
    print_unique_request_ids(cfg)