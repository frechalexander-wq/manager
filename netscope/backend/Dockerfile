FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
      nmap iputils-ping snmp snmp-mibs-downloader openssh-client \
      iperf3 krb5-user libkrb5-dev gcc postgresql-client \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml ./
RUN pip install --no-cache-dir -e .
COPY . .

EXPOSE 8080
CMD ["uvicorn", "netscope.main:app", "--host", "0.0.0.0", "--port", "8080"]
