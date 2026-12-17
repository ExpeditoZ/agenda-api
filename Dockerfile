FROM python:3.12-slim

# PYTHONPATH: o comando alembic roda de /usr/local/bin e precisa achar o pacote app.
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app
WORKDIR /app

COPY pyproject.toml ./
RUN pip install --no-cache-dir .

COPY . .

# Roda como usuário sem privilégios.
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
# Aplica as migrações e sobe a API.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
