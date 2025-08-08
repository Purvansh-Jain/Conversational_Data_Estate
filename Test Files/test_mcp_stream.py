import requests
import json

url = "https://sales-api-mcp-server-test-vww9j7.5sc6y6-1.usa-e2.cloudhub.io/mcp"

headers = {
    "Accept": "text/event-stream",
    "Content-Type": "application/json",
    "mcp-protocol-version": "2024-11-05",
    "User-Agent": "YourApp/1.0"
}

payload = {
    "method": "tools/call",
    "params": {
        "name": "sales-api-select-objects",
        "arguments": {
            "identifier": "GET_ACCOUNTS",
            "fields": "Id, Name, Type, Website",
            "object": "Account"
        },
        "_meta": {
            "progressToken": 10
        }
    },
    "jsonrpc": "2.0",
    "id": 10
}

response = requests.post(url, headers=headers, json=payload, stream=True)

print("Response headers:", response.headers)
session_id = response.headers.get("mcp-session-id")
print("Session ID:", session_id)

buffer = ""
for line in response.iter_lines(decode_unicode=True):
    line = line.strip()
    if not line:
        continue

    if line.startswith("data:"):
        data = line[5:].strip()
        try:
            parsed = json.loads(data)
            print("Parsed JSON data:", json.dumps(parsed, indent=2))
        except json.JSONDecodeError:
            print("Non-JSON data:", data)
    elif line.startswith("event:"):
        print("Event type:", line[6:].strip())
    else:
        print("Raw line:", line)
