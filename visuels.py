"""Mesure visuelle des jeux suivis pour la Veille Zedd Labs (ajouté le 10/12/2026).

Pour chaque jeu de jeux.json :
- télécharge l'icône et les 2 premières images de la page du jeu (adresses publiques de Roblox) ;
- garde une petite copie dans data/visuels/<univers>/ (pour que les veilles puissent les regarder) ;
- calcule les couleurs dominantes, la luminosité, la saturation, la part de couleurs chaudes
  et le contraste, et écrit le tout dans data/visuels.json.

Lancé à la demande (bouton « Run workflow » ou commande gh workflow run visuels.yml)
par les veilles du mercredi et du dimanche, et en secours le mercredi et le dimanche à 6 h (Paris).
Aucun compte n'est utilisé. Aucun chiffre n'est inventé : une image qui ne se charge pas est notée
dans data/visuels.json (champ « erreurs ») et simplement absente.
"""
import colorsys
import datetime as dt
import io
import json
import os
import time
import urllib.error
import urllib.request

from PIL import Image

ICI = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ICI, "data")
DOSSIER = os.path.join(DATA, "visuels")
UA = {"User-Agent": "veille-zedd-labs/1.0 (mesure visuelle de pages publiques)", "Accept": "application/json"}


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


def demander(url, brut=False):
    derniere = None
    for essai in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read() if brut else json.load(r)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            derniere = e
            time.sleep(3 * (essai + 1))
    raise derniere


def paquets(liste, taille):
    for i in range(0, len(liste), taille):
        yield liste[i:i + taille]


# --- Couleurs ---------------------------------------------------------------

def nom_couleur(r, g, b):
    """Nom simple en français d'une couleur RVB (0-255)."""
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    h *= 360
    if v < 0.18:
        return "noir"
    if s < 0.15:
        return "blanc" if v > 0.85 else "gris"
    if s < 0.45 and v < 0.55 and 15 <= h < 50:
        return "marron"
    if h < 15 or h >= 345:
        return "rouge" if v > 0.35 else "bordeaux"
    if h < 40:
        return "orange" if v > 0.6 else "marron"
    if h < 65:
        return "jaune"
    if h < 160:
        return "vert"
    if h < 200:
        return "turquoise"
    if h < 255:
        return "bleu"
    if h < 290:
        return "violet"
    return "rose"


def mesurer(img):
    """Couleurs dominantes (6 au plus), luminosité, saturation, chaud, contraste (sur 100)."""
    petit = img.convert("RGB").resize((96, 96))
    q = petit.quantize(colors=6, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()
    total = 96 * 96
    couleurs = []
    for nb, idx in sorted(q.getcolors(), reverse=True):
        r, g, b = pal[idx * 3: idx * 3 + 3]
        couleurs.append({"hex": "#%02x%02x%02x" % (r, g, b), "nom": nom_couleur(r, g, b),
                         "part": round(100 * nb / total)})
    lum, sat, chaud, lums = 0.0, 0.0, 0, []
    for r, g, b in petit.getdata():
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        lum += v
        sat += s
        lums.append(v)
        if s > 0.25 and v > 0.2 and (h * 360 < 70 or h * 360 >= 330):
            chaud += 1
    moy = lum / total
    ecart = (sum((x - moy) ** 2 for x in lums) / total) ** 0.5
    return {"couleurs": couleurs, "luminosite": round(100 * moy), "saturation": round(100 * sat / total),
            "chaud": round(100 * chaud / total), "contraste": round(200 * ecart)}


def resume_noms(mesures):
    """Les couleurs principales d'un jeu, toutes images confondues (part moyenne)."""
    parts = {}
    for m in mesures:
        for c in m["couleurs"]:
            parts[c["nom"]] = parts.get(c["nom"], 0) + c["part"] / len(mesures)
    return [n for n, p in sorted(parts.items(), key=lambda x: -x[1]) if p >= 8][:4]


# --- Relevé -------------------------------------------------------------------

def main():
    maintenant = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    jeux = lire_json(os.path.join(ICI, "jeux.json"), [])
    univers = lire_json(os.path.join(DATA, "univers.json"), {})
    erreurs = []
    for j in jeux:
        p = str(j.get("place", "")).strip()
        if p.isdigit() and p not in univers:
            try:
                univers[p] = int(demander(f"https://apis.roblox.com/universes/v1/places/{p}/universe")["universeId"])
            except Exception as e:  # noqa: BLE001
                erreurs.append(f"place {p} : {e}")
    ecrire_json(os.path.join(DATA, "univers.json"), univers)

    noms = {univers[str(j["place"])]: (j.get("nom", ""), j["place"]) for j in jeux if str(j.get("place")) in univers}
    ids = sorted(noms)
    icones, images = {}, {}
    for lot in paquets(ids, 50):
        liste = ",".join(map(str, lot))
        try:
            for d in demander("https://thumbnails.roblox.com/v1/games/icons?universeIds=" + liste +
                              "&returnPolicy=PlaceHolder&size=256x256&format=Png&isCircular=false").get("data", []):
                if d.get("state") == "Completed" and d.get("imageUrl"):
                    icones[d["targetId"]] = d["imageUrl"]
        except Exception as e:  # noqa: BLE001
            erreurs.append(f"icônes {liste} : {e}")
        try:
            for d in demander("https://thumbnails.roblox.com/v1/games/multiget/thumbnails?universeIds=" + liste +
                              "&countPerUniverse=2&defaults=true&size=768x432&format=Png&isCircular=false").get("data", []):
                images[d["universeId"]] = [t["imageUrl"] for t in d.get("thumbnails", [])
                                           if t.get("state") == "Completed" and t.get("imageUrl")][:2]
        except Exception as e:  # noqa: BLE001
            erreurs.append(f"images {liste} : {e}")

    sortie = lire_json(os.path.join(DATA, "visuels.json"), {}).get("jeux", {})
    for u in ids:
        nom, place = noms[u]
        fiche = {"nom": nom, "place": place, "maj": maintenant.strftime("%Y-%m-%d")}
        dossier = os.path.join(DOSSIER, str(u))
        os.makedirs(dossier, exist_ok=True)
        mesures = []
        sources = ([("icone", icones[u])] if u in icones else []) + \
                  [(f"image{k + 1}", url) for k, url in enumerate(images.get(u, []))]
        for cle, url in sources:
            try:
                img = Image.open(io.BytesIO(demander(url, brut=True)))
                m = mesurer(img)
                fiche[cle] = m
                mesures.append(m)
                if cle == "icone":
                    img.convert("RGB").resize((192, 192)).save(os.path.join(dossier, "icone.jpg"), quality=82)
                else:
                    img.convert("RGB").resize((384, 216)).save(os.path.join(dossier, cle + ".jpg"), quality=78)
            except Exception as e:  # noqa: BLE001
                erreurs.append(f"{nom} {cle} : {e}")
        if mesures:
            fiche["couleurs_principales"] = resume_noms(mesures)
            for k in ("luminosite", "saturation", "chaud", "contraste"):
                fiche[k] = round(sum(m[k] for m in mesures) / len(mesures))
            sortie[str(u)] = fiche
    ecrire_json(os.path.join(DATA, "visuels.json"),
                {"maj_utc": maintenant.strftime("%Y-%m-%dT%H:%M:%SZ"), "jeux": sortie, "erreurs": erreurs[-30:]})
    print(f"{len(sortie)} jeux mesurés, {len(erreurs)} erreur(s)")
    for e in erreurs:
        print(" -", e)


if __name__ == "__main__":
    main()
