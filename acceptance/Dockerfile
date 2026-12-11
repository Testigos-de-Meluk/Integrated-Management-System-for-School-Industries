# Same Playwright version as requirements.txt (and as the browser tests in e2e/).
FROM mcr.microsoft.com/playwright/python:v1.65.0-noble
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /acceptance
COPY requirements.txt ./
RUN pip install --no-cache-dir --break-system-packages -r requirements.txt
ENTRYPOINT ["python", "-m", "pytest"]
