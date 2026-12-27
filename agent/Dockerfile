# SWE 645 Extra Credit - Agentic Student Survey | Author: Akarsh Reddy Sattu
# Container image for the LangGraph AI Agent microservice on port 8001.
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

EXPOSE 8001
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]