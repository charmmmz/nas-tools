FROM python:3.12-slim-bookworm
WORKDIR /worker
COPY requirements.txt ./
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir --only-binary=:all: -r requirements.txt \
    && install -d -m 0755 -o 65534 -g 65534 /run/row9-framing
COPY --chmod=0444 server.py siglip.py calibration.json ./
USER 65534:65534
ENTRYPOINT ["python", "-B", "server.py"]
