"""Train, compare, evaluate and save the three ML components.

  1. Regression      - remaining useful life (RUL, days)       [Linear / Decision Tree / Random Forest]
  2. Classification  - Healthy / Warning / Critical            [Decision Tree / KNN / Logistic / Random Forest]
  3. Clustering      - K-Means operating-pattern groups

Run from the backend/ folder:   python -m app.ml_models.train_model

Methodology notes
  * The data are ~40 machines x ~200 daily records, so rows of one machine are strongly correlated.
    A plain random row split would leak information, therefore the split (80/20) is made BY MACHINE
    (GroupShuffleSplit) and model selection uses GroupKFold cross-validation on the training machines.
  * The best model of each family is chosen on cross-validation score, and ONLY THEN scored on the
    held-out test machines.
"""
from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.cluster import KMeans
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score, mean_absolute_error,
                             mean_squared_error, precision_recall_fscore_support, r2_score, silhouette_score)
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, cross_val_score
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

from app.config import PROJECT_ROOT, settings
from app.etl.extract import extract_file
from app.etl.pipeline import clean_dataframe
from app.ml_models import eda
from app.ml_models.features import (CLUSTER_FEATURES, CLUSTER_NAMES, CONDITIONS, CRITICAL_RUL, FEATURES,
                                    RUL_CAP, SENSORS, WARNING_RUL, condition_from_rul)

log = logging.getLogger("assetpulse.train")
SEED = 42


def _reg_metrics(y, p) -> dict:
    mse = mean_squared_error(y, p)
    return {"MAE": round(float(mean_absolute_error(y, p)), 3), "MSE": round(float(mse), 3),
            "RMSE": round(float(np.sqrt(mse)), 3), "R2": round(float(r2_score(y, p)), 4)}


def train(raw_csv: Path | None = None, out_dir: Path | None = None, figures_dir: Path | None = None) -> dict:
    t0 = time.time()
    raw_csv = Path(raw_csv or settings.DATA_DIR / "raw" / "predictive_maintenance_raw.csv")
    out_dir = Path(out_dir or settings.MODEL_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)

    # ---------------------------------------------------------- 1. data (via the ETL pipeline)
    raw = extract_file(str(raw_csv))
    df, etl = clean_dataframe(raw, "training")
    df["rul_capped"] = df["rul_days"].clip(upper=RUL_CAP)
    df["condition"] = df["rul_days"].map(condition_from_rul)          # label from the TRUE (uncapped) RUL
    log.info("Training data: %s raw rows -> %s clean rows, %s machines", len(raw), len(df), df.asset_id.nunique())

    # ---------------------------------------------------------- 2. split by machine
    X, groups = df[FEATURES], df["asset_id"]
    gss = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=SEED)
    tr_idx, te_idx = next(gss.split(X, groups=groups))
    Xtr, Xte = X.iloc[tr_idx], X.iloc[te_idx]
    gtr = groups.iloc[tr_idx]
    cv = GroupKFold(n_splits=5)

    # ---------------------------------------------------------- 3. regression (RUL)
    ytr_r, yte_r = df["rul_capped"].iloc[tr_idx], df["rul_capped"].iloc[te_idx]
    reg_candidates = {
        "Linear Regression": make_pipeline(StandardScaler(), LinearRegression()),
        "Decision Tree Regressor": DecisionTreeRegressor(max_depth=8, min_samples_leaf=10, random_state=SEED),
        "Random Forest Regressor": RandomForestRegressor(n_estimators=120, max_depth=12, min_samples_leaf=5,
                                                         n_jobs=-1, random_state=SEED),
    }
    reg_results, reg_fitted = [], {}
    for name, model in reg_candidates.items():
        cv_rmse = -cross_val_score(model, Xtr, ytr_r, groups=gtr, cv=cv, scoring="neg_root_mean_squared_error").mean()
        model.fit(Xtr, ytr_r)
        pred = model.predict(Xte).clip(0, RUL_CAP)
        reg_results.append({"model": name, "cv_rmse": round(float(cv_rmse), 3), "test": _reg_metrics(yte_r, pred)})
        reg_fitted[name] = (model, pred)
    best_reg = min(reg_results, key=lambda r: r["cv_rmse"])["model"]
    reg_model, reg_pred = reg_fitted[best_reg]
    baseline_pred = np.full(len(yte_r), ytr_r.mean())

    # ---------------------------------------------------------- 4. classification (condition)
    ytr_c, yte_c = df["condition"].iloc[tr_idx], df["condition"].iloc[te_idx]
    clf_candidates = {
        "Decision Tree": DecisionTreeClassifier(max_depth=8, min_samples_leaf=10, class_weight="balanced",
                                                random_state=SEED),
        "KNN": make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=9)),
        "Logistic Regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000,
                                                                                 class_weight="balanced")),
        "Random Forest": RandomForestClassifier(n_estimators=150, max_depth=12, min_samples_leaf=5,
                                                class_weight="balanced", n_jobs=-1, random_state=SEED),
    }
    clf_results, clf_fitted = [], {}
    for name, model in clf_candidates.items():
        cv_f1 = cross_val_score(model, Xtr, ytr_c, groups=gtr, cv=cv, scoring="f1_macro").mean()
        model.fit(Xtr, ytr_c)
        pred = model.predict(Xte)
        p, r, f, _ = precision_recall_fscore_support(yte_c, pred, labels=CONDITIONS, average="macro", zero_division=0)
        clf_results.append({"model": name, "cv_f1_macro": round(float(cv_f1), 4), "test": {
            "accuracy": round(float(accuracy_score(yte_c, pred)), 4), "precision_macro": round(float(p), 4),
            "recall_macro": round(float(r), 4), "f1_macro": round(float(f), 4)}})
        clf_fitted[name] = (model, pred)
    best_clf = max(clf_results, key=lambda r: r["cv_f1_macro"])["model"]
    clf_model, clf_pred = clf_fitted[best_clf]
    cm = confusion_matrix(yte_c, clf_pred, labels=CONDITIONS)
    pc_p, pc_r, pc_f, pc_n = precision_recall_fscore_support(yte_c, clf_pred, labels=CONDITIONS, zero_division=0)
    per_class = {c: {"precision": round(float(pc_p[i]), 4), "recall": round(float(pc_r[i]), 4),
                     "f1": round(float(pc_f[i]), 4), "support": int(pc_n[i])} for i, c in enumerate(CONDITIONS)}

    # ---------------------------------------------------------- 5. clustering (K-Means, k=3)
    Xc = df[CLUSTER_FEATURES]
    sil_by_k = {}
    sample = Xc.sample(n=min(3000, len(Xc)), random_state=SEED)
    for k in range(2, 7):
        km = make_pipeline(StandardScaler(), KMeans(n_clusters=k, n_init=10, random_state=SEED)).fit(Xc)
        sil_by_k[k] = round(float(silhouette_score(km[0].transform(sample), km[-1].predict(km[0].transform(sample)))), 4)
    cluster_model = make_pipeline(StandardScaler(), KMeans(n_clusters=3, n_init=10, random_state=SEED)).fit(Xc)
    labels = cluster_model.predict(Xc)
    # K-Means has no meaning attached to cluster ids -> interpret centroids by a "stress score"
    centroids_z = cluster_model[-1].cluster_centers_
    stress = centroids_z[:, [0, 1, 4]].sum(axis=1) - centroids_z[:, [2, 3]].sum(axis=1)  # temp+vib+current - press - rpm
    order = np.argsort(stress)
    cluster_names = {int(cid): CLUSTER_NAMES[rank] for rank, cid in enumerate(order)}
    centroids_orig = cluster_model[0].inverse_transform(centroids_z)
    cdf = df.assign(cluster=labels)
    crosstab = pd.crosstab(cdf["cluster"], cdf["condition"]).reindex(columns=CONDITIONS, fill_value=0)
    clustering = {
        "k": 3, "silhouette_by_k": sil_by_k, "silhouette_k3": sil_by_k[3],
        "clusters": [{
            "cluster_id": int(c), "label": cluster_names[int(c)], "size": int((labels == c).sum()),
            "centroid": {f: round(float(centroids_orig[c][i]), 2) for i, f in enumerate(CLUSTER_FEATURES)},
            "condition_mix": {k: int(v) for k, v in crosstab.loc[c].items()},
        } for c in range(3)],
        "note": "K-Means does not name clusters; labels were assigned by ranking centroids on a stress score "
                "(high temperature, vibration, current; low pressure, speed) and checked against the condition mix.",
    }

    # ---------------------------------------------------------- 6. baselines for recommendations
    healthy = df[df.condition == "Healthy"]
    baseline = {s: {"median": round(float(healthy[s].median()), 3), "p05": round(float(healthy[s].quantile(.05)), 3),
                    "p95": round(float(healthy[s].quantile(.95)), 3)} for s in SENSORS}

    def importances(model):
        est = model[-1] if hasattr(model, "steps") else model
        if hasattr(est, "feature_importances_"):
            return {f: round(float(v), 4) for f, v in zip(FEATURES, est.feature_importances_)}
        return None

    metadata = {
        "version": datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"),
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "sklearn_version": sklearn.__version__,
        "training_seconds": round(time.time() - t0, 1),
        "synthetic_data": True,
        "features": FEATURES, "cluster_features": CLUSTER_FEATURES, "conditions": CONDITIONS,
        "rul_cap": RUL_CAP, "thresholds": {"critical_rul_max": CRITICAL_RUL, "warning_rul_max": WARNING_RUL},
        "dataset": {"raw_rows": int(len(raw)), "clean_rows": int(len(df)), "machines": int(df.asset_id.nunique()),
                    "etl": etl.to_dict(), "class_counts": {k: int(v) for k, v in df.condition.value_counts().items()}},
        "split": {"method": "GroupShuffleSplit by machine (80/20), random_state=42",
                  "train_machines": int(gtr.nunique()), "test_machines": int(groups.iloc[te_idx].nunique()),
                  "train_rows": int(len(tr_idx)), "test_rows": int(len(te_idx))},
        "regression": {"target": f"RUL in days, capped at {RUL_CAP}", "models": reg_results, "selected": best_reg,
                       "selection_rule": "lowest 5-fold GroupKFold RMSE on training machines",
                       "baseline_mean_predictor_test": _reg_metrics(yte_r, baseline_pred)},
        "classification": {"target": "Healthy / Warning / Critical (derived from true RUL)", "models": clf_results,
                           "selected": best_clf, "selection_rule": "highest 5-fold GroupKFold macro-F1",
                           "labels": CONDITIONS, "confusion_matrix": cm.tolist(), "per_class": per_class},
        "clustering": clustering,
        "feature_importance": {"regression": importances(reg_model), "classification": importances(clf_model)},
        "healthy_baseline": baseline,
        "cluster_names": {str(k): v for k, v in cluster_names.items()},
    }

    joblib.dump(reg_model, out_dir / "rul_model.joblib", compress=3)
    joblib.dump(clf_model, out_dir / "condition_model.joblib", compress=3)
    joblib.dump(cluster_model, out_dir / "cluster_model.joblib", compress=3)
    (out_dir / "metadata.json").write_text(json.dumps(metadata, indent=2))

    fig_dir = Path(figures_dir) if figures_dir else PROJECT_ROOT / "docs" / "figures"
    try:
        figs = eda.eda_figures(df, fig_dir)
        figs += eda.evaluation_figures(fig_dir, cm.tolist(), yte_r.values, reg_pred,
                                       cdf.assign(cluster=labels)[["cluster", "temperature", "vibration"]], cluster_names)
        metadata["figures"] = figs
        (out_dir / "metadata.json").write_text(json.dumps(metadata, indent=2))
    except Exception as exc:  # figures are optional (e.g. read-only filesystem in a container)
        log.warning("Could not write figures: %s", exc)
    log.info("Training finished in %.1fs. Regression: %s, Classification: %s", time.time() - t0, best_reg, best_clf)
    return metadata


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    meta = train()
    print(json.dumps({"regression": meta["regression"]["models"], "classification": meta["classification"]["models"],
                      "clustering": {"silhouette_by_k": meta["clustering"]["silhouette_by_k"]},
                      "selected": [meta["regression"]["selected"], meta["classification"]["selected"]]}, indent=2))
