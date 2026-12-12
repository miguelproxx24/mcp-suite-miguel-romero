from __future__ import annotations

import argparse

from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

from .capcut_app import CapCutAppController
from .config import HOST, MCP_PATH, PORT
from .draft_engine import CapCutDraftEngine
from .tools import register_tools

mcp = FastMCP("CapCut Desktop Local MCP")
_app_ctrl = CapCutAppController()
_engine = CapCutDraftEngine(_app_ctrl)
register_tools(mcp, _app_ctrl, _engine)


@mcp.custom_route("/health", methods=["GET"])
async def health(_request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "service": "capcut-local-mcp", "port": PORT})


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor MCP local para CapCut Desktop en Windows")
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
