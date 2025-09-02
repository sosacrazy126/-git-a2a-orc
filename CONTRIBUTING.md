# Contributing to Git+A2A Orchestrator

Thank you for your interest in contributing to the Git+A2A Multi-Agent CLI Orchestration Platform! This document provides guidelines and information for contributors.

## 🚀 **Quick Start**

1. **Fork the repository** on GitHub
2. **Clone your fork** locally:
   ```bash
   git clone https://github.com/your-username/git-a2a-orchestrator.git
   cd git-a2a-orchestrator
   ```

3. **Set up development environment**:
   ```bash
   uv install
   uv pip install -e .[dev]
   ```

4. **Run tests** to ensure everything works:
   ```bash
   uv run pytest
   ```

5. **Create a feature branch**:
   ```bash
   git checkout -b feature/your-feature-name
   ```

## 📋 **Development Workflow**

### **1. Choose an Issue**
- Check the [TODO.md](TODO.md) for current priorities
- Look for issues labeled `good first issue` or `help wanted`
- Comment on the issue to indicate you're working on it

### **2. Code Development**
- Follow the existing code style (Black, isort, flake8)
- Write tests for new functionality
- Update documentation as needed
- Keep commits focused and descriptive

### **3. Testing**
```bash
# Run all tests
uv run pytest

# Run specific test file
uv run pytest tests/unit/test_agent.py

# Run with coverage
uv run pytest --cov=src/git_a2a --cov-report=html
```

### **4. Code Quality**
```bash
# Format code
uv run black src/ tests/
uv run isort src/ tests/

# Lint code
uv run flake8 src/ tests/

# Type check
uv run mypy src/
```

### **5. Pre-commit Hooks**
```bash
# Install hooks
uv run pre-commit install

# Run manually
uv run pre-commit run --all-files
```

## 🏗️ **Architecture Guidelines**

### **Adding New Agents**
1. Create agent adapter in `src/git_a2a/agents/`
2. Implement the `execute_task` method
3. Add health check functionality
4. Update the factory in `AgentFactory`
5. Add configuration in `orchestrator.yaml`

### **Adding New Features**
1. Start with a clear problem statement
2. Design the API first
3. Implement with tests
4. Update documentation
5. Add examples

### **Code Organization**
```
src/git_a2a/
├── core/           # Core business logic
├── agents/         # Agent implementations
├── git_integration/ # Git operations
├── a2a/           # Protocol implementation
├── config/        # Configuration management
└── cli/           # Command-line interface
```

## 📝 **Commit Guidelines**

### **Commit Message Format**
```
type(scope): description

[optional body]

[optional footer]
```

### **Types**
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation changes
- `style`: Code style changes
- `refactor`: Code refactoring
- `test`: Test additions/changes
- `chore`: Maintenance tasks

### **Examples**
```
feat(agent): add Claude Code API agent
fix(cli): handle empty task descriptions
docs(readme): update installation instructions
test(orchestrator): add multi-agent coordination tests
```

## 🧪 **Testing Guidelines**

### **Unit Tests**
- Test individual functions and classes
- Mock external dependencies
- Cover edge cases and error conditions
- Aim for 90%+ coverage

### **Integration Tests**
- Test component interactions
- Use real dependencies where possible
- Test error scenarios
- Validate data flow

### **End-to-End Tests**
- Test complete workflows
- Validate user-facing functionality
- Test with real agents (where safe)
- Include performance validation

## 📚 **Documentation**

### **Code Documentation**
- Use docstrings for all public functions
- Follow Google/NumPy docstring format
- Document parameters, return values, and exceptions

### **User Documentation**
- Update README.md for new features
- Add examples in `examples/` directory
- Update configuration documentation

## 🚨 **Issue Reporting**

### **Bug Reports**
Please include:
- Clear description of the issue
- Steps to reproduce
- Expected vs actual behavior
- Environment information
- Error logs/screenshots

### **Feature Requests**
Please include:
- Clear description of the feature
- Use case and benefits
- Implementation suggestions
- Mockups or examples

## 🔒 **Security**

- Report security vulnerabilities privately
- Follow secure coding practices
- Keep dependencies updated
- Use environment variables for secrets

## 🎉 **Pull Request Process**

1. **Update your branch** with the latest main:
   ```bash
   git fetch origin
   git rebase origin/main
   ```

2. **Run full test suite**:
   ```bash
   uv run pytest
   uv run mypy src/
   ```

3. **Update documentation** if needed

4. **Create Pull Request**:
   - Use descriptive title
   - Fill out PR template
   - Reference related issues
   - Request review from maintainers

5. **Address feedback** and iterate

## 🙏 **Code of Conduct**

- Be respectful and inclusive
- Focus on constructive feedback
- Help newcomers learn and contribute
- Maintain professional communication

## 📞 **Getting Help**

- **Documentation**: Check `docs/` directory
- **Discussions**: Use GitHub Discussions
- **Issues**: Create detailed bug reports/feature requests
- **Discord**: Join our community Discord (coming soon)

## 🏆 **Recognition**

Contributors will be:
- Listed in CONTRIBUTORS.md
- Mentioned in release notes
- Recognized for significant contributions
- Invited to join the core team for major contributions

Thank you for contributing to Git+A2A Orchestrator! 🎉

