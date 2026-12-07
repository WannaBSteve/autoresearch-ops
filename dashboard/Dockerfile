FROM python:3.12-slim
WORKDIR /app
COPY ops.py /app/ops.py
COPY static /app/static
USER 10001:10001
ENV OPS_IN_CONTAINER=1
EXPOSE 8765
CMD ["python", "/app/ops.py", "--state-dir", "/state", "serve", "--bind", "0.0.0.0", "--port", "8765"]
