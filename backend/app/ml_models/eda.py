"""Exploratory data analysis figures (bar, histogram, line, correlation) + evaluation plots."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from app.ml_models.features import CONDITIONS, SENSORS  # noqa: E402

COLORS = {"Healthy": "#2e9e6b", "Warning": "#e0a526", "Critical": "#d64545"}


def _save(fig, path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path.name


def eda_figures(df: pd.DataFrame, out: Path) -> list[str]:
    files = []
    # 1. bar chart - class balance
    fig, ax = plt.subplots(figsize=(5, 3.4))
    counts = df["condition"].value_counts().reindex(CONDITIONS)
    ax.bar(counts.index, counts.values, color=[COLORS[c] for c in counts.index])
    ax.set_title("Records per condition class")
    ax.set_ylabel("Records")
    files.append(_save(fig, out / "eda_bar_condition_counts.png"))

    # 2. histogram - vibration by condition
    fig, ax = plt.subplots(figsize=(6, 3.6))
    for c in CONDITIONS:
        ax.hist(df.loc[df.condition == c, "vibration"], bins=40, alpha=.6, label=c, color=COLORS[c])
    ax.set_title("Vibration distribution by condition")
    ax.set_xlabel("Vibration (mm/s, simulated)")
    ax.legend()
    files.append(_save(fig, out / "eda_hist_vibration.png"))

    # 3. line chart - degradation of one machine
    one = df[df.asset_id == df.asset_id.iloc[0]].sort_values("timestamp")
    fig, ax1 = plt.subplots(figsize=(6.5, 3.6))
    ax1.plot(one["timestamp"], one["temperature"], color="#d64545", label="Temperature")
    ax1.set_ylabel("Temperature (°C)", color="#d64545")
    ax2 = ax1.twinx()
    ax2.plot(one["timestamp"], one["vibration"], color="#2f6fd6", label="Vibration")
    ax2.set_ylabel("Vibration", color="#2f6fd6")
    ax1.set_title(f"Sensor trend until failure - {one.asset_id.iloc[0]}")
    fig.autofmt_xdate()
    files.append(_save(fig, out / "eda_line_sensor_trend.png"))

    # 4. correlation heatmap
    cols = [*SENSORS, "operating_hours", "rul_days"]
    corr = df[cols].corr()
    fig, ax = plt.subplots(figsize=(6, 5))
    im = ax.imshow(corr, cmap="coolwarm", vmin=-1, vmax=1)
    ax.set_xticks(range(len(cols)), cols, rotation=45, ha="right")
    ax.set_yticks(range(len(cols)), cols)
    for i in range(len(cols)):
        for j in range(len(cols)):
            ax.text(j, i, f"{corr.iloc[i, j]:.2f}", ha="center", va="center", fontsize=7)
    fig.colorbar(im)
    ax.set_title("Correlation matrix")
    files.append(_save(fig, out / "eda_correlation.png"))
    return files


def evaluation_figures(out: Path, cm: list[list[int]], y_true, y_pred, cluster_df: pd.DataFrame,
                       cluster_names: dict) -> list[str]:
    files = []
    fig, ax = plt.subplots(figsize=(4.6, 4))
    im = ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(3), CONDITIONS)
    ax.set_yticks(range(3), CONDITIONS)
    ax.set_xlabel("Predicted")
    ax.set_ylabel("Actual")
    for i in range(3):
        for j in range(3):
            ax.text(j, i, cm[i][j], ha="center", va="center",
                    color="white" if cm[i][j] > np.max(cm) / 2 else "black")
    ax.set_title("Confusion matrix (test machines)")
    fig.colorbar(im)
    files.append(_save(fig, out / "eval_confusion_matrix.png"))

    fig, ax = plt.subplots(figsize=(5, 4.4))
    ax.scatter(y_true, y_pred, s=6, alpha=.35, color="#2f6fd6")
    lim = max(float(np.max(y_true)), float(np.max(y_pred)))
    ax.plot([0, lim], [0, lim], "--", color="grey")
    ax.set_xlabel("Actual RUL (days, capped)")
    ax.set_ylabel("Predicted RUL (days)")
    ax.set_title("Regression: actual vs predicted (test)")
    files.append(_save(fig, out / "eval_rul_actual_vs_pred.png"))

    fig, ax = plt.subplots(figsize=(6, 4.4))
    for cid, g in cluster_df.groupby("cluster"):
        ax.scatter(g["temperature"], g["vibration"], s=6, alpha=.4, label=cluster_names[int(cid)])
    ax.set_xlabel("Temperature")
    ax.set_ylabel("Vibration")
    ax.set_title("K-Means clusters of operating patterns")
    ax.legend(markerscale=2, fontsize=8)
    files.append(_save(fig, out / "eval_kmeans_clusters.png"))
    return files
