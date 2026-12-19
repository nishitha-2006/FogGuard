"""Re-evaluate the serialized candidates against the held-out station-hours."""

import argparse
import json
from pathlib import Path

from .features import FEATURE_LABELS
from .workflow import ARTIFACTS, CANDIDATES, DATASET, REPORT, evaluate, load_artifact, load_splits, probabilities, sha256


def write_report(info, path):
    lines = [
        "# Fog model evaluation", "",
        f"**Deployed model:** {info['algorithm']} · `{info['version']}`",
        "",
        f"**Target:** {info['target']}. The probability refers to that event.",
        "",
        "Data are routine METAR surface observations from " + ", ".join("K" + code for code in info["stations"])
        + " via the [Iowa Environmental Mesonet archive](https://mesonet.agron.iastate.edu/request/download.phtml?network=CO_ASOS).",
        "",
        f"Prepared dataset SHA-256: `{info['dataset_sha256']}`", "",
        "## Temporal holdout", "",
        "| Split | UTC start | UTC end (exclusive) | Rows | Fog events |",
        "| --- | --- | --- | ---: | ---: |",
    ]
    for name, row in info["splits"].items():
        lines.append(f"| {name} | {row['start']} | {row['end_exclusive']} | {row['rows']:,} | {row['fog_events']:,} |")
    lines.extend([
        "", "Fit the feature imputer and models on the training period, fit the probability calibrator on the calibration period, "
        "choose the model by validation average precision, and choose each classification threshold by validation F1. "
        "The 2025 split is held out from all four decisions. Visibility, weather codes, and station identifiers never enter the estimator.",
        "", "## Held-out comparison", "",
        "| Model | Validation AP | Threshold | Precision | Recall | F1 | ROC-AUC | Test AP | Brier | TN / FP / FN / TP |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ])
    for candidate in info["candidates"].values():
        m = candidate["test"]
        (tn, fp), (fn, tp) = m["confusion_matrix"]
        lines.append(
            f"| {candidate['name']} | {candidate['validation']['average_precision']:.4f} | {candidate['threshold']:.4f} | "
            f"{m['precision']:.4f} | {m['recall']:.4f} | {m['f1']:.4f} | {m['roc_auc']:.4f} | "
            f"{m['average_precision']:.4f} | {m['brier_score']:.5f} | {tn:,} / {fp:,} / {fn:,} / {tp:,} |"
        )
    deployed = next(candidate for candidate in info["candidates"].values() if candidate["name"] == info["algorithm"])
    metrics = deployed["test"]
    detected = metrics["confusion_matrix"][1][1]
    lines.extend([
        "", f"At the frozen threshold, the deployed classifier detected {detected:,} of "
        f"{metrics['fog_events']:,} held-out fog reports. This limits its usefulness for fog alerts. "
        "Deployment selection and the threshold remain based on validation data.",
        "", "## Feature importance and explanations", "",
        "Global TreeSHAP uses a fixed random sample of 384 validation station-hours. The mean absolute "
        f"contribution is in the selected model's {info['score_space']} space. Tree importance uses each estimator's native method.",
        "", "| Feature | Tree importance | Mean absolute SHAP |", "| --- | ---: | ---: |",
    ])
    for row in info["feature_importance"]:
        lines.append(f"| {row['label']} | {row['tree_importance']:.5f} | {row['mean_abs_shap']:.5f} |")
    example = info["example"]
    lines.extend([
        "", f"The first observed positive in the test set was K{example['station']} at {example['valid_time']}. "
        f"The calibrated probability was {example['probability']:.2%}; the raw SHAP base score was {example['base_score']:.5f}. "
        "Signed SHAP contributions sum with the base score before calibration.", "",
        "| Feature | Signed SHAP contribution |", "| --- | ---: |",
    ])
    for feature, value in sorted(example["contributions"].items(), key=lambda item: -abs(item[1])):
        lines.append(f"| {FEATURE_LABELS[feature]} | {value:+.5f} |")
    lines.extend([
        "", "## Scope", "",
        "These metrics measure classification of historical airport observations from the same set of stations at later dates. "
        "Live inputs come from Open-Meteo gridded forecasts. This change in input source, forecast lead time, mountains and valleys, "
        "class imbalance, and rare fog events can change performance and calibration. The report does not establish accuracy for "
        "live forecasts, road segments, or unmonitored locations. The visibility category describes only the fog target, "
        "and the risk category is a probability band rather than a road-safety determination.",
    ])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--artifacts", type=Path, default=ARTIFACTS)
    parser.add_argument("--report", type=Path, default=REPORT)
    args = parser.parse_args()
    info = json.loads((args.artifacts / "model-info.json").read_text(encoding="utf-8"))
    test_x, test_y, _ = load_splits(args.dataset)["test"]
    dataset_hash = sha256(args.dataset)
    if dataset_hash != info["dataset_sha256"]:
        raise ValueError("Prepared dataset hash does not match this training run")
    for key in CANDIDATES:
        candidate = load_artifact(args.artifacts / f"{key}.joblib")
        if dataset_hash != candidate["dataset_sha256"]:
            raise ValueError(f"Dataset hash does not match {key} artifact")
        info["candidates"][key]["test"] = evaluate(test_y, probabilities(candidate, test_x), candidate["threshold"])
    write_report(info, args.report)
    print(f"Recomputed held-out metrics for both candidates: {args.report}")


if __name__ == "__main__":
    main()
