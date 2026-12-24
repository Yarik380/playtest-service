FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py storage.py enrollment.py reports.py steam.py schema.sql index.html report.html ./
COPY static/style.css ./static/
COPY data/steam_indie_games.csv ./data/
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
