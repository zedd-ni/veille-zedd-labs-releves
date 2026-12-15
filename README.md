# Relevé horaire Roblox — Veille Zedd Labs

Chaque heure, GitHub lance `releve.py`, qui note les **compteurs publics** de Roblox pour chaque jeu de `jeux.json` :
joueurs connectés, visites, favoris, « j'aime » et « j'aime pas ». Aucun compte n'est utilisé.

## Fichiers
- `jeux.json` : la liste des jeux suivis, `[{"place": NUMÉRO, "nom": "…"}]`. Le numéro est celui de l'adresse `roblox.com/games/NUMÉRO`. Elle est tenue à jour depuis la base de la Veille Zedd Labs.
- `data/releves/AAAA-MM.csv` : un relevé par jeu et par heure (heure UTC).
- `data/resume_jours.json` : par jeu et par jour, les joueurs moyens et maximum, les visites du jour et la **durée de session estimée** (joueurs moyens × 1 440 ÷ visites du jour, seulement si la journée a au moins 20 relevés).
- `data/etat.json` : l'heure du dernier relevé, combien de jeux ont été relevés, et les erreurs éventuelles.
- `data/univers.json` : la correspondance place → univers (cache).
- `data/maj.json` (ajouté le 15/12/2026) : les **mises à jour** de chaque jeu. Roblox donne la date de la dernière publication (« updated ») et le nom du jeu ; à chaque relevé, un changement est ajouté à l'historique du jeu (date, ancien et nouveau nom). Chaque heure, pour chaque publication, `releve.py` calcule les joueurs moyens des 3 jours avant et des 3 jours après, et l'effet en %. `autres_maj_3j` compte les autres publications proches : si elle n'est pas à 0, l'effet est mélangé. C'est une mesure simple, pas une preuve (week-ends, fêtes, pub).
- `data/visuels.json` (ajouté le 10/12/2026, script `visuels.py`, workflow « Mesure visuelle des jeux ») : pour chaque jeu, l'icône et les 2 premières images de sa page : couleurs dominantes (nom, code, part en %), luminosité, saturation, part de couleurs chaudes et contraste (sur 100), et les couleurs principales du jeu. Petites copies des images dans `data/visuels/<univers>/` pour que les veilles puissent les regarder (style, matières, ambiance). Lancé par les veilles du mercredi et du dimanche, et en secours le mercredi et le dimanche vers 6 h (Paris).

## Règles
- Aucun chiffre n'est inventé : si Roblox ne répond pas, le relevé de l'heure manque, et l'erreur est notée dans `data/etat.json`.
- La durée de session est une **estimation** (loi de Little), pas une mesure.

## Tirage au hasard de jeux neufs (ajouté le 15/12/2026)
Pourquoi : la Veille voyait surtout des jeux qui ont réussi. Pour savoir ce qui marche, il faut comparer ce qui réussit à **tout ce qui sort**, échecs compris.
- `hasard.py` (workflow « Tirage au hasard de jeux neufs », toutes les 6 heures) : une fois par jour, il repère la plage des numéros de jeux créés ces 30 derniers jours (les numéros se suivent), en pioche 10 000 au hasard, et garde les **vraies sorties** (au moins 100 visites, pas un nom par défaut). Puis, toutes les 6 heures, il relève les jeux tirés (1 500 au plus, les plus récents ; suivis 75 jours).
- `data/hasard.json` : les jeux tirés (nom, date de création, genre officiel, créateur, visites et joueurs au tirage).
- `data/hasard_suivi.json` : par jeu et par jour, le plus haut nombre de joueurs vu (pic **approché** : 4 relevés par jour), les visites et les favoris.
- `data/hasard_resume.json` : par genre, combien de jeux tirés et combien ont dépassé 100 et 1 000 joueurs ; les débuts de titre qui reviennent par semaine (les vagues de copies : « grow a », « steal a »).
- `data/hasard_etat.json` : la plage de numéros, le rythme de création (numéros par jour), et pour chaque jour combien de numéros existaient, combien étaient récents, combien étaient de vraies sorties.

