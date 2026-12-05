# Projet 2 — Pipeline CI/CD avec Jenkins et Docker

Application Flask de gestion de tâches (ajout, modification du statut, suppression), avec base SQLite, interface responsive, 16 cas de test Pytest et pipeline déclaratif Jenkins en huit étapes. Le déploiement utilise un volume nommé pour conserver les données.

## 1. Prérequis (Windows / PowerShell)

- Python 3.13 : https://www.python.org/downloads/ (cocher Add Python to PATH).
- Git : https://git-scm.com/downloads.
- Docker Desktop : https://docs.docker.com/desktop/setup/install/windows-install/ (WSL 2, conteneurs Linux).
- Comptes GitHub et Docker Hub, une connexion Internet, et les ports locaux 5000 et 8080 libres.

Démarrer Docker Desktop. Ouvrir le dossier `flask-cicd` dans VS Code ou PowerShell. Vérifier :

```powershell
python --version
git --version
docker version
docker compose version
docker info --format '{{.OSType}}'
```

La dernière commande doit afficher `linux`. Jenkins sera installé dans Docker : pas besoin d'installer Java ou Jenkins séparément sur Windows.

## 2. Tester l'application en local

À la racine du projet, sans devoir activer l'environnement virtuel :

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe app.py
```

Ouvrir http://localhost:5000 et http://localhost:5000/health. La route de santé doit retourner `{"status":"ok"}`. Ajouter, terminer et supprimer des tâches. Arrêter le serveur avec Ctrl+C avant le déploiement Docker pour libérer le port 5000.

Les 16 cas attendus comprennent 4 tests unitaires de validation et 12 tests de routes Flask et de persistance SQLite. Aucun résultat d'exécution globale n'est présumé : utiliser la sortie réelle de Pytest.

Sous Linux/macOS, remplacer `.\.venv\Scripts\python.exe` par `.venv/bin/python`.

## 3. Versionner le code sur GitHub

Créer un nouveau dépôt GitHub **flask-cicd** vide (sans README, licence ni .gitignore, car ils existent déjà localement, sauf licence). Un dépôt public simplifie le TP ; si privé, configurer des identifiants GitHub dans Jenkins.

```powershell
git init
git branch -M main
git add .
git commit -m "Initialisation du projet Flask CI-CD"
git remote add origin https://github.com/VOTRE_PSEUDO/flask-cicd.git
git push -u origin main
```

Remplacer `VOTRE_PSEUDO` par son identifiant réel. Configurer `git config --global user.name "Votre nom"` et `git config --global user.email "votre-email"` si Git le demande. Git Credential Manager peut ouvrir une fenêtre de connexion ; ne pas placer de mot de passe ou token dans l'URL. Le dépôt contient déjà les fichiers de configuration Jenkins et Docker.

## 4. Tester Docker localement (facultatif)

```powershell
docker build -t flask-cicd:test .
docker run -d --name flask-local -p 127.0.0.1:5000:5000 flask-cicd:test
curl.exe http://localhost:5000/health
docker rm -f flask-local
```

Ce test manuel ne remplace pas la construction automatique dans Jenkins. Le Dockerfile installe Flask et Gunicorn et lance le processus avec un utilisateur non-root. Le port 5000 est exposé et un HEALTHCHECK est défini.

## 5. Préparer Docker Hub

Sur https://hub.docker.com/ créer un dépôt `flask-cicd` dans son espace personnel (public ou privé). Créer un jeton d'accès personnel (Account settings > Personal access tokens) avec les permissions de lecture et d'écriture de dépôt. Vérifier son adresse e-mail si nécessaire. Conserver le jeton pour Jenkins, sans le mettre dans Git.

## 6. Démarrer Jenkins

Le fichier `compose.yaml` construit une image Jenkins à partir de l'image officielle LTS, avec Git, Python, venv, Docker CLI, Buildx, curl et plugins Pipeline, Git, Credentials Binding, JUnit, Timestamper et Pipeline Stage View.

```powershell
docker compose up -d --build
docker compose ps
docker exec jenkins-cicd docker version
docker exec jenkins-cicd python3 --version
docker exec jenkins-cicd cat /var/jenkins_home/secrets/initialAdminPassword
```

Attendre que Jenkins réponde à http://localhost:8080. Si nécessaire, consulter `docker compose logs -f jenkins` et quitter avec Ctrl+C. Copier le mot de passe initial dans l'assistant de démarrage, sélectionner Install suggested plugins, créer l'administrateur et garder `http://localhost:8080/` comme URL Jenkins. Si des plugins sont déjà installés, continuer l'assistant.

**Sécurité :** le montage `/var/run/docker.sock` et l'exécution de Jenkins en root sont réservés à ce TP local sur une machine de confiance. Ils donnent à Jenkins le contrôle du moteur Docker. Les ports sont limités à localhost. Ne pas exécuter de code non fiable avec ce Jenkins ; en production utiliser des agents dédiés et isolés, une authentification et des protections adaptées. L'application de démonstration n'a pas de comptes ni de protection CSRF et n'est pas conçue pour une exposition publique.

## 7. Ajouter les identifiants Docker Hub

Manage Jenkins > Credentials > System > Global credentials (unrestricted) > Add Credentials.

| Champ | Valeur |
|---|---|
| Kind | Username with password |
| Scope | Global |
| Username | Votre identifiant Docker Hub (pas votre e-mail) |
| Password | Votre jeton Docker Hub |
| ID | dockerhub-credentials |
| Description | Docker Hub CI/CD |

L'ID exact est indispensable : le Jenkinsfile utilise ce nom. L'identifiant Docker Hub est lu automatiquement depuis ce credential ; aucune modification du Jenkinsfile n'est requise.

## 8. Créer et lancer le pipeline

Dans Jenkins, New Item (Nouvel item) > nom `flask-cicd-pipeline` > Pipeline > OK. Dans Pipeline :

- Definition : Pipeline script from SCM.
- SCM : Git.
- Repository URL : `https://github.com/VOTRE_PSEUDO/flask-cicd.git`.
- Credentials : aucun pour un dépôt public ; identifiants GitHub pour un dépôt privé.
- Branch Specifier : `*/main`.
- Script Path : `Jenkinsfile`.

Save puis Build Now. Ouvrir le build, Console Output et Stage View. La première exécution installe aussi le déclenchement par polling GitHub (`H/2 * * * *`) : Jenkins vérifie les changements environ toutes les 2 minutes. Aucun webhook public n'est requis pour ce Jenkins local.

| Étape | Action | Résultat attendu |
|---|---|---|
| 1 | checkout scm | Sources GitHub et SHA du commit |
| 2 | python3 -m venv et pip install | Dépendances disponibles |
| 3 | python -m pytest | 16 cas, rapport JUnit |
| 4 | docker build | Image Docker versionnée |
| 5 | docker login puis docker push | Image publiée sur Docker Hub |
| 6 | docker image rm puis docker pull | Image récupérée depuis le registre |
| 7 | docker run | Conteneur déployé, données persistantes |
| 8 | curl /health et / | Vérifications HTTP et JSON réussies |

Les tags suivent `build-<numero>-<sha-court>` ; par exemple `build-1-a1b2c3d4` (exemple, pas un tag réellement publié). Le rapport Pytest est accessible dans la page Test Result de Jenkins. Si les tests échouent, les étapes de construction/publication/déploiement ne sont pas exécutées. Le pipeline échoue aussi si le service HTTP n'est pas opérationnel.

## 9. Vérifier le déploiement

```powershell
docker ps --filter name=flask-cicd-app
docker logs --tail 30 flask-cicd-app
curl.exe -f http://localhost:5000/health
docker inspect --format '{{.State.Health.Status}}' flask-cicd-app
docker volume inspect flask-cicd-data
```

Ouvrir http://localhost:5000 et le dépôt Docker Hub, onglet Tags. L'application doit fonctionner et le statut Docker devenir `healthy`. Jenkins teste via le nom DNS `flask-cicd-app` du réseau Docker partagé, et non `localhost` (qui désignerait Jenkins lui-même).

## 10. Démontrer l'automatisation

1. Ajouter une tâche dans l'application déployée.
2. Dans `templates/index.html`, modifier par exemple le texte du sous-titre.
3. Pousser la modification :

```powershell
git add templates/index.html
git commit -m "Amelioration interface"
git push
```

4. Le polling doit déclencher un nouveau build. Vérifier les huit étapes, le nouveau tag Docker Hub et le texte modifié après rafraîchissement. La tâche ajoutée avant le déploiement doit rester présente.
5. Pour démontrer la CI, faire temporairement échouer une assertion dans `tests/test_validation.py`, committer/pousser, constater que Jenkins s'arrête à l'étape 3 et que l'application précédemment déployée reste accessible. Corriger/revenir sur le commit et pousser à nouveau. Ne pas laisser le dépôt dans un état défaillant.

## 11. Captures à conserver pour le rapport

- Interface Flask et résultats Pytest réellement obtenus.
- Dépôt GitHub et historique des commits.
- Dockerfile et Jenkinsfile.
- Stage View avec les huit étapes et Console Output (masquer les secrets).
- Test Result, tags Docker Hub, sortie `docker ps`, résultat `/health` et application déployée.
- Deuxième build automatique et éventuellement échec des tests contrôlé.

## 12. Dépannage / arrêt

| Symptôme | Vérification |
|---|---|
| Docker daemon inaccessible | Docker Desktop démarré, Linux containers, `docker exec jenkins-cicd docker version` |
| Port 5000 déjà pris | Arrêter le serveur Flask local ou le conteneur de test |
| Port 8080 pris | Arrêter le service concurrent ou adapter le port hôte dans compose.yaml |
| Docker Hub denied / unauthorized | Vérifier le dépôt `flask-cicd`, l'identifiant, le token Read/Write et l'ID du credential |
| Jenkins ne trouve pas Jenkinsfile | Vérifier l'URL GitHub, la branche `main`, le chemin et l'accès au dépôt |
| Jenkinsfile: étape/plugin inconnu | Manage Jenkins > Plugins : vérifier Pipeline, Credentials Binding, Git, JUnit, Timestamper |
| `/health` inaccessible | `docker logs flask-cicd-app` ; vérifier le réseau et le volume |

Arrêter proprement, sans effacer les données :

```powershell
docker rm -f flask-cicd-app
docker compose down
```

Les volumes nommés restent conservés. Pour relancer Jenkins : `docker compose up -d`, puis lancer un build. La suppression volontaire des volumes détruirait les données et la configuration Jenkins ; ne pas utiliser `down -v` sans le vouloir.

Limites du TP : un seul serveur local et un seul conteneur applicatif ; une courte interruption est possible lors du remplacement du conteneur. Il n'y a pas de rollback automatique ni de haute disponibilité. L'image est taguée par build/commit ; les dépendances directes sont épinglées, mais les images de base LTS/slim et les dépendances transitives peuvent évoluer.

## Documentation

- Flask et Pytest : https://flask.palletsprojects.com/en/stable/testing/
- Jenkins sur Docker : https://www.jenkins.io/doc/book/installing/docker/
- Pipeline déclaratif : https://www.jenkins.io/doc/book/pipeline/syntax/
- Credentials : https://www.jenkins.io/doc/book/using/using-credentials/
- Docker Hub PAT : https://docs.docker.com/security/access-tokens/personal-access-tokens/
