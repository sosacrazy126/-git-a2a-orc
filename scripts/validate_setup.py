#!/usr/bin/env python3
"""Validation script for Git+A2A setup."""

import sys
import subprocess
from pathlib import Path

def test_imports():
    """Test basic imports."""
    print("🔍 Testing imports...")

    try:
        from src.git_a2a.git_integration.manager import GitStateManager
        print("✓ GitStateManager import successful")
    except ImportError as e:
        print(f"✗ GitStateManager import failed: {e}")
        return False

    try:
        from src.git_a2a.agents.registry import AgentRegistry
        print("✓ AgentRegistry import successful")
    except ImportError as e:
        print(f"✗ AgentRegistry import failed: {e}")
        return False

    try:
        from src.git_a2a.core.orchestrator import Orchestrator
        print("✓ Orchestrator import successful")
    except ImportError as e:
        print(f"✗ Orchestrator import failed: {e}")
        return False

    return True

def test_qodo_availability():
    """Test if Qodo CLI is available."""
    print("\n🔍 Testing Qodo CLI availability...")

    try:
        result = subprocess.run(
            ["qodo", "--version"],
            capture_output=True,
            text=True,
            timeout=10
        )

        if result.returncode == 0:
            print(f"✓ Qodo CLI available: {result.stdout.strip()}")
            return True
        else:
            print(f"✗ Qodo CLI failed: {result.stderr}")
            return False

    except FileNotFoundError:
        print("✗ Qodo CLI not found in PATH")
        print("  Install Qodo CLI: https://github.com/your-org/qodo")
        return False
    except Exception as e:
        print(f"✗ Qodo CLI test failed: {e}")
        return False

def test_configuration():
    """Test configuration loading."""
    print("\n🔍 Testing configuration...")

    config_path = Path("orchestrator.yaml")
    if not config_path.exists():
        print("✗ Configuration file not found: orchestrator.yaml")
        return False

    try:
        from src.git_a2a.config.settings import Settings
        settings = Settings.from_yaml(str(config_path))

        # Validate required settings
        issues = settings.validate_configuration()
        if issues:
            print("⚠️  Configuration issues found:")
            for issue in issues:
                print(f"  - {issue}")
            return False
        else:
            print("✓ Configuration loaded and validated")
            return True

    except Exception as e:
        print(f"✗ Configuration test failed: {e}")
        return False

def test_git_repository():
    """Test Git repository setup."""
    print("\n🔍 Testing Git repository...")

    if not Path(".git").exists():
        print("⚠️  No Git repository found")
        print("  Run: git init && git checkout -b main")
        return False

    try:
        # Check if we're on main branch
        result = subprocess.run(
            ["git", "branch", "--show-current"],
            capture_output=True,
            text=True
        )

        if result.returncode == 0:
            branch = result.stdout.strip()
            if branch == "main":
                print(f"✓ Git repository on main branch: {branch}")
                return True
            else:
                print(f"⚠️  Git repository on branch: {branch} (expected: main)")
                return False
        else:
            print(f"✗ Git branch check failed: {result.stderr}")
            return False

    except FileNotFoundError:
        print("✗ Git not found in PATH")
        return False

def main():
    """Run all validation tests."""
    print("🚀 Git+A2A Setup Validation")
    print("=" * 50)

    tests = [
        ("Import Tests", test_imports),
        ("Qodo CLI Test", test_qodo_availability),
        ("Configuration Test", test_configuration),
        ("Git Repository Test", test_git_repository),
    ]

    results = []
    for test_name, test_func in tests:
        print(f"\n📋 {test_name}")
        print("-" * 30)
        result = test_func()
        results.append(result)

    # Summary
    print("\n" + "=" * 50)
    print("📊 VALIDATION SUMMARY")
    print("=" * 50)

    passed = sum(results)
    total = len(results)

    for i, (test_name, _) in enumerate(tests):
        status = "✅ PASS" if results[i] else "❌ FAIL"
        print(f"{status} {test_name}")

    print(f"\n🎯 Overall: {passed}/{total} tests passed")

    if passed == total:
        print("\n🎉 All validation tests passed!")
        print("You're ready to run: git-a2a orchestrate \"your task\"")
        return 0
    else:
        print(f"\n⚠️  {total - passed} validation tests failed.")
        print("Please fix the issues above before proceeding.")
        return 1

if __name__ == "__main__":
    sys.exit(main())

