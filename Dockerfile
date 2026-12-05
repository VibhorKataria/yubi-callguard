FROM python:3.13.1-slim-bookworm@sha256:031ebf3cde9f3719d2db385233bcb18df5162038e9cda20e64e08f49f4b47a2f
WORKDIR /app
COPY . .
RUN python -m unittest discover -s tests -v
RUN mkdir -p /app/runtime && chown 10001:10001 /app/runtime
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "src", "serve", "--host", "0.0.0.0"]
