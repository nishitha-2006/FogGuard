# Fog prediction

After installing the backend requirements, run these commands from the repository root with the same Python environment used by FastAPI:

```sh
python -m dataset.prepare
python -m ml.train
python -m ml.evaluate
```

Training fits Random Forest and XGBoost classifiers with class-imbalance weighting. The pipeline separates model fitting, sigmoid probability calibration, threshold and model selection, and final evaluation using successive UTC periods. Both candidates are serialized in `ml/artifacts`, and `fog_model.joblib` is the deployed artifact. Load only artifacts created by this training pipeline or otherwise obtained from a trusted source.

`model-info.json` contains the comparison metrics, feature importance, split sizes, and an example local explanation. The [evaluation report](../docs/fog-model-evaluation.md) shows the held-out confusion matrices and documents the limits of applying an observation-trained model to gridded weather forecasts. The local SHAP bars in the app explain the selected tree model's score before probability calibration.

The model's visibility category refers to fog-related visibility at or below 1 km. The decision threshold is selected on validation F1. The low risk band is below that threshold, elevated is at or above the decision threshold, and high is at or above the greater of 50% or the decision threshold. These are model probability bands for the fog event.
