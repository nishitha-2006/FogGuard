"""Shared temporal split, evaluation, calibration and artifact helpers."""

import hashlib
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score, brier_score_loss, confusion_matrix, f1_score,
    precision_recall_curve, precision_score, recall_score, roc_auc_score,
)

from .features import FEATURES, build_features

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "dataset" / "processed" / "fog_observations.csv.gz"
ARTIFACTS = ROOT / "ml" / "artifacts"
REPORT = ROOT / "docs" / "fog-model-evaluation.md"
CANDIDATES = ("random_forest", "xgboost")
NAMES = {"random_forest": "Random Forest", "xgboost": "XGBoost"}
FORMAT_VERSION = 1

WINDOWS = {
    "train": ("2020-01-01", "2024-01-01"),
    "calibration": ("2024-01-01", "2024-07-01"),
    "validation": ("2024-07-01", "2025-01-01"),
    "test": ("2025-01-01", "2026-01-01"),
}


def sha256(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def load_splits(path):
    source = pd.read_csv(path, parse_dates=["valid_time"])
    features = build_features(source)
    result = {}
    for name, (start, end) in WINDOWS.items():
        selected = source["valid_time"].ge(start) & source["valid_time"].lt(end)
        observations = source.loc[selected]
        y = observations["fog_label"]
        if set(y) != {0, 1}:
            raise ValueError(f"{name} must contain both fog and non-fog reports")
        result[name] = (features.loc[selected], y, observations)
    return result


def calibration_input(model, matrix):
    raw = np.clip(model.predict_proba(matrix)[:, 1], 1e-6, 1 - 1e-6)
    return np.log(raw / (1 - raw)).reshape(-1, 1)


def probabilities(candidate, features):
    matrix = candidate["imputer"].transform(features)
    return candidate["calibrator"].predict_proba(calibration_input(candidate["model"], matrix))[:, 1]


def classification_threshold(y, p):
    precision, recall, thresholds = precision_recall_curve(y, p)
    denominator = precision[:-1] + recall[:-1]
    score = np.divide(
        2 * precision[:-1] * recall[:-1], denominator,
        out=np.zeros_like(thresholds), where=denominator > 0,
    )
    # Prefer the lower false-alarm operating point when tied.
    index = len(score) - 1 - int(np.argmax(score[::-1]))
    return float(thresholds[index])


def evaluate(y, p, threshold):
    predicted = p >= threshold
    tn, fp, fn, tp = confusion_matrix(y, predicted, labels=[0, 1]).ravel()
    return {
        "precision": float(precision_score(y, predicted, zero_division=0)),
        "recall": float(recall_score(y, predicted, zero_division=0)),
        "f1": float(f1_score(y, predicted, zero_division=0)),
        "roc_auc": float(roc_auc_score(y, p)),
        "average_precision": float(average_precision_score(y, p)),
        "brier_score": float(brier_score_loss(y, p)),
        "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
        "rows": int(len(y)),
        "fog_events": int(y.sum()),
    }


def explain(explainer, model_key, matrix):
    result = explainer(matrix, check_additivity=False)
    if model_key == "random_forest":
        return np.asarray(result.values)[:, :, 1], np.asarray(result.base_values)[:, 1]
    return np.asarray(result.values), np.asarray(result.base_values)


def save_artifact(artifact, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    joblib.dump(artifact, tmp, compress=3)
    tmp.replace(path)


def load_artifact(path):
    artifact = joblib.load(path)
    if artifact["format_version"] != FORMAT_VERSION or tuple(artifact["features"]) != FEATURES:
        raise ValueError("Unsupported FogGuard model artifact format")
    return artifact
