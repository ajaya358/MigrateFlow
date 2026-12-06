FROM python:3.12-slim AS dependencies
WORKDIR /build
COPY backend/requirements.txt backend/constraints.txt ./
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt -c constraints.txt

FROM python:3.12-slim
ENV PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN groupadd -g 10001 migration && useradd -u 10001 -g migration -M migration
WORKDIR /srv/backend
COPY --from=dependencies /install /usr/local
COPY backend/app ./app
COPY backend/mock_shc ./mock_shc
COPY data/input/patients.csv /srv/data/input/patients.csv
USER 10001:10001
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port \"${PORT:-8000}\" --no-access-log"]
