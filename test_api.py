import requests
import base64
import json

# Configuration
API_URL = "http://localhost:8000/capture_image"
IMAGE_PATH = "C:\\Users\\WaiYanHein\\Desktop\\chatbot\\backend\\static\\product_images\\prod_001.jpg"  # Replace with the path to your test image
SESSION_ID = "test_session_123"

# 1. Read the image file and encode it to a Base64 string
try:
    with open(IMAGE_PATH, "rb") as image_file:
        encoded_string = base64.b64encode(image_file.read()).decode("utf-8")
except FileNotFoundError:
    print(f"Error: The image file was not found at {IMAGE_PATH}")
    exit()

# 2. Prepare the JSON payload
payload = {
    "session_id": SESSION_ID,
    "image_data": encoded_string
}

# 3. Send the POST request
print(f"Sending request to {API_URL}...")
response = requests.post(API_URL, data=json.dumps(payload), headers={'Content-Type': 'application/json'})

# 4. Print the response
print("\n--- Response ---")
print(f"Status Code: {response.status_code}")
print(f"Response Body: {response.json()}")

# 5. Optional: Check for success
if response.status_code == 200:
    print("\nTest successful! The image was processed by the API.")
else:
    print("\nTest failed. Please check the server logs for errors.")