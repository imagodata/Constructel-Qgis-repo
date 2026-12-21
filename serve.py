#!/usr/bin/env python3
"""
Simple HTTP server for the QGIS plugin and resource repositories.
For the Constructel internal network.

The network-level restriction is handled by the network infrastructure
and by Nginx in production (allow/deny directives in nginx.conf).

Serveur statique en lecture seule. Le port git smart HTTP (--resource-port,
9082) qui acceptait `git push` sans authentification a ete retire le
21/12/2026 suite a la revue securite IT : ne pas le retablir. La publication
des collections se fait par l'admin, sur le serveur (voir README).

Usage:
    python3 serve.py [--port 9080] [--bind 192.168.160.31]
"""

import argparse
import functools
import logging
import os
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("qgis-repo")

REPO_ROOT = Path(__file__).resolve().parent


class QGISRepoHandler(SimpleHTTPRequestHandler):
    """Static HTTP handler with correct MIME types for QGIS repositories."""

    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".xml": "application/xml",
        ".zip": "application/zip",
        ".ini": "text/plain",
        ".qml": "application/xml",
        ".model3": "application/xml",
    }


def main():
    parser = argparse.ArgumentParser(description="Serve QGIS repositories - Constructel")
    parser.add_argument("--port", type=int, default=9080, help="Port plugin repo (default: 9080)")
    parser.add_argument("--bind", default=os.environ.get("QGIS_REPO_BIND", "0.0.0.0"), help="Bind address (default: $QGIS_REPO_BIND or 0.0.0.0)")
    args = parser.parse_args()

    os.chdir(REPO_ROOT)

    plugin_handler = functools.partial(QGISRepoHandler, directory=str(REPO_ROOT))
    plugin_server = HTTPServer((args.bind, args.port), plugin_handler)

    log.info("Depot QGIS Constructel")
    log.info("  Plugin repo:        http://%s:%d/plugin-repo/plugins.xml", args.bind, args.port)
    log.info("Ctrl+C pour arreter.")

    try:
        plugin_server.serve_forever()
    except KeyboardInterrupt:
        log.info("Arrete.")
        plugin_server.server_close()


if __name__ == "__main__":
    main()
