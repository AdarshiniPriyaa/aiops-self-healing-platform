
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_VERSION=1.0.1 \
    ENABLE_FAILURE_SIMULATION=false

WORKDIR /app

# Apply available OS security updates
RUN apk upgrade --no-cache

# Create non-root application user
RUN addgroup -g 10001 appgroup \
    && adduser -D -H -u 10001 -G appgroup appuser

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=appuser:appgroup app.py .

USER 10001:10001

EXPOSE 8080

CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "1", "--threads", "4", "--access-logfile", "-", "--error-logfile", "-", "app:app"]
