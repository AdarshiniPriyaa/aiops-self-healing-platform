FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/home/appuser

WORKDIR /app

RUN apk upgrade --no-cache \
    && apk add --no-cache ca-certificates

RUN addgroup -g 10001 appgroup \
    && adduser -D -u 10001 -G appgroup appuser

RUN mkdir -p /home/appuser/.config/k8sgpt \
    && chown -R 10001:10001 /home/appuser

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY bin/k8sgpt /usr/local/bin/k8sgpt

RUN chmod 755 /usr/local/bin/k8sgpt

COPY --chown=appuser:appgroup webhook.py diagnostics.py remediation.py .

COPY --chown=appuser:appgroup entrypoint.sh /app/entrypoint.sh

RUN chmod 755 /app/entrypoint.sh

USER 10001:10001

EXPOSE 9095

ENTRYPOINT ["/app/entrypoint.sh"]

CMD ["gunicorn", "--bind", "0.0.0.0:9095", "--workers", "1", "--threads", "4", "--access-logfile", "-", "--error-logfile", "-", "webhook:app"]
