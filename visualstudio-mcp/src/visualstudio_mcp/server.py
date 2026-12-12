from __future__ import annotations

import argparse

from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

from .config import HOST, MCP_PATH, PORT
from .tools import register_tools
from .vs_engine import VisualStudioEngine

mcp = FastMCP("Visual Studio Local MCP")
_engine = VisualStudioEngine()
register_tools(mcp, _engine)


@mcp.custom_route("/health", methods=["GET"])
async def health(_request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "service": "visualstudio-local-mcp", "port": PORT})


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor MCP local para Visual Studio y .NET en Windows")
    parser.add_argument("--transport", choices=["http", "stdio"], default="http")
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()

    if args.transport == "stdio":
        mcp.run(transport="stdio")
    else:
        mcp.run(transport="http", host=args.host, port=args.port, path=MCP_PATH)


if __name__ == "__main__":
    main()
