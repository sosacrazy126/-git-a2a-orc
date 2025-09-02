#!/usr/bin/env python3
"""Basic validation test for Git+A2A scaffold."""

import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

def test_basic_imports():
    """Test that basic imports work."""
    print("Testing basic imports...")

    try:
        from git_a2a.core.task import Task, TaskStatus
        from git_a2a.core.agent import Agent, AgentCard, AgentType
        from git_a2a.config.settings import Settings
        print("✅ Basic imports successful")
        return True
    except ImportError as e:
        print(f"❌ Import failed: {e}")
        return False

def test_git_integration():
    """Test Git integration imports."""
    print("Testing Git integration...")

    try:
        from git_a2a.git_integration.manager import GitStateManager, GitOps
        print("✅ Git integration imports successful")
        return True
    except ImportError as e:
        print(f"❌ Git integration failed: {e}")
        return False

def test_agent_system():
    """Test agent system imports."""
    print("Testing agent system...")

    try:
        from git_a2a.agents.registry import AgentRegistry
        from git_a2a.agents.factory import AgentFactory
        from git_a2a.agents.qodo_adapter import QodoAdapter
        print("✅ Agent system imports successful")
        return True
    except ImportError as e:
        print(f"❌ Agent system failed: {e}")
        return False

def test_orchestrator():
    """Test orchestrator imports."""
    print("Testing orchestrator...")

    try:
        from git_a2a.core.orchestrator import Orchestrator
        print("✅ Orchestrator imports successful")
        return True
    except ImportError as e:
        print(f"❌ Orchestrator failed: {e}")
        return False

def test_configuration():
    """Test configuration loading."""
    print("Testing configuration...")

    try:
        from git_a2a.config.settings import Settings
        # Try to load default config
        settings = Settings()
        print("✅ Configuration loading successful")
        return True
    except Exception as e:
        print(f"❌ Configuration failed: {e}")
        return False

def main():
    """Run basic validation tests."""
    print("🚀 Git+A2A Basic Validation Test")
    print("=" * 40)

    tests = [
        test_basic_imports,
        test_git_integration,
        test_agent_system,
        test_orchestrator,
        test_configuration,
    ]

    passed = 0
    total = len(tests)

    for test in tests:
        if test():
            passed += 1
        print()

    print("=" * 40)
    print(f"Results: {passed}/{total} tests passed")

    if passed == total:
        print("🎉 All basic tests passed! Scaffold is working correctly.")
        return 0
    else:
        print("⚠️  Some tests failed. Check the errors above.")
        return 1

if __name__ == "__main__":
    sys.exit(main())
