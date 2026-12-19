"""Train and calibrate both candidates, select on validation AP, and serialize."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import shap
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from xgboost import XGBClassifier

from .evaluate import write_report
from .features import FEATURES, FEATURE_LABELS
from .workflow import (
    ARTIFACTS, CANDIDATES, DATASET, FORMAT_VERSION, NAMES, REPORT, WINDOWS,
    calibration_input, classification_threshold, evaluate, explain, load_splits,
    probabilities, save_artifact, sha256,
)

SEED = 42


def make_models(y, jobs):
    class_ratio = int((y == 0).sum()) / int(y.sum())
    return {
        "random_forest": RandomForestClassifier(
            n_estimators=140, max_depth=11, min_samples_leaf=8,
            random_state=SEED, class_weight="balanced", n_jobs=jobs,
        ),
        "xgboost": XGBClassifier(
            n_estimators=180, max_depth=5, learning_rate=0.08, subsample=0.85,
            colsample_bytree=0.85, scale_pos_weight=class_ratio, eval_metric="logloss",
            objective="binary:logistic", random_state=SEED, n_jobs=jobs, tree_method="hist",
        ),
    }


def train(path, artifacts, report, jobs):
    split = load_splits(path)
    train_x, train_y, _ = split["train"]
    cal_x, cal_y, _ = split["calibration"]
    val_x, val_y, val_rows = split["validation"]
    test_x, test_y, test_rows = split["test"]
    dataset_hash = sha256(path)
    imputer = SimpleImputer(strategy="median", keep_empty_features=True)
    train_matrix = imputer.fit_transform(train_x)
    cal_matrix = imputer.transform(cal_x)
    trained_at = datetime.now(timezone.utc).isoformat()
    candidates = {}
    for key, model in make_models(train_y, jobs).items():
        model.fit(train_matrix, train_y)
        calibrator = LogisticRegression(random_state=SEED)
        calibrator.fit(calibration_input(model, cal_matrix), cal_y)
        candidate = {
            "format_version": FORMAT_VERSION, "features": FEATURES, "dataset_sha256": dataset_hash,
            "key": key, "model": model, "imputer": imputer, "calibrator": calibrator,
        }
        val_p = probabilities(candidate, val_x)
        candidate["threshold"] = classification_threshold(val_y, val_p)
        candidate["validation"] = evaluate(val_y, val_p, candidate["threshold"])
        candidates[key] = candidate
        print(f"{NAMES[key]} validation AP {candidate['validation']['average_precision']:.4f}", flush=True)

    selected = max(CANDIDATES, key=lambda key: candidates[key]["validation"]["average_precision"])
    summaries = {}
    for key, candidate in candidates.items():
        summaries[key] = {
            "name": NAMES[key], "threshold": candidate["threshold"], "validation": candidate["validation"],
            "test": evaluate(test_y, probabilities(candidate, test_x), candidate["threshold"]),
        }
        save_artifact(candidate, artifacts / f"{key}.joblib")

    candidate = candidates[selected]
    explainer = shap.TreeExplainer(candidate["model"], feature_perturbation="tree_path_dependent")
    background_rows = val_x.sample(n=min(384, len(val_rows)), random_state=SEED)
    values, _ = explain(explainer, selected, imputer.transform(background_rows))
    global_shap = np.abs(values).mean(axis=0)
    scores = candidate["model"].feature_importances_
    importance = sorted([
        {"feature": feature, "label": FEATURE_LABELS[feature], "tree_importance": float(score),
         "mean_abs_shap": float(mean_shap)}
        for feature, score, mean_shap in zip(FEATURES, scores, global_shap)
    ], key=lambda item: item["mean_abs_shap"], reverse=True)

    example_index = test_y[test_y == 1].index[0]
    example_x = test_x.loc[[example_index]]
    example_values, base = explain(explainer, selected, imputer.transform(example_x))
    example = {
        "station": test_rows.loc[example_index, "station"],
        "valid_time": test_rows.loc[example_index, "valid_time"].isoformat(),
        "probability": float(probabilities(candidate, example_x)[0]), "base_score": float(base[0]),
        "contributions": {name: float(value) for name, value in zip(FEATURES, example_values[0])},
    }
    info = {
        "version": f"fog-v1-{selected}-{dataset_hash[:10]}",
        "algorithm": NAMES[selected], "trained_at": trained_at,
        "source": "Iowa Environmental Mesonet ASOS/AWOS/METAR archive",
        "stations": sorted(split["train"][2]["station"].unique().tolist()),
        "target": "Reported fog with prevailing visibility at or below 1 km",
        "threshold": candidate["threshold"], "feature_importance": importance,
        "score_space": "tree probability" if selected == "random_forest" else "raw log-odds",
        "candidates": summaries, "dataset_sha256": dataset_hash,
        "splits": {
            name: {"start": start, "end_exclusive": end, "rows": len(split[name][1]),
                   "fog_events": int(split[name][1].sum())}
            for name, (start, end) in WINDOWS.items()
        },
        "example": example,
    }
    deployed = {**candidate, "info": info}
    save_artifact(deployed, artifacts / "fog_model.joblib")
    (artifacts / "model-info.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    write_report(info, report)
    print(f"Selected {info['algorithm']} using validation average precision. Report: {report}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--artifacts", type=Path, default=ARTIFACTS)
    parser.add_argument("--report", type=Path, default=REPORT)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    train(args.dataset, args.artifacts, args.report, args.jobs)


if __name__ == "__main__":
    main()
