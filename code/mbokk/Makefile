.PHONY: installer base migrer lancer demo tests verifier

installer:          ## Installe le projet et ses outils de développement
	pip install -e ".[dev]"

base:               ## Démarre PostgreSQL dans un conteneur
	docker compose up -d base

migrer:             ## Applique les migrations à la base de développement
	python -m mbokk.base

lancer:             ## Lance l'API en mode développement
	uvicorn mbokk.app:creer_app --factory --reload

demo:               ## Lance la démonstration locale : http://localhost:8000/demo
	MBOKK_DEMO=1 uvicorn mbokk.app:creer_app --factory

tests:              ## Lance les tests (la base de test doit exister)
	pytest -q

verifier:           ## Ce que la CI exécute : style, types, tests
	ruff check src tests
	mypy src
	pytest -q
