# 13 · Live Demo Script and Checklist (guide §13)

Start: `docker compose up --build` (see README) or `cd backend && uvicorn app.main:app` with `FRONTEND_DIST=../frontend/dist`.
Credentials: admin@assetpulse.local / Admin@123 · manager@assetpulse.local / Manager@123 · tech1@assetpulse.local / Tech@1234. **Change before any public deployment.**

| # | Guide checklist item | What to do | Page / file | Done |
|---|----------------------|-----------|-------------|------|
| 1 | Login | Sign in as admin; show wrong-password error | /login | ☐ |
| 2 | Role-based access | Compare admin vs technician menus; technician sees only own tasks, cannot open Users | /users | ☐ |
| 3 | CRUD | Create, edit, delete an asset and a maintenance task | /assets, /maintenance | ☐ |
| 4 | React dashboard | KPIs, charts | / | ☐ |
| 5 | Upload CSV | Upload `data/sample/sensor_readings.csv` | /data | ☐ |
| 6 | ETL processing | Show the ETL report counters | /data | ☐ |
| 7 | Pandas cleaning | Run raw file through ETL; show 41 dups / 16 glitches / 346 filled; code `app/etl/transform.py` | /data | ☐ |
| 8 | PySpark | `cd backend && python scripts/pyspark_demo.py --rows 500000`; show summary JSON | terminal | ☐ |
| 9 | Trained ML model | Show artifacts + metadata | /predictions | ☐ |
| 10 | Live ML prediction | Use "Worn-looking" preset → Predict | /predictions | ☐ |
| 11 | Evaluation metrics | RF MAE 7.708 / R² 0.919; LR acc 0.897; confusion matrix; silhouette | /predictions | ☐ |
| 12 | AI chat assistant | "Which machines are critical?" | /assistant | ☐ |
| 13 | AI report | Generate fleet summary | /reports | ☐ |
| 14 | AI content generation | Asset page → AI recommendation | /assets/AST-xxx | ☐ |
| 15 | AWS deployment | Show running stack and public URL (after deploying) | AWS console | ☐ |
| 16 | S3 storage | Show uploaded object under `uploads/` | S3 | ☐ |
| 17 | CloudWatch | Log groups, alarms | CloudWatch | ☐ |
| 18 | Explain architecture | `docs/diagrams/architecture.png` | | ☐ |
| 19 | Member contributions | Fill the table below | | ☐ |

## Team contribution (fill in)
| Member | Roll no. | Contribution |
|--------|----------|--------------|
| | | |

## Talking points / likely questions
- Why group split by machine? Prevents leakage between near-identical rows of the same machine.
- Why is Pandas faster than Spark here? Single machine, small data; Spark wins at scale.
- Why Logistic Regression over RF? Chosen on cross-validation; test scores are within 0.003 F1.
- What if the LLM is unavailable? Offline grounded mode.
- Is the data real? No, synthetic; stated in every relevant screen and document.
