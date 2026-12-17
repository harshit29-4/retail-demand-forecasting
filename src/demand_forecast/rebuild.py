"""Phase 14: rebuild the whole project with one command, then compare every result with the published one.

python -m demand_forecast.rebuild            run every step. Finished steps are skipped, so a cut-off run can be started again
python -m demand_forecast.rebuild compare    only compare the results with the last commit

Use a fresh copy of the repository, because results are compared with the last commit. It takes 6 to 7 hours, mostly for refits.

The final test is not scored again. Its forecasts are remade, and the KPI step checks them against the saved scores.
Versions of the model that were tried and dropped are not trained again, so their tables stay as published.
"""
import io
import os
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd

from .config import METRICS, ROOT, load_config

FOLDER = ROOT / "outputs" / "rebuild"
DONE, LOG = FOLDER / "done.txt", FOLDER / "log.txt"
TRAIN = ["stock_forecasts", "train"]
STEPS = {                                                            # commands in one step run at the same time
    "Simple forecasts, one store": [["run_pipeline.py"]],
    "Simple forecasts, all stores": [["run_pipeline.py", "--all-stores"]],
    "Sales patterns": [["patterns"]],
    "Promotions and empty shelves": [["fresh"]],
    "Train the model at 10 points in time": [[*TRAIN, "229", "245", "253", "261", "269"], [*TRAIN, "241", "249", "257", "265", "273"]],
    "Forecast the validation weeks": [["rebuild", "validation"]],
    "Train the other methods": [["models"]],
    "Likely range and frozen settings": [["rebuild", "calibrate"]],
    "Error by level": [["rebuild", "levels"]],
    "Error by segment": [["segments"]],
    "Matching totals": [["matching"]],
    "Forecast the final test weeks": [["final_test", "forecast"]],
    "Join the final test with its sales": [["rebuild", "final"]],
    "Review of the final test": [["final_followup"]],
    "Report of the final test": [["final_report"]],
    "Weekly forecasts for ordering": [["stock_forecasts", "weekly"]],
    "Stock simulation": [["stock", "run"]],
    "Stock report": [["stock_report"]],
    "KPIs": [["kpis"]],
    "Dashboard page": [["dashboard"]],
    "Summary and final report": [["summary"]],
    "App data": [["app_data"]],
    "Notebooks": [["nbconvert"]],
    "Tests": [["pytest", "-q"]],
}


def validation() -> None:
    """The scored validation forecasts of the final version, from the models saved by the training step."""
    import lightgbm as lgb

    from . import calibrate, final, train
    seeds = [train.settings()[n] for n in calibrate.SEEDS]
    train.fit = lambda store, s, origin, horizon, lines=None: lgb.Booster(model_file=str(final.model_file(origin, s.seed, horizon)))
    train.save_validation(train.run("full", seeds, None, load_config()["splits"]["validation_origins"]))


def join_final() -> None:
    from . import final_test as ft
    origins = load_config()["splits"]["test_origins"]
    last = max(origins) + 4
    forecasts = pd.concat([pd.read_parquet(ft.window_file(o)) for o in origins], ignore_index=True)
    ft.complete(forecasts, ft.weeks_up_to(last), last).to_parquet(ft.FORECASTS / "final_test_scored.parquet", index=False)


def without_report(module) -> None:
    """Tables only. The text also covers dropped versions, which are not trained again."""
    module.write_report = lambda: None
    module.main()


def command(args: list[str]) -> list[str]:
    start = [sys.executable, "-W", "ignore"]
    if args[0].endswith(".py"):
        return start + args
    if args[0] == "nbconvert":
        return start + ["-m", "nbconvert", "--to", "notebook", "--execute", "--inplace", *map(str, sorted((ROOT / "notebooks").glob("*.ipynb")))]
    return start + ["-m", args[0] if args[0] == "pytest" else f"demand_forecast.{args[0]}", *args[1:]]


def say(text: str) -> None:
    line = f"{time.strftime('%d %b %H:%M:%S')}  {text}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def run() -> None:
    FOLDER.mkdir(parents=True, exist_ok=True)
    done = DONE.read_text(encoding="utf-8").splitlines() if DONE.exists() else []
    env = os.environ | {"PYTHONPATH": str(ROOT / "src"), "PYTHONIOENCODING": "utf-8"}
    for i, (name, commands) in enumerate(STEPS.items(), 1):
        if name in done:
            continue
        say(f"Step {i} of {len(STEPS)}: {name}")
        start, running = time.time(), []
        for j, args in enumerate(commands, 1):
            out = (FOLDER / f"step_{i:02d}_{j}.txt").open("a", encoding="utf-8")
            running.append(subprocess.Popen(command(args), cwd=ROOT, env=env, stdout=out, stderr=subprocess.STDOUT))
        codes = [p.wait() for p in running]
        if any(codes):
            say(f"FAILED: {name}. See outputs/rebuild/step_{i:02d}_*.txt")
            raise SystemExit(1)
        with DONE.open("a", encoding="utf-8") as f:
            f.write(name + "\n")
        say(f"Done in {(time.time() - start) / 60:.1f} minutes")
    compare()


def published(path: Path) -> str | None:
    r = subprocess.run(["git", "show", f"HEAD:{path.relative_to(ROOT).as_posix()}"], cwd=ROOT, capture_output=True)
    return r.stdout.decode("utf-8") if r.returncode == 0 else None


def difference(old: pd.DataFrame, new: pd.DataFrame) -> str:
    """Empty if the tables agree. Numbers may differ by 1 part in a million. Running times are ignored."""
    drop = [c for c in old if "seconds" in c]
    old, new = old.drop(columns=drop), new.drop(columns=drop, errors="ignore")
    try:
        pd.testing.assert_frame_equal(old, new, check_dtype=False, rtol=1e-6, atol=1e-9)
    except AssertionError as e:
        return " ".join(str(e).split())[:300]
    return ""


def compare() -> None:
    start = (FOLDER / "step_01_1.txt").stat().st_ctime                # older files were not remade
    same, kept, different = [], [], []
    for path in [*sorted(METRICS.glob("*.csv")), *sorted((ROOT / "app" / "data").glob("*.csv"))]:
        name, old = path.relative_to(ROOT).as_posix(), published(path)
        if old is None:
            continue                                                  # not in the repository, because it holds single products
        if path.stat().st_mtime < start:
            kept.append(name)
        elif problem := difference(pd.read_csv(io.StringIO(old)), pd.read_csv(path)):
            different.append(f"{name}: {problem}")
        else:
            same.append(name)
    texts = [ROOT / "config" / "frozen_model.json", METRICS / "final_test_fingerprints.json", *sorted((ROOT / "reports").glob("*.md"))]
    for path in texts:
        name, old = path.relative_to(ROOT).as_posix(), published(path)
        if path.stat().st_mtime < start:
            kept.append(name)
        elif old.split() == path.read_text(encoding="utf-8").split():
            same.append(name)
        else:
            different.append(name)
    say(f"Compared with the last commit: {len(same)} files are the same, {len(different)} differ, {len(kept)} were not remade")
    for title, names in (("DIFFERENT", different), ("Not remade", kept)):
        for n in names:
            say(f"  {title}: {n}")


def main() -> None:
    from . import calibrate, levels
    jobs = {"validation": validation, "final": join_final, "calibrate": lambda: without_report(calibrate), "levels": lambda: without_report(levels), "compare": compare}
    if not sys.argv[1:]:
        run()
    elif sys.argv[1] in jobs and len(sys.argv) == 2:
        jobs[sys.argv[1]]()
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
