"""Start the Arena:  .\\.venv\\Scripts\\python -m arena  [--port 8000]"""

import argparse

from .server import serve

parser = argparse.ArgumentParser(description="Attack Arena dashboard")
parser.add_argument("--port", type=int, default=8000)
serve(parser.parse_args().port)
