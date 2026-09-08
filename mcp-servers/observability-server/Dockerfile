FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV OBSERVABILITY_MCP_HOST=0.0.0.0 \
    OBSERVABILITY_MCP_PORT=8003 \
    AUDIT_LOG_PATH=/data/audit.log
# Run as non-root; the /data audit-log volume must be writable by that user.
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /data \
    && chown appuser /data
USER appuser

EXPOSE 8003
CMD ["python", "server.py"]
