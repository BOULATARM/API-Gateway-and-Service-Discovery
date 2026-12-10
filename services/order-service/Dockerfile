# Point de depart : un ordinateur avec Python 3.12 deja installe.
# La version "slim" est legere (environ 150 Mo contre 1,6 Go pour l'image complete).
FROM python:3.12-slim

# Dossier de travail dans la boite : on ne melange pas notre code avec le systeme.
WORKDIR /app

# On copie d'abord seulement la liste des bibliotheques...
COPY requirements.txt .

# ...et on les installe. Cette etape est gardee en memoire (cache) par Docker :
# si seul le code change, elle n'est pas refaite. --no-cache-dir evite de garder
# des fichiers inutiles et allege l'image.
RUN pip install --no-cache-dir -r requirements.txt

# On copie ensuite le code. Il change souvent, donc il vient apres l'installation.
COPY . .

# La base de donnees sera rangee dans /data : ce dossier pourra etre branche
# sur un volume pour que les commandes survivent a la suppression du conteneur.
ENV ORDER_DB=/data/orders.db

# On coupe le mode debug de Flask : il est reserve au developpement et dangereux
# pour un service accessible par le reseau.
ENV FLASK_DEBUG=0

# On cree le dossier de la base pour que le service puisse y ecrire.
RUN mkdir -p /data

# Le service ecoute sur le port 8084. Il ecoute sur 0.0.0.0 (voir app.py) pour
# accepter les connexions venant de l'exterieur de la boite : avec 127.0.0.1 il ne
# serait joignable que de l'interieur. EXPOSE documente seulement le port : pour y
# acceder depuis l'ordinateur, il faut -p 8084:8084 au lancement.
EXPOSE 8084

# Commande lancee au demarrage de la boite.
CMD ["python", "app.py"]