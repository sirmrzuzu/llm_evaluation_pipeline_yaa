"""
Command-line-interface and entry point for the experiment pipeline.

Usage:
    python cli.py <step> <experiment> <pass_no>

Arguments:
    step        Pipeline step to run. One of:
                  prepare - build the requests for the experiment
                  fake    - run the pipeline with fake data (dry run)
                  submit  - submit the batch
                  status  - check the batch status
                  fetch   - fetch the batch results
                  code    - launch the coder app for the given pass
                  export  - export the coded data for the given pass
    experiment  Name of the experiment (e.g. "exp1"); the config is loaded
                from experiments/<experiment>.yaml and validated before
                any step runs.
    pass_no     Pass number (positive integer), used by the "code" and
                "export" steps.
"""
import argparse
from src.expkit import config, build_requests, batch, coder_app, export, fake_batch

def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["prepare", "fake", "submit", "status", "fetch", "code", "export"])
    p.add_argument("experiment")
    p.add_argument("pass_no", type=config.positive_int, help="Pass-Number (positive Integer)")          # z. B. "exp1"
    args = p.parse_args()

    cfg = config.load_cfg(f"experiments/{args.experiment}.yaml")
    config.validate(cfg,args.experiment)
    if args.step == "prepare":
        build_requests.prepare(cfg)
        print(config.summary(cfg))
    elif args.step == "fake":
        fake_batch.run(cfg)
    elif args.step == "submit":
        batch.submit(cfg)
    elif args.step == "status":
        batch.status(cfg)
    elif args.step == "fetch":
        batch.fetch(cfg)
    elif args.step == "code":
        coder_app.run(cfg, args.pass_no)
    elif args.step == "export":
        export.run(cfg, args.pass_no)

if __name__ == "__main__":
    main()