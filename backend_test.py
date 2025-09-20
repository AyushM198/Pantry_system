import requests
import sys
from datetime import datetime
import json

class OfficepantryAPITester:
    def __init__(self, base_url="https://inventory-buddy-6.preview.emergentagent.com/api"):
        self.base_url = base_url
        self.admin_token = None
        self.vendor_token = None
        self.tests_run = 0
        self.tests_passed = 0

    def run_test(self, name, method, endpoint, expected_status, data=None, token=None):
        """Run a single API test"""
        url = f"{self.base_url}/{endpoint}"
        headers = {'Content-Type': 'application/json'}
        if token:
            headers['Authorization'] = f'Bearer {token}'

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, timeout=10)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=headers, timeout=10)
            elif method == 'DELETE':
                response = requests.delete(url, headers=headers, timeout=10)

            success = response.status_code == expected_status
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Status: {response.status_code}")
                if response.content:
                    try:
                        response_data = response.json()
                        print(f"   Response keys: {list(response_data.keys()) if isinstance(response_data, dict) else 'Non-dict response'}")
                    except:
                        print(f"   Response length: {len(response.content)} bytes")
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                if response.content:
                    try:
                        error_data = response.json()
                        print(f"   Error: {error_data}")
                    except:
                        print(f"   Raw response: {response.text[:200]}")

            return success, response.json() if success and response.content else {}

        except requests.exceptions.Timeout:
            print(f"❌ Failed - Request timeout")
            return False, {}
        except requests.exceptions.ConnectionError:
            print(f"❌ Failed - Connection error")
            return False, {}
        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            return False, {}

    def test_admin_login(self):
        """Test admin login and get token"""
        print("\n" + "="*50)
        print("TESTING ADMIN LOGIN")
        print("="*50)
        
        success, response = self.run_test(
            "Admin Login",
            "POST",
            "auth/login",
            200,
            data={"username": "admin", "password": "admin123"}
        )
        if success and 'token' in response:
            self.admin_token = response['token']
            print(f"✅ Admin token obtained: {self.admin_token[:20]}...")
            return True
        return False

    def test_vendor_login(self):
        """Test vendor login and get token"""
        print("\n" + "="*50)
        print("TESTING VENDOR LOGIN")
        print("="*50)
        
        success, response = self.run_test(
            "Vendor Login",
            "POST",
            "auth/login",
            200,
            data={"username": "vendor", "password": "vendor123"}
        )
        if success and 'token' in response:
            self.vendor_token = response['token']
            print(f"✅ Vendor token obtained: {self.vendor_token[:20]}...")
            return True
        return False

    def test_admin_endpoints(self):
        """Test all admin endpoints"""
        if not self.admin_token:
            print("❌ No admin token available, skipping admin tests")
            return False

        print("\n" + "="*50)
        print("TESTING ADMIN ENDPOINTS")
        print("="*50)

        # Test admin dashboard
        success1, dashboard_data = self.run_test(
            "Admin Dashboard",
            "GET",
            "admin/dashboard",
            200,
            token=self.admin_token
        )

        # Test consumption logs GET
        success2, logs_data = self.run_test(
            "Get Consumption Logs",
            "GET",
            "admin/consumption-logs",
            200,
            token=self.admin_token
        )

        # Test consumption logs POST
        test_log_data = {
            "item_name": "Coffee Beans",
            "quantity": 2,
            "consumed_by": "Test User",
            "department": "Testing",
            "notes": "API Test Log"
        }
        success3, new_log = self.run_test(
            "Create Consumption Log",
            "POST",
            "admin/consumption-logs",
            200,
            data=test_log_data,
            token=self.admin_token
        )

        # Test admin reports
        success4, reports_data = self.run_test(
            "Admin Reports",
            "GET",
            "admin/reports",
            200,
            token=self.admin_token
        )

        # Test delete consumption log if we created one
        if success3 and 'id' in new_log:
            success5, _ = self.run_test(
                "Delete Consumption Log",
                "DELETE",
                f"admin/consumption-logs/{new_log['id']}",
                200,
                token=self.admin_token
            )
        else:
            success5 = False
            print("⚠️  Skipping delete test - no log ID available")

        return all([success1, success2, success3, success4, success5])

    def test_vendor_endpoints(self):
        """Test all vendor endpoints"""
        if not self.vendor_token:
            print("❌ No vendor token available, skipping vendor tests")
            return False

        print("\n" + "="*50)
        print("TESTING VENDOR ENDPOINTS")
        print("="*50)

        # Test vendor dashboard
        success1, dashboard_data = self.run_test(
            "Vendor Dashboard",
            "GET",
            "vendor/dashboard",
            200,
            token=self.vendor_token
        )

        # Test vendor pricing GET
        success2, pricing_data = self.run_test(
            "Get Pricing Items",
            "GET",
            "vendor/pricing",
            200,
            token=self.vendor_token
        )

        return all([success1, success2])

    def test_unauthorized_access(self):
        """Test unauthorized access scenarios"""
        print("\n" + "="*50)
        print("TESTING UNAUTHORIZED ACCESS")
        print("="*50)

        # Test admin endpoint without token
        success1, _ = self.run_test(
            "Admin Dashboard (No Token)",
            "GET",
            "admin/dashboard",
            401
        )

        # Test vendor endpoint without token
        success2, _ = self.run_test(
            "Vendor Dashboard (No Token)",
            "GET",
            "vendor/dashboard",
            401
        )

        # Test admin endpoint with vendor token
        if self.vendor_token:
            success3, _ = self.run_test(
                "Admin Dashboard (Vendor Token)",
                "GET",
                "admin/dashboard",
                403,
                token=self.vendor_token
            )
        else:
            success3 = False

        # Test vendor endpoint with admin token
        if self.admin_token:
            success4, _ = self.run_test(
                "Vendor Dashboard (Admin Token)",
                "GET",
                "vendor/dashboard",
                403,
                token=self.admin_token
            )
        else:
            success4 = False

        return all([success1, success2, success3, success4])

    def test_invalid_credentials(self):
        """Test invalid login credentials"""
        print("\n" + "="*50)
        print("TESTING INVALID CREDENTIALS")
        print("="*50)

        # Test wrong password
        success1, _ = self.run_test(
            "Invalid Admin Password",
            "POST",
            "auth/login",
            401,
            data={"username": "admin", "password": "wrongpassword"}
        )

        # Test wrong username
        success2, _ = self.run_test(
            "Invalid Username",
            "POST",
            "auth/login",
            401,
            data={"username": "nonexistent", "password": "admin123"}
        )

        return all([success1, success2])

def main():
    print("🚀 Starting Office Pantry Management System API Tests")
    print("="*60)
    
    tester = OfficepantryAPITester()
    
    # Test sequence
    tests_results = []
    
    # 1. Test invalid credentials first
    tests_results.append(("Invalid Credentials", tester.test_invalid_credentials()))
    
    # 2. Test valid logins
    admin_login_success = tester.test_admin_login()
    vendor_login_success = tester.test_vendor_login()
    tests_results.append(("Admin Login", admin_login_success))
    tests_results.append(("Vendor Login", vendor_login_success))
    
    # 3. Test authorized endpoints
    if admin_login_success:
        tests_results.append(("Admin Endpoints", tester.test_admin_endpoints()))
    
    if vendor_login_success:
        tests_results.append(("Vendor Endpoints", tester.test_vendor_endpoints()))
    
    # 4. Test unauthorized access
    tests_results.append(("Unauthorized Access", tester.test_unauthorized_access()))
    
    # Print final results
    print("\n" + "="*60)
    print("📊 FINAL TEST RESULTS")
    print("="*60)
    
    for test_name, result in tests_results:
        status = "✅ PASSED" if result else "❌ FAILED"
        print(f"{test_name:<25} {status}")
    
    print(f"\nOverall: {tester.tests_passed}/{tester.tests_run} individual tests passed")
    
    failed_tests = [name for name, result in tests_results if not result]
    if failed_tests:
        print(f"\n❌ Failed test categories: {', '.join(failed_tests)}")
        return 1
    else:
        print("\n🎉 All test categories passed!")
        return 0

if __name__ == "__main__":
    sys.exit(main())