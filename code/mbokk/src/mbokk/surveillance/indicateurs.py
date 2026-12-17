"""Les indicateurs d'exploitation, lus dans la base (chapitre 20).

Chaque fonction renvoie des nombres simples, publiés sur /metriques et dans le tableau
de bord. Les noms suivent une convention : domaine_mesure_unite."""
import psycopg


def indicateurs_base(cx: psycopg.Connection) -> dict[str, float]:
    v: dict[str, float] = {}
    age = cx.execute("SELECT coalesce(extract(epoch FROM now() - min(xact_start)), 0) "
                     "FROM pg_stat_activity WHERE xact_start IS NOT NULL "
                     "AND pid <> pg_backend_pid() AND datname = current_database()").fetchone()
    v["base_plus_ancienne_transaction_secondes"] = float(age[0]) if age else 0.0
    for nom, retard, age_ev in cx.execute(
            "SELECT c.consommateur, count(e.id), "
            "coalesce(extract(epoch FROM now() - min(e.cree_le)), 0) FROM curseurs c "
            "LEFT JOIN evenements e ON (e.xid, e.id) > (c.dernier_xid, c.dernier_id) "
            "GROUP BY c.consommateur"):
        v[f'evenements_retard_total{{consommateur="{nom}"}}'] = float(retard)
        v[f'evenements_retard_secondes{{consommateur="{nom}"}}'] = float(age_ev)
    for etat, n in cx.execute("SELECT etat, count(*) FROM paiements GROUP BY etat"):
        v[f'paiements_total{{etat="{etat}"}}'] = float(n)
    inconnus = cx.execute("SELECT count(*) FROM paiements WHERE a_examiner "
                          "AND etat NOT IN ('confirme', 'annule')").fetchone()
    v["paiements_a_examiner_total"] = float(inconnus[0]) if inconnus else 0.0
    susp = cx.execute("SELECT count(*) FROM suspensions WHERE levee_le IS NULL").fetchone()
    v["sorties_suspendues"] = float(bool(susp and susp[0]))
    r = cx.execute(
        "SELECT (SELECT count(*) FROM restitutions WHERE cree_le > now() - interval '7 days'),"
        " (SELECT count(*) FROM ecritures WHERE cle LIKE 'envoi:%%' "
        "  AND horodatage > now() - interval '7 days')").fetchone()
    if r and r[1]:
        v["restitutions_pour_mille_envois_7j"] = 1000.0 * r[0] / r[1]
    autres = cx.execute("SELECT count(*) FILTER (WHERE type = 'autre')::float "
                        "/ nullif(count(*), 0) FROM entrepot.operations "
                        "WHERE jour > current_date - 7").fetchone()
    if autres and autres[0] is not None:
        v["entrepot_part_type_autre_7j"] = float(autres[0])
    return v
