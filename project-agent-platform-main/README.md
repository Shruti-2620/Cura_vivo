# FastAPI Backend Template

<div align="center">
  <h1>🐍 FastAPI Backend Template</h1>
  <p><strong>A modular, production-ready REST API boilerplate</strong></p>
</div>

---

## 🛠️ Technology Stack

| Technology | Purpose |
|------------|---------|
| **FastAPI** | High-performance REST API |
| **SQLAlchemy 2.0** | Async ORM for PostgreSQL |
| **Pydantic V2** | Type-safe data validation |
| **Alembic** | Database migrations |

---

## 🏗️ Architecture Overview

The codebase follows a **Modular Router** pattern to ensure scalability and separation of concerns:

```
app/
├── api/
│   ├── app.py                    # Main FastAPI Application & Lifespan
│   └── auth/                     # Authentication routers
├── database/
│   ├── database.py               # Async DB connection
│   └── models.py                 # SQLAlchemy 2.0 Models
└── schemas/                      # Pydantic schemas (formerly types)
```

---

## 🚀 Quick Start

```bash
# 1. Clone & Enter
cd backend

# 2. Virtual Environment
python -m venv venv
venv\Scripts\activate

# 3. Install Dependencies
pip install -r requirements.txt

# 4. Configure Environment
cp .env.example .env

# 5. Run Server
uvicorn main:app --reload
```

---

## 📡 API Documentation

Access the interactive documentation:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
