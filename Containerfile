# Multi-stage Containerfile for Auron Procurement Intelligence Platform

# --- Stage 1: Rust Core ---
FROM rust:1.82-slim AS rust-core-builder
WORKDIR /app/rust-core
COPY rust-core/Cargo.toml rust-core/Cargo.lock* ./
COPY rust-core/src ./src
RUN cargo build --release

FROM debian:bookworm-slim AS rust-core
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=rust-core-builder /app/rust-core/target/release/rust-core /usr/local/bin/rust-core
EXPOSE 8080
CMD ["rust-core"]

# --- Stage 2: Python Backend (FastAPI + FastMCP) ---
FROM python:3.12-slim AS backend
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends build-essential curl && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

# --- Stage 3: Next.js Frontend ---
FROM node:20-alpine AS frontend
WORKDIR /app
COPY frontend/package*.json ./
RUN npm ci || npm install
COPY frontend/ ./
RUN npm run build
EXPOSE 3000
CMD ["npm", "run", "start"]
