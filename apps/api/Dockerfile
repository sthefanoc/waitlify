FROM python:3.12-slim
WORKDIR /app/api
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY config config
COPY modules modules
USER 1000
