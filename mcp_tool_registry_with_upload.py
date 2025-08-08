from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse
from typing import Dict, Any, List
import json
import os

app = FastAPI(title="Dynamic MCP Tool Registry")

TOOLS_FILE = "tools.json"


def parse_parameters(params: List[Dict[str, Any]]) -> Dict[str, Any]:
    properties = {}
    required = []
    for p in params:
        pname = p.get("name")
        ptype = p.get("schema", {}).get("type", "string")
        pdesc = p.get("description", "")
        properties[pname] = {"type": ptype, "description": pdesc}
        if p.get("required"):
            required.append(pname)
    return {"properties": properties, "required": required}


def parse_request_body(body: Dict[str, Any]) -> Dict[str, Any]:
    properties = {}
    required = []
    try:
        schema = body["content"]["application/json"]["schema"]
        if "properties" in schema:
            for k, v in schema["properties"].items():
                properties[k] = {
                    "type": v.get("type", "string"),
                    "description": v.get("description", "")
                }
                if k in schema.get("required", []):
                    required.append(k)
    except Exception:
        pass
    return {"properties": properties, "required": required}


def generate_mcp_tools(spec: Dict[str, Any]) -> Dict[str, Any]:
    tools = []
    paths = spec.get("paths", {})

    for path, methods in paths.items():
        for method, details in methods.items():
            if method.lower() not in ["get", "post", "put", "patch", "delete"]:
                continue

            operation_id = details.get("operationId", f"{method}_{path}".replace("/", "_"))
            description = details.get("description", f"{method.upper()} {path}")

            input_schema = {"type": "object", "properties": {}, "required": []}
            params_info = parse_parameters(details.get("parameters", []))
            input_schema["properties"].update(params_info["properties"])
            input_schema["required"].extend(params_info["required"])

            if "requestBody" in details:
                body_info = parse_request_body(details["requestBody"])
                input_schema["properties"].update(body_info["properties"])
                input_schema["required"].extend(body_info["required"])

            tool = {
                "name": operation_id,
                "description": description,
                "method": method.upper(),
                "endpoint": path,
                "inputSchema": input_schema,
                "tags": ["salesforce"]
            }
            tools.append(tool)

    return {"tools": tools}


@app.post("/upload-spec")
async def upload_spec(file: UploadFile = File(...)):
    """Upload an OpenAPI spec and convert it to tools.json"""
    if not file.filename.endswith(".json"):
        raise HTTPException(status_code=400, detail="Only JSON files are supported.")

    spec_data = await file.read()
    try:
        spec = json.loads(spec_data)
        tools_json = generate_mcp_tools(spec)
        with open(TOOLS_FILE, "w", encoding="utf-8") as f:
            json.dump(tools_json, f, indent=2)
        return {"message": f"{len(tools_json['tools'])} tools generated and saved."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to parse OpenAPI spec: {e}")


@app.get("/tools")
def get_tools():
    """Serve the current MCP tools.json"""
    if os.path.exists(TOOLS_FILE):
        with open(TOOLS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return JSONResponse(content={"tools": []}, status_code=404)
