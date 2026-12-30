FROM python:3.13-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m sahara && mkdir /data && chown sahara /data
COPY api.py engine.py intent.py providers.py schema.sql speech.py whatsapp.py ./
USER sahara
ENV DB=/data/sahara.db
CMD ["python","-m","uvicorn","api:app","--host","0.0.0.0","--no-access-log"]
