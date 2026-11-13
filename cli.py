import argparse

from src.expkit import config, build_requests, batch, coder_app, export, fake_batch


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["prepare", "fake", "submit", "status", "fetch", "code", "export"])
    p.add_argument("experiment")          # z. B. "exp1"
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
        coder_app.run(cfg)
    elif args.step == "export":
        export.run(cfg)

if __name__ == "__main__":
    main()