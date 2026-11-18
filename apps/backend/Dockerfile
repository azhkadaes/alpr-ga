FROM python:3.12-slim AS runtime
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY alembic.ini ./
COPY migrations ./migrations
COPY app ./app
RUN groupadd --gid 10001 alpr && useradd --uid 10001 --gid alpr --no-create-home alpr \
    && mkdir -p /app/data/snapshots && chown -R alpr:alpr /app/data
USER alpr
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM python:3.12-slim AS tests
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY alembic.ini pytest.ini ./
COPY migrations ./migrations
COPY app ./app
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
