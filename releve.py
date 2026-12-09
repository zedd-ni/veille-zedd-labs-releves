"""Relevé horaire des compteurs publics Roblox pour la Veille Zedd Labs.

Chaque heure (GitHub Actions), pour chaque jeu de jeux.json :
- lit les compteurs publics de Roblox : joueurs connectés, visites, favoris, j'aime / j'aime pas ;
- ajoute une ligne par jeu dans data/releves/AAAA-MM.csv ;
- recalcule data/resume_jours.json : par jeu et par jour (UTC), joueurs moyens et maximum,
  visites du jour, durée de session estimée (joueurs moyens x 1440 / visites du jour).

Aucun compte n'est utilisé : ces compteurs sont publics. Aucun chiffre n'est inventé :
une erreur de Roblox est notée dans data/etat.json et le relevé de l'heure est simplement absent.
"""
import csv
import datetime as dt
import glob
import json
import os
import time
import urllib.error
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ICI, "data")
RELEVES = os.path.join(DATA, "releves")
ENTETE = ["horodatage_utc", "univers", "place", "joueurs", "visites", "favoris", "jaime", "jaime_pas", "nom"]
UA = {"User-Agent": "veille-zedd-labs/1.0 (releve horaire de compteurs publics)", "Accept": "application/json"}


def lire_json(chemin, defaut):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return defaut


def ecrire_json(chemin, donnees):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")


def demander(url):
    """GET JSON avec 3 essais espacés ; lève la dernière erreur."""
    derniere = None
    for essai in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.load(r)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            derniere = e
            time.sleep(4 * (essai + 1))
    raise derniere


def paquets(liste, taille):
    for i in range(0, len(liste), taille):
        yield liste[i:i + taille]


def releve(maintenant, demander=demander):
    jeux = lire_json(os.path.join(ICI, "jeux.json"), [])
    univers = lire_json(os.path.join(DATA, "univers.json"), {})
    erreurs = []

    # 1. Numéro de place (adresse roblox.com/games/NUMÉRO) -> numéro d'univers (gardé en cache).
    for j in jeux:
        p = str(j.get("place", "")).strip()
        if not p.isdigit() or p in univers:
            continue
        try:
            univers[p] = int(demander(f"https://apis.roblox.com/universes/v1/places/{p}/universe")["universeId"])
        except Exception as e:  # noqa: BLE001 - on note toute erreur, on ne s'arrête pas
            erreurs.append(f"place {p} : {e}")
    ecrire_json(os.path.join(DATA, "univers.json"), univers)

    ids = sorted({univers[str(j.get("place"))] for j in jeux if str(j.get("place")) in univers})
    lignes = []
    horo = maintenant.strftime("%Y-%m-%dT%H:%M:%SZ")
    for lot in paquets(ids, 50):
        liste = ",".join(map(str, lot))
        try:
            infos = demander(f"https://games.roblox.com/v1/games?universeIds={liste}").get("data", [])
        except Exception as e:  # noqa: BLE001
            erreurs.append(f"jeux {liste} : {e}")
            continue
        try:
            votes = {v["id"]: v for v in demander(f"https://games.roblox.com/v1/games/votes?universeIds={liste}").get("data", [])}
        except Exception as e:  # noqa: BLE001
            erreurs.append(f"votes {liste} : {e}")
            votes = {}
        for g in infos:
            v = votes.get(g.get("id"), {})
            lignes.append([horo, g.get("id"), g.get("rootPlaceId"), g.get("playing"), g.get("visits"),
                           g.get("favoritedCount"), v.get("upVotes", ""), v.get("downVotes", ""), g.get("name", "")])

    if lignes:
        os.makedirs(RELEVES, exist_ok=True)
        chemin = os.path.join(RELEVES, maintenant.strftime("%Y-%m") + ".csv")
        neuf = not os.path.exists(chemin)
        with open(chemin, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if neuf:
                w.writerow(ENTETE)
            w.writerows(lignes)

    etat = lire_json(os.path.join(DATA, "etat.json"), {})
    etat.update({"dernier_releve_utc": horo, "jeux_demandes": len(jeux), "jeux_releves": len(lignes),
                 "erreurs": erreurs[-20:]})
    if lignes:
        etat["dernier_releve_reussi_utc"] = horo
    ecrire_json(os.path.join(DATA, "etat.json"), etat)
    return lignes, erreurs


def nombre(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def resume():
    """Par jeu et par jour UTC : joueurs moyens et max, visites du jour, session estimée."""
    par_jeu = {}
    for chemin in sorted(glob.glob(os.path.join(RELEVES, "*.csv")))[-3:]:  # 3 derniers mois suffisent
        with open(chemin, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                u = r["univers"]
                par_jeu.setdefault(u, {"nom": r["nom"], "points": []})["nom"] = r["nom"]
                par_jeu[u]["points"].append(r)
    sortie = {}
    for u, d in par_jeu.items():
        jours = {}
        for r in d["points"]:
            jours.setdefault(r["horodatage_utc"][:10], []).append(r)
        dates = sorted(jours)
        res = {}
        for i, jour in enumerate(dates):
            pts = jours[jour]
            j_ = [nombre(p["joueurs"]) for p in pts if nombre(p["joueurs"]) is not None]
            vis = [nombre(p["visites"]) for p in pts if nombre(p["visites"]) is not None]
            fin = pts[-1]
            ligne = {"releves": len(pts),
                     "joueurs_moyens": round(sum(j_) / len(j_), 1) if j_ else None,
                     "joueurs_max": max(j_) if j_ else None,
                     "favoris": nombre(fin["favoris"]), "jaime": nombre(fin["jaime"]), "jaime_pas": nombre(fin["jaime_pas"])}
            # Visites du jour : du premier relevé du jour au premier relevé du lendemain (journée complète seulement).
            if i + 1 < len(dates) and vis:
                lendemain = [nombre(p["visites"]) for p in jours[dates[i + 1]] if nombre(p["visites"]) is not None]
                if lendemain and lendemain[0] >= vis[0]:
                    ligne["visites_jour"] = lendemain[0] - vis[0]
            # Session estimée (minutes) : seulement avec au moins 20 relevés dans la journée.
            vj = ligne.get("visites_jour")
            if vj and ligne["joueurs_moyens"] is not None and len(pts) >= 20:
                ligne["session_estimee_min"] = round(ligne["joueurs_moyens"] * 1440 / vj, 1)
            res[jour] = ligne
        sortie[u] = {"nom": d["nom"], "jours": res}
    ecrire_json(os.path.join(DATA, "resume_jours.json"), sortie)
    return sortie


if __name__ == "__main__":
    lignes, erreurs = releve(dt.datetime.now(dt.timezone.utc).replace(microsecond=0))
    resume()
    print(f"{len(lignes)} jeux relevés, {len(erreurs)} erreur(s)")
    for e in erreurs:
        print(" -", e)
