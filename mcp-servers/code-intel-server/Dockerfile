# NOTE: the build context is the REPO ROOT, not this directory:
#   docker build -f mcp-servers/code-intel-server/Dockerfile -t gambit-code-intel-server .
# This server imports `code_intel` from code-intel-service/, which must be inside
# the build context to be COPYable — hence the wider context than the sibling servers.
# Because the context is the repo root, the exclusions live in the repo-root
# .dockerignore — the only location both BuildKit and the legacy builder honor.
# A .dockerignore in this directory is outside the context and would be ignored.
FROM python:3.12-slim

WORKDIR /app

# Engine first: it changes less often than the server, so this layer caches well.
COPY code-intel-service/ /engine/
RUN pip install --no-cache-dir /engine

COPY mcp-servers/code-intel-server/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# node + eslint for JS/TS analysis. The engine ships its own flat config, so no
# dependency tree from an analyzed project is ever installed.
RUN apt-get update \
    && apt-get install -y --no-install-recommends nodejs npm \
    && npm install -g eslint@9 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

COPY mcp-servers/code-intel-server/ .

ENV CODE_INTEL_MCP_HOST=0.0.0.0 \
    CODE_INTEL_MCP_PORT=8002 \
    AUDIT_LOG_PATH=/data/audit.log \
    TARGET_REPO_DIR=/workspace
# Run as non-root; the /data audit-log volume must be writable by that user.
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /data /workspace \
    && chown appuser /data
USER appuser

EXPOSE 8002
CMD ["python", "server.py"]
