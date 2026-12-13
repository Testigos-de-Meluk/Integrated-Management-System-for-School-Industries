FROM python:3.12-slim
WORKDIR /locust
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# The scenario, its users and its duration are in locustfile.py (environment variables).
CMD ["locust", "-f", "/load/locustfile.py", "--headless", "--only-summary", "--stop-timeout", "30"]
