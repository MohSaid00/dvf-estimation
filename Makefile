DBT = dbt build --project-dir dbt --profiles-dir dbt

.PHONY: db demo reel api test

db:        ## PostgreSQL local dans Docker
	docker compose up -d --wait db

demo:      ## Pipeline complet sur données FICTIVES
	DVF_RAW_URI=data/sample python -m pipeline.sample
	DVF_RAW_URI=data/sample python -m pipeline.load
	$(DBT)
	DVF_RAW_URI=data/sample python -m pipeline.report
	DVF_RAW_URI=data/sample python -m pipeline.train

reel:      ## Pipeline complet sur les vraies données DVF
	python -m pipeline.extract
	python -m pipeline.load
	$(DBT)
	python -m pipeline.report
	python -m pipeline.train

api:
	uvicorn pipeline.api:app --reload

test:
	ruff check .
	pytest -q
