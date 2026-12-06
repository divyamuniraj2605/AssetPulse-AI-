# 03 · System Architecture

![Architecture](diagrams/architecture.png)

| Layer | Implementation |
|-------|----------------|
| **Frontend** | React 18 SPA (Vite), react-router, recharts, axios; role-aware navigation; served by nginx (or by FastAPI when `FRONTEND_DIST` is set) |
| **Backend** | FastAPI, Pydantic v2; routers → services → database; JWT/RBAC dependencies (`deps.py`); access-log middleware; global error handler |
| **Database** | MongoDB (pymongo); `mongomock://` in-memory for demo/tests |
| **Data pipeline** | Pandas ETL (`app/etl`), PySpark demo script | 
| **ML** | scikit-learn models loaded from `joblib` artifacts; trained by `train_model.py` |
| **AI** | `app/ai`: prompts, LLM client (Anthropic API) with offline fallback, 10 read-only tools |
| **AWS** | EC2 + Docker Compose, S3, IAM, CloudWatch, SNS, Lambda, Secrets Manager, Budgets |

Request flow: Browser → nginx → `/api/*` → FastAPI router → service → MongoDB / ML artifacts / LLM → JSON.
Other diagrams: `diagrams/etl_flow.png`, `diagrams/ai_flow.png`, `diagrams/er_diagram.png`.
Repository layout is described in the root `README.md`.
