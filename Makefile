UV ?= uv
DJANGO = $(UV) run python manage.py

.PHONY: live build test

live: build
	$(DJANGO) runserver 8383

build:
	$(DJANGO) check

test:
	$(DJANGO) test demo
