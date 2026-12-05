FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npx vite build

FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY baliza ./baliza
COPY data ./data
COPY docs/ux/baliza-ux.json ./docs/ux/baliza-ux.json
RUN pip install --no-cache-dir -e .
COPY --from=web /web/dist ./web/dist
EXPOSE 8000
CMD ["uvicorn", "baliza.api:app", "--host", "0.0.0.0", "--port", "8000"]
