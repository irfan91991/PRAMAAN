PYTHON ?= python3
.PHONY: bootstrap migrate dev fixture live-smoke verify verify-accessibility evaluate evaluate-handlers build start
bootstrap:
	$(PYTHON) -c 'import sqlite3,sys; assert sys.version_info >= (3,11); print(sys.version.split()[0], sqlite3.sqlite_version)'
pdf-reader:
	$(PYTHON) -m pip install --upgrade --only-binary=:all: --target .state/pdf-deps -r requirements-pdf.txt
	$(PYTHON) -m scripts.install_ocr_data
migrate:
	$(PYTHON) -m desk migrate
dev start:
	$(PYTHON) -m desk serve
fixture:
	$(PYTHON) -m desk fixture
live-smoke:
	$(PYTHON) -m desk live-smoke
verify:
	$(PYTHON) -m unittest discover -v
	node --check ui/app.js
verify-accessibility:
	PYTHON=$(PYTHON) node ui/verify_accessibility.cjs
evaluate-handlers:
	$(PYTHON) -m scripts.evaluate_holdout --in-process
evaluate:
	$(PYTHON) -m scripts.evaluate
build:
	mkdir -p dist
	tar --exclude=__pycache__ --exclude='*.pyc' --exclude=node_modules --exclude=.DS_Store -czf dist/pramaan.tar.gz desk research sources fixtures migrations ui scripts tests docs Makefile README.md PROJECT_MASTER.md .gitignore .env.example requirements-pdf.txt requirements-postgres.txt Dockerfile .dockerignore render.yaml
