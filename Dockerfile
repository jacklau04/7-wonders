FROM python:3.13-slim-bookworm@sha256:e7eb637a371cde6969075753238611dfda78dc9eeea4b5790708ebf4f1addee7

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN install -d -m 0700 -o 10001 -g 10001 /app/data/family
COPY vendor/ vendor/
COPY public/ public/
COPY accounts.py agents.py neural.py neural.bin table.py server.py ./

USER 10001:10001
EXPOSE 4174
STOPSIGNAL SIGINT
HEALTHCHECK --interval=15s --timeout=5s --start-period=5s --retries=3 \
    CMD ["python", "-S", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:4174/healthz',timeout=3).close()"]
CMD ["python", "-S", "server.py", "--lan", "--port", "4174"]
