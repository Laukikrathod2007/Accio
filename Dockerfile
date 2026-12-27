FROM python:3.12-slim
WORKDIR /app
COPY . .
ENV PORT=8000 EVAL_HOOKS=1
EXPOSE 8000
CMD ["python3", "app.py"]
