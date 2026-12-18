"""Code du chapitre 05-intelligence - Le modèle AMIHARBI (Amiharbi Gueye)."""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import statsmodels.formula.api as smf
from donnees_kerjen import ventes, clients, PRODUITS
from tables_kerjen import calendrier

pd.set_option("display.width", 78)
v = ventes()
v["ca"] = v["kg"] * v["prix_kg"]
v = v.merge(PRODUITS[["achat_kg", "famille"]], left_on="produit",
            right_index=True, validate="many_to_one")
v["marge"] = v["kg"] * (v["prix_kg"] - v["achat_kg"])
cl = clients()
v = v.merge(cl[["segment"]], left_on="client", right_index=True,
            validate="many_to_one")

mensuel = v.groupby(v["date"].dt.to_period("M"))[["ca", "marge"]].sum() / 1e6
fig, ax = plt.subplots(figsize=(6.2, 2.8))
x = mensuel.index.to_timestamp()
ax.bar(x, mensuel["ca"], width=20, color="#9ac1ec",
       label="chiffre d'affaires")
ax.bar(x, mensuel["marge"], width=20, color="#257de0", label="marge brute")
ax.set_ylabel("M FCFA")
ax.legend(fontsize=8)
an = v.groupby(v["date"].dt.year)[["ca", "marge"]].sum() / 1e6
an["taux_marge"] = an["marge"] / an["ca"]
print(an.round(3))

cmd_jour = v.groupby("date")["commande"].nunique()
cal = calendrier()
cmd_jour = cmd_jour.reindex(cal.index, fill_value=0)
jours = ["lun", "mar", "mer", "jeu", "ven", "sam", "dim"]
par_jour = cmd_jour.groupby(cal["jour_semaine"]).mean()
par_mois = cmd_jour.groupby(cal["mois"]).mean()
fig, axes = plt.subplots(1, 2, figsize=(6.2, 2.6), sharey=True)
axes[0].bar(jours, par_jour.values, color="#257de0")
axes[1].bar(par_mois.index, par_mois.values, color="#00b894")
axes[1].set_xticks(range(1, 13))
axes[0].set_ylabel("commandes par jour")
print(f"vendredi + samedi : {par_jour[[4, 5]].mean():.0f} commandes/jour"
      f" | dimanche : {par_jour[6]:.0f}")

ca_client = v.groupby("client")["ca"].sum().sort_values(ascending=False)
part_cum = ca_client.cumsum() / ca_client.sum()
x = np.arange(1, len(ca_client) + 1) / len(ca_client)
fig, ax = plt.subplots(figsize=(4.2, 3.4))
ax.plot(np.r_[0, x], np.r_[0, part_cum], lw=2)
ax.plot([0, 1], [0, 1], color="#9a9a9a", ls="--", lw=0.8)
ax.set_xlabel("part cumulée des clients")
ax.set_ylabel("part cumulée du CA")
ax.set_aspect("equal")
for p in [0.1, 0.2, 0.5]:
    part = part_cum.iloc[int(p * len(x)) - 1]
    print(f"les {p:.0%} premiers clients font {part:.0%} du chiffre"
          " d'affaires")

# Classement ABC : A = 80 % du CA, B = 15 %, C = 5 %
classe = pd.cut(part_cum, [0, 0.80, 0.95, 1.0], labels=["A", "B", "C"])
abc = pd.DataFrame({"classe": classe}).join(cl["segment"])
print(pd.crosstab(abc["segment"], abc["classe"], margins=True,
                  margins_name="total"))

from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score

v["noble"] = (v["famille"] == "noble").astype(float)
cmd = v.groupby(["client", "date"]).agg(ca=("ca", "sum"),
                                        noble=("noble", "mean"))
comport = cmd.groupby("client").agg(commandes=("ca", "size"),
                                    panier=("ca", "median"),
                                    part_noble=("noble", "mean"))
comport["jours_actifs"] = v.groupby("client")["date"].agg(
    lambda d: (d.max() - d.min()).days + 1)
comport["frequence"] = comport["commandes"] / comport["jours_actifs"] * 7
X = np.column_stack([np.log(comport["panier"]),
                     np.log(comport["frequence"]),
                     comport["part_noble"]])
Xs = StandardScaler().fit_transform(X)
for k in range(2, 7):
    km = KMeans(n_clusters=k, n_init=10, random_state=0).fit(Xs)
    print(f"k = {k} : silhouette {silhouette_score(Xs, km.labels_):.3f}")

km = KMeans(n_clusters=4, n_init=10, random_state=0).fit(Xs)
comport["groupe"] = km.labels_
profil = comport.groupby("groupe").agg(
    clients=("commandes", "size"), panier=("panier", "median"),
    cmd_semaine=("frequence", "median"), part_noble=("part_noble", "mean"))
print(profil.round(2))
print(pd.crosstab(comport["groupe"], cl.loc[comport.index, "segment"]))

v["rel"] = v["prix_kg"] / v["produit"].map(PRODUITS["vente_kg"])
jour = pd.DataFrame({
    "commandes": v.groupby("date")["commande"].nunique(),
    "indice_prix": v.groupby("date")["rel"].median()}).join(cal)
jour = jour[jour["indice_prix"].notna()]
mod = smf.ols("np.log(commandes) ~ np.log(indice_prix) + C(jour_semaine)"
              " + fete + tourisme + C(mois)", data=jour).fit()
b = mod.params["np.log(indice_prix)"]
lo, hi = mod.conf_int().loc["np.log(indice_prix)"]
print(f"élasticité des commandes au prix : {b:.2f}"
      f"  IC 95 % [{lo:.2f} ; {hi:.2f}]")
print(f"effet d'une veille ou d'un jour de fête :"
      f" {np.expm1(mod.params['fete[T.True]']):+.0%} de commandes")

ca_tot = v["ca"].sum()
actifs_fin = (v[v["date"] > "2025-11-30"]["client"].nunique())
indicateurs = pd.Series({
    "taux de marge brute": f"{v['marge'].sum() / ca_tot:.1%}",
    "part du CA des 20 % premiers clients":
        f"{part_cum.iloc[int(0.2 * len(x)) - 1]:.0%}",
    "commandes par jour (moyenne)": f"{cmd_jour.mean():.0f}",
    "panier moyen (FCFA)": f"{v.groupby('commande')['ca'].sum().mean():,.0f}",
    "clients actifs en décembre 2025": f"{actifs_fin}",
    "élasticité des commandes au prix": f"{b:.2f}",
})
print(indicateurs.to_string())

plt.show()
