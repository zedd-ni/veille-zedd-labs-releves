"""Tirage au hasard de jeux Roblox neufs pour la Veille Zedd Labs (ajouté le 15/12/2026, demande de Samuel).

Pourquoi : la base de la Veille voit surtout des jeux qui ont réussi. Pour savoir ce qui marche
vraiment, il faut comparer ce qui RÉUSSIT à tout ce qui SORT, échecs compris. Les numéros de jeux
(« univers ») de Roblox se suivent : en piochant des numéros récents au hasard, on obtient un vrai
échantillon de ce qui sort, sans choisir.

Une fois par jour (GitHub Actions) :
1. Repère la plage des numéros créés ces 30 derniers jours (sonde vers le haut à partir des numéros
   connus, puis estimation par la date de création « created » que Roblox donne pour chaque jeu).
2. Pioche TIRAGES numéros au hasard dans cette plage et lit leurs compteurs publics.
3. Garde les « vraies sorties » : au moins SEUIL_VISITES visites et un nom qui n'est pas un nom par défaut.
   Elles s'ajoutent à data/hasard.json.
   Toutes les 6 heures, les jeux tirés (SUIVI_MAX au plus, les plus récents) sont relevés : joueurs connectés
   (le plus haut des relevés du jour, donc un pic APPROCHÉ : 4 relevés par jour) et visites, dans
   data/hasard_suivi.json. (Pas chaque heure comme les jeux de la Veille : le fichier serait trop gros.)
4. Recalcule data/hasard_resume.json : par genre officiel, combien de jeux tirés, combien dépassent
   100 et 1 000 joueurs connectés ; les mots de titre qui reviennent par semaine (pour voir les vagues
   de copies : « Grow a… », « Steal a… »).

Aucun compte n'est utilisé. Aucun chiffre n'est inventé : une erreur est notée dans data/hasard_etat.json.
"""
import collections
import datetime as dt
import json
import os
import random
import re
import time

from releve import DATA, ICI, demander, ecrire_json, lire_json, paquets

HASARD = os.path.join(DATA, "hasard.json")
ETAT = os.path.join(DATA, "hasard_etat.json")
RESUME = os.path.join(DATA, "hasard_resume.json")
SUIVI = os.path.join(DATA, "hasard_suivi.json")

TIRAGES = 10000         # numéros piochés par jour (15/12 : 3 000 donnaient 7 vraies sorties sur 2 400 jeux existants)
SEUIL_VISITES = 100     # une « vraie sortie » : au moins 100 visites
FENETRE_JOURS = 30      # jeux créés ces 30 derniers jours
SUIVI_MAX = 1500        # jeux tirés suivis chaque heure (les plus récents)
GARDER_JOURS = 75       # on arrête de suivre un jeu tiré 75 jours après sa création

NOMS_PAR_DEFAUT = re.compile(
    r"('s place|'s experience|^place\b|^baseplate|^untitled|^my experience|^experience$|title unavailable|^game$|^test\b|^\[content deleted\])",
    re.I)


def infos(ids):
    """Compteurs publics d'une liste de numéros d'univers (les numéros qui n'existent pas sont absents)."""
    sortie, erreurs = [], []
    for lot in paquets(sorted(set(ids)), 50):
        try:
            sortie.extend(demander("https://games.roblox.com/v1/games?universeIds=" + ",".join(map(str, lot))).get("data", []))
        except Exception as e:  # noqa: BLE001
            erreurs.append(str(e)[:200])
        time.sleep(0.4)
    return sortie, erreurs


def date_creation(g):
    try:
        return dt.datetime.fromisoformat(str(g["created"]).replace("Z", "+00:00"))
    except (KeyError, ValueError):
        return None


def existe_autour(depart, ecart=7, n=50):
    """Vrai si au moins un des n numéros espacés de `ecart` à partir de `depart` existe."""
    trouves, _ = infos([depart + i * ecart for i in range(n)])
    return trouves


def plage(maintenant, etat, erreurs):
    """(id_bas, id_haut, points) : la plage des numéros créés ces FENETRE_JOURS derniers jours."""
    univers = lire_json(os.path.join(DATA, "univers.json"), {})
    connus = sorted(set(int(v) for v in univers.values()) | set(etat.get("points_ids", [])))
    if not connus:
        raise RuntimeError("aucun numéro connu pour démarrer")
    points = {}  # numéro -> date de création

    # 1. Point de départ : le plus haut numéro connu.
    haut = max(connus + [etat.get("id_haut", 0)])
    for g in existe_autour(haut):
        if date_creation(g):
            points[g["id"]] = date_creation(g)

    # 2. Sonde vers le haut : on double le pas tant qu'il existe des jeux plus loin, puis on affine.
    pas, dernier_ok = 200_000, haut
    while pas < 2_000_000_000:
        trouves = existe_autour(dernier_ok + pas)
        if trouves:
            for g in trouves:
                if date_creation(g):
                    points[g["id"]] = date_creation(g)
            dernier_ok += pas
            pas *= 2
        else:
            break
    bas_vide, haut_ok = dernier_ok + pas, dernier_ok
    for _ in range(12):  # dichotomie entre le dernier numéro trouvé et le premier vide
        milieu = (haut_ok + bas_vide) // 2
        trouves = existe_autour(milieu)
        if trouves:
            haut_ok = milieu
            for g in trouves:
                if date_creation(g):
                    points[g["id"]] = date_creation(g)
        else:
            bas_vide = milieu
    id_haut = max([haut_ok] + list(points))

    # 3. Rythme de création : numéros par jour, d'après les points datés (ceux des 120 derniers jours).
    trouves, err = infos(connus[-200:])
    erreurs.extend(err)
    for g in trouves:
        if date_creation(g):
            points[g["id"]] = date_creation(g)
    recents = sorted((i, d) for i, d in points.items() if (maintenant - d).days <= 120)
    if len(recents) < 2:
        raise RuntimeError("pas assez de jeux datés pour estimer le rythme de création")
    (i1, d1), (i2, d2) = recents[0], recents[-1]
    jours = max((d2 - d1).total_seconds() / 86400, 1)
    rythme = (i2 - i1) / jours
    if rythme <= 0:
        raise RuntimeError("rythme de création incohérent")
    # Le haut de la plage : le numéro le plus haut trouvé, ramené à aujourd'hui avec le rythme.
    d_haut = points.get(id_haut) or d2
    id_haut_auj = int(id_haut + rythme * max((maintenant - d_haut).total_seconds() / 86400, 0))
    id_bas = int(id_haut_auj - rythme * FENETRE_JOURS)
    etat.update({"id_haut": id_haut, "id_bas": id_bas, "rythme_par_jour": int(rythme),
                 "points_ids": sorted(points)[-300:]})
    return id_bas, id_haut_auj


def tirage(maintenant=None, nombre=TIRAGES):
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    horo = maintenant.strftime("%Y-%m-%dT%H:%M:%SZ")
    etat = lire_json(ETAT, {})
    erreurs = []
    try:
        id_bas, id_haut = plage(maintenant, etat, erreurs)
    except Exception as e:  # noqa: BLE001
        etat.update({"dernier_tirage_utc": horo, "erreur": str(e)[:300]})
        ecrire_json(ETAT, etat)
        raise

    pioche = random.sample(range(id_bas, id_haut), min(nombre, max(id_haut - id_bas, 1)))
    trouves, err = infos(pioche)
    erreurs.extend(err)

    base = lire_json(HASARD, {})
    existants, recents, vraies = len(trouves), 0, 0
    for g in trouves:
        cree = date_creation(g)
        if not cree or (maintenant - cree).days > FENETRE_JOURS:
            continue
        recents += 1
        nom = (g.get("name") or "").strip()
        if (g.get("visits") or 0) < SEUIL_VISITES or not nom or NOMS_PAR_DEFAUT.search(nom):
            continue
        vraies += 1
        u = str(g["id"])
        if u in base:
            continue
        createur = g.get("creator") or {}
        base[u] = {"univers": g["id"], "place": g.get("rootPlaceId"), "nom": nom, "cree": g.get("created"),
                   "genre": g.get("genre"), "genre_l1": g.get("genre_l1"), "genre_l2": g.get("genre_l2"),
                   "createur": createur.get("name"), "createur_type": createur.get("type"),
                   "max_joueurs": g.get("maxPlayers"), "prix": g.get("price"),
                   "tire_le": horo[:10], "visites_au_tirage": g.get("visits"), "joueurs_au_tirage": g.get("playing")}
    ecrire_json(HASARD, base)

    historique = etat.get("historique", [])
    historique.append({"date": horo[:10], "pioches": len(pioche), "existants": existants,
                       "crees_30j": recents, "vraies_sorties": vraies, "plage": [id_bas, id_haut]})
    etat.update({"dernier_tirage_utc": horo, "erreur": None, "erreurs": erreurs[-10:],
                 "historique": historique[-120:], "jeux_tires": len(base)})
    ecrire_json(ETAT, etat)
    resume(maintenant)
    return vraies, len(base)


def suivre(maintenant=None):
    """Relevé des jeux tirés (toutes les 6 heures) : pic approché de joueurs et visites, par jour UTC."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    jour = maintenant.strftime("%Y-%m-%d")
    ids = a_suivre(maintenant)
    trouves, erreurs = infos(ids)
    suivi = lire_json(SUIVI, {})
    garde = set(map(str, ids))
    for u in list(suivi):
        if u not in garde:
            del suivi[u]
    for g in trouves:
        u = str(g["id"])
        d = suivi.setdefault(u, {}).setdefault(jour, {})
        joueurs = g.get("playing") or 0
        d["max"] = max(d.get("max", 0), joueurs)
        d["releves"] = d.get("releves", 0) + 1
        if g.get("visits") is not None:
            d["visites"] = g["visits"]
        if g.get("favoritedCount") is not None:
            d["favoris"] = g["favoritedCount"]
    ecrire_json(SUIVI, suivi)
    etat = lire_json(ETAT, {})
    etat.update({"dernier_suivi_utc": maintenant.strftime("%Y-%m-%dT%H:%M:%SZ"), "jeux_suivis": len(ids),
                 "erreurs_suivi": erreurs[-10:]})
    ecrire_json(ETAT, etat)
    return len(trouves)


def a_suivre(maintenant=None):
    """Les numéros d'univers des jeux tirés à relever chaque heure (les plus récents, SUIVI_MAX au plus)."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    base = lire_json(HASARD, {})
    garde = []
    for u, j in base.items():
        cree = date_creation({"created": j.get("cree")})
        if cree and (maintenant - cree).days <= GARDER_JOURS:
            garde.append((cree, int(u)))
    return [u for _, u in sorted(garde, reverse=True)[:SUIVI_MAX]]


def resume(maintenant=None):
    """Par genre : jeux tirés, et combien ont dépassé 100 et 1 000 joueurs connectés ; mots de titre par semaine."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    base = lire_json(HASARD, {})
    suivi = lire_json(SUIVI, {})
    par_genre = collections.defaultdict(lambda: {"tires": 0, "plus_de_100": 0, "plus_de_1000": 0, "exemples_1000": []})
    mots = collections.defaultdict(collections.Counter)
    vides = {"", "a", "the", "an", "of", "and", "roblox", "simulator", "game", "obby", "[", "]"}
    for u, j in base.items():
        genre = j.get("genre_l1") or j.get("genre") or "inconnu"
        if j.get("genre_l2"):
            genre = f"{genre} / {j['genre_l2']}"
        pic = max([d.get("max") or 0 for d in suivi.get(u, {}).values()] + [j.get("joueurs_au_tirage") or 0])
        g = par_genre[genre]
        g["tires"] += 1
        if pic >= 100:
            g["plus_de_100"] += 1
        if pic >= 1000:
            g["plus_de_1000"] += 1
            if len(g["exemples_1000"]) < 5:
                g["exemples_1000"].append(j.get("nom"))
        cree = date_creation({"created": j.get("cree")})
        if cree:
            semaine = cree.strftime("%G-S%V")
            debut = re.sub(r"[^\w\s]", " ", (j.get("nom") or "").lower()).split()[:2]
            if debut and debut[0] not in vides:
                mots[semaine][" ".join(debut)] += 1
    sortie = {"mis_a_jour_utc": maintenant.strftime("%Y-%m-%dT%H:%M:%SZ"), "jeux_tires": len(base),
              "note": "pic de joueurs APPROCHÉ (4 relevés par jour) ; un jeu tiré récemment n'a pas encore eu le temps de monter",
              "par_genre": dict(sorted(par_genre.items(), key=lambda kv: -kv[1]["tires"])),
              "debuts_de_titre_par_semaine": {s: c.most_common(15) for s, c in sorted(mots.items())[-8:]}}
    ecrire_json(RESUME, sortie)
    return sortie


if __name__ == "__main__":
    maintenant = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    etat = lire_json(ETAT, {})
    if str(etat.get("dernier_tirage_utc", ""))[:10] != maintenant.strftime("%Y-%m-%d") or os.environ.get("FORCER_TIRAGE"):
        vraies, total = tirage(maintenant)
        print(f"Tirage : {vraies} vraies sorties trouvées ; {total} jeux tirés au hasard au total")
    n = suivre(maintenant)
    resume(maintenant)
    print(f"Suivi : {n} jeux tirés relevés")
