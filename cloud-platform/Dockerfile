FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt gunicorn==23.0.0
COPY backend /app/backend
COPY materials_60.json /app/materials_60.json
COPY material_bundles /app/material_bundles
COPY frontend_bundle.zip /tmp/frontend_bundle.zip
RUN python -c "import zipfile; zipfile.ZipFile('/tmp/frontend_bundle.zip').extractall('/app/frontend/dist')"
ENV PYTHONUNBUFFERED=1 DATA_DIR=/data
EXPOSE 8000
CMD ["sh", "-c", "exec gunicorn --chdir backend --bind 0.0.0.0:${PORT:-8000} --workers 1 --threads 4 --timeout 120 cloud_wsgi:application"]
