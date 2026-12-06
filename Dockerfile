FROM python:3.12-slim AS dependencies
WORKDIR /build
COPY backend/requirements-cli.txt backend/constraints.txt ./
RUN pip install --no-cache-dir --prefix=/install -r requirements-cli.txt -c constraints.txt

FROM python:3.12-slim
ENV PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    CSV_PATH=/data/patients.csv OUTPUT_DIR=/output
RUN groupadd -g 10001 migration && useradd -u 10001 -g migration -M migration \
    && install -d -o migration -g migration -m 0700 /output
WORKDIR /srv/backend
COPY --from=dependencies /install /usr/local
COPY backend/app ./app
COPY data/input/patients.csv /data/patients.csv
USER 10001:10001
ENTRYPOINT ["python", "-m", "app.cli"]
