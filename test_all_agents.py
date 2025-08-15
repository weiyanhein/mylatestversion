import requests
import base64
import json
import time

# --- Configuration ---
API_URL = "http://localhost:8000"
SESSION_ID = "test_session_all_agents"
# This is a good absolute path, keep it as you've set it
IMAGE_PATH = "C:\\Users\\WaiYanHein\\Desktop\\chatbot\\backend\\static\\product_images\\prod_002.jpg"

# --- Helper Function to send a chat message ---
def send_chat_message(user_message, chat_history=None):
    """Sends a chat message and returns the response JSON."""
    payload = {
        "user_message": user_message,
        "session_id": SESSION_ID,
        "chat_history": chat_history or [],
    }
    response = requests.post(f"{API_URL}/chat", json=payload)
    return response.json()

# --- Helper Function to send a capture image request ---
def send_capture_image_request():
    """Sends a capture image request and returns the response JSON."""
    try:
        with open(IMAGE_PATH, "rb") as image_file:
            encoded_string = base64.b64encode(image_file.read()).decode("utf-8")
    except FileNotFoundError:
        print(f"Error: The image file was not found at {IMAGE_PATH}")
        return None

    payload = {
        "session_id": SESSION_ID,
        "image_data": encoded_string
    }
    response = requests.post(f"{API_URL}/capture_image", json=payload)
    return response.json()


# --- Test Suite ---
print("--- Starting Chatbot Agent Test Suite ---")
test_passed = True

# # Test 1: General Conversation Agent
# print("\n[Test 1] Testing General Conversation Agent...")
# response = send_chat_message("Hello, how are you today?")
# if "response" in response and "ai" in response["chat_history"][-1]:
#     print("  -> PASSED: Received a general chat response.")
# else:
#     print("  -> FAILED: Did not receive a general chat response.")
#     test_passed = False
# time.sleep(1) # Wait to avoid rate limits

# # Test 2: Product Recommendation Agent
# print("\n[Test 2] Testing Product Recommendation Agent...")
# response = send_chat_message("Can you recommend a moisturizer for oily skin?")
# if "product_recommendation" in response and response["product_recommendation"]:
#     print(f"  -> PASSED: Received {len(response['product_recommendation'])} product recommendations.")
    
#     # NEW CODE: Print the details of each recommended product
#     for i, product in enumerate(response["product_recommendation"]):
#         print(f"    - Recommendation {i+1}:")
#         print(f"      - Name: {product['name']}")
#         print(f"      - Brand: {product['brand']}")
#         print(f"      - Product ID: {product['product_id']}")
#         print(f"      - Reasoning: {product['reasoning']}")
# else:
#     print("  -> FAILED: Did not receive product recommendations.")
#     # NEW CODE: Print the full response for debugging
#     print("  -> Full response received:")
#     print(response)
#     test_passed = False
# time.sleep(1)

# Test 3: Knowledge Base Query Agent
# Test 3: Knowledge Base Query Agent
print("\n[Test 3] Testing Knowledge Base Query Agent...")
response = send_chat_message("how to care for oily skin?")
if "response" in response and len(response["response"]) > 50 and response.get("product_recommendation") is None:
    print("  -> PASSED: Received a detailed response from the knowledge base.")
    print(f"  -> Response: {response['response']}")
else:
    print("  -> FAILED: Did not receive a detailed response from the knowledge base.")
    print("  -> Full response received:")
    print(response)
    test_passed = False
time.sleep(1)

# # Test 4: Product Comparison Agent
# # Note: You may need to adjust this prompt based on your actual product data
# print("\n[Test 4] Testing Product Comparison Agent...")
# response = send_chat_message("Compare the Neutrogena Hydro Boost Water Gel with the CeraVe Moisturizing Cream.")
# if "response" in response and ("compare" in response["response"] or "difference" in response["response"]):
#     print("  -> PASSED: Received a response for product comparison.")
# else:
#     print("  -> FAILED: Did not receive a response for product comparison.")
#     test_passed = False
# time.sleep(1)

# # Test 5: Skin Analysis Integration
# print("\n[Test 5] Testing Skin Analysis Integration...")
# print("  -> First, sending image to /capture_image endpoint...")
# image_response = send_capture_image_request()
# if image_response and image_response["status"] == "success":
#     print("  -> Image upload successful. Now sending a follow-up chat message...")
#     time.sleep(2) # Give the server time to process
    
#     # The first message after an image should get a skin analysis response
#     response = send_chat_message("help me determine my skin type?")
#     if "skin_analysis_result" in response and response["skin_analysis_result"]:
#         print(f"  -> PASSED: The skin analysis agent successfully processed the image result.")
#     else:
#         print("  -> FAILED: The skin analysis agent did not return a result.")
#         test_passed = False
# else:
#     print("  -> FAILED: The image capture endpoint failed. Cannot proceed with this test.")
#     test_passed = False


# --- Final Result ---
print("\n--- Test Suite Complete ---")
if test_passed:
    print("✅ All agents are working correctly!")
else:
    print("❌ Some tests failed. Please check the chatbot logs for more details.")