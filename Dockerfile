FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    git \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN echo "__pycache__/" >> .gitignore && \
    echo "*.pyc" >> .gitignore && \
    echo "*.sqlite" >> .gitignore && \
    echo "*.sqlite3" >> .gitignore && \
    echo ".pytest_cache/" >> .gitignore && \
    git config --global init.defaultBranch main && \
    git init && \
    git config user.email "docker@localhost" && \
    git config user.name "Docker" && \
    git add . && \
    git commit -m "Initial commit"

EXPOSE 5000

CMD ["python", "run.py"]
