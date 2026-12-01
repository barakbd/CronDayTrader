FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

LABEL org.opencontainers.image.source="https://github.com/barakbd/CronDayTrader"

WORKDIR /opt/crondaytrader

COPY requirements.txt .
RUN python -m pip install --upgrade pip \
    && python -m pip install -r requirements.txt

# Application code is intentionally supplied by the checked-out repository
# at runtime; this image contains only Python and its dependencies.
CMD ["python"]
