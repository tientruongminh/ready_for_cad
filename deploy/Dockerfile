# Public demo: serves the prepared sample and the recorded answers. No CAD kernel, no OCR, no model key.
FROM python:3.13-slim
RUN pip install --no-cache-dir fastapi==0.168.2 uvicorn==0.58.0 python-docx==1.2.0 python-multipart==0.0.36 \
 && useradd -u 10001 app && mkdir /state && chown app /state
WORKDIR /app
COPY src/rfcad ./rfcad
COPY out/desk/site ./site
ENV DESK_SITE=/app/site DESK_STATE=/state/state.db PYTHONDONTWRITEBYTECODE=1
USER app
HEALTHCHECK --interval=30s --timeout=4s CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8770/healthz')"]
CMD ["uvicorn", "rfcad.desk.app:app", "--host", "0.0.0.0", "--port", "8770", "--no-proxy-headers", "--no-access-log"]
