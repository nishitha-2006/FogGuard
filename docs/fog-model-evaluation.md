# Fog model evaluation

**Deployed model:** XGBoost · `fog-v1-xgboost-b5c24cf941`

**Target:** Reported fog with prevailing visibility at or below 1 km. The probability refers to that event.

Data are routine METAR surface observations from KAPA, KASE, KBJC, KDEN, KEGE via the [Iowa Environmental Mesonet archive](https://mesonet.agron.iastate.edu/request/download.phtml?network=CO_ASOS).

Prepared dataset SHA-256: `b5c24cf94158f9b8580364d2ff461a9d53c35e24965ff4db072b70e1522a2ed8`

## Temporal holdout

| Split | UTC start | UTC end (exclusive) | Rows | Fog events |
| --- | --- | --- | ---: | ---: |
| train | 2020-01-01 | 2024-01-01 | 159,930 | 591 |
| calibration | 2024-01-01 | 2024-07-01 | 21,522 | 120 |
| validation | 2024-07-01 | 2025-01-01 | 21,865 | 51 |
| test | 2025-01-01 | 2026-01-01 | 43,205 | 148 |

Fit the feature imputer and models on the training period, fit the probability calibrator on the calibration period, choose the model by validation average precision, and choose each classification threshold by validation F1. The 2025 split is held out from all four decisions. Visibility, weather codes, and station identifiers never enter the estimator.

## Held-out comparison

| Model | Validation AP | Threshold | Precision | Recall | F1 | ROC-AUC | Test AP | Brier | TN / FP / FN / TP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Random Forest | 0.2888 | 0.1868 | 0.2414 | 0.1892 | 0.2121 | 0.9769 | 0.1646 | 0.00309 | 42,969 / 88 / 120 / 28 |
| XGBoost | 0.3996 | 0.3153 | 0.2000 | 0.0473 | 0.0765 | 0.9782 | 0.1275 | 0.00319 | 43,029 / 28 / 141 / 7 |

At the frozen threshold, the deployed classifier detected 7 of 148 held-out fog reports. This limits its usefulness for fog alerts. Deployment selection and the threshold remain based on validation data.

## Feature importance and explanations

Global TreeSHAP uses a fixed random sample of 384 validation station-hours. The mean absolute contribution is in the selected model's raw log-odds space. Tree importance uses each estimator's native method.

| Feature | Tree importance | Mean absolute SHAP |
| --- | ---: | ---: |
| Relative humidity | 0.27779 | 3.56729 |
| Temperature–dew point spread | 0.55594 | 3.14703 |
| Temperature | 0.03769 | 1.68519 |
| Dew point | 0.02607 | 0.92111 |
| Hour of day (sine) | 0.02922 | 0.43439 |
| Wind speed | 0.01906 | 0.42249 |
| Hour of day (cosine) | 0.01951 | 0.33688 |
| Preceding-hour precipitation | 0.03473 | 0.23076 |

The first observed positive in the test set was KDEN at 2025-01-03T06:53:00+00:00. The calibrated probability was 5.74%; the raw SHAP base score was 0.43729. Signed SHAP contributions sum with the base score before calibration.

| Feature | Signed SHAP contribution |
| --- | ---: |
| Hour of day (sine) | -1.50965 |
| Relative humidity | +1.27308 |
| Temperature–dew point spread | +1.27008 |
| Preceding-hour precipitation | -0.37828 |
| Dew point | +0.33199 |
| Temperature | +0.20720 |
| Hour of day (cosine) | +0.05850 |
| Wind speed | +0.03762 |

## Scope

These metrics measure classification of historical airport observations from the same set of stations at later dates. Live inputs come from Open-Meteo gridded forecasts. This change in input source, forecast lead time, mountains and valleys, class imbalance, and rare fog events can change performance and calibration. The report does not establish accuracy for live forecasts, road segments, or unmonitored locations. The visibility category describes only the fog target, and the risk category is a probability band rather than a road-safety determination.
