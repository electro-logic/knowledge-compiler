# Merges project files into a single optimized output for AI context ingestion.
# Supports configurable comment stripping, empty line removal, directory ignoring, and repository map generation.

import argparse
import re
import sys
from pathlib import Path

class CommentStripper:
    supported_extensions: set[str] = set()

    def can_handle(self, extension: str) -> bool:
        return extension.lower() in self.supported_extensions

    def strip(self, content: str) -> str:
        raise NotImplementedError

class CStyleStripper(CommentStripper):
    supported_extensions = {".cs", ".json", ".js", ".ts", ".c", ".cpp", ".h", ".hpp", ".m"}

    def strip(self, content: str) -> str:
        no_blocks = re.sub(r'/\*.*?\*/', '', content, flags=re.DOTALL)
        return re.sub(r'//.*', '', no_blocks)

class XmlStyleStripper(CommentStripper):
    supported_extensions = {".xaml", ".csproj", ".config", ".axaml", ".xml", ".html", ".md"}

    def strip(self, content: str) -> str:
        xml_pattern = '<' + r'!--.*?-->'
        return re.sub(xml_pattern, '', content, flags=re.DOTALL)

class RazorStripper(CommentStripper):
    supported_extensions = {".razor"}

    def strip(self, content: str) -> str:
        no_razor = re.sub(r'@\*.*?\*@', '', content, flags=re.DOTALL)
        xml_pattern = '<' + r'!--.*?-->'
        return re.sub(xml_pattern, '', no_razor, flags=re.DOTALL)

class PythonStyleStripper(CommentStripper):
    supported_extensions = {".py"}

    def strip(self, content: str) -> str:
        return re.sub(r'#.*', '', content)

class ProjectMerger:
    def __init__(self, target_extensions: set[str], custom_ignores: list[str] | None = None) -> None:
        self.target_extensions = target_extensions
        self.strippers: list[CommentStripper] = [
            CStyleStripper(), XmlStyleStripper(), RazorStripper(), PythonStyleStripper()
        ]
        self.ignore_dirs = {'.git', 'bin', 'obj', 'node_modules', '.venv', '__pycache__', '.idea', '.vscode'}
        
        if custom_ignores:
            self.ignore_dirs.update(custom_ignores)

    def merge(self, directory: Path, strip_comments: bool, remove_empty: bool, generate_map: bool) -> tuple[str, str, list[dict[str, str | int]]]:
        if not directory.exists() or not directory.is_dir():
            raise FileNotFoundError(f"Directory not found: {directory}")

        builder: list[str] = []
        map_builder: list[str] = []
        stats: list[dict[str, str | int]] = []

        if generate_map:
            map_builder.append("# Repository Map")
            map_builder.append("Project structure, file purposes, and core signatures.")

        for filepath in directory.rglob("*"):
            if not filepath.is_file():
                continue
                
            if any(part in self.ignore_dirs for part in filepath.parts):
                continue
                
            ext = filepath.suffix.lower()
            if ext not in self.target_extensions:
                continue

            if ext == ".md" and filepath.name.lower() not in {"readme.md", "ai.md"}:
                continue

            try:
                try:
                    raw_content = filepath.read_text(encoding='utf-8')
                except UnicodeDecodeError:
                    try:
                        raw_content = filepath.read_text(encoding='windows-1252')
                    except UnicodeDecodeError:
                        raw_content = filepath.read_text(encoding='utf-8', errors='ignore')

                relative_path = filepath.relative_to(directory).as_posix()

                if generate_map:
                    summary = self._extract_file_summary(raw_content, ext)
                    map_builder.append(f"\n### {relative_path}")
                    if summary:
                        map_builder.append(summary)

                content = raw_content
                if strip_comments and ext != ".md":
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

                builder.append(f"// FILE: {relative_path}")
                builder.append(content)
                builder.append("") 
                
                print(f"+ {relative_path} ({line_count} lines)")

            except Exception as e:
                print(f"! Error processing {filepath.name}: {e}")

        return "\n".join(builder), "\n".join(map_builder), stats

    def _extract_file_summary(self, content: str, extension: str) -> str:
        if extension == ".md":
            return content.strip()

        lines = content.splitlines()
        summary: list[str] = []
        reading_header = True

        type_regex = re.compile(r'^(public|internal|protected)?\s*(abstract|sealed|static|partial)?\s*(class|interface|struct|record|enum)\s+')
        member_regex = re.compile(r'^(public|protected)\s+')
        
        py_type_regex = re.compile(r'^class\s+')
        py_member_regex = re.compile(r'^\s*def\s+')

        html_comment_start = "<" + "!--"
        header_prefixes = ("//", "/*", "*", html_comment_start, "#")

        for line in lines:
            trimmed = line.strip()
            if not trimmed:
                continue

            if reading_header:
                if trimmed.startswith(header_prefixes):
                    summary.append(trimmed)
                    continue
                else:
                    reading_header = False

            if not reading_header:
                is_type = type_regex.search(trimmed) or py_type_regex.search(trimmed)
                is_member = member_regex.search(trimmed) or py_member_regex.search(trimmed)

                if is_type or is_member:
                    clean_line = trimmed.split('{')[0].split('=>')[0].split(':')[0].strip()
                    clean_line = clean_line.rstrip(';')

                    if is_type:
                        summary.append(clean_line)
                    else:
                        summary.append("  " + clean_line)

        return "\n".join(summary).strip()

def main() -> None:
    version = "2.2.0"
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