"""An MCP server, so an AI assistant can ask the same questions: station-density-mcp"""

from __future__ import annotations

import json

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from . import __version__, tool

server = MCPServer(
    "station-density-england",
    version=__version__,
    instructions="Homes per hectare that stand around stations in England now. Always give the figure for the whole circle and the figure for developed land apart, each with its range, and say what counts as developed land. Pass on every line of 'read_this'. "
    "National policy L3 (35 or 45 homes per hectare) is measured on a new scheme's own net developable area. Never call a low figure here a breach. Never say from this tool that a station is or is not well-connected, or how many homes could be built.",
)


def _ask(question, *args):
    """Pass the reason on, so the assistant can put it right instead of guessing."""
    try:
        return question(*args)
    except tool.CannotAnswer as e:
        raise ToolError(str(e)) from e


@server.tool()
def density_around_station(station: str) -> dict:
    """Homes per hectare within 800 m of a station in England: the whole circle, developed land, two rings and the street blocks, with ranges. ``station`` is its name ("Surbiton"), with the council if the name is used twice."""
    return _ask(tool.around, station)


@server.tool()
def density_at_place(where: str) -> dict:
    """The density of the street block at a place in England and the stations within 800 m of it. ``where`` is a full postcode or "latitude, longitude"."""
    return _ask(tool.at, where)


@server.tool()
def stations_side_by_side(area: str) -> list[dict]:
    """The stations of a council ("East Hertfordshire") or a region ("South East") with homes per hectare, least dense developed land first."""
    return json.loads(_ask(tool.ranking, area).to_json(orient="records"))


def main():
    server.run()


if __name__ == "__main__":
    main()
