.PHONY: test setup clean

# Default target
.DEFAULT_GOAL := help

# Help command
help:
	@echo "Lab Makefile"
	@echo ""
	@echo "Usage:"
	@echo "  make test         Run all tests"
	@echo "  make lint         Run all linters"
	@echo "  make clean        Clean cache files"
	@echo "  make setup        Setup development environment"


# Setup development environment
setup: clean
	@echo "Seting up the environment"

# Run all tests
test:
	@echo "Executing tests ..."

# Run formatting and type checking
lint:
	@echo "Running linters ..."

# Clean cache files
clean:
	@echo "Cleaning up the workspace"