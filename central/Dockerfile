FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

RUN useradd --create-home appuser

COPY central/ ./central/
COPY comun/ ./comun/

RUN pip install --no-cache-dir "psycopg[binary]>=3.2,<4"

USER appuser

EXPOSE 5000/tcp
EXPOSE 5003/tcp
EXPOSE 5002/udp

CMD ["python", "-m", "central.servidor"]
