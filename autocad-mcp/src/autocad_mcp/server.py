from __future__ import annotations

import argparse
import logging

from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

from .bridge import AutoCADBridge
from .config import HOST, MCP_PATH, PORT
from .tools import register_tools

logger = logging.getLogger("autocad_mcp")

mcp = FastMCP("AutoCAD Local MCP")
_bridge = AutoCADBridge()
register_tools(mcp, _bridge)


@mcp.custom_route("/health", methods=["GET"])
async def health(_request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "service": "autocad-local-mcp", "port": PORT})


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor MCP local para AutoCAD en Windows")
    parser.add_argument("--transport", choices=["http", "stdio"], default="http")
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()

    logger.info("Iniciando AutoCAD MCP en http://%s:%s%s", args.host, args.port, MCP_PATH)
    if args.transport == "stdio":
        mcp.run(transport="stdio")
    else:
        mcp.run(transport="http", host=args.host, port=args.port, path=MCP_PATH)


if __name__ == "__main__":
    main()
