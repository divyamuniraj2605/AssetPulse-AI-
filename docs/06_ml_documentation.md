# 06 · Machine Learning Documentation

## 1. ML problem
Predict the health of rotating industrial equipment from five sensor channels plus operating hours.
Three components are integrated in the application (guide requires two models and three experiments):

| # | Task | Type | Output shown in the app |
|---|------|------|-------------------------|
| 1 | Remaining Useful Life (RUL) | Regression | Estimated days to failure (capped at 120) |
| 2 | Condition: Healthy / Warning / Critical | Classification | Label + class probabilities |
| 3 | Operating pattern | Clustering (K-Means, k=3) | Cluster label per reading |

Condition labels derive from RUL: **Critical ≤ 20 days, Warning ≤ 60 days, Healthy otherwise**.

## 2. Dataset
`data/raw/predictive_maintenance_raw.csv` – 8,302 raw rows, 40 machines, synthetic (see `05_dataset_documentation.md`).
After ETL: 8,261 rows. Classes: Healthy 5,861, Warning 1,600, Critical 800.

## 3. Features
`temperature, vibration, pressure, rotational_speed, current, operating_hours` (code: `app/ml_models/features.py`).
`asset_id` and the RUL target are never used as inputs.

## 4. Split and validation (leakage control)
Rows of one machine are highly correlated, so a random row split would leak. We use
`GroupShuffleSplit` by machine (80/20): **train 32 machines / 6,541 rows; test 8 machines / 1,720 rows**.
Model selection uses `GroupKFold(5)` on the training machines only. The test machines are touched once.

## 5. Algorithms and results (held-out test machines)

### Regression (target: RUL days)
| Model | MAE | RMSE | R² |
|-------|-----|------|----|
| Mean predictor (baseline) | 34.985 | – | −0.0019 |
| Linear Regression | 9.798 | – | 0.885 |
| Decision Tree | 8.776 | – | 0.8898 |
| **Random Forest (selected)** | **7.708** | **11.177** | **0.919** |

Feature importance (RF): vibration 0.8169, temperature 0.0796, current 0.0522 (rest small).

### Classification
| Model | Accuracy | Macro-F1 |
|-------|----------|----------|
| Decision Tree | 0.8692 | 0.784 |
| KNN | 0.8831 | 0.7511 |
| Random Forest | 0.8919 | 0.8193 |
| **Logistic Regression (selected, best CV macro-F1 0.7976)** | **0.8971** | **0.8171** |

Confusion matrix (rows actual, columns predicted; Healthy/Warning/Critical):
```
Healthy   [1173   67    0]
Warning   [  32  252   36]
Critical  [   0   42  118]
```
Per-class F1: Healthy 0.9595, Warning 0.7401, Critical 0.7516.
Random Forest has a marginally higher test macro-F1 (0.8193 vs 0.8171); Logistic Regression was
chosen because selection is made on cross-validation, not on the test set. Both are reported.
No Critical case was predicted Healthy, and no Healthy case Critical.

### Clustering
Silhouette: k=2 0.4506, **k=3 0.3104**, k=4 0.2753, k=5 0.2769, k=6 0.2605.
k=2 scores highest; k=3 was chosen because it yields three interpretable operating patterns
(low / medium / high stress) that match the three maintenance states. This is a judgement, stated openly.

Figures: `docs/figures/` (class counts, histogram, correlation, sensor trend, confusion matrix, RUL actual vs predicted, cluster plot).

## 6. Training and integration
`python -m app.ml_models.train_model` trains, evaluates and writes `joblib` artifacts and
`metadata.json` to `backend/app/ml_models/artifacts/` (version 20261205-042606, scikit-learn 1.9.1, ≈7.5 s).
`predict.py` loads them once; the API exposes `/api/ml/predict`, `/predict/asset/{id}`, `/predict/all`,
`/models`, `/train` (admin). For an asset, the mean of its latest readings is used.
If the classifier and the RUL-derived condition disagree, the response flags `models_agree=false`
and the UI shows a caution.

## 7. Limitations (shown in the UI as well)
- Data are **synthetic**; real-world accuracy is unknown and is not implied by these scores.
- RUL is capped at 120 days; longer horizons are not predicted.
- Warning is the weakest class (F1 0.74): borderline readings are ambiguous.
- Vibration dominates (0.82 importance); a failed vibration sensor would degrade predictions.
- Mean of recent readings hides short spikes; no time-series model is used.
- Predictions are advisory; qualified maintenance staff must decide.
