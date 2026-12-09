PYTHON ?= python3
.PHONY: bootstrap migrate dev fixture live-smoke verify evaluate build start
bootstrap:
	$(PYTHON) -c 'import sqlite3,sys; assert sys.version_info >= (3,11); print(sys.version.split()[0], sqlite3.sqlite_version)'
pdf-reader:
	$(PYTHON) -m pip install --target .state/pdf-deps -r requirements-pdf.txt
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
evaluate:
	$(PYTHON) -m scripts.evaluate
build:
	mkdir -p dist
	tar --exclude=__pycache__ --exclude='*.pyc' -czf dist/pramaan.tar.gz desk research sources fixtures migrations ui scripts tests docs Makefile README.md PROJECT_MASTER.md .gitignore .env.example requirements-pdf.txt
