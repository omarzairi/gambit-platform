FROM python:3.12-slim

# ---- Terraform CLI ----
ARG TERRAFORM_VERSION=1.9.8
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl unzip ca-certificates \
    && curl -fsSL "https://releases.hashicorp.com/terraform/${TERRAFORM_VERSION}/terraform_${TERRAFORM_VERSION}_linux_amd64.zip" -o /tmp/tf.zip \
    && unzip /tmp/tf.zip -d /usr/local/bin \
    && rm /tmp/tf.zip \
    && apt-get purge -y unzip \
    && apt-get autoremove -y \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Terraform environments are mounted here by docker-compose; audit log to a volume.
ENV INFRA_DIR=/infra \
    AUDIT_LOG_PATH=/data/audit.log \
    MCP_INFRA_HOST=0.0.0.0 \
    MCP_INFRA_PORT=8000
RUN mkdir -p /data

EXPOSE 8000
CMD ["python", "server.py"]
