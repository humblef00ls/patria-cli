# Contributing to Patria

## Development Setup

```bash
# Clone the repo
git clone https://github.com/your-org/patria-cli.git
cd patria-cli

# Create a virtual environment
python -m venv .venv
source .venv/bin/activate

# Install in editable mode with dev dependencies
pip install -e ".[dev]"

# Verify
patria --version
```

## Running Tests

```bash
# Unit tests (no IB Gateway needed)
pytest tests/unit/

# Integration tests (requires IB Gateway running on paper trading)
pytest tests/integration/
```

## Code Quality

```bash
# Lint
ruff check src/ tests/

# Format
ruff format src/ tests/

# Type check
mypy src/patria/
```

## Pull Request Guidelines

1. Create a feature branch from `main`
2. Write tests for new functionality
3. Ensure all tests pass and linting is clean
4. Keep PRs focused — one feature or fix per PR
5. Update documentation if adding/changing commands
