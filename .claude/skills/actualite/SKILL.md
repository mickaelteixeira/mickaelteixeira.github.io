---
name: actualite
description: Publier un article de la rubrique Actualités du portfolio à partir d'un post LinkedIn du propriétaire. À lancer quand il signale un nouveau post à reprendre sur le site, ou demande une nouvelle actualité ou un nouvel article.
---

# Nouvelle actualité depuis un post LinkedIn

L'article prolonge le post : même voix, plus de profondeur, tout sourcé. Rédaction et illustration par Codex en ligne de commande, vérification et intégration par moi. Règle qui gouverne chaque étape : **n'invente rien**, chaque fait a une source primaire relue.

Outillage : `_build/news.py` (brief, trame, ajout) et les modèles `_build/briefs/article.md` et `_build/briefs/illustration.md`. Fichiers de travail dans le scratchpad, jamais dans le dépôt.

## 1. Récupérer le post

Extension Chrome, onglet neuf : `https://www.linkedin.com/in/dev-php-bordeaux/recent-activity/all/`.
- Cliquer « … plus » du post, puis lire son texte dans `main` ; dans la sortie de `javascript_tool`, remplacer `?` et `=` (sinon « BLOCKED »).
- Adresse du post : `document.querySelector('main').innerHTML.match(/urn:li:activity:\d{19}/g)`, puis ouvrir `https://www.linkedin.com/feed/update/urn:li:activity:<id>/` pour confirmer que c'est le bon texte.
- Écrire le texte exact dans `post.txt` (sans les caractères gras unicode) et décrire le visuel du post en une phrase.

Fini quand `post.txt` contient le post entier et que l'adresse ouvre ce post.

## 2. Faire rédiger par Codex

1. `python3 -I _build/news.py brief post.txt <adresse> --rubrique "<rubrique>" --out brief-article.md` (rubriques existantes : IA et métier, Outils, Écosystème PHP, Yedra). Le script calcule le numéro, la date et l'heure depuis l'adresse du post.
2. Dans le dossier de travail, en arrière-plan :
   `codex --search exec -m gpt-6.2-astra -c model_reasoning_effort='"ultra"' --skip-git-repo-check --sandbox workspace-write -o reponse.md - < brief-article.md > codex-article.log 2>&1`
   `--search` (recherche web) se place avant `exec`, sinon Codex refuse l'option.
3. Compter dix minutes ou plus ; attendre la notification de fin.

Fini quand `article.json` passe `python3 -m json.tool` et que `corrections.md` liste les corrections de faits et ce qui n'a pas été vérifié.

## 3. Vérifier moi-même

- Chaque URL de `sources`, `chiffre` et `citation` répond 200.
- Chaque chiffre et chaque citation se retrouvent mot pour mot dans leur source (curl puis texte de la page).
- Un fait introuvable sort de l'article. Les exemples hypothétiques restent annoncés comme tels.
- Relecture « pas de bruit » : aucune mention de LinkedIn comme origine, de l'IA, ni de méta.

Fini quand chaque affirmation chiffrée a été retrouvée dans sa source.

## 4. Faire l'illustration

Même procédé que tous les visuels publiés : une photographie noir et blanc, puis la trame.
1. Écrire `pistes.md` : trois pistes de photographie noir et blanc (architecture, objet, lumière franche), dont une qui prolonge le visuel du post.
2. `python3 -I _build/news.py illustration-brief post.txt <adresse> pistes.md --out brief-illustration.md`
3. Dans un dossier de travail : `codex exec --skip-git-repo-check --sandbox workspace-write --add-dir <dépôt>/_build - < brief-illustration.md > codex.log 2>&1`, en arrière-plan.
4. Regarder `apercus/planche.png`, puis comparer la proposition retenue à un visuel publié rendu de la même façon. Retenir le texte alternatif proposé (« Trame de lignes : … »).

Fini quand une proposition se lit d'un coup d'œil, en clair comme en nuit.

## 5. Intégrer

1. Mettre `visuel_alt` dans le JSON de l'article.
2. `python3 -I _build/news.py add article.json visuels/<id>-x-light.svg visuels/<id>-x-night.svg` (refuse un champ manquant, un type de bloc inconnu, un doublon).
3. `python3 _build/partage.py && python3 _build/build.py && python3 _build/verifier.py` : 0 erreur.

## 6. Livrer

- Branche `git switch -c feat/article-<slug> --no-track origin/main`, deux commits en anglais : `feat(news): add the … article` (données et images de l'article), puis `build: regenerate the site with the … article` (pages générées, `dates.json`, images de partage).
- `git push -u origin HEAD:refs/heads/<branche>`, PR en anglais : résumé, corrections de faits, procédé de l'illustration.
- Résumer au propriétaire, en français, les corrections de faits et ce qui n'a pas été vérifié, puis attendre un « fusionne » explicite.
- Après la fusion : la page répond en ligne, l'action IndexNow a tourné ; proposer la demande d'indexation dans la Search Console.
