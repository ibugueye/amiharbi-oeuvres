"""Code du chapitre 04-modelisation - Le modèle AMIHARBI (Amiharbi Gueye)."""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from donnees_kerjen import ventes, clients, PRODUITS, FETES

pd.set_option("display.width", 78)
pd.set_option("display.max_columns", 9)

from matplotlib.patches import FancyBboxPatch

def boite(ax, x, y, titre, champs, couleur):
    h = 0.45 + 0.32 * len(champs)
    ax.add_patch(FancyBboxPatch((x, y), 3.2, h,
                 boxstyle="round,pad=0.04,rounding_size=0.15",
                 fc="white", ec=couleur, lw=1.6))
    ax.add_patch(FancyBboxPatch((x, y + h - 0.45), 3.2, 0.45,
                 boxstyle="round,pad=0.04,rounding_size=0.15",
                 fc=couleur, ec=couleur))
    ax.text(x + 1.6, y + h - 0.22, titre, ha="center", va="center",
            color="white", fontsize=8, fontweight="bold")
    for k, c in enumerate(champs):
        ax.text(x + 0.15, y + h - 0.7 - 0.32 * k, c, fontsize=6.5,
                va="center", family="DejaVu Sans Mono")
    return x + 1.6, y + h / 2

fig, ax = plt.subplots(figsize=(6.2, 4.0))
ax.set_xlim(0, 13); ax.set_ylim(0, 8.4); ax.axis("off")
f = boite(ax, 4.9, 2.9, "FAIT : lignes", ["commande", "date (clé)",
          "client (clé)", "produit (clé)", "kg", "prix_kg", "ca"],
          "#f47230")
dims = [boite(ax, 0.2, 5.6, "DIM : client", ["client (clé)", "segment",
              "zone", "debut, fin"], "#257de0"),
        boite(ax, 9.6, 5.6, "DIM : produit", ["produit (clé)", "famille",
              "achat_kg", "conservation_j"], "#257de0"),
        boite(ax, 4.9, 0.0, "DIM : calendrier", ["date (clé)",
              "jour_semaine", "mois, saison", "fete, tourisme"],
              "#00b894")]
for d in dims:
    ax.plot([f[0], d[0]], [f[1], d[1]], color="#9a9a9a", lw=1, zorder=0)

def calendrier(debut="2024-01-01", fin="2025-12-31"):
    jours = pd.date_range(debut, fin)
    cal = pd.DataFrame({"date": jours})
    cal["jour_semaine"] = cal["date"].dt.dayofweek       # 0 = lundi
    cal["mois"] = cal["date"].dt.month
    cal["saison"] = np.where(cal["mois"].isin([12, 1, 2, 3, 4, 5]),
                             "froide", "chaude")
    cal["fete"] = cal["date"].isin(FETES) | \
        (cal["date"] + pd.Timedelta(days=1)).isin(FETES)
    cal["tourisme"] = cal["mois"].isin([12, 1, 2, 7, 8])
    return cal.set_index("date")

cal = calendrier()
print(cal.head())
print(f"{len(cal)} jours, dont {cal['fete'].sum()} jours de fête ou de"
      " veille de fête")

v = ventes()
cl = clients()
lignes = (v.merge(cl[["segment", "zone"]], left_on="client",
                  right_index=True, how="left", validate="many_to_one")
           .merge(PRODUITS[["famille", "achat_kg"]], left_on="produit",
                  right_index=True, how="left", validate="many_to_one")
           .merge(cal, left_on="date", right_index=True, how="left",
                  validate="many_to_one"))
lignes["ca"] = lignes["kg"] * lignes["prix_kg"]
lignes["marge"] = lignes["kg"] * (lignes["prix_kg"] - lignes["achat_kg"])
assert len(lignes) == len(v), "la jointure a changé le nombre de lignes"
assert lignes[["segment", "famille"]].notna().all().all()
print(", ".join(lignes.columns[:9]))
print(", ".join(lignes.columns[9:]))

cl_err = pd.concat([cl, cl.loc[["C150"]]])
try:
    v.merge(cl_err[["segment"]], left_on="client", right_index=True,
            validate="many_to_one")
except Exception as e:
    print("erreur détectée :", type(e).__name__)
sans_controle = v.merge(cl_err[["segment"]], left_on="client",
                        right_index=True)
print(f"sans contrôle : {len(sans_controle) - len(v)} lignes en trop,"
      " sans aucun message")

from tables_kerjen import demande_journaliere, table_clients

dem = demande_journaliere()
print(dem[["date", "produit", "kg", "jour_semaine", "fete"]].head())
print(f"grain : {dem['date'].nunique()} jours x {dem['produit'].nunique()}"
      f" produits = {len(dem)} lignes")
assert not dem.duplicated(["date", "produit"]).any()
print(f"jours sans aucune vente de langouste :"
      f" {(dem.query('produit == \"langouste\"')['kg'] == 0).sum()}")

tc = table_clients("2025-06-30")
print(tc[["segment", "nb_commandes", "recence_j", "tendance",
          "ecart_moyen_j", "parti"]].head().round(2))
print(f"{len(tc)} clients actifs au 30/06/2025,"
      f" dont {tc['parti'].sum()} partis dans les 90 jours suivants")

from tables_kerjen import table_attrition

T = table_attrition()
print(f"{len(T)} situations client-date, {T['parti'].sum()} départs"
      f" ({T['parti'].mean():.1%})")
print(T.groupby("segment")["parti"].agg(["size", "mean"]).round(3))

from sklearn.metrics import roc_auc_score

v = ventes()
derniere = v.groupby("client")["date"].max()
jours_restants = (derniere.reindex(T.index).to_numpy()
                  - T["date_ref"].to_numpy()) / np.timedelta64(1, "D")
print(f"AUC de la récence (information disponible)  :"
      f" {roc_auc_score(T['parti'], T['recence_j']):.3f}")
print(f"AUC de la dernière commande connue (fuite) :"
      f" {roc_auc_score(T['parti'], -jours_restants):.3f}")

plt.show()
