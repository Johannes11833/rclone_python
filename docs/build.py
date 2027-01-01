"""Builds the API reference: pip install -r requirements.txt pdoc && python docs/build.py"""

import inspect
import re
import sys
from pathlib import Path

import pdoc
import pdoc.render

DOCS_DIR = Path(__file__).parent
OUTPUT_DIR = DOCS_DIR.parent / "build" / "docs"

# document the files of this repo, not an installed version
sys.path.insert(0, str(DOCS_DIR.parent))

import rclone_python
from rclone_python import rclone, utils


def check_function_table(front_page: str) -> None:
    """Makes sure that the front page links to all public functions."""
    functions = {
        name
        for name, function in inspect.getmembers(rclone, inspect.isfunction)
        if function.__module__ == rclone.__name__ and not name.startswith("_")
    }
    linked = set(re.findall(r"\(rclone_python/rclone\.html#(\w+)\)", front_page))

    if functions != linked:
        sys.exit(
            "The function table in docs/index.md is outdated. "
            f"Missing: {sorted(functions - linked)}, "
            f"no longer existing: {sorted(linked - functions)}"
        )


if __name__ == "__main__":
    front_page = (DOCS_DIR / "index.md").read_text(encoding="utf-8")
    check_function_table(front_page)
    rclone_python.__doc__ = front_page

    # only show the parts that are relevant for users
    submodules = ["rclone", "hash_types", "remote_types", "utils"]
    setattr(rclone_python, "__all__", submodules)
    setattr(utils, "__all__", ["RcloneException", "ExitCode", "TransferStopped"])
    modules = ["rclone_python", "!rclone_python.logs", "!rclone_python.scripts"]

    pdoc.render.configure(
        docformat="google",
        template_directory=DOCS_DIR / "template",
        footer_text=f"rclone_python {rclone_python.VERSION}",
    )
    pdoc.pdoc(*modules, output_directory=OUTPUT_DIR)
    print(f"Saved the API reference to {OUTPUT_DIR / 'index.html'}")
