FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY server.py ./
COPY core ./core
COPY web ./web

RUN mkdir -p /app/data

ENV PORT=8080
ENV HOST=0.0.0.0
ENV WARMPATH_DB_PATH=/app/data/warmpath_cache.db

EXPOSE 8080

CMD ["python3", "server.py"]
