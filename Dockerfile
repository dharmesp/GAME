FROM python:3.12-slim
WORKDIR /app
COPY . .
ENV PYTHONUNBUFFERED=1 NO_BROWSER=1 DATA_DIR=/data PORT=8000 SEED_DATA=1
RUN mkdir -p /data
EXPOSE 8000
# Set the ADMIN_PIN secret (Fly dashboard → Secrets). PUBLIC_URL is optional: the server uses the address people open.
CMD ["python", "server.py"]
