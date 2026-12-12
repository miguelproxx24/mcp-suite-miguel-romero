from __future__ import annotations

import argparse

from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

from .config import HOST, MCP_PATH, PORT
from .environment import RadioCondaEnv
from .grc_engine import GRCEngine
from .live_tools import register_live_tools
from .tools import register_tools

mcp = FastMCP("GNU Radio Local MCP")
_env = RadioCondaEnv()
_engine = GRCEngine(_env)
register_tools(mcp, _env, _engine)
register_live_tools(mcp)


@mcp.custom_route("/health", methods=["GET"])
async def health(_request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "service": "gnuradio-local-mcp", "port": PORT})


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor MCP local para GNU Radio Companion en Windows")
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
