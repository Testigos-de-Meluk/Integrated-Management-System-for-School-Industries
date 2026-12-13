"""Completes the OpenAPI schema with what every endpoint shares (drf-spectacular hook).

The views declare their successful responses. The errors come from one place
(``exceptions.py``), so they are documented here, once, for every operation.
"""

from typing import Any

_METHODS = {"get", "post", "put", "patch", "delete"}

_API_ERROR = {
    "type": "object",
    "description": "Body of every error response. Messages are in Spanish.",
    "properties": {
        "detail": {"type": "string", "description": "General message for the user"},
        "errors": {
            "type": "object",
            "additionalProperties": {},
            "description": "Messages by field; empty when the error is not about a field",
        },
        "code": {"type": "string", "description": "Machine-readable code, when there is one"},
    },
    "required": ["detail", "errors"],
}
_ERROR_CONTENT = {"application/json": {"schema": {"$ref": "#/components/schemas/ApiError"}}}

_DESCRIPTIONS = {
    "400": "Invalid data",
    "401": "Not signed in, or the session ended",
    "403": "The role does not have the permission",
    "404": "Not found",
    "409": "Conflict with the current state",
    "415": "Unsupported content type",
    "429": "Too many requests from this connection",
}


def _shared_errors(method: str, path: str, operation: dict[str, Any], secured: bool) -> set[str]:
    errors = set()
    has_body = "requestBody" in operation
    if has_body or operation.get("parameters"):
        errors.add("400")
    if has_body:
        errors.add("415")
    if secured:
        errors |= {"401", "403"}
    else:
        errors.add("429")
    if "{" in path:
        errors.add("404")
    if method != "get":
        errors.add("409")
    return errors


def document_shared_behaviour(result, generator, request, public):
    """Adds the standard errors and marks the protected operations as really protected."""
    result["components"].setdefault("schemas", {})["ApiError"] = _API_ERROR
    for path, operations in result["paths"].items():
        for method, operation in operations.items():
            if method not in _METHODS:
                continue
            # DRF's AllowAny (the use cases authorize) makes spectacular add "or no token at all".
            secured = any("BearerAuth" in option for option in operation.get("security", []))
            if secured:
                operation["security"] = [{"BearerAuth": []}]
            else:
                operation.pop("security", None)  # "[{}]" also means public
            responses = operation["responses"]
            for code in _shared_errors(method, path, operation, secured):
                responses.setdefault(code, {"description": _DESCRIPTIONS[code]})
            for code, response in responses.items():
                if code.startswith("4"):
                    response.setdefault("content", _ERROR_CONTENT)
    return result
