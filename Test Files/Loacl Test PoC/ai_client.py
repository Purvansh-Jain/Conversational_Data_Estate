# Creating a simple Python client that interacts with the local MCP server

import requests
import json

# Base URL of the local MCP server
BASE_URL = "http://127.0.0.1:8000"

# Step 1: Get the list of tools
def get_tools():
    response = requests.get(f"{BASE_URL}/list_tools")
    return response.json()

# Step 2: Mock an LLM pass to choose the right tool based on user query
def mock_llm_tool_selector(query, tools):
    # Naive keyword match (placeholder for LLM)
    for tool in tools:
        if "contact" in query and "contact" in tool["name"]:
            return tool
        if "sales" in query and "sales" in tool["name"]:
            return tool
        if "invoice" in query and "invoice" in tool["name"]:
            return tool
        if "account" in query and "account" in tool["name"]:
            return tool
    return None

# Step 3: Invoke the selected tool
def invoke_tool(tool_name, parameters):
    payload = {
        "tool": tool_name,
        "parameters": parameters
    }
    response = requests.post(f"{BASE_URL}/invoke_tool", json=payload)
    return response.json()

# Step 4: Pretty print response
def format_response(tool_name, response):
    print(f"\n🛠 Tool Invoked: {tool_name}")
    print("📊 Response:")
    print(json.dumps(response, indent=2))

# Simulate the full flow
def main():
    user_query = "Show me the sales data for 2023"
    tools = get_tools()
    selected_tool = mock_llm_tool_selector(user_query, tools)

    if not selected_tool:
        print("❌ No matching tool found for the query.")
        return

    # Mock parameter extraction
    params = {"year": "2023"} if selected_tool["name"] == "get_sales_data" else {}

    response = invoke_tool(selected_tool["name"], params)
    format_response(selected_tool["name"], response)

main()
