import logging
from collections.abc import Callable
from pathlib import Path
from threading import Lock

import numpy as np

from ..intelligence import Contribution, Explanation, FogPrediction, ForecastHour, ForecastResponse, ModelInfo
from .errors import ServiceUnavailable

LOG = logging.getLogger(__name__)


def features_for_hours(hours: list[ForecastHour]):
    import pandas as pd

    from ml.features import INPUTS, build_features

    return build_features(pd.DataFrame([
        {"valid_time": hour.valid_at, **{name: getattr(hour, name) for name in INPUTS}}
        for hour in hours
    ]))


class PredictionService:
    def __init__(self, artifact_path: Path, artifact_resolver: Callable[[], Path] | None = None):
        self.artifact_path = artifact_path
        self.artifact_resolver = artifact_resolver
        self.lock = Lock()
        self.artifact_signature = None
        self.model = None

    def load(self):
        from ml.workflow import load_artifact

        with self.lock:
            try:
                path = self.artifact_resolver() if self.artifact_resolver is not None else self.artifact_path
                stat = path.stat()
                signature = (path, stat.st_mtime_ns, stat.st_size)
                if self.model is None or signature != self.artifact_signature:
                    import shap

                    artifact = load_artifact(path)
                    info = ModelInfo.model_validate(artifact["info"])
                    explainer = shap.TreeExplainer(artifact["model"], feature_perturbation="tree_path_dependent")
                    self.model = (artifact, info, explainer)
                    self.artifact_signature = signature
                return self.model
            except Exception as exc:
                LOG.warning("Fog model could not be loaded: %s", type(exc).__name__)
                raise ServiceUnavailable(
                    "model_unavailable", "The trained fog model is unavailable. Install or regenerate the model artifact."
                ) from exc

    def info(self) -> ModelInfo:
        return self.load()[1]

    def probabilities_for_hours(self, hours: list[ForecastHour]) -> tuple[str, list[float | None]]:
        from ml.features import INPUTS
        from ml.workflow import probabilities

        artifact, info, _ = self.load()
        if not hours:
            return info.version, []
        features = features_for_hours(hours)
        eligible = features.loc[:, list(INPUTS)].notna().all(axis=1)
        result: list[float | None] = [None] * len(hours)
        try:
            if eligible.any():
                selected = features.loc[eligible]
                for index, probability in zip(selected.index, probabilities(artifact, selected)):
                    if np.isfinite(probability) and 0 <= probability <= 1:
                        result[index] = float(probability)
        except Exception as exc:
            LOG.exception("Batched fog inference failed")
            raise ServiceUnavailable("prediction_unavailable", "The fog model could not score the route.") from exc
        return info.version, result

    def predict(self, forecast: ForecastResponse, hour: ForecastHour) -> FogPrediction:
        from ml.features import FEATURES, FEATURE_LABELS, FEATURE_UNITS, INPUTS
        from ml.workflow import calibration_input, explain

        artifact, info, explainer = self.load()
        features = features_for_hours([hour])
        missing = [name for name in INPUTS if features[name].isna().iloc[0]]
        if missing:
            raise ServiceUnavailable(
                "insufficient_data", "This hour is missing weather inputs required by the fog model.",
                [FEATURE_LABELS[name] for name in missing],
            )

        try:
            matrix = artifact["imputer"].transform(features)
            raw = calibration_input(artifact["model"], matrix)
            probability = float(artifact["calibrator"].predict_proba(raw)[0, 1])
            values, base = explain(explainer, artifact["key"], matrix)
            if not np.isfinite(probability) or not np.isfinite(values).all() or not np.isfinite(base).all():
                raise ValueError("Non-finite model output")
        except Exception as exc:
            LOG.exception("Fog inference failed")
            raise ServiceUnavailable(
                "prediction_unavailable", "The fog model could not produce a valid prediction for this hour."
            ) from exc

        fog_limited = probability >= info.threshold
        high_cutoff = max(0.5, info.threshold)
        risk = "high" if probability >= high_cutoff else "elevated" if fog_limited else "low"
        contributions = [
            Contribution(
                feature=name, label=FEATURE_LABELS[name], unit=FEATURE_UNITS[name],
                value=float(value), shap_value=float(shap_value),
            )
            for name, value, shap_value in zip(FEATURES, matrix[0], values[0])
        ]
        return FogPrediction(
            station=forecast.station,
            forecast_retrieved_at=forecast.retrieved_at,
            forecast=hour,
            model_version=info.version,
            fog_probability=probability,
            visibility_category="fog_limited_le_1km" if fog_limited else "fog_limited_not_indicated",
            risk_category=risk,
            explanation=Explanation(
                score_space=info.score_space, base_score=float(base[0]),
                raw_score=float(base[0] + values[0].sum()),
                contributions=sorted(contributions, key=lambda item: abs(item.shap_value), reverse=True),
            ),
        )
