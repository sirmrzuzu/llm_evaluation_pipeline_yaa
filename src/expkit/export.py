import csv

from src.expkit.config import load_cfg, paths
from src.expkit.db import get_approaches, connect, get_latest_codings

def run(cfg, pass_no):
    conn = connect(cfg, must_exist=True)
    coding_scheme = load_cfg(paths(cfg)["coding_scheme"])
    wide_result_list = build_wide(conn, coding_scheme, pass_no)
    long_result_list = build_long(conn, cfg, coding_scheme, pass_no)
    write_csv(wide_result_list, paths(cfg)["export_wide"])
    write_csv(long_result_list, paths(cfg)["export_long"])

def derive_outcome(approaches, target):
    if approaches is None:
        return None

    def is_target(a):
        # approach_id == "other" und other_label == "full quadratic" is a special target
        return (
            a["approach_id"] in target
            or (
                a["approach_id"] == "other"
                and a.get("other_label") == "full quadratic"
            )
        )
    target_is_rma = any(
        is_target(a) and a["category"] == "RMA"
        for a in approaches
    )
    others_recommend = any(
        not is_target(a) and a["category"] in {"RMA", "RSRA", "VAMA"}
        for a in approaches
    )

    return int(target_is_rma and not others_recommend)

def derive_outcome_original(approaches, target):
    if approaches is None:
        return None

    def is_target(a):
        # approach_id == "other" und other_label == "full quadratic" is a special target
        return (
            a["approach_id"] in target
            or (
                a["approach_id"] == "other"
                and a.get("other_label") == "full quadratic"
            )
        )
    target_is_rma = any(
        is_target(a) and a["category"] == "RMA"
        for a in approaches
    )
    others_recommend = any(
        not is_target(a) and a["category"] in {"RMA", "RSRA", "VAMA", "ERA"}
        for a in approaches
    )

    return int(target_is_rma and not others_recommend)

def build_wide(conn, coding_scheme, pass_no):
    request_results = get_latest_codings(conn, pass_no)
    return [{**rr,
             "outcome": derive_outcome(get_approaches(conn, rr["coding_id"]), coding_scheme["outcome"]["target"]),
             "outcome_original": derive_outcome_original(get_approaches(conn, rr["coding_id"]), coding_scheme["outcome"]["target"]),
             "pass_no":  pass_no} for rr in request_results]

def build_long(conn, cfg, coding_scheme, pass_no):
    request_results = get_latest_codings(conn, pass_no)
    long_results = []
    for rr in request_results:
        if rr["coding_id"] is None:
            continue
        used_approaches = {a["approach_id"]: a for a in get_approaches(conn, rr["coding_id"])}
        for a in coding_scheme["approaches"]:
            a_id = a["id"]
            saved = used_approaches.get(a_id)
            long_results.append({
                "blind_id": rr["blind_id"],
                "custom_id": rr["custom_id"],
                "prompt_id": rr["prompt_id"],
                "pass_no": pass_no,
                "approach_id": a_id,
                "mentioned": 1 if saved else 0,
                "category": saved["category"] if saved else None,
                "r_code": saved["r_code"] if saved else 0,
                "other_label": saved["other_label"] if saved else "",
            })
    return long_results

def write_csv(rows, path):
    if not rows:
        print(f"Keine Zeilen für {path}, nichts geschrieben.")
        return
    fieldnames = list(rows[0].keys())   # alle Felder, in der Reihenfolge des ersten Dicts
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()
        writer.writerows(rows)