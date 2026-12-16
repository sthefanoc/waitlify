FROM node:24-slim AS web
WORKDIR /web
COPY apps/web/package*.json ./
RUN npm ci
COPY apps/web/ .
RUN npm run build

FROM python:3.12-slim
WORKDIR /app/api
COPY apps/api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY apps/api/manage.py .
COPY apps/api/config config
COPY apps/api/modules modules
COPY --from=web /web/dist /app/web/dist
USER 10001
CMD ["gunicorn","config.wsgi","--no-control-socket","--bind","0.0.0.0:8000","--workers","2","--threads","4","--limit-request-line","4094"]
