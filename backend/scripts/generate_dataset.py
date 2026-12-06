"""Generate the SYNTHETIC datasets used by AssetPulse AI.

Two groups of files are produced (everything is synthetic - no real machine data):

1. data/raw/predictive_maintenance_raw.csv
   Run-to-failure histories of 40 simulated machines (~8,000 daily records).
   Used to train/evaluate the ML models. Deliberately contains data-quality
   problems (missing values, duplicate rows, sensor glitches) so that the ETL
   pipeline has real work to do.

2. data/sample/{assets,sensor_readings,maintenance_records}.csv
   A small "live fleet" of 15 machines whose histories stop at different points
   of their life, so the demo dashboard shows Healthy / Warning / Critical
   machines. This is what the seed script loads into MongoDB.

Run:  python backend/scripts/generate_dataset.py
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
SAMPLE_DIR = ROOT / "data" / "sample"

SEED = 42
END_DATE = date(2026, 12, 4)  # last day of the demo fleet's history

# Baseline sensor values per machine type (small offsets between types)
MACHINE_TYPES = {
    "Centrifugal Pump": dict(temp=62, vib=2.0, press=85, rpm=2900, cur=14.0),
    "Electric Motor": dict(temp=66, vib=1.8, press=80, rpm=2950, cur=15.5),
    "Air Compressor": dict(temp=68, vib=2.2, press=88, rpm=2850, cur=15.0),
    "CNC Spindle": dict(temp=60, vib=1.7, press=82, rpm=2980, cur=13.5),
    "Conveyor Drive": dict(temp=63, vib=2.1, press=84, rpm=2900, cur=14.5),
    "Cooling Fan": dict(temp=59, vib=1.9, press=81, rpm=2920, cur=13.0),
}
MANUFACTURERS = ["Helix Dynamics", "Orion Fluidworks", "Vertex Drives", "Cobalt Compression", "Nimbus Cooling"]
LOCATIONS = ["Plant A - Line 1", "Plant A - Line 2", "Plant B - Utility Room", "Plant B - Line 3", "Warehouse - Dock 2"]
FAULTS = {
    "Bearing wear": "Abnormal vibration and noise reported near the drive end bearing",
    "Overheating": "Operating temperature rising above the usual range",
    "Lubrication": "Lubricant level low / lubricant degraded",
    "Misalignment": "Shaft or coupling misalignment suspected",
    "Electrical": "Motor current fluctuations observed",
    "Seal leak": "Minor leakage detected at the seal",
    "Imbalance": "Rotor imbalance causing vibration",
}


def simulate_machine(rng: np.random.Generator, machine_type: str, life: int, upto: int | None = None) -> pd.DataFrame:
    """Simulate daily sensor readings for one machine until failure (or `upto` days)."""
    base = MACHINE_TYPES[machine_type]
    sens = rng.uniform(0.85, 1.15)          # how strongly this machine degrades
    mode = rng.choice(["bearing", "thermal", "mixed"])  # dominant fault mode
    vib_w, temp_w = {"bearing": (1.4, 0.8), "thermal": (0.8, 1.4), "mixed": (1.0, 1.0)}[mode]
    offsets = dict(
        temp=rng.normal(0, 1.5), vib=rng.normal(0, 0.12), press=rng.normal(0, 1.5),
        rpm=rng.normal(0, 12), cur=rng.normal(0, 0.4),
    )
    n = life if upto is None else min(life, upto + 1)
    t = np.arange(n)
    d = t / life
    wear = (d ** 2.0) * sens
    df = pd.DataFrame({
        "temperature": base["temp"] + offsets["temp"] + 24 * wear * temp_w + rng.normal(0, 1.6, n),
        "vibration": base["vib"] + offsets["vib"] + 4.2 * wear * vib_w + rng.normal(0, 0.30, n),
        "pressure": base["press"] + offsets["press"] - 13 * wear + rng.normal(0, 1.7, n),
        "rotational_speed": base["rpm"] + offsets["rpm"] - 110 * wear + rng.normal(0, 17, n),
        "current": base["cur"] + offsets["cur"] + 6.5 * wear + rng.normal(0, 0.55, n),
    })
    df["operating_hours"] = (t * 20 + rng.normal(0, 4, n)).clip(min=0).round(1)  # hours since last overhaul
    df["rul_days"] = life - t
    return df


def build_training_dataset(rng: np.random.Generator) -> pd.DataFrame:
    frames = []
    types = list(MACHINE_TYPES)
    for i in range(1, 41):
        life = int(rng.integers(140, 261))
        mtype = types[(i - 1) % len(types)]
        df = simulate_machine(rng, mtype, life)
        start = date(2024, 1, 1) + timedelta(days=int(rng.integers(0, 200)))
        df.insert(0, "timestamp", [(start + timedelta(days=int(k))).isoformat() for k in range(len(df))])
        df.insert(0, "asset_id", f"TRN-{i:03d}")
        frames.append(df)
    data = pd.concat(frames, ignore_index=True)
    sensors = ["temperature", "vibration", "pressure", "rotational_speed", "current"]
    data[sensors + ["operating_hours"]] = data[sensors + ["operating_hours"]].round(2)

    # ---- inject realistic data-quality problems (for the ETL demo) ----
    n = len(data)
    for col in sensors:                                   # ~0.8% missing per sensor
        idx = rng.choice(n, size=int(n * 0.008), replace=False)
        data.loc[idx, col] = np.nan
    glitch_idx = rng.choice(n, size=int(n * 0.002), replace=False)   # sensor glitches
    data.loc[glitch_idx, "vibration"] = 9999.0
    dup_idx = rng.choice(n, size=int(n * 0.005), replace=False)      # duplicate rows
    data = pd.concat([data, data.loc[dup_idx]], ignore_index=True)
    return data.sample(frac=1.0, random_state=SEED).sort_values(["asset_id", "timestamp"]).reset_index(drop=True)


def build_fleet(rng: np.random.Generator):
    fracs = [0.15, 0.30, 0.45, 0.50, 0.55, 0.62, 0.70, 0.80, 0.84, 0.88, 0.92, 0.95, 0.97, 0.35, 0.25]
    names = {
        "Centrifugal Pump": "Pump", "Electric Motor": "Motor", "Air Compressor": "Compressor",
        "CNC Spindle": "Spindle", "Conveyor Drive": "Conveyor", "Cooling Fan": "Fan",
    }
    types = list(MACHINE_TYPES)
    assets, readings = [], []
    for i, frac in enumerate(fracs, start=1):
        mtype = types[(i - 1) % len(types)]
        life = int(rng.integers(150, 261))
        t_end = int(frac * life)
        df = simulate_machine(rng, mtype, life, upto=t_end)
        aid = f"AST-{i:03d}"
        last = len(df) - 1
        df.insert(0, "timestamp", [(END_DATE - timedelta(days=last - k)).isoformat() for k in range(len(df))])
        df.insert(0, "asset_id", aid)
        readings.append(df.drop(columns=["rul_days"]))  # real fleets do not know their RUL
        status = "active"
        if i == 6:
            status = "under_maintenance"
        if i == 15:
            status = "inactive"
        assets.append(dict(
            asset_id=aid,
            asset_name=f"{names[mtype]} {['P','M','C','S','V','F'][(i-1)%6]}-{100+i}",
            machine_type=mtype,
            manufacturer=MANUFACTURERS[(i - 1) % len(MANUFACTURERS)],
            location=LOCATIONS[(i - 1) % len(LOCATIONS)],
            installation_date=(date(2018, 1, 1) + timedelta(days=int(rng.integers(0, 2200)))).isoformat(),
            status=status,
        ))
    readings_df = pd.concat(readings, ignore_index=True).round(2)
    return pd.DataFrame(assets), readings_df


def build_maintenance(rng: np.random.Generator, assets: pd.DataFrame) -> pd.DataFrame:
    techs = ["tech1@assetpulse.local", "tech2@assetpulse.local"]
    fault_names = list(FAULTS)
    rows, counter = [], 1
    for _, a in assets.iterrows():
        # historical (completed) work during 2026
        for _ in range(int(rng.integers(2, 5))):
            fault = fault_names[int(rng.integers(0, len(fault_names)))]
            sched = date(2026, 1, 5) + timedelta(days=int(rng.integers(0, 300)))
            dur = int(rng.integers(0, 4))
            rows.append(dict(
                maintenance_id=f"MNT-{counter:04d}", asset_id=a.asset_id, issue=FAULTS[fault],
                fault_category=fault, priority=str(rng.choice(["low", "medium", "high"], p=[.35, .45, .2])),
                status="completed", assigned_technician=str(rng.choice(techs)),
                scheduled_date=sched.isoformat(), completion_date=(sched + timedelta(days=dur)).isoformat(),
                action_taken=f"Inspected and resolved: {fault.lower()}",
                cost=int(rng.integers(40, 900)) * 10, downtime_hours=round(float(rng.uniform(1, 18)), 1),
            ))
            counter += 1
    # open work for machines that are deteriorating (matches the last asset numbers)
    open_defs = [
        ("AST-013", "Overheating", "critical", "in_progress", date(2026, 12, 3)),
        ("AST-012", "Bearing wear", "high", "open", date(2026, 12, 8)),
        ("AST-011", "Imbalance", "high", "open", date(2026, 11, 28)),   # overdue on purpose
        ("AST-010", "Lubrication", "medium", "open", date(2026, 12, 12)),
        ("AST-006", "Seal leak", "medium", "in_progress", date(2026, 12, 2)),
        ("AST-009", "Electrical", "medium", "open", date(2026, 12, 15)),
    ]
    for aid, fault, prio, status, sched in open_defs:
        rows.append(dict(
            maintenance_id=f"MNT-{counter:04d}", asset_id=aid, issue=FAULTS[fault], fault_category=fault,
            priority=prio, status=status, assigned_technician=str(rng.choice(techs)),
            scheduled_date=sched.isoformat(), completion_date="", action_taken="", cost="", downtime_hours="",
        ))
        counter += 1
    return pd.DataFrame(rows)


def main() -> None:
    rng = np.random.default_rng(SEED)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)

    training = build_training_dataset(rng)
    training.to_csv(RAW_DIR / "predictive_maintenance_raw.csv", index=False)

    assets, readings = build_fleet(rng)
    maintenance = build_maintenance(rng, assets)
    assets.to_csv(SAMPLE_DIR / "assets.csv", index=False)
    readings.to_csv(SAMPLE_DIR / "sensor_readings.csv", index=False)
    maintenance.to_csv(SAMPLE_DIR / "maintenance_records.csv", index=False)

    print(f"training raw rows : {len(training):,}  ({training.asset_id.nunique()} machines)")
    print(f"fleet assets      : {len(assets)}")
    print(f"fleet readings    : {len(readings):,}")
    print(f"maintenance rows  : {len(maintenance)}")


if __name__ == "__main__":
    main()
