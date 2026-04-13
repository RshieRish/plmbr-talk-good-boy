# Migrations

This hackathon build uses SQLAlchemy metadata creation for local and test execution.
For Neon Postgres deployment, point `DATABASE_URL` at Neon and replace metadata creation with Alembic migrations generated from `backend/app/models/__init__.py`.
