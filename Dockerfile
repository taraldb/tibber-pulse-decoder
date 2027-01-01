# The public Docker image. The HA app builds from tibber_pulse_decoder/Dockerfile instead;
# both use the same pulse_decoder.py.
FROM python:3.12-slim

LABEL org.opencontainers.image.source="https://github.com/taraldb/tibber-pulse-decoder"

WORKDIR /app

COPY tibber_pulse_decoder/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY tibber_pulse_decoder/pulse_decoder.py .

# unbuffered so `docker logs` shows output promptly
ENV PYTHONUNBUFFERED=1

USER nobody

CMD ["python", "pulse_decoder.py"]
