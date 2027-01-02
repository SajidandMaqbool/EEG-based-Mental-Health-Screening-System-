"""Trains and evaluates XGBoost and SVM on the Mumtaz MDD / healthy controls EEG files.

    python -m training.train_models "D:\\path\\to\\the\\EDF\\folder"

All recordings of one person stay in the same fold, so the scores describe unseen people.
"""
import argparse
import hashlib
import json
import platform
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.dummy import DummyClassifier
from sklearn.metrics import balanced_accuracy_score, confusion_matrix, roc_auc_score
from sklearn.model_selection import GridSearchCV, StratifiedGroupKFold, StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from xgboost import XGBClassifier

from training.features import FEATURES, extract_features

SEED = 42
FILE_NAME = re.compile(r"(?<![A-Z])(MDD|H)[ _]*S(\d+)[ _]+(EC|EO)\b", re.IGNORECASE)
METRICS = ["accuracy", "balanced_accuracy", "sensitivity", "specificity", "auc"]


def find_recordings(folder: Path) -> tuple[pd.DataFrame, list[str]]:
    """Lists eyes-closed and eyes-open files and removes repeated recordings."""
    notes, rows, seen = [], [], {}
    for path in sorted(p for p in folder.rglob("*") if p.suffix.lower() == ".edf"):
        match = FILE_NAME.search(path.stem)
        if not match:
            continue  # TASK files and other data
        group, number, condition = match[1].upper(), int(match[2]), match[3].upper()
        subject = f"{group}_S{number}"  # S1 exists in both groups
        content = path.read_bytes()
        digest = hashlib.sha256(content[256:]).hexdigest()  # Skips name and date in the header
        if digest in seen:
            notes.append(f"{path.name}: same signal as {seen[digest]}, not used")
            continue
        seen[digest] = path.name
        rows.append(dict(path=str(path), file=path.name, subject=subject, condition=condition, label=int(group == "MDD")))
    return pd.DataFrame(rows, columns=["path", "file", "subject", "condition", "label"]), notes


def build_table(recordings: pd.DataFrame, notes: list[str]) -> pd.DataFrame:
    rows = []
    for i, row in enumerate(recordings.to_dict("records"), 1):
        print(f"\r[{i}/{len(recordings)}] {row['file']:<30}", end="", flush=True)
        try:
            rows.append({**row, **extract_features(row["path"])})
        except ValueError as exc:
            notes.append(f"{row['file']}: {exc}, not used")
    print()
    return pd.DataFrame(rows)


def models() -> dict:
    return {
        "XGBoost": (
            XGBClassifier(n_estimators=150, learning_rate=0.05, subsample=0.8, colsample_bytree=0.5, random_state=SEED, n_jobs=1),
            {"max_depth": [2, 3], "min_child_weight": [1, 4]},
        ),
        "SVM": (
            make_pipeline(StandardScaler(), SVC(class_weight="balanced")),
            {"svc__C": [0.1, 1, 10], "svc__gamma": ["scale", 0.005]},
        ),
    }


def fit(name: str, x, y, groups):
    """Chooses settings inside the training people only, then adds probabilities."""
    model, grid = models()[name]
    splits = list(StratifiedGroupKFold(3, shuffle=True, random_state=SEED).split(x, y, groups))
    search = GridSearchCV(model, grid, scoring="balanced_accuracy", cv=splits, n_jobs=-1).fit(x, y)
    if name == "XGBoost":
        return search.best_estimator_, search.best_params_
    from sklearn.calibration import CalibratedClassifierCV

    return CalibratedClassifierCV(search.best_estimator_, cv=splits, ensemble=False).fit(x, y), search.best_params_


def per_subject(table: pd.DataFrame, probability: np.ndarray) -> pd.DataFrame:
    frame = table[["subject", "label"]].assign(p=probability)
    return frame.groupby("subject").agg(label=("label", "first"), p=("p", "mean"))


def score(label: np.ndarray, p: np.ndarray) -> list[float]:
    guess = (p >= 0.5).astype(int)
    tn, fp, fn, tp = confusion_matrix(label, guess, labels=[0, 1]).ravel()
    return [
        (tp + tn) / len(label), balanced_accuracy_score(label, guess), tp / (tp + fn), tn / (tn + fp),
        roc_auc_score(label, p),
    ]


def evaluate(name: str, table: pd.DataFrame, folds: int, repeats: int, by_subject=True) -> dict:
    x, y, groups = table[FEATURES].to_numpy(), table["label"].to_numpy(), table["subject"].to_numpy()
    runs = []
    for repeat in range(repeats):
        splitter = (StratifiedGroupKFold if by_subject else StratifiedKFold)(folds, shuffle=True, random_state=SEED + repeat)
        p = np.zeros(len(y))
        for train, test in splitter.split(x, y, groups):
            assert not by_subject or not set(groups[train]) & set(groups[test])
            model = DummyClassifier(strategy="prior").fit(x[train], y[train]) if name == "Baseline" else fit(name, x[train], y[train], groups[train])[0]
            p[test] = model.predict_proba(x[test])[:, 1]
        runs.append(per_subject(table, p))
        print(f"\r{name}: repeat {repeat + 1}/{repeats}", end="", flush=True)
    print()
    label = runs[0]["label"].to_numpy()
    p = np.array([run["p"].to_numpy() for run in runs])
    mean = np.mean([score(label, row) for row in p], axis=0)
    # 95% interval: people are drawn again at random, separately for each group
    rng, sick, well = np.random.default_rng(SEED), np.flatnonzero(label == 1), np.flatnonzero(label == 0)
    draws = []
    for _ in range(1000):
        pick = np.concatenate([rng.choice(sick, sick.size), rng.choice(well, well.size)])
        draws.append(np.mean([score(label[pick], row[pick]) for row in p], axis=0))
    low, high = np.percentile(draws, [2.5, 97.5], axis=0)
    matrix = np.mean([confusion_matrix(label, row >= 0.5, labels=[0, 1]) for row in p], axis=0)
    return dict(
        metrics={m: dict(value=float(v), low=float(a), high=float(b)) for m, v, a, b in zip(METRICS, mean, low, high)},
        confusion=matrix.tolist(), subjects=runs[0].index.tolist(), label=label.tolist(), p=p.mean(axis=0).tolist(),
    )


def write_report(out: Path, table: pd.DataFrame, results: dict, file_split: dict, notes: list[str], run: dict) -> None:
    people = table.drop_duplicates("subject")
    lines = [
        "# Model evaluation: XGBoost and SVM", "",
        f"Created {run['created']} from commit `{run['commit']}`.", "",
        "## Data", "",
        "MDD Patients and Healthy Controls EEG Data (Mumtaz, 2016), https://doi.org/10.6084/m9.figshare.4244171", "",
        "| Group | People | Recordings |", "| --- | --- | --- |",
        *[f"| {name} | {(people.label == v).sum()} | {(table.label == v).sum()} |" for name, v in (("MDD", 1), ("Healthy", 0))], "",
        "## Results on unseen people", "",
        f"{run['folds']}-fold cross-validation, repeated {run['repeats']} times. All recordings of a person are in one fold. "
        "Settings were chosen inside the training folds. Each value is given with its 95% interval.", "",
        "| Model | Accuracy | Balanced accuracy | Sensitivity (MDD) | Specificity (healthy) | AUC |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for name, result in results.items():
        cells = [f"{100 * v['value']:.1f}% ({100 * v['low']:.0f}-{100 * v['high']:.0f})" if m != "auc" else f"{v['value']:.2f} ({v['low']:.2f}-{v['high']:.2f})" for m, v in result["metrics"].items()]
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    wrong = file_split["metrics"]["balanced_accuracy"]["value"]
    right = results["XGBoost"]["metrics"]["balanced_accuracy"]["value"]
    lines += [
        "", "Baseline ignores the EEG and always gives the same answer.", "",
        "## Why the split matters", "",
        f"With a split by file, XGBoost reaches {100 * wrong:.1f}% balanced accuracy instead of {100 * right:.1f}%. "
        "In that split, recordings of one person can be in both training and test data. **Do not report the file-split number as model accuracy.**", "",
        "## Limits", "",
        "- The data comes from one hospital and a small group of people.",
        "- The model has not been tested on recordings from another hospital or device.",
        "- It is a research prototype and not a diagnostic tool.", "",
        "## Files that were not used", "", *([f"- {n}" for n in notes] or ["None"]), "",
    ]
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")

    fig, axes = plt.subplots(1, 2, figsize=(8, 3.8))
    for ax, name in zip(axes, ("XGBoost", "SVM")):
        matrix = np.array(results[name]["confusion"])
        ax.imshow(matrix, cmap="Blues", vmin=0)
        for (i, j), v in np.ndenumerate(matrix):
            ax.text(j, i, f"{v:.1f}", ha="center", va="center", color="white" if v > matrix.max() / 2 else "black")
        ax.set(title=name, xlabel="Model result", ylabel="True group", xticks=[0, 1], yticks=[0, 1], xticklabels=["Healthy", "MDD"], yticklabels=["Healthy", "MDD"])
    fig.suptitle("People per cell, average of all repeats")
    fig.tight_layout()
    fig.savefig(out / "confusion_matrix.png", dpi=150)
    plt.close(fig)


def main(argv=None) -> Path:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path, help="Folder with the EDF files")
    parser.add_argument("--out", type=Path, default=Path("training/output"))
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args(argv)
    if not args.folder.is_dir():
        sys.exit(f"Folder not found: {args.folder}")

    recordings, notes = find_recordings(args.folder)
    if recordings.empty:
        sys.exit("No files such as 'H S1 EC.edf' or 'MDD S1 EC.edf' were found in this folder.")
    table = build_table(recordings, notes)
    people = table.drop_duplicates("subject")["label"].value_counts() if len(table) else {}
    print(f"People: {people.get(1, 0)} MDD, {people.get(0, 0)} healthy. Recordings: {len(table)}. Not used: {len(notes)}.")
    if min(people.get(1, 0), people.get(0, 0)) < 2 * args.folds:
        sys.exit(f"At least {2 * args.folds} people are needed in each group.")

    results = {name: evaluate(name, table, args.folds, args.repeats) for name in ("XGBoost", "SVM", "Baseline")}
    print("Comparison with a split by file:")
    file_split = evaluate("XGBoost", table, args.folds, 1, by_subject=False)

    args.out.mkdir(parents=True, exist_ok=True)
    x, y, groups = table[FEATURES].to_numpy(), table["label"].to_numpy(), table["subject"].to_numpy()
    final = {name: fit(name, x, y, groups) for name in ("XGBoost", "SVM")}
    final["XGBoost"][0].save_model(args.out / "xgboost_model.json")
    joblib.dump(final["SVM"][0], args.out / "svm_model.joblib")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    run = dict(
        created=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), commit=commit or "unknown", seed=SEED,
        folds=args.folds, repeats=args.repeats, features=FEATURES, settings={k: v[1] for k, v in final.items()},
        versions=dict(python=platform.python_version(), sklearn=sklearn.__version__, xgboost=xgboost.__version__, numpy=np.__version__),
        metrics={k: v["metrics"] for k, v in results.items()}, file_split=file_split["metrics"], not_used=notes,
    )
    (args.out / "run.json").write_text(json.dumps(run, indent=1), encoding="utf-8")
    table.drop(columns="path").to_csv(args.out / "features.csv", index=False)
    write_report(args.out, table, results, file_split, notes, run)
    for name in ("XGBoost", "SVM"):
        m = results[name]["metrics"]["balanced_accuracy"]
        print(f"{name}: balanced accuracy {100 * m['value']:.1f}% (95% interval {100 * m['low']:.0f}-{100 * m['high']:.0f}%)")
    print(f"Report: {(args.out / 'report.md').resolve()}")
    return args.out


if __name__ == "__main__":
    main()
