"""États mensuels des variables du réseau, tirés des séries de data/etat/ (feuille de route v0, bloc 3).

Usage : python scripts/etat.py [--ecrire]
Affiche, mois par mois, l'état de VE-POP, VE-SOND, VE-TGAUCHE, VE-RN, VE-MOBIL et VE-LYCEE selon les définitions de
modele/reseau/structure_v0.json ; avec --ecrire, complète modele/reseau/observations.json (les états déjà
inscrits ne sont pas modifiés, sauf le mois en cours de VE-SOND, VE-RN et VE-TGAUCHE, provisoire, recalculé à
chaque relevé hebdomadaire des sondages). VE-ECART vient de la collecte nocturne (data/historique/ecart_FR_DE_pb.csv).

Sondages : moyenne des hypothèses du mois qui testent Édouard Philippe (hypothèse principale). Les états VE-RN et
VE-SOND suivent leur définition (moyenne publiée, sans correction). La moyenne corrigée de l'erreur historique
(data/etat/erreur_sondages.json : résultat moins moyenne du dernier mois, 2012, 2017 et 2022, par bloc) est
affichée à côté : elle vaut pour le dernier mois avant le scrutin, et son usage plus tôt dans la campagne est un
point ouvert de la procédure du réseau.
"""
import json
import statistics
import sys

from commun import RACINE, lire_json, lire_jsonl

CORRECTION = {"RN": 0.0, "centre": 0.0, "gauche": 0.0, "droite": 0.0}   # appliquée aux états : aucune (définition)
HISTORIQUE = (lire_json("data/etat/erreur_sondages.json") or {}).get("correction_moyenne", {})
# Rattachements ajoutés le 23 novembre 2026 (Lagarde, Bayrou, Darmanin, Le Maire, Lecornu au centre ; Hollande, Royal,
# Guedj, Maurel à gauche) : testés sans être rattachés à un bloc, ils n'étaient comptés nulle part
# (rapport modele/reseau/rapports/2026-11-23_sondages.md). Hors bloc : voir test_blocs_des_sondages.
BLOCS = {"Le Pen": "RN", "Bardella": "RN",
         "Philippe": "centre", "Attal": "centre", "Lagarde": "centre", "Bayrou": "centre", "Darmanin": "centre",
         "Le Maire": "centre", "Lecornu": "centre",
         "Mélenchon": "gauche", "Glucksmann": "gauche", "Ruffin": "gauche", "Tondelier": "gauche", "Roussel": "gauche",
         "Faure": "gauche", "Hollande": "gauche", "Royal": "gauche", "Guedj": "gauche", "Maurel": "gauche",
         "Retailleau": "droite", "Lisnard": "droite", "Wauquiez": "droite", "Bertrand": "droite"}


SEUIL_SERRE = 2.0   # VE-SOND « serré » : deux premiers blocs derrière le RN à 2 points ou moins (16 octobre 2026)


def etat_sond(moy):
    """État de VE-SOND à partir de la moyenne du mois par bloc (centre, gauche, droite)."""
    o = sorted(moy, key=moy.get, reverse=True)
    if len(o) > 1 and moy[o[0]] - moy[o[1]] <= SEUIL_SERRE:
        return "serré"
    return o[0]


def etat_tete_gauche(liste):
    """État de VE-TGAUCHE (4 décembre 2026) : candidat de gauche en tête, moyenne du mois de chaque candidat de gauche
    testé dans au moins la moitié des hypothèses ; « serré » si les deux premiers sont à SEUIL_SERRE points ou moins ;
    sinon « Mélenchon », « Glucksmann » ou « autre »."""
    acc = {}
    for sc in liste:
        for k, v in sc.items():
            if bloc(k) == "gauche":
                acc.setdefault(k, []).append(v)
    moy = {k: statistics.mean(v) for k, v in acc.items() if len(v) >= len(liste) / 2}
    if not moy:
        return None
    o = sorted(moy, key=moy.get, reverse=True)
    if len(o) > 1 and moy[o[0]] - moy[o[1]] <= SEUIL_SERRE:
        return "serré"
    return next((c for c in ("Mélenchon", "Glucksmann") if c in o[0]), "autre")


SONDAGES_MOIS_EN_COURS = ("VE-SOND", "VE-RN", "VE-TGAUCHE")


def completer(o, e, mois_courant):
    """Complète les observations : un état déjà inscrit n'est pas modifié, sauf, pour les variables tirées des
    sondages, celui du mois en cours, provisoire et recalculé à chaque relevé (4 décembre 2026, demande de Nathan :
    le duel doit réagir dans le mois, sans attendre le cycle)."""
    for v, d in e.items():
        if v.startswith("_"):
            continue
        for m, s in d.items():
            if m < "2026-10":
                continue
            if m == mois_courant and v in SONDAGES_MOIS_EN_COURS:
                o["etats"].setdefault(v, {})[m] = s
            else:
                o["etats"].setdefault(v, {}).setdefault(m, s)
    return o


def bloc(nom):
    return next((b for k, b in BLOCS.items() if k in nom), None)


def etats():
    out = {}
    for p in lire_jsonl("data/etat/popularite.jsonl"):
        v = p.get("president")
        if v is not None:
            out.setdefault("VE-POP", {})[p["mois"]] = "< 25 %" if v < 25 else "25-35 %" if v <= 35 else "> 35 %"
    parmois = {}
    for s in lire_jsonl("data/etat/sondages.jsonl"):
        if any("Philippe" in k for k in s["scores"]):
            parmois.setdefault(s["date_fin_terrain"][:7], []).append(s["scores"])
    for m, liste in parmois.items():
        rn = statistics.mean(max(v for k, v in sc.items() if bloc(k) == "RN") for sc in liste if any(bloc(k) == "RN" for k in sc))
        rn += CORRECTION["RN"]
        out.setdefault("VE-RN", {})[m] = "< 30 %" if rn < 30 else "30-35 %" if rn <= 35 else "> 35 %"
        meilleur = {}
        for sc in liste:
            for b in ("centre", "gauche", "droite"):
                vals = [v for k, v in sc.items() if bloc(k) == b]
                if vals:
                    meilleur.setdefault(b, []).append(max(vals) + CORRECTION[b])
        moy = {b: statistics.mean(v) for b, v in meilleur.items()}
        tg = etat_tete_gauche(liste)
        if tg:
            out.setdefault("VE-TGAUCHE", {})[m] = tg
        if moy:
            out.setdefault("VE-SOND", {})[m] = etat_sond(moy)
            corr = {b: round(v + HISTORIQUE.get(b, 0), 1) for b, v in moy.items()}
            out.setdefault("_corrigee", {})[m] = {"RN": round(rn + HISTORIQUE.get("RN", 0), 1), **corr}
    for j in lire_jsonl("data/etat/mobilisation.jsonl"):
        m = j["date"][:7]
        man, eta = j.get("manifestants_interieur"), j.get("etablissements_perturbes_education")
        if man is not None:
            e = "forte" if man > 500000 else "modérée" if man >= 200000 else "calme"
            o = out.setdefault("VE-MOBIL", {})
            o[m] = max(o.get(m, "calme"), e, key=["calme", "modérée", "forte"].index)
        if eta is not None:
            e = "forte" if eta >= 1000 else "modérée" if eta >= 300 else "calme"
            o = out.setdefault("VE-LYCEE", {})
            o[m] = max(o.get(m, "calme"), e, key=["calme", "modérée", "forte"].index)
    return out


if __name__ == "__main__":
    e = etats()
    for v, d in sorted(e.items()):
        print(v, " ".join(f"{m}:{s}" for m, s in sorted(d.items())[-6:]))
    if "--ecrire" in sys.argv:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        f = "modele/reseau/observations.json"
        o = completer(lire_json(f) or {"etats": {}}, e, datetime.now(ZoneInfo("Europe/Paris")).strftime("%Y-%m"))
        (RACINE / f).write_text(json.dumps(o, ensure_ascii=False, indent=1), "utf-8")
        print("observations complétées")
