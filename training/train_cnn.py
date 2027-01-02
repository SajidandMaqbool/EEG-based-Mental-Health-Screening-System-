"""US-34 and the STFT/CWT comparison of US-32: trains ResNet18 on the image grids.

    pip install -r requirements-cnn.txt
    python -m training.train_cnn "D:\\path\\to\\the\\EDF\\folder"

Both image types use the same people in the same folds. The better type is trained on all
data and written to backend/ml/cnn_model/. It stays off until a person reads
training/output/cnn_report.md and sets "approved" to true in evaluation.json.
"""
import argparse
import hashlib
import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.model_selection import StratifiedGroupKFold

from backend.ml import cnn
from backend.ml.artifacts import PIPELINE_VERSION
from backend.ml.spectrograms import BUILDERS, METHODS, SETTINGS, build_grid, keep_clean, load_clean, split_epochs
from backend.preprocessing import signal_pipeline
from training.train_models import METRICS, SEED, find_recordings, per_subject, score


def recording_grids(path: str, per_recording: int) -> dict:
    """Images of evenly spaced clean sections. Only these sections are calculated, which saves memory."""
    signal_pipeline.preprocess_eeg_file(path, "recording")
    data, sfreq, names = load_clean(signal_pipeline.clean_file_path("recording"))
    epochs = split_epochs(data, sfreq)
    try:
        clean = keep_clean(epochs)
    except ValueError as exc:
        peaks = np.median(np.abs(epochs).max(axis=2), axis=0)  # Shows which channels are the problem
        raise ValueError(f"{exc} Typical peaks: " + ", ".join(f"{n} {p:.0f} uV" for n, p in zip(names, peaks))) from exc
    clean = clean[np.unique(np.linspace(0, len(clean) - 1, min(per_recording, len(clean))).astype(int))]
    return {m: (build_grid(build(clean, sfreq), names)[..., 0] * 255).astype(np.uint8) for m, build in BUILDERS.items()}


def make_grids(recordings: pd.DataFrame, per_recording: int, notes: list[str], saved: Path) -> tuple[pd.DataFrame, dict]:
    """The same cleaning and images as in the application. Finished recordings are kept in the
    folder saved, so an interrupted run continues where it stopped."""
    rows, grids = [], {m: [] for m in METHODS}
    saved.mkdir(parents=True, exist_ok=True)
    settings = json.dumps([PIPELINE_VERSION, SETTINGS, per_recording], sort_keys=True)
    with tempfile.TemporaryDirectory() as folder:
        original, signal_pipeline.PREPROCESSED_DIR = signal_pipeline.PREPROCESSED_DIR, Path(folder)
        try:
            for i, row in enumerate(recordings.to_dict("records"), 1):
                print(f"\r[{i}/{len(recordings)}] {row['file']:<30}", end="", flush=True)
                key = hashlib.sha256(settings.encode() + Path(row["path"]).read_bytes()).hexdigest()[:24]
                file = saved / f"{key}.npz"
                if not file.exists():
                    try:
                        made = recording_grids(row["path"], per_recording)
                    except ValueError as exc:
                        notes.append(f"{row['file']}: {exc}, not used")
                        continue
                    part = saved / "part.npz"
                    np.savez_compressed(part, **made)
                    part.replace(file)  # A file with its final name is always complete
                with np.load(file) as made:
                    for m in METHODS:
                        grids[m].append(made[m])
                rows += [{k: row[k] for k in ("file", "subject", "label")}] * len(grids["stft"][-1])
        finally:
            signal_pipeline.PREPROCESSED_DIR = original
    print()
    return pd.DataFrame(rows), {m: np.concatenate(g) for m, g in grids.items() if g}


def body_output(grids: np.ndarray, pretrained: bool) -> torch.Tensor:
    """Output of the layers that are not trained. Calculated once, which saves most of the time."""
    torch.manual_seed(SEED)
    network = cnn.new_network(pretrained).eval()
    body = torch.nn.Sequential(*list(network.children())[:-3])
    parts = []
    with torch.inference_mode():
        for i in range(0, len(grids), 16):
            part = np.repeat(grids[i : i + 16, ..., None] / np.float32(255), 3, axis=-1)
            parts.append(body(cnn.to_tensor(part)).half())
    return torch.cat(parts)


def train_head(inputs: torch.Tensor, labels: np.ndarray, pretrained: bool, rounds: int):
    """Trains the last block and the classifier of ResNet18."""
    torch.manual_seed(SEED)
    network = cnn.new_network(pretrained)
    head = torch.nn.Sequential(network.layer4, network.avgpool, torch.nn.Flatten(), torch.nn.Dropout(0.5), network.fc)
    target = torch.tensor(labels, dtype=torch.float32)
    weight = torch.tensor(float((labels == 0).sum() / max((labels == 1).sum(), 1)))
    loss = torch.nn.BCEWithLogitsLoss(pos_weight=weight)
    step = torch.optim.AdamW(head.parameters(), lr=1e-4, weight_decay=1e-2)
    for _ in range(rounds):
        head.train()
        order = torch.randperm(len(target))
        for i in range(0, len(order) - 1, 32):
            pick = order[i : i + 32]
            if len(pick) < 2:
                continue  # Batch normalization needs two images
            step.zero_grad()
            loss(head(inputs[pick].float()).ravel(), target[pick]).backward()
            step.step()
    return network, head.eval()


def probabilities(head, inputs: torch.Tensor) -> np.ndarray:
    with torch.inference_mode():
        return np.concatenate([torch.sigmoid(head(inputs[i : i + 64].float())).numpy().ravel() for i in range(0, len(inputs), 64)])


def evaluate(table: pd.DataFrame, inputs: torch.Tensor, folds: int, pretrained: bool, rounds: int, name: str) -> dict:
    labels, groups, p = table["label"].to_numpy(), table["subject"].to_numpy(), np.zeros(len(table))
    splitter = StratifiedGroupKFold(folds, shuffle=True, random_state=SEED)
    for fold, (train, test) in enumerate(splitter.split(p, labels, groups), 1):
        assert not set(groups[train]) & set(groups[test])
        print(f"\r{name}: fold {fold}/{folds}", end="", flush=True)
        _, head = train_head(inputs[train], labels[train], pretrained, rounds)
        p[test] = probabilities(head, inputs[test])
    print()
    people = per_subject(table, p)
    label, values = people["label"].to_numpy(), people["p"].to_numpy()
    rng, sick, well = np.random.default_rng(SEED), np.flatnonzero(label == 1), np.flatnonzero(label == 0)
    draws = []
    for _ in range(1000):
        pick = np.concatenate([rng.choice(sick, sick.size), rng.choice(well, well.size)])
        draws.append(score(label[pick], values[pick]))
    low, high = np.percentile(draws, [2.5, 97.5], axis=0)
    return {m: dict(value=float(v), low=float(a), high=float(b)) for m, v, a, b in zip(METRICS, score(label, values), low, high)}


def main(argv=None) -> dict:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path, help="Folder with the EDF files")
    parser.add_argument("--out", type=Path, default=Path("training/output"))
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--rounds", type=int, default=4, help="Passes over the training images")
    parser.add_argument("--images", type=int, default=15, help="Images used from each recording")
    parser.add_argument("--no-pretrained", action="store_true", help="Start without ImageNet weights (only for tests)")
    args = parser.parse_args(argv)
    if not args.folder.is_dir():
        sys.exit(f"Folder not found: {args.folder}")
    recordings, notes = find_recordings(args.folder)
    if recordings.empty:
        sys.exit("No files such as 'H S1 EC.edf' or 'MDD S1 EC.edf' were found in this folder.")
    total = recordings.drop_duplicates("subject")["label"].value_counts()
    table, grids = make_grids(recordings, args.images, notes, args.out / "cnn_images")
    people = table.drop_duplicates("subject")["label"].value_counts() if len(table) else {}
    if min(people.get(0, 0), people.get(1, 0)) < 2 * args.folds:
        sys.exit(f"At least {2 * args.folds} people are needed in each group.")
    print(f"People: {people[1]} MDD, {people[0]} healthy. Images of each type: {len(table)}.")

    pretrained, inputs, results = not args.no_pretrained, {}, {}
    for method in METHODS:
        inputs[method] = body_output(grids.pop(method), pretrained)
        results[method] = evaluate(table, inputs[method], args.folds, pretrained, args.rounds, method.upper())
    best = max(METHODS, key=lambda m: [results[m][k]["value"] for k in ("balanced_accuracy", "auc")])
    network, _ = train_head(inputs[best], table["label"].to_numpy(), pretrained, args.rounds)

    cnn.MODEL_DIR.mkdir(parents=True, exist_ok=True)
    weights = cnn.MODEL_DIR / "resnet18.pt"
    # The layers that were not trained come from the same start as in body_output
    torch.manual_seed(SEED)
    complete = cnn.new_network(pretrained)
    complete.layer4, complete.fc = network.layer4, network.fc
    torch.save(complete.state_dict(), weights)
    created = datetime.now(timezone.utc)
    record = dict(
        version=f"resnet18-{best}-{created:%Y%m%d}", approved=False, method=best, metrics=results[best], comparison=results,
        created=created.strftime("%Y-%m-%d %H:%M UTC"), sha256=hashlib.sha256(weights.read_bytes()).hexdigest(),
        people=dict(mdd=int(people[1]), healthy=int(people[0])), folds=args.folds, rounds=args.rounds,
        images_per_recording=args.images, seed=SEED, pretrained=pretrained, dataset="https://doi.org/10.6084/m9.figshare.4244171",
    )
    (cnn.MODEL_DIR / "evaluation.json").write_text(json.dumps(record, indent=1), encoding="utf-8")

    cell = lambda m, v: f"{v['value']:.2f} ({v['low']:.2f}-{v['high']:.2f})" if m == "auc" else f"{100 * v['value']:.1f}% ({100 * v['low']:.0f}-{100 * v['high']:.0f})"
    report = [
        "# ResNet18: STFT and CWT compared", "", f"Created {record['created']}. {people[1]} people with MDD and {people[0]} healthy people.", "",
        f"{args.folds}-fold cross-validation with the same people in the same folds for both image types. "
        "All recordings of a person are in one fold. Each value is given with its 95% interval.", "",
        "| Images | Accuracy | Balanced accuracy | Sensitivity (MDD) | Specificity (healthy) | AUC |", "| --- | --- | --- | --- | --- | --- |",
        *[f"| {m.upper()} | " + " | ".join(cell(k, v) for k, v in results[m].items()) + " |" for m in METHODS], "",
        f"Saved model: **{best.upper()}**, because its balanced accuracy is higher, or its AUC if that is equal. This choice used the same people as the table, "
        "so its score can be slightly too high. If the intervals overlap, the data does not show a clear winner.", "",
        "The application uses this model only after a person sets `approved` to `true` in `backend/ml/cnn_model/evaluation.json`.", "",
        f"Used: {people[1]} of {total[1]} people with MDD and {people[0]} of {total[0]} healthy people. "
        "If one group lost more people than the other, the result can be one-sided.", "",
        "## Files that were not used", "", *([f"- {n}" for n in notes] or ["None"]), "",
    ]
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "cnn_report.md").write_text("\n".join(report), encoding="utf-8")
    for m in METHODS:
        print(f"{m.upper()}: balanced accuracy {100 * results[m]['balanced_accuracy']['value']:.1f}%")
    print(f"Report: {(args.out / 'cnn_report.md').resolve()}")
    return record


if __name__ == "__main__":
    main()
