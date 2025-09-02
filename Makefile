# Git+A2A Orchestration Platform Makefile

.PHONY: help install dev-install test test-unit test-integration test-e2e lint format type-check clean build docs serve-docs

# Default target
help: ## Show this help message
	@echo "Git+A2A Orchestration Platform"
	@echo ""
	@echo "Available commands:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-20s %s\n", $$1, $$2}'

# Installation
install: ## Install the package
	pip install -e .

dev-install: ## Install development dependencies
	pip install -e .[dev]
	pre-commit install

# Testing
test: ## Run all tests
	pytest

test-unit: ## Run unit tests only
	pytest tests/unit/ -v

test-integration: ## Run integration tests only
	pytest tests/integration/ -v

test-e2e: ## Run end-to-end tests only
	pytest tests/e2e/ -v

test-cov: ## Run tests with coverage report
	pytest --cov=src/git_a2a --cov-report=html --cov-report=term-missing

test-watch: ## Run tests in watch mode
	ptw

# Code Quality
lint: ## Run all linting checks
	flake8 src/git_a2a tests
	black --check src/git_a2a tests
	isort --check-only src/git_a2a tests

format: ## Format code with black and isort
	black src/git_a2a tests
	isort src/git_a2a tests

type-check: ## Run mypy type checking
	mypy src/git_a2a

quality: ## Run all code quality checks
	make lint
	make type-check
	make test-cov

# Development
clean: ## Clean up build artifacts and cache
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info/
	rm -rf .coverage
	rm -rf htmlcov/
	rm -rf .pytest_cache/
	rm -rf .mypy_cache/
	rm -rf __pycache__/
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete

build: ## Build the package
	python -m build

# Documentation
docs: ## Build documentation
	mkdocs build

serve-docs: ## Serve documentation locally
	mkdocs serve

# Development workflow
dev-setup: ## Complete development environment setup
	make dev-install
	make test
	make quality

# Docker
docker-build: ## Build Docker image
	docker build -t git-a2a-orchestrator .

docker-run: ## Run in Docker container
	docker run -v $(PWD):/workspace \
		-e GITA2A_A2A_API_KEY=${GITA2A_A2A_API_KEY} \
		-e GITA2A_A2A_JWT_SECRET=${GITA2A_A2A_JWT_SECRET} \
		git-a2a-orchestrator

# Git hooks
pre-commit: ## Run pre-commit hooks on all files
	pre-commit run --all-files

# CI simulation
ci: ## Simulate CI pipeline locally
	make clean
	make quality
	make test-cov
	make build

# Release
release-patch: ## Create patch release
	bump2version patch
	git push --tags
	git push

release-minor: ## Create minor release
	bump2version minor
	git push --tags
	git push

release-major: ## Create major release
	bump2version major
	git push --tags
	git push

# Utility
deps-update: ## Update dependencies
	pip install --upgrade pip-tools
	pip-compile --upgrade pyproject.toml
	pip install -e .[dev]

# Project info
info: ## Show project information
	@echo "Git+A2A Orchestration Platform"
	@echo "=============================="
	@echo "Python version: $$(python --version)"
	@echo "Pip version: $$(pip --version)"
	@echo "Project root: $$(pwd)"
	@echo "Git branch: $$(git branch --show-current)"
	@echo "Git status: $$(git status --porcelain | wc -l) changes"

# Example usage
example-init: ## Initialize example project
	mkdir -p examples/my-project
	cd examples/my-project && git init
	cp orchestrator.yaml examples/my-project/
	cd examples/my-project && echo "# Example Project" > README.md
	cd examples/my-project && git add . && git commit -m "Initial example project"

example-run: ## Run example orchestration
	cd examples/my-project && git-a2a orchestrate "Create a simple Python script"

# Help for specific commands
help-test: ## Help for test commands
	@echo "Test Commands:"
	@echo "  make test          - Run all tests"
	@echo "  make test-unit     - Run unit tests only"
	@echo "  make test-integration - Run integration tests only"
	@echo "  make test-e2e      - Run end-to-end tests only"
	@echo "  make test-cov      - Run tests with coverage"
	@echo "  make test-watch    - Run tests in watch mode"

help-dev: ## Help for development commands
	@echo "Development Commands:"
	@echo "  make dev-setup     - Complete development setup"
	@echo "  make format        - Format code"
	@echo "  make lint          - Run linting"
	@echo "  make type-check    - Run type checking"
	@echo "  make quality       - Run all quality checks"
	@echo "  make clean         - Clean build artifacts"
