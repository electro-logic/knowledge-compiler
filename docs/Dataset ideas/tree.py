#!/usr/bin/env python3
"""
Generates a visual directory tree structure starting from a specified path.
Ignores hidden entries, directories prefixed with '_', and hides file extensions.
"""

import argparse
import sys
from pathlib import Path
from typing import Iterator, List

class TreeGenerator:
    def __init__(self, root_dir: Path) -> None:
        self.root_dir = root_dir

    def generate(self) -> Iterator[str]:
        if not self.root_dir.exists():
            raise FileNotFoundError(f"Path does not exist: {self.root_dir}")
        if not self.root_dir.is_dir():
            raise NotADirectoryError(f"Path is not a directory: {self.root_dir}")

        yield self.root_dir.name or str(self.root_dir.absolute())
        yield from self._walk_directory(self.root_dir, "")

    def _walk_directory(self, current_dir: Path, prefix: str) -> Iterator[str]:
        try:
            allowed_paths = (
                path_item for path_item in current_dir.iterdir()
                if not (path_item.is_dir() and path_item.name.startswith("_"))
                and not path_item.name.startswith(".")
            )
            entries: List[Path] = sorted(
                allowed_paths,
                key=lambda item: (not item.is_dir(), item.name.lower())
            )
        except PermissionError:
            yield f"{prefix}└── [Permission Denied]"
            return

        entries_count = len(entries)
        for index, entry in enumerate(entries):
            is_last = index == entries_count - 1
            connector = "└── " if is_last else "├── "
            
            display_name = entry.name if entry.is_dir() else entry.stem
            yield f"{prefix}{connector}{display_name}"

            if entry.is_dir():
                extension = "    " if is_last else "│   "
                yield from self._walk_directory(entry, prefix + extension)

def main() -> None:
    parser = argparse.ArgumentParser(description="Build a tree of files from a path.")
    parser.add_argument("path", type=Path, help="Target directory path")
    args = parser.parse_args()

    try:
        generator = TreeGenerator(args.path)
        for line in generator.generate():
            print(line)
    except Exception as error:
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
