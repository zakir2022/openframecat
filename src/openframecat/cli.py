"""Command-line interface: ``openframecat <command> ...``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _csv(s: str) -> list[str]:
    return [x.strip() for x in s.split(",") if x.strip()]


def _filters(args) -> dict:
    out = {}
    for k in ("framework", "metal", "adsorbate", "status", "kind", "protocol"):
        v = getattr(args, k, None)
        if v is not None:
            out[k] = "" if v == "clean" and k == "adsorbate" else v
    return out


def _add_filters(p: argparse.ArgumentParser) -> None:
    for k in ("framework", "metal", "adsorbate", "status", "kind", "protocol"):
        p.add_argument(f"--{k}", help=f"only records with this {k}"
                       + (" ('clean' for the bare site)" if k == "adsorbate" else ""))


def _plan(args):
    from .sampling import load_frameworks, make_plan, trim

    jobs = make_plan(load_frameworks(args.frameworks), metals=_csv(args.metals),
                     reactions=_csv(args.reactions))
    report = None
    if args.budget:
        jobs, report = trim(jobs, args.budget, spins_per_state=args.spins_per_state or None,
                            max_priority=args.max_priority)
    return jobs, report


def cmd_plan(args) -> int:
    from .sampling import summarize, write_plan

    jobs, report = _plan(args)
    write_plan(jobs, args.out, report)
    print(json.dumps(report or summarize(jobs), indent=2))
    return 0


def cmd_bundle(args) -> int:
    from .bundle import write_bundle
    from .sampling import summarize

    jobs, report = _plan(args)
    write_bundle(jobs, args.out, args.protocol, report=report or {"summary": summarize(jobs)},
                 archive=args.archive)
    print(f"wrote {len(jobs)} jobs to {args.out}")
    return 0


def cmd_pilot(args) -> int:
    from .pilot import write_pilot

    print(json.dumps(write_pilot(args.out, archive=args.archive, engine=args.engine), indent=2))
    return 0


def cmd_ingest(args) -> int:
    from .db import Database

    db = Database(args.db)
    code = 0
    for b in args.bundles:
        rep = db.ingest_bundle(b, strict=not args.lenient)
        print(f"{b}: {rep.summary()}")
        for jid, errs in rep.rejected.items():
            print(f"  rejected {jid}: {'; '.join(errs)}")
            code = 1
    return code


def cmd_query(args) -> int:
    from .db import Database

    db = Database(args.db)
    recs = db.records(**_filters(args))
    if args.ground:
        recs = list(db.ground_states(**_filters(args)).values())
    if args.json:
        print(json.dumps([r.key_value_pairs() for r in recs], indent=1))
        return 0
    print(f"{'job_id':60s} {'status':11s} {'energy':>12s} {'mu(M)':>6s}")
    for r in recs:
        e = f"{r.energy:12.4f}" if r.energy is not None else " " * 12
        m = f"{r.magmom_metal:6.2f}" if r.magmom_metal is not None else " " * 6
        print(f"{r.job_id:60s} {r.status:11s} {e} {m}")
    print(f"{len(recs)} records")
    return 0


def cmd_stats(args) -> int:
    from .db import Database

    print(json.dumps(Database(args.db).stats(), indent=2))
    return 0


def cmd_analyze(args) -> int:
    from .analysis import site_table, write_table
    from .db import Database

    rows = site_table(Database(args.db), pH=args.ph, **_filters(args))
    if args.out:
        write_table(rows, args.out)
        print(f"wrote {len(rows)} sites to {args.out}")
    else:
        print(json.dumps(rows, indent=1))
    return 0


def cmd_benchmark(args) -> int:
    from .benchmark import run_benchmark
    from .db import Database

    res = run_benchmark(Database(args.db), args.model, descriptor=args.descriptor,
                        **_filters(args))
    if args.out:
        res.save(args.out)
    print(json.dumps({k: v for k, v in res.to_dict().items() if k != "pairs"}, indent=2))
    return 0


def cmd_next(args) -> int:
    from .active import propose_next
    from .bundle import write_bundle
    from .db import Database
    from .sampling import load_frameworks, make_plan, trim

    plan = make_plan(load_frameworks(args.frameworks), metals=_csv(args.metals),
                     reactions=_csv(args.reactions))
    if args.spins_per_state:
        plan, _ = trim(plan, len(plan), spins_per_state=args.spins_per_state)
    db = Database(args.db) if args.db and Path(args.db).exists() else None
    rnd = propose_next(plan, db, budget=args.jobs, strategy=args.strategy, goal=args.goal)
    report = {k: v for k, v in rnd.report.items() if k != "chosen_structures"}
    if args.out and rnd.jobs:
        write_bundle(rnd.jobs, args.out, args.protocol, report=rnd.report, archive=args.archive)
        report["bundle"] = args.out
    print(json.dumps(report, indent=2))
    return 0


def cmd_finetune(args) -> int:
    from .db import Database
    from .finetune import write_finetune

    hold = {}
    for item in args.hold_out or []:
        key, _, vals = item.partition("=")
        hold[key] = vals.split(",")
    root = write_finetune(Database(args.db), args.out, hold_out=hold or None,
                          seeds=[int(x) for x in _csv(args.seeds)], scheduler=args.scheduler,
                          device=args.device, foundation_model=args.foundation)
    print(f"wrote {root}: copy it to the server and run submit.sh")
    return 0


def cmd_web(args) -> int:
    from .db import Database
    from .web import build_site

    out = build_site(Database(args.db), args.out, structures=not args.no_structures)
    print(f"open {out / 'index.html'}")
    return 0


def cmd_release(args) -> int:
    from .db import Database
    from .release import export_release

    try:
        out = export_release(Database(args.db), args.out, args.version)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"release written to {out}")
    return 0


def cmd_demo(args) -> int:
    from .demo import make_demo_db

    db = make_demo_db(args.db)
    print(f"synthetic demo database with {len(db)} records: {args.db}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    from . import __version__

    p = argparse.ArgumentParser(prog="openframecat", description=__doc__)
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    def planargs(s):
        s.add_argument("frameworks", help="framework list (.json or .csv: name,path,source)")
        s.add_argument("--metals", default="Mn,Fe,Co,Ni,Cu,Zn")
        s.add_argument("--reactions", default="HER,CO2RR_CO,NO3RR_NH3")
        s.add_argument("--budget", type=int, help="maximum number of jobs")
        s.add_argument("--spins-per-state", type=int, default=2)
        s.add_argument("--max-priority", type=int)

    s = sub.add_parser("plan", help="enumerate (and trim) the jobs for a framework list")
    planargs(s)
    s.add_argument("--out", default="plan.csv")
    s.set_defaults(func=cmd_plan)

    s = sub.add_parser("bundle", help="write a job bundle for the DFT server")
    planargs(s)
    s.add_argument("--out", required=True)
    s.add_argument("--protocol", default="OFC-PBEU-D3-v1")
    s.add_argument("--archive", action="store_true", help="also write <out>.tar.gz")
    s.set_defaults(func=cmd_bundle)

    s = sub.add_parser("pilot", help="write the pilot bundles (cutoff, reference set, U test)")
    s.add_argument("out")
    s.add_argument("--archive", action="store_true")
    s.add_argument("--engine", default="vasp", choices=["vasp", "atk"],
                   help="atk: the trimmed QuantumATK pilot")
    s.set_defaults(func=cmd_pilot)

    s = sub.add_parser("ingest", help="read finished jobs from bundles into the database")
    s.add_argument("bundles", nargs="+")
    s.add_argument("--db", default="openframecat.db")
    s.add_argument("--lenient", action="store_true", help="store records that fail checks")
    s.set_defaults(func=cmd_ingest)

    s = sub.add_parser("query", help="list records")
    s.add_argument("--db", default="openframecat.db")
    _add_filters(s)
    s.add_argument("--ground", action="store_true", help="only the lowest-energy spin state")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_query)

    s = sub.add_parser("stats", help="database summary")
    s.add_argument("--db", default="openframecat.db")
    s.set_defaults(func=cmd_stats)

    s = sub.add_parser("analyze", help="per-site descriptors and limiting potentials")
    s.add_argument("--db", default="openframecat.db")
    s.add_argument("--out", help="CSV file (default: print JSON)")
    s.add_argument("--ph", type=float, default=0.0)
    _add_filters(s)
    s.set_defaults(func=cmd_analyze)

    s = sub.add_parser("benchmark", help="benchmark an ML potential against the DFT records")
    s.add_argument("--db", default="openframecat.db")
    s.add_argument("--model", default="mace-mp",
                   help="mace-mp, mace:<file>, uma, orb (install the matching package)")
    s.add_argument("--descriptor", default="H")
    s.add_argument("--out")
    _add_filters(s)
    s.set_defaults(func=cmd_benchmark)

    s = sub.add_parser("next", help="active learning: write the next round of jobs")
    s.add_argument("frameworks", help="framework list (.json or .csv: name,path,source)")
    s.add_argument("--metals", default="Mn,Fe,Co,Ni,Cu,Zn")
    s.add_argument("--reactions", default="HER,CO2RR_CO,NO3RR_NH3")
    s.add_argument("--spins-per-state", type=int, default=2)
    s.add_argument("--db", default="openframecat.db", help="records so far (may not exist yet)")
    s.add_argument("--jobs", type=int, default=200, help="jobs in this round")
    s.add_argument("--strategy", default="uncertainty", choices=["uncertainty", "ei", "ucb"])
    s.add_argument("--goal", default="min", choices=["min", "max"],
                   help="for ei/ucb: look for the strongest (min) or weakest (max) binders")
    s.add_argument("--out", help="write the round as a job bundle here")
    s.add_argument("--protocol", default="OFC-PBEU-D3-v1")
    s.add_argument("--archive", action="store_true")
    s.set_defaults(func=cmd_next)

    s = sub.add_parser("finetune", help="export the records and write a MACE fine-tuning bundle")
    s.add_argument("--db", default="openframecat.db")
    s.add_argument("--out", required=True)
    s.add_argument("--hold-out", action="append", metavar="FIELD=V1,V2",
                   help="keep these records for testing transfer, e.g. metal=Cu")
    s.add_argument("--seeds", default="0,1,2")
    s.add_argument("--device", default="cuda")
    s.add_argument("--foundation", default="medium", help="MACE-MP size or a model file")
    s.add_argument("--scheduler", default="slurm",
                   help="slurm, pbs, local or a reticore server TOML file")
    s.set_defaults(func=cmd_finetune)

    s = sub.add_parser("web", help="build the static web browser")
    s.add_argument("--db", default="openframecat.db")
    s.add_argument("--out", default="site")
    s.add_argument("--no-structures", action="store_true")
    s.set_defaults(func=cmd_web)

    s = sub.add_parser("release", help="package a data release")
    s.add_argument("--db", default="openframecat.db")
    s.add_argument("--out", required=True)
    s.add_argument("--version", required=True)
    s.set_defaults(func=cmd_release)

    s = sub.add_parser("demo", help="build the synthetic demo database (tutorials only)")
    s.add_argument("--db", default="demo.db")
    s.set_defaults(func=cmd_demo)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
