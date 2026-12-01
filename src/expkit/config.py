import argparse
from pathlib import Path
import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

def load_cfg(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        raise FileNotFoundError(f"Config-File not found: {path}") from None
    except yaml.YAMLError as e:
        raise ValueError(f"Config-File {path} contains invalid YAML") from e

def paths(cfg):
    """
    returns a dict {path_key: path} for the given cfg
    """
    name_exp = cfg['experiment']
    dir_exp = PROJECT_ROOT / "data" / name_exp
    locations = {
        "dir": dir_exp,
        "batch_input": dir_exp / "batch_input.jsonl",
        "batch_info": dir_exp / "batch_info.json",
        "batch_output": dir_exp / "batch_output.jsonl",
        "batch_error_output": dir_exp / "batch_error_output.jsonl",
        "db": dir_exp / f"{name_exp}.sqlite",
        "export_wide": dir_exp / f"{name_exp}_wide.csv",
        "export_long": dir_exp / f"{name_exp}_long.csv",
        "coding_scheme": PROJECT_ROOT / "coding_schemes" / f"{cfg["coding_scheme"]}.yaml",
        "papers": PROJECT_ROOT / "papers",
        "pdf_files": dir_exp / "pdf_files.json",
    }
    return locations

def summary(cfg):
    return (f"""Config Summary
    Experiment: {cfg['experiment']}
    Model: {cfg['model']}
    Effort: {cfg["params"]["effort"]}
    Max Tokens: {cfg['params']['max_tokens']}
    Repetitions: {cfg["repetitions"]}""")

def validate(cfg, ex_in_args):
    if cfg["experiment"] != ex_in_args:
        raise ValueError(f"Warning: The experiment in YAML does not match the parsed argument. {cfg['experiment']} != {ex_in_args}")

def positive_int(value):
    try:
        ivalue = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{value}' is not a valid positive integer")
    if ivalue <= 0:
        raise argparse.ArgumentTypeError(f"{value} needs to be a positive integer")
    return ivalue