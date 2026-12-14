FROM python:3.13.18-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_ROOT_USER_ACTION=ignore

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --uid 1000 --no-create-home --shell /usr/sbin/nologin tasmeter \
    && mkdir /data \
    && chown tasmeter:tasmeter /data

COPY LICENSE ./
COPY tasmeter ./tasmeter

USER tasmeter
VOLUME /data
EXPOSE 1883 5000

# Default command runs the web dashboard; the collector overrides it in docker-compose.yaml.
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--no-control-socket", "tasmeter.web:app"]
