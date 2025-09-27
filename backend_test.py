#!/usr/bin/env python3
"""
Comprehensive Backend Testing for Photo-to-3D House Application
Tests all backend APIs, AI processing pipeline, and database operations.
"""

import requests
import json
import time
import os
import sys
from pathlib import Path
import tempfile
from PIL import Image
import numpy as np
import io
import asyncio
import motor.motor_asyncio
from dotenv import load_dotenv

# Load environment variables
load_dotenv('/app/backend/.env')

# Configuration
BACKEND_URL = os.getenv('REACT_APP_BACKEND_URL', 'https://pic-to-3d-house.preview.emergentagent.com')
API_BASE_URL = f"{BACKEND_URL}/api"
MONGO_URL = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
DB_NAME = os.environ.get('DB_NAME', 'test_database')

print(f"Testing backend at: {API_BASE_URL}")
print(f"MongoDB URL: {MONGO_URL}")

class BackendTester:
    def __init__(self):
        self.session = requests.Session()
        self.test_results = []
        self.job_ids = []
        
    def log_result(self, test_name, success, message, details=None):
        """Log test result"""
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}: {message}")
        
        self.test_results.append({
            'test': test_name,
            'success': success,
            'message': message,
            'details': details or {}
        })
        
        if not success:
            print(f"   Details: {details}")
    
    def create_test_image(self, width=800, height=600):
        """Create a realistic test house image"""
        # Create a simple house-like image
        img = Image.new('RGB', (width, height), color='lightblue')
        pixels = img.load()
        
        # Draw a simple house structure
        # Ground
        for y in range(height//2, height):
            for x in range(width):
                pixels[x, y] = (34, 139, 34)  # Forest green
        
        # House base
        house_left = width//4
        house_right = 3*width//4
        house_top = height//3
        house_bottom = 2*height//3
        
        for y in range(house_top, house_bottom):
            for x in range(house_left, house_right):
                pixels[x, y] = (139, 69, 19)  # Saddle brown
        
        # Roof
        roof_peak = height//4
        for y in range(roof_peak, house_top):
            roof_width = int((house_right - house_left) * (house_top - y) / (house_top - roof_peak))
            roof_left = width//2 - roof_width//2
            roof_right = width//2 + roof_width//2
            
            for x in range(roof_left, roof_right):
                if x < width and y < height:
                    pixels[x, y] = (178, 34, 34)  # Fire brick red
        
        # Door
        door_width = 40
        door_height = 80
        door_left = width//2 - door_width//2
        door_right = width//2 + door_width//2
        door_top = house_bottom - door_height
        
        for y in range(door_top, house_bottom):
            for x in range(door_left, door_right):
                pixels[x, y] = (101, 67, 33)  # Dark brown
        
        # Windows
        window_size = 30
        # Left window
        win_left = house_left + 50
        win_top = house_top + 50
        for y in range(win_top, win_top + window_size):
            for x in range(win_left, win_left + window_size):
                pixels[x, y] = (173, 216, 230)  # Light blue
        
        # Right window
        win_left = house_right - 80
        for y in range(win_top, win_top + window_size):
            for x in range(win_left, win_left + window_size):
                pixels[x, y] = (173, 216, 230)  # Light blue
        
        return img
    
    def test_basic_connectivity(self):
        """Test basic API connectivity"""
        try:
            response = self.session.get(f"{API_BASE_URL}/")
            if response.status_code == 200:
                data = response.json()
                self.log_result("Basic Connectivity", True, f"API responding: {data.get('message', 'OK')}")
                return True
            else:
                self.log_result("Basic Connectivity", False, f"HTTP {response.status_code}", 
                              {"response": response.text})
                return False
        except Exception as e:
            self.log_result("Basic Connectivity", False, f"Connection failed: {str(e)}")
            return False
    
    def test_supported_formats(self):
        """Test supported formats endpoint"""
        try:
            response = self.session.get(f"{API_BASE_URL}/supported-formats")
            if response.status_code == 200:
                data = response.json()
                formats = data.get('formats', [])
                expected_formats = ['obj', 'ply', 'stl', 'pointcloud_ply']
                
                if all(fmt in formats for fmt in expected_formats):
                    self.log_result("Supported Formats", True, f"All expected formats available: {formats}")
                    return True
                else:
                    self.log_result("Supported Formats", False, f"Missing formats. Got: {formats}, Expected: {expected_formats}")
                    return False
            else:
                self.log_result("Supported Formats", False, f"HTTP {response.status_code}")
                return False
        except Exception as e:
            self.log_result("Supported Formats", False, f"Request failed: {str(e)}")
            return False
    
    def test_photo_upload_valid(self):
        """Test photo upload with valid image"""
        try:
            # Create test image
            test_image = self.create_test_image()
            
            # Save to bytes
            img_bytes = io.BytesIO()
            test_image.save(img_bytes, format='JPEG')
            img_bytes.seek(0)
            
            # Upload
            files = {'file': ('test_house.jpg', img_bytes, 'image/jpeg')}
            data = {'model_name': 'test_house_model'}
            
            response = self.session.post(f"{API_BASE_URL}/upload-photo", files=files, data=data)
            
            if response.status_code == 200:
                result = response.json()
                job_id = result.get('id')
                
                if job_id:
                    self.job_ids.append(job_id)
                    self.log_result("Photo Upload (Valid)", True, 
                                  f"Upload successful, Job ID: {job_id[:8]}...", 
                                  {"job_id": job_id, "status": result.get('status')})
                    return job_id
                else:
                    self.log_result("Photo Upload (Valid)", False, "No job ID returned", {"response": result})
                    return None
            else:
                self.log_result("Photo Upload (Valid)", False, f"HTTP {response.status_code}", 
                              {"response": response.text})
                return None
                
        except Exception as e:
            self.log_result("Photo Upload (Valid)", False, f"Upload failed: {str(e)}")
            return None
    
    def test_photo_upload_invalid_file(self):
        """Test photo upload with invalid file"""
        try:
            # Create a text file instead of image
            text_content = b"This is not an image file"
            files = {'file': ('test.txt', io.BytesIO(text_content), 'text/plain')}
            
            response = self.session.post(f"{API_BASE_URL}/upload-photo", files=files)
            
            if response.status_code == 400:
                self.log_result("Photo Upload (Invalid File)", True, "Correctly rejected non-image file")
                return True
            else:
                self.log_result("Photo Upload (Invalid File)", False, 
                              f"Should reject non-image, got HTTP {response.status_code}")
                return False
                
        except Exception as e:
            self.log_result("Photo Upload (Invalid File)", False, f"Test failed: {str(e)}")
            return False
    
    def test_generation_status_valid(self, job_id):
        """Test generation status for valid job ID"""
        if not job_id:
            self.log_result("Generation Status (Valid)", False, "No job ID provided")
            return None
            
        try:
            response = self.session.get(f"{API_BASE_URL}/generation-status/{job_id}")
            
            if response.status_code == 200:
                status_data = response.json()
                status = status_data.get('status', 'unknown')
                progress = status_data.get('progress', 0)
                
                self.log_result("Generation Status (Valid)", True, 
                              f"Status: {status}, Progress: {progress}%", 
                              {"status_data": status_data})
                return status_data
            else:
                self.log_result("Generation Status (Valid)", False, f"HTTP {response.status_code}")
                return None
                
        except Exception as e:
            self.log_result("Generation Status (Valid)", False, f"Request failed: {str(e)}")
            return None
    
    def test_generation_status_invalid(self):
        """Test generation status for invalid job ID"""
        try:
            fake_job_id = "invalid-job-id-12345"
            response = self.session.get(f"{API_BASE_URL}/generation-status/{fake_job_id}")
            
            if response.status_code == 404:
                self.log_result("Generation Status (Invalid)", True, "Correctly returned 404 for invalid job ID")
                return True
            else:
                self.log_result("Generation Status (Invalid)", False, 
                              f"Should return 404, got HTTP {response.status_code}")
                return False
                
        except Exception as e:
            self.log_result("Generation Status (Invalid)", False, f"Request failed: {str(e)}")
            return False
    
    def wait_for_completion(self, job_id, max_wait_time=300):
        """Wait for job completion with timeout"""
        if not job_id:
            return None
            
        start_time = time.time()
        last_status = None
        
        print(f"Waiting for job {job_id[:8]}... to complete (max {max_wait_time}s)")
        
        while time.time() - start_time < max_wait_time:
            try:
                response = self.session.get(f"{API_BASE_URL}/generation-status/{job_id}")
                if response.status_code == 200:
                    status_data = response.json()
                    status = status_data.get('status')
                    progress = status_data.get('progress', 0)
                    
                    if status != last_status:
                        print(f"  Status: {status}, Progress: {progress}%")
                        last_status = status
                    
                    if status == 'completed':
                        self.log_result("Job Completion", True, 
                                      f"Job completed in {time.time() - start_time:.1f}s", 
                                      {"final_status": status_data})
                        return status_data
                    elif status == 'failed':
                        error_msg = status_data.get('error_message', 'Unknown error')
                        self.log_result("Job Completion", False, f"Job failed: {error_msg}", 
                                      {"final_status": status_data})
                        return status_data
                    
                time.sleep(5)  # Wait 5 seconds between checks
                
            except Exception as e:
                print(f"  Error checking status: {e}")
                time.sleep(5)
        
        self.log_result("Job Completion", False, f"Job timed out after {max_wait_time}s")
        return None
    
    def test_file_download(self, job_id, status_data):
        """Test file download for completed job"""
        if not job_id or not status_data:
            self.log_result("File Download", False, "No job data provided")
            return False
            
        if status_data.get('status') != 'completed':
            self.log_result("File Download", False, "Job not completed")
            return False
            
        output_files = status_data.get('output_files', [])
        if not output_files:
            self.log_result("File Download", False, "No output files found")
            return False
        
        download_success = 0
        total_files = len(output_files)
        
        for file_info in output_files:
            file_path = file_info.get('path', '')
            filename = os.path.basename(file_path)
            file_format = file_info.get('format', 'unknown')
            
            try:
                response = self.session.get(f"{API_BASE_URL}/download/{job_id}/{filename}")
                
                if response.status_code == 200:
                    content_length = len(response.content)
                    if content_length > 0:
                        download_success += 1
                        print(f"  ✅ Downloaded {filename} ({file_format}): {content_length} bytes")
                    else:
                        print(f"  ❌ Downloaded {filename} but file is empty")
                else:
                    print(f"  ❌ Failed to download {filename}: HTTP {response.status_code}")
                    
            except Exception as e:
                print(f"  ❌ Error downloading {filename}: {e}")
        
        if download_success == total_files:
            self.log_result("File Download", True, 
                          f"Successfully downloaded all {total_files} files", 
                          {"files_downloaded": download_success})
            return True
        else:
            self.log_result("File Download", False, 
                          f"Downloaded {download_success}/{total_files} files")
            return False
    
    def test_file_download_invalid(self):
        """Test file download with invalid job/file"""
        try:
            fake_job_id = "invalid-job-id"
            fake_filename = "nonexistent.obj"
            
            response = self.session.get(f"{API_BASE_URL}/download/{fake_job_id}/{fake_filename}")
            
            if response.status_code == 404:
                self.log_result("File Download (Invalid)", True, "Correctly returned 404 for invalid download")
                return True
            else:
                self.log_result("File Download (Invalid)", False, 
                              f"Should return 404, got HTTP {response.status_code}")
                return False
                
        except Exception as e:
            self.log_result("File Download (Invalid)", False, f"Request failed: {str(e)}")
            return False
    
    def test_generations_list(self):
        """Test listing all generations"""
        try:
            response = self.session.get(f"{API_BASE_URL}/generations")
            
            if response.status_code == 200:
                generations = response.json()
                if isinstance(generations, list):
                    self.log_result("Generations List", True, 
                                  f"Retrieved {len(generations)} generation records")
                    return True
                else:
                    self.log_result("Generations List", False, "Response is not a list")
                    return False
            else:
                self.log_result("Generations List", False, f"HTTP {response.status_code}")
                return False
                
        except Exception as e:
            self.log_result("Generations List", False, f"Request failed: {str(e)}")
            return False
    
    async def test_database_connection(self):
        """Test direct database connection and operations"""
        try:
            client = motor.motor_asyncio.AsyncIOMotorClient(MONGO_URL)
            db = client[DB_NAME]
            
            # Test connection
            await client.admin.command('ping')
            
            # Test collection access
            collections = await db.list_collection_names()
            
            # Check if model_generations collection exists and has data
            if 'model_generations' in collections:
                count = await db.model_generations.count_documents({})
                self.log_result("Database Connection", True, 
                              f"Connected to MongoDB, {count} generation records found")
                
                # Test a simple query
                if count > 0:
                    latest = await db.model_generations.find_one(sort=[("created_at", -1)])
                    if latest:
                        print(f"  Latest generation: {latest.get('model_name', 'Unknown')} - {latest.get('status', 'Unknown')}")
                
                client.close()
                return True
            else:
                self.log_result("Database Connection", True, 
                              "Connected to MongoDB, but no model_generations collection yet")
                client.close()
                return True
                
        except Exception as e:
            self.log_result("Database Connection", False, f"Database connection failed: {str(e)}")
            return False
    
    def test_ai_model_availability(self):
        """Test if AI models are available by checking system info"""
        try:
            # This is indirect - we'll check if the photo_to_3d module can be imported
            sys.path.append('/app/backend')
            from photo_to_3d import PhotoTo3DConverter
            
            converter = PhotoTo3DConverter()
            
            # Check if depth estimator loaded
            if hasattr(converter, 'depth_estimator'):
                if converter.depth_estimator is not None:
                    self.log_result("AI Model Availability", True, "Depth estimation model loaded successfully")
                else:
                    self.log_result("AI Model Availability", True, "Using fallback depth estimation (no AI model)")
                return True
            else:
                self.log_result("AI Model Availability", False, "PhotoTo3DConverter not properly initialized")
                return False
                
        except Exception as e:
            self.log_result("AI Model Availability", False, f"AI model check failed: {str(e)}")
            return False
    
    def run_comprehensive_test(self):
        """Run all backend tests in sequence"""
        print("=" * 80)
        print("PHOTO-TO-3D HOUSE APPLICATION - COMPREHENSIVE BACKEND TESTING")
        print("=" * 80)
        
        # Test 1: Basic connectivity
        if not self.test_basic_connectivity():
            print("❌ Basic connectivity failed - stopping tests")
            return False
        
        # Test 2: Supported formats
        self.test_supported_formats()
        
        # Test 3: AI model availability
        self.test_ai_model_availability()
        
        # Test 4: Database connection
        asyncio.run(self.test_database_connection())
        
        # Test 5: Invalid file upload
        self.test_photo_upload_invalid_file()
        
        # Test 6: Invalid status check
        self.test_generation_status_invalid()
        
        # Test 7: Invalid download
        self.test_file_download_invalid()
        
        # Test 8: Valid photo upload and full workflow
        print("\n" + "=" * 50)
        print("TESTING FULL END-TO-END WORKFLOW")
        print("=" * 50)
        
        job_id = self.test_photo_upload_valid()
        if job_id:
            # Test status checking
            initial_status = self.test_generation_status_valid(job_id)
            
            # Wait for completion
            final_status = self.wait_for_completion(job_id, max_wait_time=300)
            
            if final_status and final_status.get('status') == 'completed':
                # Test file downloads
                self.test_file_download(job_id, final_status)
            else:
                print("⚠️  Job did not complete successfully - skipping download tests")
        
        # Test 9: Generations list
        self.test_generations_list()
        
        # Summary
        self.print_summary()
        
        return True
    
    def print_summary(self):
        """Print test summary"""
        print("\n" + "=" * 80)
        print("TEST SUMMARY")
        print("=" * 80)
        
        total_tests = len(self.test_results)
        passed_tests = sum(1 for result in self.test_results if result['success'])
        failed_tests = total_tests - passed_tests
        
        print(f"Total Tests: {total_tests}")
        print(f"Passed: {passed_tests} ✅")
        print(f"Failed: {failed_tests} ❌")
        print(f"Success Rate: {(passed_tests/total_tests)*100:.1f}%")
        
        if failed_tests > 0:
            print("\nFAILED TESTS:")
            for result in self.test_results:
                if not result['success']:
                    print(f"  ❌ {result['test']}: {result['message']}")
        
        print("\nCRITICAL ISSUES:")
        critical_failures = []
        
        for result in self.test_results:
            if not result['success']:
                test_name = result['test']
                if any(critical in test_name for critical in ['Connectivity', 'Upload (Valid)', 'Job Completion', 'Database']):
                    critical_failures.append(result)
        
        if critical_failures:
            for failure in critical_failures:
                print(f"  🚨 {failure['test']}: {failure['message']}")
        else:
            print("  None - Core functionality appears to be working")
        
        return passed_tests, failed_tests

if __name__ == "__main__":
    tester = BackendTester()
    tester.run_comprehensive_test()