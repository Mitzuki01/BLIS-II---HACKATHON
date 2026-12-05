FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY baliza ./baliza
COPY data ./data
COPY docs/ux/baliza-ux.json ./docs/ux/baliza-ux.json
RUN pip install --no-cache-dir -e .
EXPOSE 8000
CMD ["uvicorn", "baliza.api:app", "--host", "0.0.0.0", "--port", "8000"]
