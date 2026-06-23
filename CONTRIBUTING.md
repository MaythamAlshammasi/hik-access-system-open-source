# Contributing to Hik Access System

Thank you for your interest in contributing! This document outlines the process for contributing to the project.

## How to Contribute

1. **Fork the repository** and create a feature branch from `main`.
2. **Make your changes** following the code style guidelines below.
3. **Add or update tests** as needed.
4. **Run the test suite** to ensure nothing is broken.
5. **Submit a pull request** with a clear description of the changes.

## Pull Request Process

1. Ensure your PR description clearly describes the problem and solution. Include the relevant issue number if applicable.
2. Update documentation (`docs/`) if your changes affect configuration, APIs, or setup procedures.
3. Add or update tests to cover your changes. Aim for at least 80% coverage on new code.
4. Run `pytest -v` locally and confirm all tests pass.
5. Keep PRs focused — one feature or fix per PR. Large PRs are difficult to review.
6. PRs require at least one maintainer review before merging.
7. All commits must be signed. See [GitHub's signing guide](https://docs.github.com/en/authentication/managing-commit-signature-verification/signing-commits).

## Code Style

- **Python**: Follow [PEP 8](https://peps.python.org/pep-0008/) with a line length of 120 characters.
- **Type hints**: Use Python type hints for all function signatures and public methods.
- **Imports**: Group imports in the order: standard library, third-party, local. Use absolute imports.
- **Async**: All I/O-bound operations must be async. Avoid blocking calls in async routes.
- **Naming**: `snake_case` for functions and variables, `PascalCase` for classes, `UPPER_CASE` for constants.
- **Error handling**: Use explicit exception types. Avoid bare `except:` clauses.
- **Docstrings**: Use Google-style docstrings for public modules, classes, and functions.
- **No comments in code**: Keep code self-documenting with clear naming. Use docstrings where explanation is needed.

### Linting

```bash
pip install ruff
ruff check app/
```

Ensure no warnings or errors are introduced.

## Testing

```bash
# Install test dependencies
pip install -r requirements.txt

# Run all tests
pytest -v

# Run with coverage
pytest --cov=app --cov-report=term-missing

# Run a specific test file
pytest tests/test_attendance.py -v
```

- Tests are located in the `tests/` directory.
- Use `pytest-asyncio` for async test functions.
- Use `aiosqlite` for in-memory database testing (see `conftest.py` for the fixture).
- Write tests for both success and failure cases.
- Mock external services (Hikvision devices, AI providers, Teams bot) in unit tests.

## Commit Messages

Use conventional commit format:

```
type(scope): description

feat:     New feature
fix:      Bug fix
docs:     Documentation only
style:    Formatting, missing semicolons, etc.
refactor: Code change that neither fixes a bug nor adds a feature
test:     Adding or updating tests
chore:    Build process, dependencies, etc.
```

Examples:
```
feat(attendance): add cross-midnight detection for night shifts
fix(teams-bot): handle null employee_number in access events
docs(config): document AI_BACKUP_PROVIDER variable
```

## Reporting Issues

- Use the [bug report template](ISSUE_TEMPLATES/bug_report.md) for bugs.
- Use the [feature request template](ISSUE_TEMPLATES/feature_request.md) for feature requests.
- Check existing issues before creating a new one.
- Include environment details (OS, Python version, deployment method) for bugs.

## Security Issues

Do not open public issues for security vulnerabilities. Contact the maintainers directly or follow responsible disclosure practices.

## Code of Conduct

Be respectful and constructive. Harassment, trolling, and personal attacks are not tolerated.
