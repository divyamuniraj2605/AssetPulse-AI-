# 12 · The 20 Development Steps (guide §10) and where each deliverable is

| # | Activity | Deliverable | Location |
|---|----------|-------------|----------|
| 1 | Identify problem | Problem statement | `01_project_proposal.md` |
| 2 | Define objectives | Objectives | `01_project_proposal.md` |
| 3 | Identify users | User roles | `02_SRS.md` §1 |
| 4 | Define modules | Module specification | `02_SRS.md` §2, `03_system_architecture.md` |
| 5 | Design UI | Wireframes → implemented screens | `docs/screenshots/` (no separate hand-drawn wireframes were produced) |
| 6 | Design database | ER/model diagram | `04_database_design.md`, `diagrams/er_diagram.png` |
| 7 | Create GitHub repository | Repository | local git repo initialised; **push to GitHub is a team action** |
| 8 | Create React frontend | UI | `frontend/` |
| 9 | Develop login | Authentication | `backend/app/routers/auth.py`, `frontend/src/pages/Login.jsx` |
| 10 | Develop CRUD APIs | Backend | `backend/app/routers/` |
| 11 | Integrate database | Data storage | `backend/app/database`, doc 04 |
| 12 | Develop dashboard | Analytics | `Dashboard.jsx`, `analytics.py` |
| 13 | Create dataset | Dataset | `data/`, doc 05 |
| 14 | Perform ETL | Data pipeline | `backend/app/etl`, doc 08 |
| 15 | Perform EDA | Data analysis | `ml_models/eda.py`, `docs/figures/` |
| 16 | Train ML models | Trained models | `ml_models/artifacts/`, doc 06 |
| 17 | Integrate AI | AI features | `backend/app/ai`, doc 07 |
| 18 | Test application | Testing report | `11_testing_report.md` |
| 19 | Deploy on AWS | Cloud application | `deploy/aws/`, doc 09 (**not yet deployed**) |
| 20 | Present application | Demo and report | `13_demo_script.md`, `AssetPulse_AI_Final_Presentation.pptx`, `10_final_project_report.md` |

## Six-week schedule mapping (guide §9)
W1 planning/UI · W2 React · W3 FastAPI/DB/auth/CRUD/tests · W4 data engineering (dataset, CSV, ETL, Pandas, PySpark) · W5 EDA, regression, classification, clustering, AI integration · W6 Docker, AWS, S3, monitoring, testing, docs, presentation.
