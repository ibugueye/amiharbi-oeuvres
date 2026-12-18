"""tables_kerjen.py - tables analytiques du cas Kër Jën."""
import numpy as np
import pandas as pd
from donnees_kerjen import ventes, clients, FETES


def calendrier(debut="2024-01-01", fin="2025-12-31"):
    jours = pd.date_range(debut, fin)
    cal = pd.DataFrame({"date": jours})
    cal["jour_semaine"] = cal["date"].dt.dayofweek
    cal["mois"] = cal["date"].dt.month
    cal["froide"] = cal["mois"].isin([12, 1, 2, 3, 4, 5])
    cal["fete"] = cal["date"].isin(FETES) | \
        (cal["date"] + pd.Timedelta(days=1)).isin(FETES)
    cal["tourisme"] = cal["mois"].isin([12, 1, 2, 7, 8])
    return cal.set_index("date")


def demande_journaliere():
    """Une ligne par jour et par produit, jours sans vente compris."""
    v = ventes()
    d = v.pivot_table(index="date", columns="produit", values="kg",
                      aggfunc="sum", fill_value=0.0)
    d = d.reindex(pd.date_range("2024-01-01", "2025-12-31"),
                  fill_value=0.0)
    d.index.name = "date"
    long = d.stack().rename("kg").reset_index()
    return long.merge(calendrier(), left_on="date", right_index=True)


def table_clients(date_ref, histoire=180, horizon=90):
    """Une ligne par client actif à date_ref.

    Variables : calculées sur les `histoire` jours précédant date_ref.
    Cible : 1 si le client ne commande plus dans les `horizon` jours
    suivants (attrition), 0 sinon.
    """
    v = ventes()
    v["ca"] = v["kg"] * v["prix_kg"]
    ref = pd.Timestamp(date_ref)
    passe = v[(v["date"] < ref) & (v["date"] >= ref
                                   - pd.Timedelta(days=histoire))]
    futur = v[(v["date"] >= ref) & (v["date"] < ref
                                    + pd.Timedelta(days=horizon))]
    cmd = passe.groupby(["client", "date"])["ca"].sum().reset_index()
    t = cmd.groupby("client").agg(
        derniere=("date", "max"), nb_commandes=("date", "size"),
        ca_total=("ca", "sum"), panier_moyen=("ca", "mean"))
    t["recence_j"] = (ref - t["derniere"]).dt.days
    mi = ref - pd.Timedelta(days=histoire / 2)
    recent = cmd[cmd["date"] >= mi].groupby("client").size()
    ancien = cmd[cmd["date"] < mi].groupby("client").size()
    t["tendance"] = (recent.reindex(t.index, fill_value=0) + 1) / \
        (ancien.reindex(t.index, fill_value=0) + 1)
    t["nb_produits"] = passe.groupby("client")["produit"].nunique()
    ecarts = cmd.groupby("client")["date"].apply(
        lambda s: s.diff().dt.days.mean())
    t["ecart_moyen_j"] = ecarts.fillna(histoire)
    t["part_noble"] = passe.assign(noble=passe["produit"].isin(
        ["thiof", "dorade", "capitaine", "sole", "carpe rouge"]) *
        passe["ca"]).groupby("client")["noble"].sum() / t["ca_total"]
    t = t[t["recence_j"] <= 30]                  # clients encore actifs
    t["parti"] = (~t.index.isin(futur["client"].unique())).astype(int)
    t = t.join(clients()[["segment", "zone"]])
    return t.drop(columns="derniere")


def table_attrition(debut="2024-07-31", fin="2025-09-30"):
    """Empile les tables clients à chaque fin de mois (date de référence)."""
    morceaux = []
    for d in pd.date_range(debut, fin, freq="ME"):
        t = table_clients(d)
        t["date_ref"] = d
        morceaux.append(t)
    return pd.concat(morceaux)
