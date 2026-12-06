---
title: "AssetPulse AI – Intelligent Predictive Maintenance & Asset Management System"
subtitle: "Final Project Report – B.Tech ECE Capstone, Alliance University"
---

# 1. Introduction
AssetPulse AI is a full-stack intelligent application that helps maintenance teams register industrial assets, ingest and clean sensor data, predict equipment health with machine learning, and get grounded generative-AI assistance. It follows the group-project guide: React frontend, FastAPI backend, MongoDB, ETL (Pandas and PySpark), machine learning, generative AI, Docker and AWS.

# 2. Problem statement
Plants react to failures instead of anticipating them; sensor data is scattered and unused; managers lack a single view of risk. See `01_project_proposal.md`.

# 3. Objectives
Secure CRUD for assets/readings/maintenance; ETL pipeline; regression, classification and clustering models; three AI features with responsible-AI controls; cloud-ready deployment; documentation and tests.

# 4. Architecture
![System architecture](diagrams/architecture.png)

React SPA → FastAPI (routers, services) → MongoDB; ML artifacts loaded in-process; LLM client with offline fallback; AWS: EC2/Docker, S3, CloudWatch, Lambda, IAM, Secrets Manager. Details: `03_system_architecture.md`, `04_database_design.md`.

![Document model](diagrams/er_diagram.png)

# 5. Implementation
**Backend:** 9 routers, ~50 endpoints, JWT + bcrypt, roles admin/manager/technician, lockout after 5 failures. **Frontend:** 11 pages, role-aware navigation, responsive layout. **Data engineering:** Pandas ETL (dedupe, range validation, imputation, outlier flags, daily aggregates), PySpark demo on 2 M rows. **ML:** scikit-learn. **AI:** prompts + tools. **DevOps:** Docker, Compose, CloudFormation, Lambda.

![ETL flow](diagrams/etl_flow.png)

# 6. Screenshots
![Login](screenshots/01_login.png)

![Dashboard](screenshots/02_dashboard.png)

![Assets](screenshots/03_assets.png)

![Asset detail](screenshots/05_asset_detail.png)

![CSV upload and ETL](screenshots/06_data_upload_etl.png)

![ML prediction](screenshots/07_ml_prediction.png)

![Maintenance](screenshots/08_maintenance.png)

![AI assistant](screenshots/10_ai_assistant.png)

![AI report](screenshots/11_ai_report.png)

![Analytics](screenshots/12_analytics.png)

![Users (admin)](screenshots/13_users.png)

![Technician view](screenshots/14_technician_view.png)

![Mobile dashboard](screenshots/15_mobile_dashboard.png)

# 7. Testing
56 automated tests pass (77 % coverage); Playwright smoke/screenshot run; cfn-lint clean. Not tested: Docker build, AWS deployment, live LLM, real MongoDB. See `11_testing_report.md`.

# 8. ML results
Held-out test on 8 unseen machines. Regression: Random Forest MAE 7.708 days, RMSE 11.177, R² 0.919 (mean baseline MAE 34.985). Classification: Logistic Regression accuracy 0.8971, macro-F1 0.8171 (Random Forest 0.8919 / 0.8193). Clustering: K-Means k=3, silhouette 0.3104 (k=2 scores 0.4506).

![Confusion matrix](figures/eval_confusion_matrix.png)

![RUL actual vs predicted](figures/eval_rul_actual_vs_pred.png)

![K-Means clusters](figures/eval_kmeans_clusters.png)

Data are synthetic; scores show the pipeline works, not real-world accuracy. See `06_ml_documentation.md`.

# 9. AI features
Chat assistant (few-shot router + role/context answer), per-asset recommendations (role-based, zero-shot), report generator (context-based). Offline fallback without an API key; disclaimers and read-only allow-listed tools. See `07_ai_documentation.md`.

# 10. Cloud deployment
CloudFormation stack (S3, least-privilege IAM role, security group, EC2 with Docker Compose, CloudWatch logs/alarms, SNS), Lambda CSV validator, Secrets Manager, budget script. **Status: authored and linted, not yet deployed**; the team must deploy and add console screenshots. See `09_aws_documentation.md`.

# 11. Conclusion
The project delivers every software component the guide lists and demonstrates the full journey from data to prediction to AI explanation. Limitations: synthetic data, capped RUL, Pandas outperforming Spark at this scale, undeployed AWS assets, untested live-LLM path. Future work: real plant data, time-series models, streaming ingestion, HTTPS with a domain, CI/CD.

# Team and contributions
_(to be completed by the team)_
