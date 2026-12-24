# =============================================================================
# Quant-AI-Finance — Master Makefile
# =============================================================================
# A comprehensive command center for the AI-native quantitative finance platform.
# Self-documenting: run `make help` to see all available commands.
#
# Usage:
#   make help              # Show all available commands
#   make quickstart        # Complete setup + run demo
#   make all               # Start the entire platform
#   make local-ci          # Run CI checks locally before pushing
#   make quality           # Run all quality checks
#   make clean             # Clean build artifacts
#
# Author: Andre Zimin
# Version: 2.0.0
# License: Apache-2.0
# =============================================================================

# =============================================================================
# CONFIGURATION — Project Variables
# =============================================================================
PROJECT_NAME     := quantai-finance-engine
VERSION          := 2.0.0
AUTHOR           := Andre Zimin

# Python configuration
PYTHON           := python3
PYTHON_VERSION   := 3.12
PIP              := $(PYTHON) -m pip
VENV_DIR         := .venv
VENV_PYTHON      := $(VENV_DIR)/bin/python
VENV_PIP         := $(VENV_DIR)/bin/pip

# Directory structure
SRC_DIR          := src
API_DIR          := api
APP_DIR          := app
TESTS_DIR        := tests
NOTEBOOKS_DIR    := notebooks
DOCS_DIR         := docs
DATA_DIR         := data
DEMO_OUTPUT_DIR  := demo_outputs
SCRIPTS_DIR      := scripts
DATABASE_DIR     := database
PROMETHEUS_DIR   := prometheus
GRAFANA_DIR      := grafana

# Ports (matching .env)
API_PORT             := 8000
STREAMLIT_PORT       := 8501
PROMETHEUS_PORT      := 9090
ALERTMANAGER_PORT    := 9093
GRAFANA_PORT         := 3000
MLFLOW_PORT          := 5000
FLOWER_PORT          := 5555
REDIS_PORT           := 6379
KAFKA_PORT           := 9092
POSTGRES_PORT        := 5432
PGADMIN_PORT         := 5050
NODE_EXPORTER_PORT   := 9100

# Docker
DOCKER_COMPOSE   := docker-compose
DOCKER_IMAGE     := $(PROJECT_NAME):$(VERSION)

# Database
PG_USER          := quantai
PG_DB            := quantai_db
PG_HOST          := localhost
PG_PORT          := $(POSTGRES_PORT)

# Test configuration
PYTEST_OPTS      := -v --tb=short
COVERAGE_OPTS    := --cov=$(SRC_DIR) --cov-report=term-missing --cov-report=html

# Colors for terminal output (ANSI escape codes)
BLUE             := \033[0;34m
GREEN            := \033[0;32m
YELLOW           := \033[0;33m
RED              := \033[0;31m
CYAN             := \033[0;36m
MAGENTA          := \033[0;35m
BOLD             := \033[1m
DIM              := \033[2m
NC               := \033[0m  # No Color

# =============================================================================
# DEFAULT TARGET
# =============================================================================
.DEFAULT_GOAL := help

# Mark all targets as phony (no file with these names)
.PHONY: help \
        venv venv-check activate \
        install install-dev install-all setup quickstart dev \
        demo demo-verbose interactive \
        api api-prod streamlit \
        infra infra-up infra-down infra-logs infra-status infra-tools infra-restart \
        celery celery-beat flower mlflow worker \
        all start stop restart status \
        test test-quick test-slow test-integration test-coverage test-watch \
        lint format type-check security quality \
        local-ci local-ci-quick local-ci-lint local-ci-test local-ci-security local-ci-build local-ci-parallel \
        pre-commit notebook lab \
        docker-build docker-run docker-push docker-test \
        docs docs-serve \
        clean clean-all clean-docker clean-python \
        build publish publish-test \
        backup restore \
        db-shell db-backup db-restore db-vacuum db-status \
        health check-ports check-services \
        pr commit release info stats \
        cache-stats cache-clear cache-warm

# =============================================================================
# 📖 HELP — Self-Documenting Commands
# =============================================================================
help: ## 📖 Show this help message
	@echo ""
	@echo "$(BOLD)$(CYAN)╔══════════════════════════════════════════════════════════════════╗$(NC)"
	@echo "$(BOLD)$(CYAN)║                                                                  ║$(NC)"
	@echo "$(BOLD)$(CYAN)║   $(BOLD)$(GREEN)🧠 $(PROJECT_NAME) v$(VERSION)$(CYAN)           ║$(NC)"
	@echo "$(BOLD)$(CYAN)║   $(DIM)AI-Native Quantitative Finance Platform$(CYAN)           ║$(NC)"
	@echo "$(BOLD)$(CYAN)║   $(DIM)Author: $(AUTHOR)$(CYAN)                                 ║$(NC)"
	@echo "$(BOLD)$(CYAN)║                                                                  ║$(NC)"
	@echo "$(BOLD)$(CYAN)╚══════════════════════════════════════════════════════════════════╝$(NC)"
	@echo ""
	@echo "$(BOLD)$(GREEN)🚀 Getting Started:$(NC)"
	@$(call show_commands,setup|quickstart|dev|install|install-dev|install-all|venv)
	@echo ""
	@echo "$(BOLD)$(GREEN)🎬 Running the Platform:$(NC)"
	@$(call show_commands,demo|demo-verbose|interactive|api|api-prod|streamlit)
	@echo ""
	@echo "$(BOLD)$(GREEN)🏗️  Infrastructure:$(NC)"
	@$(call show_commands,infra|infra-up|infra-down|infra-logs|infra-status|infra-tools|infra-restart|celery|celery-beat|flower|mlflow|worker|all|start|stop|restart|status)
	@echo ""
	@echo "$(BOLD)$(GREEN)🧪 Testing & Quality:$(NC)"
	@$(call show_commands,test|test-quick|test-slow|test-integration|test-coverage|test-watch|lint|format|type-check|security|quality|pre-commit)
	@echo ""
	@echo "$(BOLD)$(GREEN)🧪 Local CI (Pre-Push):$(NC)"
	@$(call show_commands,local-ci|local-ci-quick|local-ci-lint|local-ci-test|local-ci-security|local-ci-build|local-ci-parallel)
	@echo ""
	@echo "$(BOLD)$(GREEN)🏥 Health & Monitoring:$(NC)"
	@$(call show_commands,health|check-ports|check-services|cache-stats|cache-clear|cache-warm)
	@echo ""
	@echo "$(BOLD)$(GREEN)🗄️  Database:$(NC)"
	@$(call show_commands,db-shell|db-backup|db-restore|db-vacuum|db-status)
	@echo ""
	@echo "$(BOLD)$(GREEN)🐳 Docker:$(NC)"
	@$(call show_commands,docker-build|docker-run|docker-push|docker-test)
	@echo ""
	@echo "$(BOLD)$(GREEN)📦 Packaging & Distribution:$(NC)"
	@$(call show_commands,build|publish|publish-test)
	@echo ""
	@echo "$(BOLD)$(GREEN)📚 Documentation & Notebooks:$(NC)"
	@$(call show_commands,docs|docs-serve|notebook|lab)
	@echo ""
	@echo "$(BOLD)$(GREEN)🧹 Maintenance:$(NC)"
	@$(call show_commands,clean|clean-all|clean-docker|clean-python|backup|restore)
	@echo ""
	@echo "$(BOLD)$(GREEN)🎯 Development Workflow:$(NC)"
	@$(call show_commands,pr|commit|release)
	@echo ""
	@echo "$(BOLD)$(GREEN)ℹ️  Information:$(NC)"
	@$(call show_commands,info|stats)
	@echo ""
	@echo "$(DIM)💡 Tip: Run 'make <command>' to execute a command$(NC)"
	@echo "$(DIM)💡 Tip: Run 'make -n <command>' to see what would be executed (dry-run)$(NC)"
	@echo ""

# Helper function to extract and format commands from this file
define show_commands
	@grep -E '^(?:$(1)):[^#]*## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  $(YELLOW)make %-20s$(NC) %s\n", $$1, $$2}'
endef

# =============================================================================
# 🐍 INSTALLATION & SETUP
# =============================================================================
venv: ## 🐍 Create Python virtual environment
	@echo "$(BLUE)📦 Creating virtual environment with Python $(PYTHON_VERSION)...$(NC)"
	@$(PYTHON) --version | grep -q "$(PYTHON_VERSION)" || \
		(echo "$(RED)❌ Python $(PYTHON_VERSION) required. Found: $(shell $(PYTHON) --version)$(NC)" && exit 1)
	$(PYTHON) -m venv $(VENV_DIR)
	@echo "$(GREEN)✅ Virtual environment created at $(VENV_DIR)/$(NC)"
	@echo "$(YELLOW)Activate with:$(NC)"
	@echo "  $(CYAN)source $(VENV_DIR)/bin/activate$(NC)         $(DIM)# Linux/macOS$(NC)"
	@echo "  $(CYAN)$(VENV_DIR)\\Scripts\\activate$(NC)         $(DIM)# Windows$(NC)"

venv-check: ## ✅ Verify virtual environment is active
	@echo "$(BLUE)🔍 Checking Python environment...$(NC)"
	@which python | grep -q "$(VENV_DIR)" || \
		(echo "$(RED)❌ Virtual environment not active!$(NC)" && \
		 echo "$(YELLOW)Run:$(NC) $(CYAN)source $(VENV_DIR)/bin/activate$(NC)" && exit 1)
	@echo "$(GREEN)✅ Virtual environment is active$(NC)"
	@echo "   Python: $(shell which python)"
	@echo "   Version: $(shell python --version)"

activate: ## 🔓 Show activation command
	@echo "$(YELLOW)Activate the virtual environment with:$(NC)"
	@echo "  $(CYAN)source $(VENV_DIR)/bin/activate$(NC)"

install: venv-check ## 📦 Install package in development mode (core deps)
	@echo "$(BLUE)📦 Installing $(PROJECT_NAME)...$(NC)"
	$(VENV_PIP) install --upgrade pip setuptools wheel
	$(VENV_PIP) install -e .
	@echo "$(GREEN)✅ Core installation complete!$(NC)"
	@echo "$(YELLOW)💡 Run 'make install-all' for full functionality$(NC)"

install-dev: venv-check ## 📦 Install with development dependencies
	@echo "$(BLUE)📦 Installing $(PROJECT_NAME) with dev dependencies...$(NC)"
	$(VENV_PIP) install --upgrade pip setuptools wheel
	$(VENV_PIP) install -r requirements-dev.txt
	$(VENV_PIP) install -e .
	@echo "$(GREEN)✅ Development installation complete!$(NC)"
	@echo "$(YELLOW)💡 Install pre-commit hooks:$(NC) $(CYAN)make pre-commit$(NC)"

install-all: venv-check ## 📦 Install with ALL dependencies (ML, API, streaming, etc.)
	@echo "$(BLUE)📦 Installing $(PROJECT_NAME) with all dependencies...$(NC)"
	@echo "$(DIM)This may take several minutes...$(NC)"
	$(VENV_PIP) install --upgrade pip setuptools wheel
	$(VENV_PIP) install -r requirements.txt
	$(VENV_PIP) install -e ".[all]"
	@echo "$(GREEN)✅ Full installation complete!$(NC)"
	@echo "$(YELLOW)💡 Available extras: ml, quant, api, data, streaming, cache, observability, dev$(NC)"

setup: venv install-all pre-commit ## 🚀 Complete setup (venv + all deps + hooks)
	@echo ""
	@echo "$(GREEN)╔══════════════════════════════════════════════════════════════════╗$(NC)"
	@echo "$(GREEN)║  ✅ Setup complete!                                              ║$(NC)"
	@echo "$(GREEN)╚══════════════════════════════════════════════════════════════════╝$(NC)"
	@echo ""
	@echo "$(BOLD)Next steps:$(NC)"
	@echo "  1. $(CYAN)cp .env.example .env$(NC)       $(DIM)# Configure environment$(NC)"
	@echo "  2. $(CYAN)make demo$(NC)                  $(DIM)# Run the interactive demo$(NC)"
	@echo "  3. $(CYAN)make help$(NC)                  $(DIM)# See all available commands$(NC)"
	@echo ""

quickstart: install-all infra demo ## 🚀 Quick start (install + infra + demo)
	@echo "$(GREEN)✅ Quickstart complete!$(NC)"

dev: install-dev infra api streamlit ## 💻 Start full development environment
	@echo "$(GREEN)✅ Development environment ready!$(NC)"

# =============================================================================
# 🎬 RUNNING THE PLATFORM
# =============================================================================
demo: ## 🎬 Run the interactive demonstration
	@echo "$(BLUE)🎬 Running QuantAI demo...$(NC)"
	@echo "$(DIM)Output will be saved to $(DEMO_OUTPUT_DIR)/$(NC)"
	$(VENV_PYTHON) demo.py

demo-verbose: ## 🎬 Run demo with verbose logging
	@echo "$(BLUE)🎬 Running QuantAI demo (verbose)...$(NC)"
	QUANTAI_QUIET=0 LOG_LEVEL=DEBUG $(VENV_PYTHON) demo.py

interactive: ## 🎮 Launch the interactive CLI explorer
	@echo "$(BLUE)🎮 Launching interactive explorer...$(NC)"
	$(VENV_PYTHON) interactive_exploration.py

api: ## ⚡ Start FastAPI backend with hot reload (port 8000)
	@echo "$(BLUE)⚡ Starting FastAPI backend on port $(API_PORT)...$(NC)"
	@echo "$(DIM)API Docs: http://localhost:$(API_PORT)/docs$(NC)"
	$(VENV_PYTHON) -m uvicorn $(API_DIR).main:app \
		--host 0.0.0.0 \
		--port $(API_PORT) \
		--reload \
		--reload-dir $(SRC_DIR) \
		--reload-dir $(API_DIR)

api-prod: ## ⚡ Start FastAPI in production mode
	@echo "$(BLUE)⚡ Starting FastAPI in production mode...$(NC)"
	$(VENV_PYTHON) -m uvicorn $(API_DIR).main:app \
		--host 0.0.0.0 \
		--port $(API_PORT) \
		--workers 4 \
		--log-level info

streamlit: ## 🎨 Start Streamlit dashboard (port 8501)
	@echo "$(BLUE)🎨 Starting Streamlit dashboard on port $(STREAMLIT_PORT)...$(NC)"
	@echo "$(DIM)Dashboard: http://localhost:$(STREAMLIT_PORT)$(NC)"
	$(VENV_DIR)/bin/streamlit run $(APP_DIR)/streamlit_app.py \
		--server.port $(STREAMLIT_PORT) \
		--server.headless false \
		--browser.gatherUsageStats false

# =============================================================================
# 🏗️  INFRASTRUCTURE (Docker Services)
# =============================================================================
infra: infra-up ## 🏗️ Start all infrastructure (Kafka, Redis, PostgreSQL, etc.)
	@echo "$(GREEN)✅ Infrastructure started!$(NC)"
	@echo ""
	@echo "$(BOLD)Available services:$(NC)"
	@echo "  $(CYAN)• Kafka:$(NC)           localhost:$(KAFKA_PORT)"
	@echo "  $(CYAN)• Redis:$(NC)           localhost:$(REDIS_PORT)"
	@echo "  $(CYAN)• PostgreSQL:$(NC)      localhost:$(POSTGRES_PORT)"
	@echo "  $(CYAN)• Prometheus:$(NC)      http://localhost:$(PROMETHEUS_PORT)"
	@echo "  $(CYAN)• Alertmanager:$(NC)    http://localhost:$(ALERTMANAGER_PORT)"
	@echo "  $(CYAN)• Grafana:$(NC)         http://localhost:$(GRAFANA_PORT) $(DIM)(admin/admin)$(NC)"
	@echo "  $(CYAN)• MLflow:$(NC)          http://localhost:$(MLFLOW_PORT)"
	@echo "  $(CYAN)• Flower:$(NC)          http://localhost:$(FLOWER_PORT) $(DIM)(admin/admin)$(NC)"
	@echo "  $(CYAN)• Redis Exporter:$(NC)  localhost:9121"
	@echo "  $(CYAN)• Postgres Exporter:$(NC) localhost:9187"
	@echo "  $(CYAN)• Kafka Exporter:$(NC)  localhost:9308"
	@echo "  $(CYAN)• Node Exporter:$(NC)   localhost:$(NODE_EXPORTER_PORT)"

infra-up: ## 🆙 Start infrastructure services
	@echo "$(BLUE)🏗️ Starting infrastructure stack...$(NC)"
	$(DOCKER_COMPOSE) up -d
	@echo "$(GREEN)✅ Services started$(NC)"
	@echo "$(YELLOW)💡 Wait 30 seconds for services to become healthy$(NC)"

infra-down: ## 🛑 Stop infrastructure services
	@echo "$(BLUE)🛑 Stopping infrastructure stack...$(NC)"
	$(DOCKER_COMPOSE) down
	@echo "$(GREEN)✅ Services stopped$(NC)"

infra-logs: ## 📜 View infrastructure logs (follow mode)
	@echo "$(BLUE)📜 Viewing logs (Ctrl+C to exit)...$(NC)"
	$(DOCKER_COMPOSE) logs -f

infra-status: ## 📊 Show infrastructure status
	@echo "$(BLUE)📊 Infrastructure status:$(NC)"
	$(DOCKER_COMPOSE) ps

infra-restart: infra-down infra-up ## 🔄 Restart all infrastructure services
	@echo "$(GREEN)✅ Infrastructure restarted$(NC)"

infra-tools: ## 🛠️ Start infrastructure with optional tools (pgAdmin)
	@echo "$(BLUE)🛠️ Starting infrastructure with tools...$(NC)"
	$(DOCKER_COMPOSE) --profile tools up -d
	@echo "$(GREEN)✅ All services started (including pgAdmin)$(NC)"
	@echo "  $(CYAN)• pgAdmin:$(NC)     http://localhost:$(PGADMIN_PORT) $(DIM)(admin@quantai.local / admin)$(NC)"

celery: ## ⚡ Start Celery worker for async tasks
	@echo "$(BLUE)⚡ Starting Celery worker...$(NC)"
	$(VENV_DIR)/bin/celery -A $(SRC_DIR).tasks.celery_app worker \
		--loglevel=info \
		--concurrency=4 \
		--pool=prefork

celery-beat: ## ⏰ Start Celery beat scheduler
	@echo "$(BLUE)⏰ Starting Celery beat scheduler...$(NC)"
	$(VENV_DIR)/bin/celery -A $(SRC_DIR).tasks.celery_app beat \
		--loglevel=info

flower: ## 🌸 Start Flower (Celery monitoring UI on port 5555)
	@echo "$(BLUE)🌸 Starting Flower on port $(FLOWER_PORT)...$(NC)"
	@echo "$(DIM)Flower UI: http://localhost:$(FLOWER_PORT)$(NC)"
	$(VENV_DIR)/bin/celery -A $(SRC_DIR).tasks.celery_app flower \
		--port=$(FLOWER_PORT)

mlflow: ## 🧪 Start MLflow UI (port 5000)
	@echo "$(BLUE)🧪 Starting MLflow UI on port $(MLFLOW_PORT)...$(NC)"
	@echo "$(DIM)MLflow: http://localhost:$(MLFLOW_PORT)$(NC)"
	$(VENV_DIR)/bin/mlflow ui \
		--host 0.0.0.0 \
		--port $(MLFLOW_PORT)

worker: celery ## ⚡ Alias for celery worker

all: infra-up api celery streamlit ## 🚀 Start the complete platform
	@echo ""
	@echo "$(GREEN)╔══════════════════════════════════════════════════════════════════╗$(NC)"
	@echo "$(GREEN)║  🚀 All services started!                                        ║$(NC)"
	@echo "$(GREEN)╚══════════════════════════════════════════════════════════════════╝$(NC)"
	@echo ""
	@echo "$(BOLD)Access points:$(NC)"
	@echo "  $(CYAN)• API:$(NC)            http://localhost:$(API_PORT)"
	@echo "  $(CYAN)• API Docs:$(NC)       http://localhost:$(API_PORT)/docs"
	@echo "  $(CYAN)• Streamlit:$(NC)      http://localhost:$(STREAMLIT_PORT)"
	@echo "  $(CYAN)• Grafana:$(NC)        http://localhost:$(GRAFANA_PORT)"
	@echo "  $(CYAN)• Prometheus:$(NC)     http://localhost:$(PROMETHEUS_PORT)"
	@echo "  $(CYAN)• Alertmanager:$(NC)   http://localhost:$(ALERTMANAGER_PORT)"
	@echo "  $(CYAN)• MLflow:$(NC)         http://localhost:$(MLFLOW_PORT)"
	@echo "  $(CYAN)• Flower:$(NC)         http://localhost:$(FLOWER_PORT)"
	@echo ""

start: all ## 🚀 Alias for 'all'

stop: infra-down ## 🛑 Stop all services
	@echo "$(GREEN)✅ All services stopped$(NC)"

restart: stop start ## 🔄 Restart all services

status: infra-status ## 📊 Show status of all services
	@echo ""
	@echo "$(BOLD)$(YELLOW)Redis Status:$(NC)"
	@redis-cli -h localhost -p $(REDIS_PORT) ping 2>/dev/null || \
		echo "  $(RED)Redis not available$(NC)"
	@echo ""
	@echo "$(BOLD)$(YELLOW)PostgreSQL Status:$(NC)"
	@docker exec quantai_postgres psql -U $(PG_USER) -d $(PG_DB) -c "SELECT 1" 2>/dev/null || \
		echo "  $(RED)PostgreSQL not available$(NC)"
	@echo ""
	@echo "$(BOLD)$(YELLOW)Kafka Status:$(NC)"
	@docker exec quantai_kafka kafka-broker-api-versions --bootstrap-server localhost:$(KAFKA_PORT) >/dev/null 2>&1 && \
		echo "  $(GREEN)Kafka is running$(NC)" || echo "  $(RED)Kafka not available$(NC)"
	@echo ""
	@echo "$(BOLD)$(YELLOW)API Health:$(NC)"
	@curl -s http://localhost:$(API_PORT)/ 2>/dev/null | head -c 200 || \
		echo "  $(RED)API not running$(NC)"
	@echo ""

# =============================================================================
# 🗄️  DATABASE OPERATIONS
# =============================================================================
db-shell: ## 🐚 Open PostgreSQL interactive shell
	@echo "$(BLUE)🐚 Opening PostgreSQL shell...$(NC)"
	@docker exec -it quantai_postgres psql -U $(PG_USER) -d $(PG_DB)

db-backup: ## 💾 Backup PostgreSQL database
	@echo "$(BLUE)💾 Backing up database...$(NC)"
	@mkdir -p backups
	@BACKUP_FILE="backups/postgres_$$(date +%Y%m%d_%H%M%S).sql.gz"
	@docker exec quantai_postgres pg_dump -U $(PG_USER) -d $(PG_DB) | gzip > $$BACKUP_FILE
	@echo "$(GREEN)✅ Database backed up to: $$BACKUP_FILE$(NC)"

db-restore: ## 📥 Restore PostgreSQL database from backup
	@echo "$(YELLOW)📥 Restoring database...$(NC)"
	@ls -t backups/postgres_*.sql.gz 2>/dev/null | head -5 || echo "$(RED)No backups found$(NC)"
	@read -p "Enter backup filename: " backup; \
		if [ -f "backups/$$backup" ]; then \
			gunzip -c "backups/$$backup" | docker exec -i quantai_postgres psql -U $(PG_USER) -d $(PG_DB); \
			echo "$(GREEN)✅ Database restored from $$backup$(NC)"; \
		else \
			echo "$(RED)❌ Backup not found$(NC)"; \
		fi

db-vacuum: ## 🧹 Run VACUUM ANALYZE on PostgreSQL
	@echo "$(BLUE)🧹 Running VACUUM ANALYZE...$(NC)"
	@docker exec quantai_postgres psql -U $(PG_USER) -d $(PG_DB) -c "VACUUM (ANALYZE, VERBOSE);"
	@echo "$(GREEN)✅ Vacuum complete$(NC)"

db-status: ## 📊 Show database statistics
	@echo "$(BLUE)📊 Database statistics:$(NC)"
	@echo ""
	@docker exec quantai_postgres psql -U $(PG_USER) -d $(PG_DB) -c "
	SELECT
		schemaname,
		tablename,
		pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS size,
		n_live_tup AS rows
	FROM pg_stat_user_tables
	ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC
	LIMIT 15;"

# =============================================================================
# 🧪 TESTING & QUALITY
# =============================================================================
test: ## 🧪 Run the full test suite with coverage
	@echo "$(BLUE)🧪 Running full test suite with coverage...$(NC)"
	$(VENV_PYTHON) -m pytest $(TESTS_DIR) $(PYTEST_OPTS) $(COVERAGE_OPTS)
	@echo "$(GREEN)✅ Tests complete!$(NC)"
	@echo "$(YELLOW)💡 View coverage:$(NC) $(CYAN)open htmlcov/index.html$(NC)"

test-quick: ## ⚡ Run tests without coverage (faster feedback)
	@echo "$(BLUE)⚡ Running quick tests...$(NC)"
	$(VENV_PYTHON) -m pytest $(TESTS_DIR) $(PYTEST_OPTS) --no-cov -x

test-slow: ## 🐢 Run only slow tests
	@echo "$(BLUE)🐢 Running slow tests...$(NC)"
	$(VENV_PYTHON) -m pytest $(TESTS_DIR) $(PYTEST_OPTS) -m slow --no-cov

test-integration: ## 🔗 Run integration tests only
	@echo "$(BLUE)🔗 Running integration tests...$(NC)"
	$(VENV_PYTHON) -m pytest $(TESTS_DIR)/test_integration $(PYTEST_OPTS) --no-cov

test-coverage: test ## 📊 Run tests and open HTML coverage report
	@echo "$(BLUE)📊 Opening coverage report...$(NC)"
	@which open >/dev/null 2>&1 && open htmlcov/index.html || \
		(which xdg-open >/dev/null 2>&1 && xdg-open htmlcov/index.html) || \
		echo "$(YELLOW)Open htmlcov/index.html manually$(NC)"

test-watch: ## 👀 Run tests in watch mode (rerun on changes)
	@echo "$(BLUE)👀 Running tests in watch mode...$(NC)"
	$(VENV_DIR)/bin/ptw $(TESTS_DIR) -- --tb=short -v || \
		$(VENV_PYTHON) -m pytest $(TESTS_DIR) $(PYTEST_OPTS) --no-cov -f

lint: ## 🔍 Run all linters (ruff, black)
	@echo "$(BLUE)🔍 Running linters...$(NC)"
	@echo "$(DIM)Checking with ruff...$(NC)"
	$(VENV_PYTHON) -m ruff check $(SRC_DIR) $(API_DIR) $(APP_DIR) $(TESTS_DIR)
	@echo "$(DIM)Checking formatting with black...$(NC)"
	$(VENV_PYTHON) -m black --check $(SRC_DIR) $(API_DIR) $(APP_DIR) $(TESTS_DIR)
	@echo "$(GREEN)✅ All linting checks passed!$(NC)"

format: ## 🎨 Auto-format code with black and ruff
	@echo "$(BLUE)🎨 Formatting code...$(NC)"
	$(VENV_PYTHON) -m ruff check --fix $(SRC_DIR) $(API_DIR) $(APP_DIR) $(TESTS_DIR)
	$(VENV_PYTHON) -m black $(SRC_DIR) $(API_DIR) $(APP_DIR) $(TESTS_DIR)
	$(VENV_PYTHON) -m isort $(SRC_DIR) $(API_DIR) $(APP_DIR) $(TESTS_DIR)
	@echo "$(GREEN)✅ Code formatted!$(NC)"

type-check: ## 🔎 Run mypy type checker
	@echo "$(BLUE)🔎 Running mypy type checker...$(NC)"
	$(VENV_PYTHON) -m mypy $(SRC_DIR) $(API_DIR) $(APP_DIR) \
		--ignore-missing-imports \
		--check-untyped-defs \
		--no-strict-optional \
		--show-error-codes
	@echo "$(GREEN)✅ Type check complete!$(NC)"

security: ## 🔒 Run security checks with bandit
	@echo "$(BLUE)🔒 Running security scanner...$(NC)"
	$(VENV_PYTHON) -m bandit -r $(SRC_DIR) $(API_DIR) $(APP_DIR) \
		--severity-level medium \
		--confidence-level medium \
		--skip B101
	@echo "$(GREEN)✅ Security scan complete!$(NC)"

quality: lint type-check test ## ✅ Run all quality checks (lint + types + tests)
	@echo ""
	@echo "$(GREEN)╔══════════════════════════════════════════════════════════════════╗$(NC)"
	@echo "$(GREEN)║  ✅ All quality checks passed!                                   ║$(NC)"
	@echo "$(GREEN)╚══════════════════════════════════════════════════════════════════╝$(NC)"

pre-commit: ## 🪝 Install and run pre-commit hooks
	@echo "$(BLUE)🪝 Setting up pre-commit hooks...$(NC)"
	$(VENV_PIP) install pre-commit
	$(VENV_DIR)/bin/pre-commit install
	$(VENV_DIR)/bin/pre-commit install --hook-type commit-msg
	@echo "$(GREEN)✅ Pre-commit hooks installed!$(NC)"
	@echo "$(YELLOW)Running on all files...$(NC)"
	$(VENV_DIR)/bin/pre-commit run --all-files

# =============================================================================
# 🧪 LOCAL CI — Run CI Checks Before Pushing
# =============================================================================
local-ci: ## 🧪 Run full CI checks locally (before pushing)
	@echo "$(BLUE)🧪 Running local CI checks...$(NC)"
	@bash $(SCRIPTS_DIR)/ci/local_ci.sh

local-ci-quick: ## ⚡ Run quick CI checks (lint + quick tests)
	@echo "$(BLUE)⚡ Running quick CI checks...$(NC)"
	@bash $(SCRIPTS_DIR)/ci/local_ci.sh --quick

local-ci-lint: ## 🔍 Run lint checks only
	@bash $(SCRIPTS_DIR)/ci/local_ci.sh --lint

local-ci-test: ## 🧪 Run tests only
	@bash $(SCRIPTS_DIR)/ci/local_ci.sh --test

local-ci-security: ## 🔒 Run security scans only
	@bash $(SCRIPTS_DIR)/ci/local_ci.sh --security

local-ci-build: ## 📦 Build package only
	@bash $(SCRIPTS_DIR)/ci/local_ci.sh --build

local-ci-parallel: ## 🚀 Run all CI checks in parallel
	@bash $(SCRIPTS_DIR)/ci/local_ci.sh --parallel

# =============================================================================
# 🏥 HEALTH & MONITORING
# =============================================================================
health: ## 🏥 Run comprehensive health check
	@echo "$(BLUE)🏥 Running health check...$(NC)"
	@if [ -f "$(SCRIPTS_DIR)/health/health_check.sh" ]; then \
		bash $(SCRIPTS_DIR)/health/health_check.sh --verbose; \
	else \
		echo "$(YELLOW)Health check script not found. Running basic checks...$(NC)"; \
		curl -f http://localhost:$(API_PORT)/ >/dev/null 2>&1 && \
			echo "$(GREEN)✓ API: OK$(NC)" || echo "$(RED)✗ API: FAILED$(NC)"; \
		redis-cli -h localhost -p $(REDIS_PORT) ping 2>/dev/null | grep -q "PONG" && \
			echo "$(GREEN)✓ Redis: OK$(NC)" || echo "$(RED)✗ Redis: FAILED$(NC)"; \
		docker exec quantai_postgres psql -U $(PG_USER) -d $(PG_DB) -c "SELECT 1" >/dev/null 2>&1 && \
			echo "$(GREEN)✓ PostgreSQL: OK$(NC)" || echo "$(RED)✗ PostgreSQL: FAILED$(NC)"; \
	fi

check-ports: ## 🔌 Check port availability
	@echo "$(BLUE)🔌 Checking port availability...$(NC)"
	@if [ -f "$(SCRIPTS_DIR)/health/check_service_ports.sh" ]; then \
		bash $(SCRIPTS_DIR)/health/check_service_ports.sh; \
	else \
		echo "$(YELLOW)Port check script not found.$(NC)"; \
	fi

check-services: status ## 📊 Alias for status (check all services)

cache-stats: ## 📊 Show Redis cache statistics
	@echo "$(BLUE)📊 Cache statistics:$(NC)"
	@curl -s http://localhost:$(API_PORT)/api/v1/cache/stats 2>/dev/null | \
		$(VENV_PYTHON) -m json.tool 2>/dev/null || \
		echo "$(RED)Cache stats unavailable (is API running?)$(NC)"

cache-clear: ## 🗑️ Clear all Redis cache
	@echo "$(YELLOW)🗑️ Clearing Redis cache...$(NC)"
	@curl -X DELETE http://localhost:$(API_PORT)/api/v1/cache 2>/dev/null | \
		$(VENV_PYTHON) -m json.tool 2>/dev/null || \
		echo "$(RED)Cache clear failed (is API running?)$(NC)"

cache-warm: ## 🔥 Pre-warm the cache with common scenarios
	@echo "$(BLUE)🔥 Warming cache...$(NC)"
	@if [ -f "$(SCRIPTS_DIR)/maintenance/warm_cache.py" ]; then \
		$(VENV_PYTHON) $(SCRIPTS_DIR)/maintenance/warm_cache.py; \
	else \
		echo "$(YELLOW)Warm cache script not found.$(NC)"; \
	fi

# =============================================================================
# 🐳 DOCKER
# =============================================================================
docker-build: ## 🐳 Build Docker image
	@echo "$(BLUE)🐳 Building Docker image $(DOCKER_IMAGE)...$(NC)"
	docker build \
		--build-arg VERSION=$(VERSION) \
		--build-arg BUILD_DATE=$(shell date -u +"%Y-%m-%dT%H:%M:%SZ") \
		--build-arg VCS_REF=$(shell git rev-parse --short HEAD 2>/dev/null || echo "unknown") \
		-t $(DOCKER_IMAGE) \
		-t $(PROJECT_NAME):latest \
		.
	@echo "$(GREEN)✅ Docker image built!$(NC)"
	@echo "  $(CYAN)$(DOCKER_IMAGE)$(NC)"
	@echo "  $(CYAN)$(PROJECT_NAME):latest$(NC)"

docker-run: ## 🐳 Run Docker container
	@echo "$(BLUE)🐳 Running container...$(NC)"
	docker run -it --rm \
		-p $(API_PORT):$(API_PORT) \
		-p $(STREAMLIT_PORT):$(STREAMLIT_PORT) \
		--env-file .env \
		$(DOCKER_IMAGE)

docker-push: ## 🐳 Push Docker image to registry
	@echo "$(BLUE)🐳 Pushing to registry...$(NC)"
	@read -p "Enter registry (e.g., ghcr.io/username): " registry; \
		docker tag $(DOCKER_IMAGE) $$registry/$(PROJECT_NAME):$(VERSION); \
		docker tag $(DOCKER_IMAGE) $$registry/$(PROJECT_NAME):latest; \
		docker push $$registry/$(PROJECT_NAME):$(VERSION); \
		docker push $$registry/$(PROJECT_NAME):latest
	@echo "$(GREEN)✅ Image pushed!$(NC)"

docker-test: ## 🧪 Test Docker container
	@echo "$(BLUE)🧪 Testing Docker container...$(NC)"
	docker run --rm $(DOCKER_IMAGE) python -c "import quantai; print(f'Version: {quantai.__version__}')"
	@echo "$(GREEN)✅ Container test passed!$(NC)"

# =============================================================================
# 📦 PACKAGING & DISTRIBUTION
# =============================================================================
build: clean-python ## 📦 Build the package (sdist + wheel)
	@echo "$(BLUE)📦 Building package...$(NC)"
	$(VENV_PIP) install --upgrade build twine
	$(VENV_PYTHON) -m build
	@echo ""
	@echo "$(GREEN)✅ Package built in dist/$(NC)"
	@ls -lh dist/
	@echo ""
	@echo "$(BLUE)🔎 Verifying distributions...$(NC)"
	$(VENV_PYTHON) -m twine check dist/*
	@echo "$(GREEN)✅ All distributions valid!$(NC)"

publish-test: build ## 📤 Publish to TestPyPI
	@echo "$(YELLOW)📤 Publishing to TestPyPI...$(NC)"
	@read -p "Are you sure? [y/N] " confirm; \
		if [ "$$confirm" = "y" ] || [ "$$confirm" = "Y" ]; then \
			$(VENV_PYTHON) -m twine upload --repository testpypi dist/*; \
			echo "$(GREEN)✅ Published to TestPyPI!$(NC)"; \
			echo "$(CYAN)Install with:$(NC) pip install --index-url https://test.pypi.org/simple/ $(PROJECT_NAME)"; \
		else \
			echo "$(RED)❌ Cancelled$(NC)"; \
		fi

publish: build ## 📤 Publish to PyPI (production)
	@echo "$(RED)📤 Publishing to PyPI (PRODUCTION)...$(NC)"
	@read -p "⚠️  Are you SURE? This is PRODUCTION! [y/N] " confirm; \
		if [ "$$confirm" = "y" ] || [ "$$confirm" = "Y" ]; then \
			$(VENV_PYTHON) -m twine upload dist/*; \
			echo "$(GREEN)✅ Published to PyPI!$(NC)"; \
			echo "$(CYAN)Install with:$(NC) pip install $(PROJECT_NAME)==$(VERSION)"; \
		else \
			echo "$(RED)❌ Cancelled$(NC)"; \
		fi

# =============================================================================
# 📚 DOCUMENTATION & NOTEBOOKS
# =============================================================================
docs: ## 📚 Build documentation with MkDocs
	@echo "$(BLUE)📚 Building documentation...$(NC)"
	$(VENV_DIR)/bin/mkdocs build
	@echo "$(GREEN)✅ Documentation built in site/$(NC)"

docs-serve: ## 📚 Serve documentation locally
	@echo "$(BLUE)📚 Serving documentation...$(NC)"
	$(VENV_DIR)/bin/mkdocs serve

notebook: ## 📓 Start Jupyter notebook server
	@echo "$(BLUE)📓 Starting Jupyter notebook...$(NC)"
	$(VENV_PYTHON) -m jupyter notebook $(NOTEBOOKS_DIR)

lab: ## 🔬 Start JupyterLab
	@echo "$(BLUE)🔬 Starting JupyterLab...$(NC)"
	$(VENV_PYTHON) -m jupyter lab $(NOTEBOOKS_DIR)

# =============================================================================
# 🧹 MAINTENANCE
# =============================================================================
clean-python: ## 🧹 Clean Python build artifacts
	@echo "$(BLUE)🧹 Cleaning Python artifacts...$(NC)"
	@find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name ".ruff_cache" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name "htmlcov" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name ".ipynb_checkpoints" -exec rm -rf {} + 2>/dev/null || true
	@find . -type f -name "*.pyc" -delete 2>/dev/null || true
	@find . -type f -name "*.pyo" -delete 2>/dev/null || true
	@find . -type f -name ".coverage" -delete 2>/dev/null || true
	@echo "$(GREEN)✅ Python artifacts cleaned$(NC)"

clean: clean-python ## 🧹 Clean all build artifacts
	@echo "$(BLUE)🧹 Cleaning build artifacts...$(NC)"
	@rm -rf build/ dist/ .eggs/ 2>/dev/null || true
	@rm -rf site/ 2>/dev/null || true
	@rm -rf .benchmarks/ 2>/dev/null || true
	@echo "$(GREEN)✅ Build artifacts cleaned$(NC)"

clean-docker: ## 🐳 Clean Docker images and volumes
	@echo "$(YELLOW)🐳 Cleaning Docker resources...$(NC)"
	@read -p "⚠️  This will remove Docker volumes (data loss!). Continue? [y/N] " confirm; \
		if [ "$$confirm" = "y" ] || [ "$$confirm" = "Y" ]; then \
			$(DOCKER_COMPOSE) down -v --remove-orphans; \
			docker system prune -f; \
			echo "$(GREEN)✅ Docker cleaned$(NC)"; \
		else \
			echo "$(RED)❌ Cancelled$(NC)"; \
		fi

clean-all: clean clean-docker ## 🧹 Deep clean (everything including Docker + venv)
	@echo "$(RED)🧹 Deep cleaning (this removes venv and Docker data!)...$(NC)"
	@read -p "⚠️  This will remove .venv and Docker volumes! Continue? [y/N] " confirm; \
		if [ "$$confirm" = "y" ] || [ "$$confirm" = "Y" ]; then \
			rm -rf $(VENV_DIR) mlruns $(DEMO_OUTPUT_DIR) logs/ 2>/dev/null || true; \
			echo "$(GREEN)✅ Deep clean complete$(NC)"; \
		else \
			echo "$(RED)❌ Cancelled$(NC)"; \
		fi

backup: ## 💾 Backup important data
	@echo "$(BLUE)💾 Creating backup...$(NC)"
	@if [ -f "$(SCRIPTS_DIR)/backup/backup.sh" ]; then \
		bash $(SCRIPTS_DIR)/backup/backup.sh; \
	else \
		mkdir -p backups; \
		BACKUP_FILE="backups/backup-$$(date +%Y%m%d-%H%M%S).tar.gz"; \
		tar -czf $$BACKUP_FILE \
			--exclude='.venv' \
			--exclude='__pycache__' \
			--exclude='node_modules' \
			--exclude='.git' \
			--exclude='dist' \
			--exclude='build' \
			. 2>/dev/null || true; \
		echo "$(GREEN)✅ Backup created: $$BACKUP_FILE$(NC)"; \
	fi

restore: ## 📥 Restore from backup
	@echo "$(YELLOW)📥 Restoring from backup...$(NC)"
	@if [ -f "$(SCRIPTS_DIR)/backup/restore.sh" ]; then \
		echo "$(CYAN)Usage:$(NC) bash $(SCRIPTS_DIR)/backup/restore.sh <timestamp|latest>"; \
	else \
		ls -t backups/*.tar.gz 2>/dev/null | head -5 || echo "$(RED)No backups found$(NC)"; \
		read -p "Enter backup filename: " backup; \
		if [ -f "backups/$$backup" ]; then \
			tar -xzf "backups/$$backup"; \
			echo "$(GREEN)✅ Restored from $$backup$(NC)"; \
		else \
			echo "$(RED)❌ Backup not found$(NC)"; \
		fi; \
	fi

# =============================================================================
# 🎯 DEVELOPMENT WORKFLOW SHORTCUTS
# =============================================================================
pr: quality local-ci-quick ## ✅ Prepare for pull request (runs all quality checks + quick CI)
	@echo ""
	@echo "$(GREEN)╔══════════════════════════════════════════════════════════════════╗$(NC)"
	@echo "$(GREEN)║  ✅ Ready for pull request!                                      ║$(NC)"
	@echo "$(GREEN)╚══════════════════════════════════════════════════════════════════╝$(NC)"

commit: pre-commit ## 🪝 Run pre-commit before committing
	@echo "$(GREEN)✅ Pre-commit checks passed. Safe to commit!$(NC)"

release: ## 🏷️ Create a new release
	@echo "$(BLUE)🏷️ Creating release...$(NC)"
	@read -p "Enter new version (current: $(VERSION)): " new_version; \
		if [ -z "$$new_version" ]; then \
			echo "$(RED)❌ Version required$(NC)"; exit 1; \
		fi; \
		echo "$(YELLOW)Updating version to $$new_version...$(NC)"; \
		sed -i.bak "s/version = \"$(VERSION)\"/version = \"$$new_version\"/" pyproject.toml && rm pyproject.toml.bak; \
		git add pyproject.toml; \
		git commit -m "chore(release): bump version to $$new_version"; \
		git tag -a "v$$new_version" -m "Release v$$new_version"; \
		echo "$(GREEN)✅ Release v$$new_version created!$(NC)"; \
		echo "$(YELLOW)Push with:$(NC) git push origin main && git push origin v$$new_version"

# =============================================================================
# 📊 STATISTICS & INFO
# =============================================================================
info: ## ℹ️  Show project information
	@echo ""
	@echo "$(BOLD)$(CYAN)🧠 $(PROJECT_NAME)$(NC)"
	@echo "$(DIM)$(BOLD)═══════════════════════════════════════════════════════════════════$(NC)"
	@echo ""
	@echo "$(BOLD)Version:$(NC)       $(VERSION)"
	@echo "$(BOLD)Author:$(NC)        $(AUTHOR)"
	@echo "$(BOLD)Python:$(NC)        $(shell $(PYTHON) --version 2>&1)"
	@echo "$(BOLD)Pip:$(NC)           $(shell $(PIP) --version 2>&1 | head -1)"
	@echo ""
	@echo "$(BOLD)Source files:$(NC)  $(shell find $(SRC_DIR) -name "*.py" 2>/dev/null | wc -l | tr -d ' ')"
	@echo "$(BOLD)Test files:$(NC)    $(shell find $(TESTS_DIR) -name "test_*.py" 2>/dev/null | wc -l | tr -d ' ')"
	@echo "$(BOLD)Notebooks:$(NC)     $(shell find $(NOTEBOOKS_DIR) -name "*.ipynb" 2>/dev/null | wc -l | tr -d ' ')"
	@echo ""
	@echo "$(BOLD)Lines of code:$(NC)"
	@echo "  $(CYAN)src/:$(NC)    $(shell find $(SRC_DIR) -name "*.py" -exec cat {} + 2>/dev/null | wc -l | tr -d ' ')"
	@echo "  $(CYAN)api/:$(NC)    $(shell find $(API_DIR) -name "*.py" -exec cat {} + 2>/dev/null | wc -l | tr -d ' ')"
	@echo "  $(CYAN)app/:$(NC)    $(shell find $(APP_DIR) -name "*.py" -exec cat {} + 2>/dev/null | wc -l | tr -d ' ')"
	@echo "  $(CYAN)tests/:$(NC)  $(shell find $(TESTS_DIR) -name "*.py" -exec cat {} + 2>/dev/null | wc -l | tr -d ' ')"
	@echo ""

stats: info ## 📊 Alias for info

# =============================================================================
# 🚨 CATCH-ALL FOR UNDEFINED TARGETS
# =============================================================================
%:
	@echo "$(RED)❌ Unknown command: '$@'$(NC)"
	@echo ""
	@echo "$(YELLOW)💡 Did you mean one of these?$(NC)"
	@echo "  $(CYAN)make help$(NC)          $(DIM)# See all available commands$(NC)"
	@echo "  $(CYAN)make setup$(NC)         $(DIM)# Complete setup$(NC)"
	@echo "  $(CYAN)make demo$(NC)          $(DIM)# Run the demo$(NC)"
	@echo "  $(CYAN)make test$(NC)          $(DIM)# Run tests$(NC)"
	@echo "  $(CYAN)make all$(NC)           $(DIM)# Start everything$(NC)"
	@echo "  $(CYAN)make infra$(NC)         $(DIM)# Start infrastructure$(NC)"
	@echo "  $(CYAN)make health$(NC)        $(DIM)# Run health check$(NC)"
	@echo "  $(CYAN)make local-ci$(NC)      $(DIM)# Run CI checks locally$(NC)"
	@echo "  $(CYAN)make local-ci-quick$(NC)$(DIM)# Quick CI checks$(NC)"
	@echo ""
	@exit 1