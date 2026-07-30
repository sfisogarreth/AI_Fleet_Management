import os
import time
import base64
import requests

# Adjust this URL to match your actual ML route in ml_models.py
API_URL = "http://127.0.0.1:5000/api/ml/predict" 

# Pick an image from your training school
IMAGE_PATH = os.path.abspath(os.path.join(
    os.path.dirname(__file__), 
    '..', 
    'ml_training', 
    'datasets', 
    'obstacle_images', 
    'sample_001.jpg' # Replace with a real file name from your folder
))

def test_ml_endpoint():
    if not os.path.exists(IMAGE_PATH):
        print(f"Error: Could not find image at {IMAGE_PATH}")
        return

    # Read and encode the image exactly as the C++ hardware will
    with open(IMAGE_PATH, "rb") as image_file:
        encoded_string = base64.b64encode(image_file.read()).decode('utf-8')

    payload = {
        "image_data": encoded_string,
        "sensor_type": "camera"
    }

    print("Sending image to AI Engine...")
    start_time = time.time()
    
    try:
        response = requests.post(API_URL, json=payload)
        end_time = time.time()
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.json()}")
        print(f"Processing Time: {round((end_time - start_time) * 1000, 2)} ms")
        
    except requests.exceptions.ConnectionError:
        print("Failed to connect. Is your Flask API running on port 5000?")

if __name__ == "__main__":
    test_ml_endpoint()