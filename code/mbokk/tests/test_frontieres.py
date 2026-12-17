"""Un domaine n'importe d'un autre domaine que son module api (chapitre 4)."""
import ast
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1] / "src" / "mbokk"
DOMAINES = {p.name for p in RACINE.iterdir() if p.is_dir() and (p / "__init__.py").exists()}


def violations() -> list[str]:
    trouvees = []
    for fichier in RACINE.rglob("*.py"):
        parties = fichier.relative_to(RACINE).parts
        domaine = parties[0] if len(parties) > 1 else None
        for noeud in ast.walk(ast.parse(fichier.read_text(encoding="utf-8"))):
            if isinstance(noeud, ast.ImportFrom) and noeud.module:
                cible = noeud.module.split(".")
                if (len(cible) >= 2 and cible[0] == "mbokk" and cible[1] in DOMAINES
                        and cible[1] != domaine and cible[2:3] != ["api"]
                        and not (domaine is None and cible[2:3] == ["http"])):
                    trouvees.append(f"{fichier.relative_to(RACINE)} importe {noeud.module}")
    return trouvees


def test_aucune_frontiere_franchie() -> None:
    assert violations() == []
