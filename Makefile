.PHONY: install run test seed docker-up docker-down

install:
	python -m pip install -r requirements.txt

run:
	uvicorn app.main:app --reload

test:
	pytest -q

seed:
	python -m app.seed

docker-up:
	docker compose up --build

docker-down:
	docker compose down
