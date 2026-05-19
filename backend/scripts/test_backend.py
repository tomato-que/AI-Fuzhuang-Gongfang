"""
Backend function quick test script.

Tests:
1. Backend imports
2. Database connection
3. API route registration
4. Provider instantiation
"""

import sys
import os

# Add project root to Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def test_imports():
    """Test all module imports"""
    print("=" * 50)
    print("Testing module imports...")
    print("=" * 50)

    try:
        from app.main import app
        print("[OK] FastAPI app imported")

        from app.common.response import success_response, error_response
        print("[OK] Unified response format imported")

        from app.common.enums import TaskStatus, AssetType, RestyleType
        print("[OK] Enum types imported")

        from app.exceptions.business import BusinessException
        print("[OK] Business exceptions imported")

        from app.models.restyle import RestyleJob, RestyleResult
        print("[OK] Restyle models imported")

        from app.models.model_video import ModelVideoJob, ModelVideoResult
        print("[OK] ModelVideo models imported")

        from app.providers.restyle.mock_restyle_provider import MockRestyleProvider
        print("[OK] Restyle Provider imported")

        from app.providers.video.mock_video_provider import MockVideoProvider
        print("[OK] Video Provider imported")

        from app.services.compliance_service import compliance_service
        print("[OK] Compliance service imported")

        from app.services.quality_check_service import quality_check_service
        print("[OK] Quality check service imported")

        from app.api.restyle import router as restyle_router
        print("[OK] Restyle API imported")

        from app.api.model_video import router as model_video_router
        print("[OK] ModelVideo API imported")

        print("\n[OK] All modules imported successfully!\n")
        return True

    except Exception as e:
        print(f"\n[FAIL] Import failed: {e}\n")
        import traceback
        traceback.print_exc()
        return False


def test_database():
    """Test database connection"""
    print("=" * 50)
    print("Testing database connection...")
    print("=" * 50)

    try:
        from app.db.session import SessionLocal
        from app.models.user import User

        db = SessionLocal()
        users = db.query(User).limit(1).all()
        db.close()

        print(f"[OK] Database connected, found {len(users)} users")
        return True

    except Exception as e:
        print(f"[FAIL] Database connection failed: {e}")
        return False


def test_routes():
    """Test API route registration"""
    print("=" * 50)
    print("Testing API routes...")
    print("=" * 50)

    try:
        from app.main import app

        routes = [route.path for route in app.routes]

        required_routes = [
            "/api/user/restyle/jobs",
            "/api/user/model-videos/jobs",
        ]

        for route in required_routes:
            if any(r.startswith(route) for r in routes):
                print(f"[OK] Route registered: {route}")
            else:
                print(f"[FAIL] Route not registered: {route}")
                return False

        print(f"\n[OK] All routes registered! Total: {len(routes)} routes\n")
        return True

    except Exception as e:
        print(f"[FAIL] Route test failed: {e}")
        return False


def test_providers():
    """Test Provider instantiation"""
    print("=" * 50)
    print("Testing Providers...")
    print("=" * 50)

    try:
        from app.providers.restyle.mock_restyle_provider import MockRestyleProvider
        from app.providers.video.mock_video_provider import MockVideoProvider

        restyle_provider = MockRestyleProvider({})
        print("[OK] MockRestyleProvider instantiated")

        video_provider = MockVideoProvider({})
        print("[OK] MockVideoProvider instantiated")

        print("\n[OK] All Providers instantiated!\n")
        return True

    except Exception as e:
        print(f"[FAIL] Provider test failed: {e}")
        return False


def test_services():
    """Test service layer"""
    print("=" * 50)
    print("Testing services...")
    print("=" * 50)

    try:
        from app.services.compliance_service import compliance_service

        # Test compliance check
        is_compliant, reason = compliance_service.check_text("normal text")
        assert is_compliant, "Normal text should pass compliance check"
        print("[OK] Compliance service normal")

        is_compliant, reason = compliance_service.check_text("taylor swift")
        assert not is_compliant, "Celebrity keyword should be blocked"
        print("[OK] Compliance service correctly blocks sensitive words")

        from app.services.quality_check_service import quality_check_service
        print("[OK] Quality check service imported")

        print("\n[OK] All service tests passed!\n")
        return True

    except Exception as e:
        print(f"[FAIL] Service test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all tests"""
    print("\n" + "=" * 50)
    print("Starting backend functionality tests")
    print("=" * 50 + "\n")

    results = []

    results.append(("Module imports", test_imports()))
    results.append(("Database connection", test_database()))
    results.append(("API routes", test_routes()))
    results.append(("Providers", test_providers()))
    results.append(("Services", test_services()))

    print("\n" + "=" * 50)
    print("Test Results Summary")
    print("=" * 50)

    for name, result in results:
        status = "[PASS]" if result else "[FAIL]"
        print(f"{name}: {status}")

    all_passed = all(result for _, result in results)

    print("\n" + "=" * 50)
    if all_passed:
        print("[SUCCESS] All tests passed! Backend is working.")
    else:
        print("[FAIL] Some tests failed, check error messages.")
    print("=" * 50 + "\n")

    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
