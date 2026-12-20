FROM python:3.12-slim
WORKDIR /app
COPY odds_ui/ /app/odds_ui/
ENV PYTHONUNBUFFERED=1
EXPOSE 8080
CMD ["python","/app/odds_ui/server.py"]
