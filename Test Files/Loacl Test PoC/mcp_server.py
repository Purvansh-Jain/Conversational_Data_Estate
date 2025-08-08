from fastapi import FastAPI, Request
from pydantic import BaseModel
from typing import List, Dict, Any
import uvicorn

app = FastAPI()
TOOLS = [
    {
        "name": "get_contacts",
        "description": "Returns a list of contacts including name, email, and phone number for a given account name or account ID.",
        "parameters": ["account_name", "account_id"]
    },
    {
        "name": "get_sales_data",
        "description": "Fetches monthly sales figures (amount, region) for a given year and product category.",
        "parameters": ["year", "product_category"]
    },
    {
        "name": "get_invoices_due",
        "description": "Retrieves due invoices for a specific customer ID within a given date range.",
        "parameters": ["customer_id", "start_date", "end_date"]
    },
    {
        "name": "get_account_summary",
        "description": "Returns financial summary including current balance, credit limit, and last transaction date for a given account ID.",
        "parameters": ["account_id"]
    }
]


# Sample responses for each tool
STATIC_RESPONSES = {
    "get_contacts": {
        "account_id": "ACC2345",
        "contacts": [
            {"name": "John Doe", "email": "john.doe@acme.com", "phone": "+1-202-555-0171"},
            {"name": "Jane Smith", "email": "jane.smith@acme.com", "phone": "+1-202-555-0118"},
            {"name": "Raj Patel", "email": "raj.patel@acme.com", "phone": "+91-98765-43210"}
        ]
    },
    "get_sales_data": {
        "year": "2023",
        "product_category": "Electronics",
        "sales": [
            {"month": "Jan", "amount": 20000, "region": "North America"},
            {"month": "Feb", "amount": 18000, "region": "Europe"},
            {"month": "Mar", "amount": 22000, "region": "Asia"},
            {"month": "Apr", "amount": 19500, "region": "North America"}
        ]
    },
    "get_invoices_due": {
        "customer_id": "CUST789",
        "start_date": "2023-09-01",
        "end_date": "2023-10-31",
        "invoices": [
            {"invoice_id": "INV1001", "amount": 7000, "due_date": "2023-10-05", "status": "Overdue"},
            {"invoice_id": "INV1002", "amount": 4500, "due_date": "2023-10-15", "status": "Pending"},
            {"invoice_id": "INV1003", "amount": 3000, "due_date": "2023-10-20", "status": "Pending"}
        ]
    },
    "get_account_summary": {
        "account_id": "ACC9012",
        "summary": {
            "balance": 54500.75,
            "credit_limit": 100000,
            "last_transaction_date": "2023-10-18",
            "status": "Active"
        }
    }
}

class ToolInvokeRequest(BaseModel):
    tool: str
    parameters: Dict[str, Any]

@app.get("/list_tools")
async def list_tools():
    return TOOLS

@app.post("/invoke_tool")
async def invoke_tool(request: ToolInvokeRequest):
    tool_name = request.tool
    return STATIC_RESPONSES.get(tool_name, {"error": "Tool not found"})

# This will not be run here, but the following command can be used to run locally:
# uvicorn filename:app --reload
app.openapi_schema  # Just to show schema structure in notebook



""" python -m venv env
    env/Scripts/activate
    pip install fastapi uvicorn openai gradio mcp
    uvicorn mcp_server:app --reload

"""