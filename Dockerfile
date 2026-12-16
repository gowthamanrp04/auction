# Stage 1: build the React frontend
FROM node:20-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Flask + Socket.IO server that also serves the built frontend
FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=web /web/build ./frontend/build
# Railway supplies $PORT. Socket.IO needs exactly one eventlet worker.
CMD gunicorn --worker-class eventlet -w 1 -b 0.0.0.0:${PORT:-5000} app_v2:app
