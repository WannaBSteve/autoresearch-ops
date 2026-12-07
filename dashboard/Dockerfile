FROM ghcr.io/astral-sh/uv:python3.12-alpine@sha256:759973db04888b33bd504f59f4303938baad39689a7591348d15ec3da1f3bbda
WORKDIR /app
COPY ops.py /app/ops.py
COPY nirvana_research.py /app/nirvana_research.py
COPY static /app/static
USER 10001:10001
ENV OPS_IN_CONTAINER=1
EXPOSE 8765
CMD ["python", "/app/ops.py", "--state-dir", "/state", "serve", "--bind", "0.0.0.0", "--port", "8765"]
