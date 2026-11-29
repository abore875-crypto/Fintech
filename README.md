# FINETECH

Application Django de gestion des frais de déplacement.

## Installation locale

Depuis la racine du projet, activez l’environnement virtuel puis appliquez les migrations :

```powershell
.\env\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Ouvrez `http://127.0.0.1:8000/` puis cliquez sur **Connexion**.
Après connexion, le tableau de bord FINETECH permet de régler le taux per diem,
de créer et consulter les missions, puis de télécharger les récapitulatifs PDF.
Le taux per diem n’a pas de valeur par défaut; configurez-le avant de créer une mission.

## Rôles et circuit d’une demande

- **Administrateur** : règle les taux per diem et hébergement et crée/modifie les comptes et leurs rôles.
- **Consultant / agent** : soumet une demande avec l’intitulé du projet, la mission,
  la destination et les dates du projet; il suit le statut de ses demandes.
- **Chargé de billet** : saisit les dates de départ/retour, le transporteur, la référence
  et le prix de la réservation, puis envoie la proposition dans FINETECH.
- Le consultant valide la proposition ou demande une correction. Après validation,
  le chargé de billet confirme le billet; le statut est alors visible dans l’espace consultant.
- Les propositions et confirmations sont transmises dans les espaces FINETECH; aucun e-mail n’est envoyé.

Le premier compte administrateur se crée avec `createsuperuser`. Ensuite, l’administrateur
crée les comptes **Consultant / agent** et **Chargé de billet** depuis **Comptes** dans FINETECH.

Les jours du projet sont comptés inclusivement. Les frais per diem et d’hébergement
conservent leurs taux au moment de la demande. Le taux per diem doit être saisi par
l’administrateur; le taux hébergement est initialisé à 25 000 FCFA/jour et peut être
modifié dans **Paramètres**. Le prix de réservation du billet est conservé séparément
et n’est pas ajouté au montant per diem. La fiche PDF indique son numéro, le projet/mission, les dates,
le montant, la date de génération et des lignes de signature consultant/comptabilité.
Depuis la demande, utilisez **Télécharger la fiche per diem PDF**.

L’interface d’administration Django reste disponible à `http://127.0.0.1:8000/admin/`
comme outil technique de secours. L’application s’utilise normalement depuis l’accueil FINETECH.
# Fintech

Application Django de gestion des frais de déplacement.

## Installation

```bash
python -m venv env
env\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

## Configuration

Définir la variable d'environnement `DJANGO_SECRET_KEY` avant tout déploiement.