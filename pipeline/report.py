"""Écrit reports/qualite.md : effet du dédoublonnage et lignes écartées."""
import psycopg

from pipeline import config


def main() -> None:
    with psycopg.connect(config.dsn()) as connexion:
        lignes, mutations, naive, juste = connexion.execute(
            """select sum(nb_lignes), count(*), sum(somme_naive), sum(valeur_fonciere)
               from analytics.int_mutations"""
        ).fetchone()
        motifs = connexion.execute(
            """select coalesce(motif_exclusion, 'conservée'), count(*)
               from analytics.int_mutations group by 1 order by 2 desc"""
        ).fetchall()

    naive, juste = float(naive), float(juste)
    texte = [
        "# Rapport qualité",
        "",
        f"Source : `{config.RAW_URI}`, département {config.DEPARTEMENT}, années {config.ANNEES}.",
        "",
        f"- Lignes brutes : {lignes}",
        f"- Mutations : {mutations}",
        f"- Somme naïve (par ligne) : {naive / 1e6:.1f} M€",
        f"- Somme par mutation : {juste / 1e6:.1f} M€",
        f"- Surestimation de la somme naïve : {100 * (naive / juste - 1):.0f} %",
        "",
        "| Statut de la mutation | Nombre |",
        "|---|---|",
        *[f"| {motif} | {n} |" for motif, n in motifs],
    ]
    config.REPORTS.mkdir(exist_ok=True)
    (config.REPORTS / "qualite.md").write_text("\n".join(texte) + "\n", encoding="utf-8")
    print("\n".join(texte))


if __name__ == "__main__":
    main()
