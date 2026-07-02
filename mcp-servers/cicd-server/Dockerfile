FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV CICD_MCP_HOST=0.0.0.0 \
    CICD_MCP_PORT=8001 \
    AUDIT_LOG_PATH=/data/audit.log
RUN mkdir -p /data

EXPOSE 8001
CMD ["python", "server.py"]
