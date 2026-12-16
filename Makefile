.PHONY: dev test lint build run_mongo

# Looking for packet manager
ifeq ($(shell which apt-get 2>/dev/null),)
    ifeq ($(shell which dnf 2>/dev/null),)
        ifeq ($(shell which pacman 2>/dev/null),)
            INSTALL_CMD = echo "Пакетный менеджер не найден. Установите зависимости вручную:"
        else
            INSTALL_CMD = sudo pacman -Syu --noconfirm
            PKGS = python python-virtualenv libpcap tcpdump
        endif
    else
        INSTALL_CMD = sudo dnf install -y
        PKGS = python3 python3-virtualenv libpcap-devel tcpdump
    endif
else
    INSTALL_CMD = sudo apt-get update && sudo apt-get install -y
    PKGS = python3 python3-venv libpcap-dev tcpdump
endif

dev: lint test run_mongo
	@chafa --symbols braille --fg-only -s 40 images/favicon.png
	@printf "\033[1;36m AirBreaker is running successfully\033[0m\n"
	@printf "\033[1;36m backend running on http://0.0.0.0:5000\033[1;36m\n"
	@printf "\033[1;36m see swagger on http://0.0.0.0:5000/docs\033[1;36m\n"
	@printf "\033[1;33m frontend will be created in the future\033[1;33m\n"

	@sudo ./env/bin/python3 -m uvicorn main:app --reload --host 0.0.0.0 --port 5000 --env-file .env --log-level warning
	@printf "\033[1;36m AirBreaker was stopped successfully\033[0m\n"

test:
	@./env/bin/python3 -m pytest

lint:
	@./env/bin/ruff check --fix .

build: run_mongo
	@echo "Detected package manager command: $(INSTALL_CMD)"
	$(INSTALL_CMD) $(PKGS)

	python3 -m venv env
	./env/bin/pip install --upgrade pip
	./env/bin/pip install -r requirements.txt

run_mongo:
	sudo docker compose up -d --build
