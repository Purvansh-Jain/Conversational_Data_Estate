import os
import json
import asyncio
import aiohttp
import async_timeout
import gradio as gr
from datetime import datetime
from openai import AzureOpenAI
from dotenv import load_dotenv
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamablehttp_client

# ------------------------------------------------------------------
# Load environment variables
# ------------------------------------------------------------------
load_dotenv()
AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY")
AZURE_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
AZURE_API_VERSION = os.getenv("AZURE_OPENAI_VERSION")
DEPLOYMENT_NAME = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME")  
# DEPLOYMENT_NAME = os.getenv("AZURE_OPENAI_DEPLOYMENT")

# Endpoint to GET tools and for invoking tools
TOOL_METADATA_URL = "https://sales-api-mcp-server-test-vww9j7.5sc6y6-1.usa-e2.cloudhub.io/tools"
MCP_SERVER_URL = "https://sales-api-mcp-server-test-vww9j7.5sc6y6-1.usa-e2.cloudhub.io/mcp"
DEBUG_MODE = True

client = AzureOpenAI(
    api_key=AZURE_OPENAI_API_KEY,
    api_version=AZURE_API_VERSION,
    azure_endpoint=AZURE_ENDPOINT,
)

# ------------------------------------------------------------------
# Fetch Tool Metadata from /tools endpoint
# ------------------------------------------------------------------
async def fetch_tool_metadata(retries=3, timeout=10):
    for attempt in range(retries):
        try:
            print(f"[Tool Fetch Attempt {attempt+1}] Sending GET to {TOOL_METADATA_URL}")
            async with aiohttp.ClientSession() as session:
                async with async_timeout.timeout(timeout):
                    async with session.get(TOOL_METADATA_URL) as resp:
                        print(f"[Tool Fetch Attempt {attempt+1}] HTTP Status: {resp.status}")
                        if resp.status != 200:
                            raise Exception(f"HTTP {resp.status}")
                        data = await resp.json()
                        print(f"[Tool Fetch Attempt {attempt+1}] Response: {json.dumps(data, indent=2)}")
                        if "tools" not in data or not isinstance(data["tools"], list):
                            raise Exception("Invalid tool list structure.")
                        return {"tools": data["tools"]}
        except Exception as e:
            print(f"[Tool Fetch Attempt {attempt+1}] Failed: {e}")
            if attempt == retries - 1:
                raise

TOOL_CACHE = None

def get_tool_guide_string(tools_metadata):
    guide = "You can call the Salesforce MCP middleware using these identifiers:\n\n"
    for tool in tools_metadata.get("tools", []):
        guide += f"{tool['name']}:\n"
        schema = tool.get("inputSchema", {}).get("properties", {})
        if isinstance(schema, dict):
            for field_name, props in schema.items():
                if "description" in props:
                    guide += f"  {field_name}: {props['description']}\n"
        guide += "\n"
    return guide

def build_selector_prompt(user_query: str, dynamic_tool_guide: str) -> str:
    return f"""You are an assistant that maps natural language business questions to Salesforce MCP API calls.

User asked: \"{user_query}\"

Here are the available identifiers and guidance:
{dynamic_tool_guide}

Respond ONLY in valid JSON with this schema:
{{
  "parameters": {{
    "identifier": "<one of the tool names above>",
    "fields": "<comma-separated field names>",
    "object": "<Salesforce object name>",
    "filter": "<SOQL-style filter or omit if not needed>"
  }}
}}

If no filter is required, omit it. Do NOT include explanations.
"""

async def invoke_tool_async(params):
    async with streamablehttp_client(MCP_SERVER_URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(
                name=params.get("identifier", ""),
                arguments=params
            )
            return result.model_dump()

def invoke_tool(params):
    print("Invoking tool with parameters:", json.dumps(params, indent=2))
    return asyncio.run(invoke_tool_async(params))

def log_event(user_query: str, identifier: str, parameters: dict, raw_response=None):
    log_entry = {
        "timestamp": datetime.utcnow().isoformat(),
        "user_query": user_query,
        "identifier": identifier,
        "parameters": parameters,
        "raw_response": raw_response,
    }
    with open("mcp_log.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(log_entry) + "\n")
    print("LOGGED EVENT:", json.dumps(log_entry, indent=2))

def stream_llm_tool_selector(user_query: str, tool_guide: str):
    prompt = build_selector_prompt(user_query, tool_guide)
    print("Prompt to GPT:\n", prompt)

    try:
        resp = client.chat.completions.create(
            model=DEPLOYMENT_NAME,
            messages=[
                {"role": "system", "content": "You produce JSON payloads for Salesforce MCP APIs."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
            max_tokens=400,
            stream=False,
        )
        content = resp.choices[0].message.content or ""
        print("GPT Response:", content)
        if not content.strip():
            yield "\n\n❌ GPT returned empty content."
            return
        yield f"__FINAL_JSON__{content}"
    except Exception as e:
        yield f"\n\n❌ GPT call failed: {e}"

def process_query_streaming(user_query: str):
    global TOOL_CACHE

    if TOOL_CACHE is None:
        TOOL_CACHE = asyncio.run(fetch_tool_metadata())

    tool_guide = get_tool_guide_string(TOOL_CACHE)

    content = ""
    for partial in stream_llm_tool_selector(user_query, tool_guide):
        if partial.startswith("__FINAL_JSON__"):
            content = partial.replace("__FINAL_JSON__", "").strip()
        else:
            yield partial

    if not content:
        yield "\n\n❌ No content returned from GPT."
        return

    try:
        llm_result = json.loads(content)
    except Exception as e:
        yield f"\n\n❌ Could not parse GPT JSON: {e}\nRaw:\n{content}"
        return

    params = llm_result.get("parameters")
    if not isinstance(params, dict):
        yield f"\n\n❌ GPT JSON missing 'parameters' object.\nRaw:\n{content}"
        return

    mcp_response = invoke_tool(params)
    log_event(user_query, params.get("identifier", "unknown"), params, raw_response=mcp_response)

    summary_prompt = f"""You are an assistant that summarizes Salesforce MCP responses.

User query: {user_query}
Request parameters: {json.dumps(params)}
Tool response: {json.dumps(mcp_response)}

Write a short, clear answer for the user. If response includes rows, summarize key counts or items."""

    try:
        summary_resp = client.chat.completions.create(
            model=DEPLOYMENT_NAME,
            messages=[
                {"role": "system", "content": "You generate clear business summaries from Salesforce data."},
                {"role": "user", "content": summary_prompt},
            ],
            temperature=0.3,
            max_tokens=300,
        )
        summary = summary_resp.choices[0].message.content.strip()
        yield f"\n\n✅ {summary}"
    except Exception as e:
        yield "\n\n⚠️ Could not summarize response. Showing raw result:\n" + json.dumps(mcp_response, indent=2)

# ------------------------------------------------------------------
# Gradio UI
# ------------------------------------------------------------------
demo = gr.Interface(
    fn=process_query_streaming,
    inputs=gr.Textbox(
        lines=2,
        label="Your question about Salesforce data",
        placeholder="e.g. How much business is in my pipeline?",
    ),
    outputs=gr.Textbox(label="Answer"),
    title="Salesforce MCP Assistant (Tool Endpoint)",
    description="Ask business questions. Tools are loaded dynamically from /tools endpoint.",
    examples=[
        ["How much business is in my pipeline?"],
        ["Show me closed won opportunities."],
        ["List contacts with email."],
        ["List my active accounts."],
    ],
    live=True,
)

if __name__ == "__main__":
    demo.launch(share=True)