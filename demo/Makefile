UV ?= uv
# The demo runs against this checkout; `static` and `deploy` use the release in uv.lock.
UV_RUN_FLAGS ?= --with-editable ..
DJANGO = $(UV) run $(UV_RUN_FLAGS) python manage.py
TESTS ?= demo
DEPLOY_PATH = /var/www/gridviewspec

.PHONY: live build test static sync deploy check-host

live: build
	$(DJANGO) migrate --noinput
	DEMO_DEBUG=1 $(DJANGO) runserver 0.0.0.0:8383

build:
	$(DJANGO) check

test:
	$(DJANGO) test $(TESTS)

check-host:
ifndef HOST
	$(error HOST is required. Example: make deploy HOST=root@server)
endif

static: UV_RUN_FLAGS =
static:
	$(DJANGO) collectstatic --noinput

sync: check-host static
	rsync -avz --delete \
		--chown=nginx:nginx \
		--exclude='.git' \
		--exclude='.venv' \
		--exclude='/db.sqlite3' \
		--exclude='/.secret_key' \
		--exclude='venv' \
		--exclude='.pytest_cache' \
		--exclude='.ruff_cache' \
		--exclude='.agents' \
		--exclude='AGENTS.md' \
		--exclude='docs' \
		--exclude='/fastapi' \
		--exclude='__pycache__' \
		--exclude='*.pyc' \
		./ $(HOST):$(DEPLOY_PATH)/

deploy: sync
	ssh $(HOST) "systemctl restart gridviewspec"
