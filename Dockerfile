FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SELFLEARNER_HOST=0.0.0.0 \
    SELFLEARNER_PORT=8091 \
    SELFLEARNER_DATA_DIR=/data

RUN apt-get update \
    && apt-get install -y --no-install-recommends zstd \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 selflearner \
    && useradd --uid 10001 --gid 10001 --create-home --shell /usr/sbin/nologin selflearner \
    && mkdir -p /app /data/user /data/decks /data/config /data/audio \
    && chown -R selflearner:selflearner /app /data

WORKDIR /app

COPY --chown=selflearner:selflearner \
    sync_server.py \
    manage_user.py \
    audio_db.py \
    import_training_list.py \
    safe_xml.py \
    /app/

USER selflearner

EXPOSE 8091

VOLUME ["/data"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python3", "-c", "import http.client, os, sys; c = http.client.HTTPConnection('127.0.0.1', int(os.environ.get('SELFLEARNER_PORT', '8091')), timeout=3); c.request('GET', '/healthz'); r = c.getresponse(); sys.exit(0 if r.status == 200 else 1)"]

CMD ["python3", "/app/sync_server.py"]
