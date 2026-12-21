# Web front end container (service_app in docker-compose.yml)
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 HOST=0.0.0.0
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py auth.py ./
COPY templates ./templates
EXPOSE 8000
CMD ["python", "app.py"]
