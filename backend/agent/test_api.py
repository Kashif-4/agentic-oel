import requests
import json

url = "http://127.0.0.1:8000/chat"
payload = {
    "message": "Hello, can you fetch a physics question?",
    "thread_id": "test-thread-001"
}
headers = {
    "Content-Type": "application/json"
}

try:
    print("Testing /chat endpoint...")
    response = requests.post(url, json=payload, headers=headers)
    
    with open(r"d:\PastPapers\agentic-past-paper\api_test_results.txt", "w", encoding="utf-8") as f:
        f.write("Status Code: " + str(response.status_code) + "\n")
        f.write("Response:\n")
        f.write(json.dumps(response.json(), indent=2))
        
    print("Test completed successfully. Results saved to api_test_results.txt")
except Exception as e:
    print("Error:", e)
