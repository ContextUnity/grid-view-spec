UV ?= uv
UV_RUN_FLAGS ?=
DJANGO = $(UV) run $(UV_RUN_FLAGS) python manage.py
DEPLOY_PATH = /var/www/gridviewspec

.PHONY: live live-local build test static sync deploy check-host

live: build
	DEMO_DEBUG=1 $(DJANGO) runserver 0.0.0.0:8383

live-local: UV_RUN_FLAGS = --with-editable ../grid-view-spec
live-local: live

build:
	$(DJANGO) check

test:
	$(DJANGO) test demo

check-host:
ifndef HOST
	$(error HOST is required. Example: make deploy HOST=root@192.168.77.108)
endif

static:
	$(DJANGO) collectstatic --noinput

sync: check-host static
	rsync -avz --delete \
		--chown=nginx:nginx \
		--exclude='.git' \
		--exclude='.venv' \
		--exclude='venv' \
		--exclude='.pytest_cache' \
		--exclude='.ruff_cache' \
		--exclude='.agents' \
		--exclude='AGENTS.md' \
		--exclude='docs' \
		--exclude='__pycache__' \
		--exclude='*.pyc' \
		./ $(HOST):$(DEPLOY_PATH)/

deploy: sync
	ssh $(HOST) "systemctl restart gridviewspec"
