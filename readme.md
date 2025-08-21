📌 Bot Instagram Scraper (Version Smart)
🎯 Description

Ce bot permet de générer aléatoirement des noms d’utilisateurs Instagram plausibles, de vérifier s’ils existent, et, si oui, de récupérer leurs compteurs de followers, suivis et publications.
Les résultats sont sauvegardés automatiquement dans des fichiers CSV et Excel.

👉 Important : le bot n’utilise aucune API officielle. Il simule la navigation via Selenium + Chrome et peut donc rencontrer des limites (login wall, blocage temporaire). À utiliser uniquement pour un exposé/démo pédagogique.

⚙ Dépendances nécessaires

Avant d’exécuter le script, assure-toi d’avoir installé :

Python 3.9+

Google Chrome (navigateur)

ChromeDriver (sera installé automatiquement via webdriver-manager)

Bibliothèques Python :

pip install selenium webdriver-manager pandas openpyxl

💻 Installation de Chrome & ChromeDriver

Télécharge Google Chrome : https://www.google.com/chrome/

(installe la version stable)

ChromeDriver : pas besoin de l’installer manuellement.
Le paquet webdriver-manager se charge de télécharger et mettre à jour automatiquement la version adaptée à ton Chrome.

▶ Utilisation du bot

Télécharge le script Python insta_random_probe_smart.py et mets-le dans un dossier.

(Optionnel) Crée un fichier seeds.txt dans le même dossier avec des prénoms, mots ou pseudos fréquents (un par ligne). Le bot les utilisera pour générer des usernames plus réalistes.

Dans un terminal, lance :

python insta_random_probe_smart.py


Le bot ouvre Chrome en mode automatisé et commence à tester des noms d’utilisateur.

Chaque tentative est enregistrée dans :

out_instagram/instagram_random_counts_all.csv → toutes les tentatives

Les comptes existants sont regroupés dans :

out_instagram/instagram_random_counts_valid.csv

out_instagram/instagram_random_counts_valid.xlsx

📂 Fichiers générés

instagram_random_counts_all.csv → contient chaque tentative, avec colonnes :

username, exists, followers, following, posts, source, error

instagram_random_counts_valid.csv → uniquement les comptes valides

instagram_random_counts_valid.xlsx → version Excel (facile pour analyser)

🔎 Algorithme du bot

Génération intelligente de usernames

Combine des prénoms courants (FR/EN), des suffixes (années, chiffres), des handles typiques (official, real, dev, etc.) et des séparateurs (_, ., etc.).

Exemple généré : alex_dev2001, real.marie23, john.sport99.

Vérification de l’existence

Ouvre https://instagram.com/<username> dans Chrome automatisé.

Analyse la page :

Si message “Page not found” → utilisateur inexistant.

Sinon, continue.

Extraction des données

Récupère le texte de la balise og:description (qui contient souvent : X followers, Y following, Z posts).

Si échec, analyse le HTML pour trouver les mêmes infos.

Convertit les valeurs “k / M” en nombres (12.3k → 12300).

Sauvegarde immédiate

Chaque tentative est ajoutée en append dans *_all.csv.

En fin de run, un filtrage produit *_valid.csv et *_valid.xlsx.

📊 Exemple d’entrée/sortie

Tentative → real.kevin2000

Existe ✅

Followers : 1 230

Following : 540

Posts : 12

Résultat CSV :

try_idx,username,profile_url,exists,followers,following,posts,source,error
12,real.kevin2000,https://instagram.com/real.kevin2000,True,1230,540,12,og:description,


👉 En résumé :

Installation simple (Python + Chrome + pip install).

Exécution directe avec python insta_random_probe_smart.py.

Résultats automatiques en CSV/Excel dans out_instagram/.