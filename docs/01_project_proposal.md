# 01 · Project Proposal

**Project name:** AssetPulse AI – Intelligent Predictive Maintenance & Asset Management System
**Team:** _(fill in names, roll numbers, guide)_ · Alliance University, B.Tech ECE capstone
The original proposal is in `docs/AssetPulse_AI_Project_Proposal_original.pdf`.

## Problem statement
Industrial plants track machines in spreadsheets and fix them after they break. Unplanned downtime is costly,
sensor data is unused, and managers cannot easily see which asset needs attention first.

## Objectives
1. Central, role-secured register of assets, sensor readings and maintenance work (CRUD).
2. ETL pipeline that cleans uploaded sensor CSVs (Pandas) and a PySpark demo for large volumes.
3. ML: estimate remaining useful life, classify Healthy/Warning/Critical, cluster operating patterns.
4. Generative AI: chat assistant, maintenance recommendations, executive report generator – grounded and reviewed by humans.
5. Deploy on AWS with Docker, S3, CloudWatch, IAM, Lambda, secrets and budget control.

## Scope
In: web app, API, dataset, ETL, 3 ML components, 3 AI features, AWS deployment assets, documentation, tests.
Out: live sensor streaming/IoT gateway, real plant data, mobile app, multi-tenant billing, safety-certified decisions.

## Target users
Admin (users, data, retraining), Maintenance Manager (assets, planning, reports), Technician (assigned tasks, readings).

## Technologies
React 18 + Vite · FastAPI · MongoDB · Pandas, PySpark · scikit-learn · Anthropic API (offline fallback) · Docker/Compose · AWS (EC2, S3, IAM, CloudWatch, Lambda, Secrets Manager, Budgets) · pytest, Playwright · Git/GitHub.
