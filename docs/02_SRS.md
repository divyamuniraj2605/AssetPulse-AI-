# 02 · Software Requirements Specification

## 1. User roles
| Role | Rights |
|------|--------|
| admin | everything, incl. users, ML retraining, delete assets/tasks |
| manager | create/edit assets and tasks, upload data, run predictions for all assets, generate reports |
| technician | view assets, add readings, update only own assigned tasks, run per-asset prediction/recommendation, use assistant, generate reports; sees only tasks assigned to them. Uploads and 'predict all' are admin/manager only |

## 2. Functional requirements
| ID | Requirement |
|----|-------------|
| FR1 | Login with e-mail/password; JWT session; logout; `/me` |
| FR2 | Brute-force lockout after 5 failures in 300 s |
| FR3 | Role-based access on every endpoint and in navigation |
| FR4 | Asset CRUD with search, filter, pagination |
| FR5 | Add/list sensor readings per asset (validated ranges) |
| FR6 | Maintenance task CRUD (priority, status, technician, cost, downtime) |
| FR7 | Dashboard: fleet KPIs, condition distribution, monthly activity, trend |
| FR8 | CSV upload with template, ETL, per-run report |
| FR9 | ML what-if prediction and per-asset stored prediction with history |
| FR10 | Model evaluation page (metrics, confusion matrix, clusters, limitations) |
| FR11 | AI chat assistant over fleet data |
| FR12 | AI recommendation per asset |
| FR13 | AI report generation, view, download |
| FR14 | User administration (admin) |
| FR15 | Analytics (fault categories, downtime by asset) |
| FR16 | Admin can retrain models |

## 3. Non-functional requirements
| ID | Requirement | How addressed |
|----|-------------|---------------|
| NFR1 Security | hashed passwords, JWT, RBAC, no secrets in repo, DB not public | bcrypt, env/Secrets Manager, internal network |
| NFR2 Performance | typical API call < 1 s on demo data | measured informally only |
| NFR3 Usability | responsive UI down to phone width | screenshot 15 |
| NFR4 Reliability | works offline from LLM | fallback engine |
| NFR5 Maintainability | layered code, 56 automated tests (77 % coverage) | routers/services/models |
| NFR6 Portability | runs with in-memory DB, Docker, or AWS | `MONGO_URI` switch |
| NFR7 Observability | structured logs, CloudWatch alarms | JSON logging |
| NFR8 Responsible AI | disclaimers, grounding, allow-listed tools | doc 07 |

## 4. System requirements
Development: Python 3.12, Node 20+, optional Java 17 for PySpark. Runtime: 2 vCPU / 2 GB RAM (t3.small), Docker 24+, modern browser.

## 5. Constraints and assumptions
Synthetic data; single-site deployment; English UI; demo credentials must be changed before any real use.
