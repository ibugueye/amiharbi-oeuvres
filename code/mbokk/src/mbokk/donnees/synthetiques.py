"""Générateur de données synthétiques réalistes pour Mbokk (chapitre 15).

Il fabrique une population de clients fictifs et six mois de leur activité :
dépôts, retraits, envois, cotisations de tontine, prêts et leur issue, et quelques
fraudes connues. Tout est tiré au hasard à partir d'une graine : mêmes paramètres,
mêmes données.

Chaque client a des caractéristiques cachées (revenu, régularité, fiabilité) qui
gouvernent son comportement. Elles sont écrites à part, dans « verite.csv », pour
vérifier qu'un modèle les retrouve. Elles ne doivent JAMAIS servir de variables :
dans la réalité, on ne les connaît pas.

Usage : python -m mbokk.donnees.synthetiques --sortie donnees/ [--clients 5000]"""
import argparse
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

PROFILS = {
    #             part, revenu journalier médian (F), envois par jour, part en tontine
    "commercante": (0.45, 6_000, 0.30, 0.70),
    "salarie":     (0.20, 7_000, 0.15, 0.35),
    "etudiant":    (0.15, 1_500, 0.10, 0.20),
    "artisan":     (0.12, 4_500, 0.20, 0.45),
    "famille":     (0.08, 2_500, 0.12, 0.40),   # vit surtout d'envois de la diaspora
}
QUARTIERS = ["Castors", "Grand Yoff", "Médina", "Pikine", "Guédiawaye", "Parcelles",
             "Ngor", "Ouakam", "Rufisque", "Thiaroye"]
COTISATIONS = [1_000, 2_000, 5_000, 10_000]
SEUIL_DECLARATIF = 100_000           # seuil illustratif autour duquel on fractionne


@dataclass
class Parametres:
    graine: int = 2027
    nb_clients: int = 5_000
    nb_agents: int = 50
    debut: date = date(2027, 1, 1)
    jours: int = 180
    tabaski: date = date(2027, 5, 17)    # date approximative : elle dépend de la lune
    taux_defaut_cible: float = 0.08
    nb_comptes_de_passage: int = 12
    nb_fractionneurs: int = 8
    # Scénarios ajoutés au chapitre 17, absents par défaut : les règles ne les visent pas.
    nb_prises_de_controle: int = 0
    nb_passages_discrets: int = 0
    # Ajouté au chapitre 23 : part des clientes qui cessent d'utiliser Mbokk chaque mois.
    # Nulle par défaut, pour ne pas changer les données des chapitres 15 à 17.
    attrition_mensuelle: float = 0.0
    sortie: Path = field(default_factory=lambda: Path("donnees"))


def _arrondir(montants: np.ndarray, pas: int = 500) -> np.ndarray:
    """Les gens envoient des montants ronds : 5 000, 12 500, pas 12 347."""
    return np.maximum(pas, (np.round(montants / pas) * pas)).astype(np.int64)


def _facteur_saison(jour: date, p: Parametres) -> float:
    """Pic avant la Tabaski, petit pic de fin de mois."""
    avant_fete = (p.tabaski - jour).days
    facteur = 1.0
    if 0 <= avant_fete <= 10:
        facteur *= 1.0 + 1.5 * (10 - avant_fete) / 10       # jusqu'à 2,5 fois la veille
    if jour.day >= 27 or jour.day <= 2:
        facteur *= 1.25
    return facteur


class Generateur:
    def __init__(self, p: Parametres):
        self.p = p
        self.r = np.random.default_rng(p.graine)
        self._lignes: list[tuple[int, str, int, int, int, int]] = []

    # -- Population -----------------------------------------------------------------------
    def population(self) -> pd.DataFrame:
        n, r = self.p.nb_clients, self.r
        noms = list(PROFILS)
        parts = np.array([PROFILS[k][0] for k in noms])
        profil = r.choice(noms, size=n, p=parts / parts.sum())
        revenu = np.array([PROFILS[k][1] for k in profil]) * r.lognormal(0, 0.45, n)
        clients = pd.DataFrame({
            "client": [f"C{i:05d}" for i in range(n)],
            "profil": profil,
            "quartier": r.choice(QUARTIERS, size=n),
            "inscription": [self.p.debut + timedelta(days=int(d))
                            for d in r.integers(0, 60, n)],
            "niveau": r.choice([1, 2, 3], size=n, p=[0.55, 0.40, 0.05]),
        })
        # Ce qu'on ne connaît pas dans la réalité, et que le modèle devra approcher.
        self.verite = pd.DataFrame({
            "client": clients["client"],
            "revenu_journalier": revenu.round().astype(int),
            "regularite": r.beta(4, 2, n).round(3),        # régularité des rentrées
            "fiabilite": r.beta(5, 1.6, n).round(3),       # tient-on ses engagements ?
        })
        # Chaque client a quelques contacts, plutôt dans son quartier.
        idx = np.arange(n)
        meme = {q: idx[clients["quartier"].to_numpy() == q] for q in QUARTIERS}
        contacts = np.empty((n, 6), dtype=np.int64)
        for i in range(n):
            proches = meme[clients.at[i, "quartier"]]
            k = r.integers(2, 5)
            choix = list(r.choice(proches, size=k)) + list(r.integers(0, n, 6 - k))
            contacts[i] = [c if c != i else (i + 1) % n for c in choix]
        self.contacts = contacts
        self.clients = clients
        return clients

    # -- Activité quotidienne -----------------------------------------------------------------
    def activite(self) -> pd.DataFrame:
        p, r, n = self.p, self.r, self.p.nb_clients
        profil = self.clients["profil"].to_numpy()
        revenu = self.verite["revenu_journalier"].to_numpy().astype(float)
        regul = self.verite["regularite"].to_numpy()
        debut_i = np.array([(d - p.debut).days for d in self.clients["inscription"]])
        taux_envoi = np.array([PROFILS[k][2] for k in profil])
        solde = np.zeros(n, dtype=np.int64)
        lignes: list[tuple[int, str, int, int, int, int]] = []
        for j in range(p.jours):
            jour = p.debut + timedelta(days=j)
            actifs = debut_i <= j
            s = _facteur_saison(jour, p)
            # Rentrées : dépôts chez l'agent (commerçantes, artisans), salaires, envois diaspora.
            depot_prob = np.where(np.isin(profil, ["commercante", "artisan"]),
                                  0.15 + 0.35 * regul, 0.04)
            depose = actifs & (r.random(n) < depot_prob)
            montant = _arrondir(revenu * r.lognormal(0.8, 0.5, n) * s)
            salaire = actifs & (profil == "salarie") & (jour.day == 28)
            montant = np.where(salaire, _arrondir(revenu * 22), montant)
            diaspora = actifs & np.isin(profil, ["famille", "etudiant"]) & (jour.day == 5)
            montant = np.where(diaspora, _arrondir(revenu * 25 * r.lognormal(0, 0.3, n)), montant)
            entree = depose | salaire | diaspora
            agents = r.integers(0, p.nb_agents, n)
            for i in np.flatnonzero(entree):
                type_ = "reception" if (salaire[i] or diaspora[i]) else "depot"
                lignes.append((j, type_, int(i), -1, int(montant[i]),
                               int(agents[i]) if type_ == "depot" else -1))
            solde += np.where(entree, montant, 0)
            # Envois vers les contacts.
            nb_envois = r.poisson(taux_envoi * s * actifs)
            for i in np.flatnonzero(nb_envois):
                for _ in range(int(nb_envois[i])):
                    m = int(_arrondir(np.array([revenu[i] * r.lognormal(0.3, 0.7) * s]))[0])
                    if m > solde[i]:
                        break
                    dest = int(self.contacts[i, r.integers(0, 6)])
                    solde[i] -= m
                    solde[dest] += m
                    lignes.append((j, "envoi", int(i), dest, m, -1))
            # Retraits quand le solde dépasse ce qu'on veut garder.
            garde = revenu * (3 + 10 * regul)
            retire = actifs & (solde > garde) & (r.random(n) < 0.4)
            for i in np.flatnonzero(retire):
                m = int(_arrondir(np.array([(solde[i] - garde[i]) * r.uniform(0.5, 1)]))[0])
                m = min(m, int(solde[i]))
                if m > 0:
                    solde[i] -= m
                    lignes.append((j, "retrait", int(i), -1, m, int(agents[i])))
        self.solde_final = solde
        self._lignes = lignes
        return self._operations()

    def _operations(self) -> pd.DataFrame:
        j, t, c, k, m, a = zip(*self._lignes, strict=True)
        ops = pd.DataFrame({"jour": j, "type": t, "client": c, "contrepartie": k,
                            "montant": m, "agent": a})
        ops["jour"] = [self.p.debut + timedelta(days=int(x)) for x in ops["jour"]]
        ops["heure"] = self.r.integers(7, 22, len(ops))
        ops.insert(0, "operation", np.arange(1, len(ops) + 1))
        return ops

    # -- Tontines ---------------------------------------------------------------------------
    def tontines(self) -> pd.DataFrame:
        p, r = self.p, self.r
        profil = self.clients["profil"].to_numpy()
        fiab = self.verite["fiabilite"].to_numpy()
        part = np.array([PROFILS[k][3] for k in profil])
        candidats = list(np.flatnonzero(r.random(p.nb_clients) < part))
        r.shuffle(candidats)
        lignes, cercle = [], 0
        while len(candidats) >= 5:
            taille = min(len(candidats), int(r.integers(5, 21)))
            membres, candidats = candidats[:taille], candidats[taille:]
            cotisation = int(r.choice(COTISATIONS))
            debut = int(r.integers(10, 60))
            for tour in range(1, taille + 1):
                echeance = debut + 7 * (tour - 1)
                if echeance >= p.jours:
                    break
                for m in membres:
                    # Plus on est fiable, moins on est en retard, et plus rarement.
                    en_retard = r.random() > fiab[m]
                    retard = int(r.geometric(0.5)) if en_retard else 0
                    if r.random() < 0.02 * (1 - fiab[m]) * 10:
                        retard = int(r.integers(14, 40))     # retard grave
                    lignes.append((f"T{cercle:04d}", tour, f"C{m:05d}", cotisation,
                                   p.debut + timedelta(days=echeance),
                                   p.debut + timedelta(days=echeance + retard), retard))
            cercle += 1
        return pd.DataFrame(lignes, columns=["cercle", "tour", "client", "cotisation",
                                             "echeance", "payee_le", "retard_jours"])

    # -- Prêts et leur issue ---------------------------------------------------------------------
    def prets(self) -> pd.DataFrame:
        """Des microcrédits accordés à partir du 4e mois, et leur issue. L'issue dépend de
        la fiabilité, de la régularité et du revenu cachés, plus une part de hasard."""
        p, r = self.p, self.r
        v = self.verite
        n = p.nb_clients
        emprunte = r.random(n) < 0.25
        jour = r.integers(min(120, p.jours - 30), p.jours - 30, n)
        montant = _arrondir(v["revenu_journalier"].to_numpy() * r.uniform(5, 15, n), 5_000)
        x = (-0.5 + 4.5 * (v["fiabilite"].to_numpy() - 0.75)
             + 2.0 * (v["regularite"].to_numpy() - 0.66)
             + 0.6 * np.log(v["revenu_journalier"].to_numpy() / 5_000)
             + r.normal(0, 0.8, n))
        # On décale x pour viser le taux de défaut voulu en moyenne.
        decalage = np.quantile(x[emprunte], p.taux_defaut_cible)
        defaut = (x - decalage < 0) & emprunte
        ids = np.flatnonzero(emprunte)
        return pd.DataFrame({
            "pret": [f"L{i:05d}" for i in range(len(ids))],
            "client": [f"C{i:05d}" for i in ids],
            "accorde_le": [p.debut + timedelta(days=int(jour[i])) for i in ids],
            "montant": montant[ids],
            "duree_jours": 30,
            "defaut": defaut[ids].astype(int),
        })

    # -- Fraudes injectées, avec leur étiquette -------------------------------------------------
    def fraudes(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        p, r = self.p, self.r
        nouvelles, etiquettes = [], []
        n = p.nb_clients
        for _ in range(p.nb_comptes_de_passage):
            mule = int(r.integers(0, n))
            j = int(r.integers(30, p.jours - 3))
            total = 0
            for e in r.choice(n, size=int(r.integers(8, 40)), replace=False):
                m = int(r.choice([5_000, 7_500, 10_000]))
                total += m
                nouvelles.append((j + int(r.integers(0, 2)), "envoi", int(e), mule, m, -1))
            # L'argent ressort presque tout de suite, en quelques gros envois vers un seul compte.
            sortie = int(r.integers(0, n))
            parts = int(r.integers(3, 8))
            tranche = total // parts // 500 * 500
            for i in range(parts):
                m = tranche if i < parts - 1 else total - tranche * (parts - 1)
                nouvelles.append((j + 2, "envoi", mule, sortie, m, -1))
            etiquettes.append((f"C{mule:05d}", "compte_de_passage",
                               p.debut + timedelta(days=j)))
        for _ in range(p.nb_fractionneurs):
            client = int(r.integers(0, n))
            j = int(r.integers(30, p.jours - 5))
            for _ in range(int(r.integers(4, 9))):
                m = int(SEUIL_DECLARATIF - r.choice([500, 1_000, 2_000, 2_500]))
                nouvelles.append((j + int(r.integers(0, 3)), "depot", client, -1, m,
                                  int(r.integers(0, p.nb_agents))))
            etiquettes.append((f"C{client:05d}", "fractionnement", p.debut + timedelta(days=j)))
        revenu = self.verite["revenu_journalier"].to_numpy()
        for _ in range(p.nb_prises_de_controle):
            # Un compte volé : en une journée, plusieurs gros envois vers des inconnus.
            victime = int(r.integers(0, n))
            j = int(r.integers(30, p.jours - 2))
            for _ in range(int(r.integers(2, 5))):
                m = int(_arrondir(np.array([revenu[victime] * r.uniform(3, 8)]))[0])
                nouvelles.append((j, "envoi", victime, int(r.integers(0, n)), m, -1))
            etiquettes.append((f"C{victime:05d}", "prise_de_controle",
                               p.debut + timedelta(days=j)))
        for _ in range(p.nb_passages_discrets):
            # Un compte de passage prudent : peu d'expéditeurs, une partie seulement ressort.
            mule = int(r.integers(0, n))
            j = int(r.integers(30, p.jours - 3))
            total = 0
            for e in r.choice(n, size=int(r.integers(3, 5)), replace=False):
                m = int(r.choice([10_000, 15_000, 20_000]))
                total += m
                nouvelles.append((j, "envoi", int(e), mule, m, -1))
            sortie = int(r.integers(0, n))
            m = int(total * r.uniform(0.6, 0.85)) // 500 * 500
            nouvelles.append((j + 1, "envoi", mule, sortie, m, -1))
            etiquettes.append((f"C{mule:05d}", "passage_discret", p.debut + timedelta(days=j)))
        self._lignes.extend(nouvelles)
        return self._operations(), pd.DataFrame(etiquettes, columns=["client", "scenario",
                                                                     "debut"])

    def _attrition(self, ops: pd.DataFrame) -> pd.DataFrame:
        """Chaque cliente a une date de départ ; après elle, elle n'initie plus rien.
        Le risque est plus fort le premier mois et chez les étudiantes, plus faible chez
        les commerçantes, qui vivent de leurs encaissements. Générateur séparé : les
        autres tirages ne changent pas."""
        r = np.random.default_rng(self.p.graine + 1)
        profil = self.clients["profil"].to_numpy()
        f_profil = np.select([profil == "etudiant", profil == "commercante"], [1.5, 0.7], 1.0)
        debut = np.array([(d - self.p.debut).days for d in self.clients["inscription"]])
        depart = np.full(len(profil), 10**6)
        for i in range(len(profil)):
            jour, mois = int(debut[i]), 0
            while jour < self.p.jours:
                risque = self.p.attrition_mensuelle * f_profil[i] * (2.0 if mois == 0 else 1.0)
                if r.random() < risque:
                    depart[i] = jour + int(r.integers(0, 30))
                    break
                jour, mois = jour + 30, mois + 1
        jour_op = np.array([(d - self.p.debut).days for d in ops["jour"]])
        return ops[jour_op < depart[ops["client"].to_numpy()]].reset_index(drop=True)

    # -- Tout ---------------------------------------------------------------------------------
    def tout(self) -> dict[str, pd.DataFrame]:
        clients = self.population()
        self.activite()
        cotisations = self.tontines()
        prets = self.prets()
        ops, fraude = self.fraudes()
        if self.p.attrition_mensuelle > 0:
            ops = self._attrition(ops)
        ops["client"] = [f"C{c:05d}" for c in ops["client"]]
        ops["contrepartie"] = [f"C{c:05d}" if c >= 0 else "" for c in ops["contrepartie"]]
        ops["agent"] = [f"A{a:03d}" if a >= 0 else "" for a in ops["agent"]]
        ops = ops.sort_values(["jour", "heure", "operation"]).reset_index(drop=True)
        return {"clients": clients, "operations": ops, "cotisations": cotisations,
                "prets": prets, "fraude": fraude, "verite": self.verite}


def generer(p: Parametres) -> dict[str, pd.DataFrame]:
    tables = Generateur(p).tout()
    p.sortie.mkdir(parents=True, exist_ok=True)
    for nom, table in tables.items():
        table.to_csv(p.sortie / f"{nom}.csv", index=False)
    return tables


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--sortie", type=Path, default=Path("donnees"))
    a.add_argument("--clients", type=int, default=5_000)
    a.add_argument("--graine", type=int, default=2027)
    args = a.parse_args()
    t = generer(Parametres(graine=args.graine, nb_clients=args.clients, sortie=args.sortie))
    for nom, table in t.items():
        print(f"{nom:<12} {len(table):>8} lignes")
