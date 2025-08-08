import gradio as gr
import json
import os
import requests
from openai import AzureOpenAI
from dotenv import load_dotenv
from datetime import datetime

# === Load environment variables from .env ===
load_dotenv()
AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY")
AZURE_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
AZURE_API_VERSION = os.getenv("AZURE_OPENAI_VERSION")
DEPLOYMENT_NAME = os.getenv("AZURE_OPENAI_DEPLOYMENT")
MCP_SERVER_URL = "http://127.0.0.1:8000"

# === Azure OpenAI Client ===
client = AzureOpenAI(
    api_key=AZURE_OPENAI_API_KEY,
    api_version=AZURE_API_VERSION,
    azure_endpoint=AZURE_ENDPOINT
)

# === MCP Tool Logic ===
def get_tools():
    response = requests.get(f"{MCP_SERVER_URL}/list_tools")
    return response.json()

def invoke_tool(tool_name, parameters):
    payload = {"tool": tool_name, "parameters": parameters}
    response = requests.post(f"{MCP_SERVER_URL}/invoke_tool", json=payload)
    return response.json()

def format_response(tool_name, response):
    return {
        "Tool Invoked": tool_name,
        "Response": response
    }

# === Log Utility ===
def log_event(user_query, selected_tool, parameters):
    log_entry = {
        "timestamp": datetime.utcnow().isoformat(),
        "user_query": user_query,
        "selected_tool": selected_tool,
        "parameters": parameters
    }
    with open("mcp_log.jsonl", "a") as log_file:
        log_file.write(json.dumps(log_entry) + "\n")

# === LLM Tool Selector ===
def llm_tool_selector(user_query, tools):
    tools_text = "\n".join([f"{i+1}. {tool['name']} - {tool['description']}" for i, tool in enumerate(tools)])
    prompt = f"""You are a smart assistant with MCP tools.
User asked: "{user_query}"
Available tools:
{tools_text}
Respond in JSON like:
{{
  "tool": "tool_name",
  "parameters": {{
    "param1": "value1"
  }}
}}"""

    try:
        response = client.chat.completions.create(
            model=DEPLOYMENT_NAME,
            messages=[
                {"role": "system", "content": "You help choose tools for the MCP platform."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.2,
            max_tokens=300
        )
        result = response.choices[0].message.content
        return json.loads(result)

    except Exception as e:
        return {"error": str(e), "raw": "No response from LLM due to error."}

# === Gradio UI Logic ===
def process_query(user_query):
    tools = get_tools()
    llm_result = llm_tool_selector(user_query, tools)

    if "tool" not in llm_result or "parameters" not in llm_result:
        return {
            "error": "❌ LLM did not return a valid tool or parameters",
            "llm_output": llm_result
        }

    tool_name = llm_result["tool"]
    params = llm_result["parameters"]

    try:
        response = invoke_tool(tool_name, params)
        log_event(user_query, tool_name, params)  # 🪵 Log it
        return format_response(tool_name, response)
    except Exception as e:
        return {"error": str(e)}

# === Launch Gradio Interface ===
gr.Interface(
    fn=process_query,
    inputs=gr.Textbox(lines=2, label="Enter your query (e.g. Show sales for 2023)"),
    outputs=gr.JSON(label="Tool Response"),
    title="🧠 MCP Tool Selector using Azure GPT",
    description="Ask a business query. LLM will pick the tool and run it via MCP.",
    examples=[
        ["Show me sales in 2023 for electronics"],
        ["Get invoices due for CUST789 between September and October 2023"],
        ["Give me the account summary for ACC9012"],
        ["List contacts for account ACC2345"]
    ]
).launch(share=True)



"""
"examples": [
    "Show me sales in 2023 for electronics",
    "What invoices are due for CUST789 this month?"
]"""
