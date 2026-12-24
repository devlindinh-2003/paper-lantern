FROM python:3.13-slim

# Show log lines right away instead of holding them back.
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Packages come first, so Docker can reuse this step when only the code changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY *.py ./

# "docker run IMAGE" runs main.py. "docker run IMAGE upload.py" runs another script.
ENTRYPOINT ["python"]
CMD ["main.py"]
