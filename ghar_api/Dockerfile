FROM python:3.12-slim
WORKDIR /srv
# engine package + config + api
COPY ghar_re/ ./ghar_re/
COPY config/ ./config/
COPY ghar_api/ ./ghar_api/
RUN pip install --no-cache-dir -r ghar_api/requirements.txt
ENV GHAR_CONFIG_DIR=/srv/config
EXPOSE 8080
CMD ["uvicorn","ghar_api.app.main:app","--host","0.0.0.0","--port","8080"]
