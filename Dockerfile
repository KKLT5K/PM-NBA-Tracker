FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends unzip && rm -rf /var/lib/apt/lists/*
COPY PM_NBA_Tracker_Project.zip /tmp/project.zip
RUN unzip -q /tmp/project.zip -d /app && rm /tmp/project.zip
WORKDIR /app/pm_nba_tracker
RUN pip install --no-cache-dir -r requirements.txt
CMD ["python", "bot.py"]
