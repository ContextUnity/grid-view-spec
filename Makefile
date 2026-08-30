UV ?= uv
DJANGO = $(UV) run python manage.py
DEPLOY_PATH = /var/www/gridviewspec

.PHONY: live build test sync deploy check-host

live: build
	$(DJANGO) runserver 8383

build:
	$(DJANGO) check

test:
	$(DJANGO) test demo

check-host:
ifndef HOST
	$(error HOST is required. Example: make deploy HOST=root@192.168.77.108)
endif

sync: check-host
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

