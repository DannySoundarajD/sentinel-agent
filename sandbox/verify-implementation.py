#!/usr/bin/env python3
"""
Sandbox Implementation Verification Script
Automated verification of the Sentinel sandbox with separate Chrome browser
"""

import os
import sys
import json
import subprocess
import time
import requests
import docker
from datetime import datetime
from typing import Dict, List, Tuple, Optional

class SandboxVerifier:
    """Verifies sandbox implementation with separate browser."""
    
    def __init__(self):
        self.docker_client = docker.from_env()
        self.results = {
            "timestamp": datetime.now().isoformat(),
            "tests": {},
            "summary": {}
        }
    
    def log_test(self, name: str, passed: bool, message: str, details: Dict = None):
        """Log test result."""
        self.results["tests"][name] = {
            "passed": passed,
            "message": message,
            "details": details or {},
            "timestamp": datetime.now().isoformat()
        }
        
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status}: {name} - {message}")
        
        if details:
            for key, value in details.items():
                print(f"    {key}: {value}")
    
    def run_command(self, cmd: str, capture: bool = True) -> Tuple[bool, str]:
        """Run shell command."""
        try:
            if capture:
                result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
                return result.returncode == 0, result.stdout.strip()
            else:
                result = subprocess.run(cmd, shell=True, timeout=30)
                return result.returncode == 0, ""
        except subprocess.TimeoutExpired:
            return False, "Command timed out"
        except Exception as e:
            return False, str(e)
    
    def test_1_directory_structure(self):
        """Test 1: Verify directory structure."""
        required_dirs = [
            "browser-container",
            "security-proxy", 
            "config",
            "policies",
            "scripts"
        ]
        
        required_files = [
            "deploy.sh",
            "test-sandbox.sh",
            "docker-compose.sandbox.yml",
            "Dockerfile.sandbox",
            "README.md"
        ]
        
        missing_dirs = []
        missing_files = []
        
        for dir_name in required_dirs:
            if not os.path.isdir(dir_name):
                missing_dirs.append(dir_name)
        
        for file_name in required_files:
            if not os.path.isfile(file_name):
                missing_files.append(file_name)
        
        passed = len(missing_dirs) == 0 and len(missing_files) == 0
        message = "Directory structure verified"
        
        if not passed:
            message = f"Missing: {missing_dirs + missing_files}"
        
        self.log_test("directory_structure", passed, message, {
            "missing_dirs": missing_dirs,
            "missing_files": missing_files
        })
    
    def test_2_docker_containers(self):
        """Test 2: Verify Docker containers are running."""
        expected_containers = [
            "sentinel-sandbox",
            "sentinel-browser", 
            "sentinel-security-proxy",
            "sentinel-redis"
        ]
        
        try:
            running_containers = []
            for container in self.docker_client.containers.list():
                running_containers.append(container.name)
            
            missing = []
            for expected in expected_containers:
                if expected not in running_containers:
                    missing.append(expected)
            
            passed = len(missing) == 0
            message = "All required containers are running"
            
            if not passed:
                message = f"Missing containers: {missing}"
            
            self.log_test("docker_containers", passed, message, {
                "running": running_containers,
                "missing": missing
            })
            
        except Exception as e:
            self.log_test("docker_containers", False, f"Error checking containers: {str(e)}")
    
    def test_3_browser_container(self):
        """Test 3: Verify browser container functionality."""
        tests = []
        
        # Test CDP endpoint
        try:
            response = requests.get("http://localhost:9222/json/version", timeout=5)
            if response.status_code == 200:
                data = response.json()
                tests.append(("CDP Endpoint", True, f"Browser: {data.get('Browser', 'Unknown')}"))
            else:
                tests.append(("CDP Endpoint", False, f"HTTP {response.status_code}"))
        except Exception as e:
            tests.append(("CDP Endpoint", False, str(e)))
        
        # Test browser security settings
        try:
            container = self.docker_client.containers.get("sentinel-browser")
            security_opts = container.attrs['HostConfig']['SecurityOpt']
            read_only = container.attrs['HostConfig']['ReadonlyRootfs']
            
            has_security = any('no-new-privileges' in opt for opt in security_opts) if security_opts else False
            tests.append(("Security Options", has_security, f"Security: {security_opts}"))
            tests.append(("Read-only FS", read_only, f"Read-only: {read_only}"))
            
        except Exception as e:
            tests.append(("Security Settings", False, str(e)))
        
        # Overall result
        all_passed = all(passed for _, passed, _ in tests)
        message = "Browser container verified"
        
        if not all_passed:
            message = "Some browser container tests failed"
        
        self.log_test("browser_container", all_passed, message, {
            "details": [{"test": t[0], "passed": t[1], "info": t[2]} for t in tests]
        })
    
    def test_4_security_proxy(self):
        """Test 4: Verify security proxy functionality."""
        tests = []
        
        # Test health endpoint
        try:
            response = requests.get("http://localhost:8081/health", timeout=5)
            if response.status_code == 200:
                data = response.json()
                tests.append(("Health Endpoint", True, f"Status: {data.get('status')}"))
            else:
                tests.append(("Health Endpoint", False, f"HTTP {response.status_code}"))
        except Exception as e:
            tests.append(("Health Endpoint", False, str(e)))
        
        # Test URL filtering
        try:
            # Test blocked URL (localhost)
            response = requests.get("http://localhost:8081/proxy?url=http://localhost:8080", timeout=5)
            tests.append(("Block Localhost", response.status_code == 403, f"Status: {response.status_code}"))
            
            # Test allowed URL (should redirect or proxy)
            response = requests.get("http://localhost:8081/proxy?url=https://httpbin.org/status/200", timeout=10, allow_redirects=False)
            tests.append(("Allow HTTPBin", response.status_code in [200, 302], f"Status: {response.status_code}"))
            
        except Exception as e:
            tests.append(("URL Filtering", False, str(e)))
        
        # Test security service API
        try:
            response = requests.post(
                "http://localhost:8082/api/security/validate",
                json={"url": "https://example.com"},
                timeout=5
            )
            if response.status_code == 200:
                data = response.json()
                tests.append(("Validation API", data.get('valid', False), f"Valid: {data.get('valid')}"))
            else:
                tests.append(("Validation API", False, f"HTTP {response.status_code}"))
        except Exception as e:
            tests.append(("Validation API", False, str(e)))
        
        # Overall result
        all_passed = all(passed for _, passed, _ in tests)
        message = "Security proxy verified"
        
        if not all_passed:
            message = "Some security proxy tests failed"
        
        self.log_test("security_proxy", all_passed, message, {
            "details": [{"test": t[0], "passed": t[1], "info": t[2]} for t in tests]
        })
    
    def test_5_sentinel_integration(self):
        """Test 5: Verify Sentinel integration."""
        tests = []
        
        # Check if sandbox tools file exists in container
        try:
            container = self.docker_client.containers.get("sentinel-sandbox")
            exit_code, output = container.exec_run("ls /opt/sentinel/tools/sandboxed_browser_tool.py")
            tests.append(("Sandbox Tools File", exit_code == 0, "File exists in container"))
        except Exception as e:
            tests.append(("Sandbox Tools File", False, str(e)))
        
        # Check sandbox configuration
        try:
            container = self.docker_client.containers.get("sentinel-sandbox")
            exit_code, output = container.exec_run("cat /etc/sentinel/sandbox/sandbox.yaml | head -5")
            if exit_code == 0 and "sandbox:" in output.decode():
                tests.append(("Sandbox Config", True, "Configuration loaded"))
            else:
                tests.append(("Sandbox Config", False, "Configuration not found"))
        except Exception as e:
            tests.append(("Sandbox Config", False, str(e)))
        
        # Test connectivity from Sentinel to services
        try:
            container = self.docker_client.containers.get("sentinel-sandbox")
            
            # Test connection to security proxy
            exit_code, output = container.exec_run("curl -s http://security-proxy:8080/health")
            tests.append(("Connect to Proxy", exit_code == 0, "Can reach security proxy"))
            
            # Test connection to browser
            exit_code, output = container.exec_run("curl -s http://browser-container:9222/json/version")
            tests.append(("Connect to Browser", exit_code == 0, "Can reach browser container"))
            
        except Exception as e:
            tests.append(("Service Connectivity", False, str(e)))
        
        # Overall result
        all_passed = all(passed for _, passed, _ in tests)
        message = "Sentinel integration verified"
        
        if not all_passed:
            message = "Some integration tests failed"
        
        self.log_test("sentinel_integration", all_passed, message, {
            "details": [{"test": t[0], "passed": t[1], "info": t[2]} for t in tests]
        })
    
    def test_6_security_isolation(self):
        """Test 6: Verify security isolation."""
        tests = []
        
        # Test network isolation - browser shouldn't reach Sentinel directly
        try:
            container = self.docker_client.containers.get("sentinel-browser")
            exit_code, output = container.exec_run("curl -s --connect-timeout 5 http://sentinel-sandbox:8080", demux=True)
            # Connection should fail (refused or timeout)
            tests.append(("Network Isolation", exit_code != 0, "Browser isolated from Sentinel"))
        except Exception as e:
            tests.append(("Network Isolation", False, str(e)))
        
        # Test filesystem isolation
        try:
            container = self.docker_client.containers.get("sentinel-browser")
            exit_code, output = container.exec_run("ls /opt/data 2>&1", demux=True)
            # Should fail (no such directory or permission denied)
            output_str = output[1].decode() if output[1] else ""
            isolated = "No such file or directory" in output_str or "Permission denied" in output_str
            tests.append(("Filesystem Isolation", isolated, "Browser cannot access Sentinel data"))
        except Exception as e:
            tests.append(("Filesystem Isolation", False, str(e)))
        
        # Test resource limits
        try:
            container = self.docker_client.containers.get("sentinel-browser")
            memory_limit = container.attrs['HostConfig']['Memory']
            cpu_limit = container.attrs['HostConfig']['NanoCpus']
            
            has_limits = memory_limit > 0 or cpu_limit > 0
            tests.append(("Resource Limits", has_limits, f"Memory: {memory_limit}, CPU: {cpu_limit}"))
        except Exception as e:
            tests.append(("Resource Limits", False, str(e)))
        
        # Overall result
        all_passed = all(passed for _, passed, _ in tests)
        message = "Security isolation verified"
        
        if not all_passed:
            message = "Some isolation tests failed"
        
        self.log_test("security_isolation", all_passed, message, {
            "details": [{"test": t[0], "passed": t[1], "info": t[2]} for t in tests]
        })
    
    def test_7_functional_test(self):
        """Test 7: Functional test - actual browser usage."""
        tests = []
        
        # Create a browser tab via CDP
        try:
            response = requests.post(
                "http://localhost:9222/json/new",
                json={"url": "about:blank"},
                timeout=10
            )
            
            if response.status_code == 200:
                tab_data = response.json()
                tab_id = tab_data.get('id')
                
                if tab_id:
                    tests.append(("Create Browser Tab", True, f"Tab ID: {tab_id}"))
                    
                    # Navigate the tab
                    navigate_response = requests.post(
                        f"http://localhost:9222/json/navigate/{tab_id}",
                        json={"url": "https://httpbin.org/html"},
                        timeout=10
                    )
                    
                    if navigate_response.status_code == 200:
                        tests.append(("Navigate Tab", True, "Navigation successful"))
                    else:
                        tests.append(("Navigate Tab", False, f"HTTP {navigate_response.status_code}"))
                    
                    # Close the tab
                    close_response = requests.get(
                        f"http://localhost:9222/json/close/{tab_id}",
                        timeout=5
                    )
                    
                    if close_response.status_code == 200:
                        tests.append(("Close Tab", True, "Tab closed"))
                    else:
                        tests.append(("Close Tab", False, f"HTTP {close_response.status_code}"))
                    
                else:
                    tests.append(("Create Browser Tab", False, "No tab ID returned"))
            else:
                tests.append(("Create Browser Tab", False, f"HTTP {response.status_code}"))
                
        except Exception as e:
            tests.append(("Browser Functionality", False, str(e)))
        
        # Test through security proxy
        try:
            response = requests.get(
                "http://localhost:8081/proxy?url=https://httpbin.org/get",
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                tests.append(("Proxy Browser Access", True, f"Response via proxy: {response.status_code}"))
            else:
                tests.append(("Proxy Browser Access", False, f"HTTP {response.status_code}"))
                
        except Exception as e:
            tests.append(("Proxy Browser Access", False, str(e)))
        
        # Overall result
        all_passed = all(passed for _, passed, _ in tests)
        message = "Functional tests passed"
        
        if not all_passed:
            message = "Some functional tests failed"
        
        self.log_test("functional_test", all_passed, message, {
            "details": [{"test": t[0], "passed": t[1], "info": t[2]} for t in tests]
        })
    
    def test_8_performance_test(self):
        """Test 8: Performance characteristics."""
        tests = []
        
        # Measure sandbox overhead
        try:
            # Direct request timing
            start = time.time()
            requests.get("https://httpbin.org/delay/0.1", timeout=5)
            direct_time = time.time() - start
            
            # Sandbox request timing
            start = time.time()
            requests.get("http://localhost:8081/proxy?url=https://httpbin.org/delay/0.1", timeout=10)
            sandbox_time = time.time() - start
            
            overhead = sandbox_time - direct_time
            acceptable = overhead < 2.0  # Less than 2 seconds overhead
            
            tests.append(("Performance Overhead", acceptable, 
                         f"Direct: {direct_time:.2f}s, Sandbox: {sandbox_time:.2f}s, Overhead: {overhead:.2f}s"))
            
        except Exception as e:
            tests.append(("Performance Overhead", False, str(e)))
        
        # Test concurrent requests
        try:
            import concurrent.futures
            
            def make_request(i):
                try:
                    response = requests.get(
                        f"http://localhost:8081/proxy?url=https://httpbin.org/delay/0.05",
                        timeout=10
                    )
                    return response.status_code == 200
                except:
                    return False
            
            with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
                futures = [executor.submit(make_request, i) for i in range(5)]
                results = [f.result() for f in concurrent.futures.as_completed(futures)]
            
            success_rate = sum(results) / len(results)
            acceptable = success_rate >= 0.8  # At least 80% success
            
            tests.append(("Concurrent Requests", acceptable, 
                         f"Success rate: {success_rate:.0%} ({sum(results)}/{len(results)})"))
            
        except Exception as e:
            tests.append(("Concurrent Requests", False, str(e)))
        
        # Overall result
        all_passed = all(passed for _, passed, _ in tests)
        message = "Performance tests acceptable"
        
        if not all_passed:
            message = "Some performance tests failed"
        
        self.log_test("performance_test", all_passed, message, {
            "details": [{"test": t[0], "passed": t[1], "info": t[2]} for t in tests]
        })
    
    def run_all_tests(self):
        """Run all verification tests."""
        print("=" * 60)
        print("SENTINEL SANDBOX IMPLEMENTATION VERIFICATION")
        print("=" * 60)
        print(f"Timestamp: {self.results['timestamp']}")
        print()
        
        # Run tests
        self.test_1_directory_structure()
        self.test_2_docker_containers()
        self.test_3_browser_container()
        self.test_4_security_proxy()
        self.test_5_sentinel_integration()
        self.test_6_security_isolation()
        self.test_7_functional_test()
        self.test_8_performance_test()
        
        # Calculate summary
        total_tests = len(self.results["tests"])
        passed_tests = sum(1 for test in self.results["tests"].values() if test["passed"])
        
        self.results["summary"] = {
            "total_tests": total_tests,
            "passed_tests": passed_tests,
            "failed_tests": total_tests - passed_tests,
            "success_rate": passed_tests / total_tests if total_tests > 0 else 0
        }
        
        # Print summary
        print()
        print("=" * 60)
        print("VERIFICATION SUMMARY")
        print("=" * 60)
        print(f"Total Tests: {total_tests}")
        print(f"Passed: {passed_tests}")
        print(f"Failed: {total_tests - passed_tests}")
        print(f"Success Rate: {self.results['summary']['success_rate']:.0%}")
        print()
        
        # Determine overall status
        if passed_tests == total_tests:
            print("🎉 ALL TESTS PASSED! Sandbox implementation is verified.")
            print("The separate browser sandbox is working correctly.")
            return True
        elif passed_tests >= total_tests * 0.8:
            print("⚠️  MOST TESTS PASSED. Sandbox implementation is mostly working.")
            print("Some minor issues may need attention.")
            return True
        else:
            print("❌ MANY TESTS FAILED. Sandbox implementation has issues.")
            print("Review failed tests and fix implementation.")
            return False
    
    def save_results(self, filename: str = "verification-results.json"):
        """Save verification results to file."""
        with open(filename, 'w') as f:
            json.dump(self.results, f, indent=2)
        print(f"Results saved to {filename}")

def main():
    """Main entry point."""
    verifier = SandboxVerifier()
    
    # Check if we're in the right directory
    if not os.path.exists("docker-compose.sandbox.yml"):
        print("Error: Run this script from the sentinel/sandbox directory")
        print("Current directory:", os.getcwd())
        sys.exit(1)
    
    # Run verification
    try:
        success = verifier.run_all_tests()
        verifier.save_results()
        
        if success:
            print("\n✅ VERIFICATION COMPLETE")
            print("\nNext steps:")
            print("1. Review detailed results in verification-results.json")
            print("2. Check the VERIFICATION_GUIDE.md for manual verification steps")
            print("3. Test with actual Sentinel usage: docker exec sentinel-sandbox sentinel chat")
            sys.exit(0)
        else:
            print("\n❌ VERIFICATION FAILED")
            print("\nFailed tests:")
            for name, test in verifier.results["tests"].items():
                if not test["passed"]:
                    print(f"  - {name}: {test['message']}")
            print("\nCheck the detailed results and fix issues.")
            sys.exit(1)
            
    except KeyboardInterrupt:
        print("\n\nVerification interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\nError during verification: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()