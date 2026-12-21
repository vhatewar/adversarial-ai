# Web front end container (service_app in docker-compose.yml)
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 HOST=0.0.0.0
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Unprivileged user; uploads/ must be writable by it
RUN useradd --uid 1000 --no-create-home --shell /usr/sbin/nologin web \
 && mkdir -p /app/uploads && chown web /app/uploads
COPY --chown=web app.py auth.py ./
COPY --chown=web templates ./templates
USER web

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/heartbeat', timeout=3).status == 200 else 1)"
CMD ["python", "app.py"]
