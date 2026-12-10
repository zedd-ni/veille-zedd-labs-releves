# Relevé horaire Roblox — Veille Zedd Labs

Chaque heure, GitHub lance `releve.py`, qui note les **compteurs publics** de Roblox pour chaque jeu de `jeux.json` :
joueurs connectés, visites, favoris, « j'aime » et « j'aime pas ». Aucun compte n'est utilisé.

## Fichiers
- `jeux.json` : la liste des jeux suivis, `[{"place": NUMÉRO, "nom": "…"}]`. Le numéro est celui de l'adresse `roblox.com/games/NUMÉRO`. Elle est tenue à jour depuis la base de la Veille Zedd Labs.
- `data/releves/AAAA-MM.csv` : un relevé par jeu et par heure (heure UTC).
- `data/resume_jours.json` : par jeu et par jour, les joueurs moyens et maximum, les visites du jour et la **durée de session estimée** (joueurs moyens × 1 440 ÷ visites du jour, seulement si la journée a au moins 20 relevés).
- `data/etat.json` : l'heure du dernier relevé, combien de jeux ont été relevés, et les erreurs éventuelles.
- `data/univers.json` : la correspondance place → univers (cache).
- `data/visuels.json` (ajouté le 10/12/2026, script `visuels.py`, workflow « Mesure visuelle des jeux ») : pour chaque jeu, l'icône et les 2 premières images de sa page : couleurs dominantes (nom, code, part en %), luminosité, saturation, part de couleurs chaudes et contraste (sur 100), et les couleurs principales du jeu. Petites copies des images dans `data/visuels/<univers>/` pour que les veilles puissent les regarder (style, matières, ambiance). Lancé par les veilles du mercredi et du dimanche, et en secours le mercredi et le dimanche vers 6 h (Paris).

## Règles
- Aucun chiffre n'est inventé : si Roblox ne répond pas, le relevé de l'heure manque, et l'erreur est notée dans `data/etat.json`.
- La durée de session est une **estimation** (loi de Little), pas une mesure.
