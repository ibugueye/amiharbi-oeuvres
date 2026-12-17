"""Variables de surveillance : une ligne par compte et par jour (chapitre 17).

Chaque variable décrit les derniers jours d'un compte, jusqu'au jour inclus. Elles
servent aux règles, aux modèles et aux analystes, qui doivent pouvoir les lire."""
import numpy as np
import pandas as pd

SEUIL_DECLARATIF = 100_000        # illustratif, comme dans le générateur
VARIABLES = ["recus_2j", "expediteurs_2j", "nouveaux_expediteurs_2j", "envoyes_2j",
             "part_ressortie_2j", "destinataires_2j", "nouveaux_destinataires_2j",
             "envoyes_relatifs", "depots_sous_seuil_3j", "operations_jour",
             "activite_relative", "anciennete"]


def _glissant(table: pd.DataFrame, colonne: str, jours: int) -> pd.Series:
    """Somme sur les `jours` derniers jours, jour courant compris, par compte."""
    return (table.groupby("client")[colonne]
            .transform(lambda s: s.rolling(jours, min_periods=1).sum()))


def variables_jour(operations: pd.DataFrame, clients: pd.DataFrame) -> pd.DataFrame:
    ops = operations.assign(jour=pd.to_datetime(operations["jour"]))
    jours = pd.date_range(ops["jour"].min(), ops["jour"].max(), freq="D")
    grille = pd.MultiIndex.from_product([sorted(ops["client"].unique()), jours],
                                        names=["client", "jour"])
    t = pd.DataFrame(index=grille)

    envois = ops[ops["type"] == "envoi"]
    # Une première fois : ce couple expéditeur -> destinataire n'avait jamais servi.
    premiere = envois.groupby(["client", "contrepartie"])["jour"].transform("min") == envois["jour"]
    recus = envois.assign(nouveau=premiere.to_numpy()).rename(
        columns={"client": "expediteur", "contrepartie": "client"})
    r = recus.groupby(["client", "jour"]).agg(recus=("montant", "sum"),
                                              nouveaux=("nouveau", "sum"))
    e = envois.assign(nouveau=premiere.to_numpy()).groupby(["client", "jour"]).agg(
        envoyes=("montant", "sum"), nouveaux_dest=("nouveau", "sum"))
    t = t.join(r).join(e)
    depots = ops[(ops["type"] == "depot") & (ops["montant"] >= 0.9 * SEUIL_DECLARATIF)
                 & (ops["montant"] < SEUIL_DECLARATIF)]
    t = t.join(depots.groupby(["client", "jour"]).size().rename("sous_seuil"))
    t = t.join(ops.groupby(["client", "jour"]).size().rename("operations_jour"))
    t = t.fillna(0).reset_index()

    t["recus_2j"] = _glissant(t, "recus", 2)
    t["envoyes_2j"] = _glissant(t, "envoyes", 2)
    t["nouveaux_expediteurs_2j"] = _glissant(t, "nouveaux", 2)
    t["nouveaux_destinataires_2j"] = _glissant(t, "nouveaux_dest", 2)
    t["depots_sous_seuil_3j"] = _glissant(t, "sous_seuil", 3)
    # Envoyé ces deux jours, rapporté à ce que le compte envoie d'habitude en deux jours.
    habituel = t.groupby("client")["envoyes"].transform(
        lambda s: s.shift(2).rolling(30, min_periods=7).mean())
    t["envoyes_relatifs"] = t["envoyes_2j"] / (2 * habituel.fillna(0) + 5_000)
    t["part_ressortie_2j"] = np.where(t["recus_2j"] > 0, t["envoyes_2j"] / t["recus_2j"], 0.0)
    # Nombre d'interlocuteurs distincts sur deux jours : compté sur les opérations.
    for nom, cote, autre in [("expediteurs_2j", "contrepartie", "client"),
                             ("destinataires_2j", "client", "contrepartie")]:
        paires = envois[[cote, autre, "jour"]].rename(columns={cote: "client", autre: "autre"})
        paires = pd.concat([paires, paires.assign(jour=paires["jour"] + pd.Timedelta(days=1))])
        n = paires.groupby(["client", "jour"])["autre"].nunique().rename(nom)
        t = t.merge(n, on=["client", "jour"], how="left")
        t[nom] = t[nom].fillna(0)
    moyenne = t.groupby("client")["operations_jour"].transform(
        lambda s: s.shift(1).rolling(30, min_periods=7).mean())
    t["activite_relative"] = t["operations_jour"] / (moyenne.fillna(1.0) + 1.0)
    inscr = pd.to_datetime(clients.set_index("client")["inscription"])
    t["anciennete"] = (t["jour"] - inscr.reindex(t["client"]).to_numpy()).dt.days
    return t[t["anciennete"] >= 0][["client", "jour", *VARIABLES]].reset_index(drop=True)


def etiqueter(table: pd.DataFrame, fraude: pd.DataFrame, duree: int = 3) -> pd.Series:
    """1 pour un compte frauduleux entre le début du scénario et `duree` jours après."""
    f = fraude.assign(debut=pd.to_datetime(fraude["debut"]))
    y = pd.Series(0, index=table.index)
    for c, d in zip(f["client"], f["debut"], strict=True):
        dans = (table["client"] == c) & (table["jour"] >= d) & (
            table["jour"] <= d + pd.Timedelta(days=duree))
        y[dans] = 1
    return y
