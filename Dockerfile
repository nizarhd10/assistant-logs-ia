# Image légère avec Python
FROM python:3.12-slim

WORKDIR /app

# 1. Installer les librairies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 2. Copier le code et créer les logs d'exemple
COPY src/ src/
RUN python src/generer_logs.py

# 3. Lancer l'interface web
EXPOSE 8501
CMD ["streamlit", "run", "src/app.py", "--server.address=0.0.0.0", "--server.port=8501"]
