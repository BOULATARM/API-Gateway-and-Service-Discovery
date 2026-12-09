FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV ORDER_DB=/data/orders.db
ENV FLASK_DEBUG=0
RUN mkdir -p /data
EXPOSE 8084
CMD ["python", "app.py"]