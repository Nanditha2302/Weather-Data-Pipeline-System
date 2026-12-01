FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir requests
COPY . .
RUN useradd -m weather && chown -R weather /app
USER weather
VOLUME ["/app/database", "/app/logs", "/app/reports"]
HEALTHCHECK --interval=5m --timeout=20s CMD python -m src.main health || exit 1
CMD ["python", "-m", "src.main", "schedule"]
