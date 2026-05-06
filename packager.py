# Merges project files into a single optimized output for AI context ingestion.
# Supports configurable comment stripping, empty line removal, and repository map generation.

import argparse
import re
import sys
from pathlib import Path
from typing import Final

class CommentStripper:
    supported_extensions: set[str] = set()

    def can_handle(self, extension: str) -> bool:
        return extension.lower() in self.supported_extensions

    def strip(self, content: str) -> str:
        raise NotImplementedError

class CStyleStripper(CommentStripper):
    supported_extensions: Final = {".cs", ".json", ".js", ".ts", ".c", ".cpp", ".h", ".hpp", ".m"}

    def strip(self, content: str) -> str:
        no_blocks = re.sub(r'/\*.*?\*/', '', content, flags=re.DOTALL)
        return re.sub(r'//.*', '', no_blocks)

class XmlStyleStripper(CommentStripper):
    supported_extensions: Final = {".xaml", ".csproj", ".config", ".axaml", ".xml", ".html", ".md"}

    def strip(self, content: str) -> str:
        xml_pattern = f"<!--.*?-->"
        return re.sub(xml_pattern, '', content, flags=re.DOTALL)

class RazorStripper(CommentStripper):
    supported_extensions: Final = {".razor"}

    def strip(self, content: str) -> str:
        no_razor = re.sub(r'@\*.*?\*@', '', content, flags=re.DOTALL)
        xml_pattern = f"<!--.*?-->"
        return re.sub(xml_pattern, '', no_razor, flags=re.DOTALL)

class PythonStyleStripper(CommentStripper):
    supported_extensions: Final = {".py"}

    def strip(self, content: str) -> str:
        return re.sub(r'#.*', '', content)

class ProjectMerger:
    def __init__(self, target_extensions: set[str], custom_ignores: list[str] | None = None) -> None:
        self.target_extensions = {ext.lower() for ext in target_extensions}
        self.strippers: list[CommentStripper] = [
            CStyleStripper(), XmlStyleStripper(), RazorStripper(), PythonStyleStripper()
        ]
        self.ignore_dirs = {
            '.git', 'bin', 'obj', 'node_modules', '.venv', 
            '__pycache__', '.idea', '.vscode'
        }
        
        if custom_ignores:
            self.ignore_dirs.update(custom_ignores)

    def merge(self, directory: Path, strip_comments: bool, remove_empty: bool, generate_map: bool) -> tuple[str, str, list[dict[str, str | int]]]:
        if not directory.exists() or not directory.is_dir():
            raise FileNotFoundError(f"Directory not found: {directory}")

        builder: list[str] = []
        map_builder: list[str] = []
        stats: list[dict[str, str | int]] = []

        if generate_map:
            map_builder.extend(["# Repository Map", "Project structure, file purposes, and core signatures."])

        for filepath in directory.rglob("*"):
            if not filepath.is_file() or any(part in self.ignore_dirs for part in filepath.parts):
                continue
                
            ext = filepath.suffix.lower()
            if ext not in self.target_extensions:
                continue

            try:
                content = self._read_file_safely(filepath)
                relative_path = filepath.relative_to(directory).as_posix()

                if generate_map:
                    summary = self._extract_file_summary(content, ext)
                    map_builder.append(f"\n### {relative_path}")
                    if summary:
                        map_builder.append(summary)

                if strip_comments:
                    for stripper in self.strippers:
                        if stripper.can_handle(ext):
                            content = stripper.strip(content)
                            break

                if remove_empty:
                    content = re.sub(r'(?m)^[ \t]*$\r?\n?', '', content).strip()

                if not content.strip():
                    continue

                line_count = len(content.splitlines())
                stats.append({"name": relative_path, "lines": line_count})

                builder.append(f"// FILE: {relative_path}\n{content}\n")
                print(f"+ {relative_path} ({line_count} lines)")

            except Exception as e:
                print(f"! Error processing {filepath.name}: {e}")

        return "\n".join(builder), "\n".join(map_builder), stats

    def _read_file_safely(self, filepath: Path) -> str:
        encodings = ['utf-8', 'windows-1252']
        for enc in encodings:
            try:
                return filepath.read_text(encoding=enc)
            except UnicodeDecodeError:
                continue
        return filepath.read_text(encoding='utf-8', errors='ignore')

    def _extract_file_summary(self, content: str, extension: str) -> str:
        if extension == ".md":
            return content.strip()

        lines = content.splitlines()
        summary: list[str] = []
        reading_header = True

        type_pattern = re.compile(r'^(public|internal|protected)?\s*(abstract|sealed|static|partial)?\s*(class|interface|struct|record|enum)\s+')
        member_pattern = re.compile(r'^(public|protected)\s+')
        py_type_pattern = re.compile(r'^class\s+')
        py_member_pattern = re.compile(r'^\s*def\s+')
        header_prefixes = ("//", "/*", "*", "<!--", "#")

        for line in lines:
            trimmed = line.strip()
            if not trimmed: continue

            if reading_header:
                if trimmed.startswith(header_prefixes):
                    summary.append(trimmed)
                    continue
                reading_header = False

            if type_pattern.search(trimmed) or py_type_pattern.search(trimmed) or \
               member_pattern.search(trimmed) or py_member_pattern.search(trimmed):
                clean_line = trimmed.split('{')[0].split('=>')[0].split(':')[0].strip().rstrip(';')
                summary.append(clean_line)

        return "\n".join(summary)

def main() -> None:
    version = "2.5.0"
    print(f"ProjectPackager v{version}\n")

    parser = argparse.ArgumentParser(description="Merge project files and generate AI-optimized repository maps.")
    parser.add_argument("dir", type=str, help="Target directory to scan")
    parser.add_argument("out", type=str, help="Output file path")
    parser.add_argument("-map", action="store_true", help="Generate a repository map file")
    parser.add_argument("-noComments", action="store_true", dest="no_comments", help="Strip comments from code files")
    parser.add_argument("-noEmptyLines", action="store_true", dest="no_empty", help="Remove empty lines")
    parser.add_argument("--ignore", nargs="*", default=[], help="Additional folder names to ignore (applies to subfolders too)")

    args = parser.parse_args()

    input_dir = Path(args.dir).resolve()
    out_file = Path(args.out).resolve()
    
    extensions = {".cs", ".xaml", ".csproj", ".axaml", ".razor", ".json", ".config", ".c", ".h", ".cpp", ".hpp", ".py", ".m", ".md"}

    merger = ProjectMerger(extensions, custom_ignores=args.ignore)

    try:
        content, map_content, stats = merger.merge(input_dir, args.no_comments, args.no_empty, args.map)

        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(content, encoding='utf-8')

        if args.map:
            map_name = out_file.with_name(f"{out_file.stem}_map.txt")
            map_name.write_text(map_content, encoding='utf-8')
            print(f"\nGenerated Map: {map_name}")

        total_lines = sum(int(s["lines"]) for s in stats)
        print(f"\nSummary: {len(stats)} files, {total_lines} lines. Output: {out_file}")

    except Exception as e:
        print(f"Fatal: {e}", file=sys.stderr)

if __name__ == "__main__":
    main()
