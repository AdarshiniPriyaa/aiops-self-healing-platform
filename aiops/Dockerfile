
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apk upgrade --no-cache

RUN addgroup -g 10001 appgroup \
    && adduser -D -H -u 10001 -G appgroup appuser

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=appuser:appgroup webhook.py .

USER 10001:10001

EXPOSE 9095

CMD ["gunicorn", "--bind", "0.0.0.0:9095", "--workers", "1", "--threads", "4", "--access-logfile", "-", "--error-logfile", "-", "webhook:app"]

