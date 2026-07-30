#!/usr/bin/env python3
"""Builds the FIXED Phase-1 extraction sample. Run once; outputs are committed.

Five chunks spanning three genres, chosen so the bench measures extraction
quality across the regimes v8 actually cares about:

  S1  clean authored prose      dataset_local/fpga.md      (the pre-pivot source
                                                            phi4:14b was tuned on)
  S2  noisy PDF, ASIC authority SNUG 2000 clock gating     (conflict corpus, pro-gating)
  S3  noisy PDF, FPGA authority Xilinx WP389               (conflict corpus, anti-gating)
  S4  noisy PDF, vendor manual  Arria 10 handbook clocking (tables + figure captions
                                                            interleaved by pypdf)
  S5  noisy PDF, component DS   TMP411 functional section  (register/measurement genre)

PDF text is extracted with pypdf (NOT docling) on purpose: pypdf's raw output
keeps the running headers, figure captions and column-merge artifacts that make
these chunks genuinely noisy. Text extraction is held constant across all
candidate models, so the ablated variable is the model alone.
"""
import re
import sys
from pathlib import Path

from pypdf import PdfReader

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "logs/v8/phase1/sample"
FPGA_PDF = Path("/home/leonardo/FpgaHutter/docs/PDF")
CATAPULT_DS = Path("/home/leonardo/Github/catapult-v3-smartnic-re/Documents/Datasheets")

# (chunk_id, source, page indices 0-based or None for markdown, char budget)
SPECS = [
    ("S1_fpga_prose", REPO / "dataset_local/fpga.md", None, 2600),
    ("S2_snug_asic_clock_gating", FPGA_PDF / "asic_rtl_clock_gating_snug2000.pdf", [4, 5], 2600),
    ("S3_wp389_fpga_power", FPGA_PDF / "xilinx_wp389_lowering_power_28nm.pdf", [13, 14], 2600),
    ("S4_a10_clock_networks", FPGA_PDF / "a10_handbook_core_fabric_gpio.pdf", [89, 90], 2600),
    ("S5_tmp411_functional", CATAPULT_DS / "U18 - TMP411/tmp411.pdf", [13], 2600),
]


def pdf_text(path: Path, pages: list[int]) -> str:
    reader = PdfReader(str(path))
    raw = "\n".join(reader.pages[i].extract_text() or "" for i in pages)
    # Collapse runs of blank lines only; every other artifact is kept deliberately.
    return re.sub(r"\n{3,}", "\n\n", raw).strip()


def md_text(path: Path) -> str:
    """First two sections of the authored prose source (metastability + CDC)."""
    body = path.read_text(encoding="utf-8")
    sections = body.split("\n# ")
    return ("# " + "\n# ".join(s.strip() for s in sections[1:4])).strip()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for chunk_id, src, pages, budget in SPECS:
        if not src.exists():
            print(f"MISSING SOURCE: {src}", file=sys.stderr)
            return 1
        text = md_text(src) if pages is None else pdf_text(src, pages)
        text = text[:budget]
        dest = OUT / f"{chunk_id}.txt"
        dest.write_text(text, encoding="utf-8")
        print(f"{chunk_id:28s} {len(text):5d} chars  <- {src.name}"
              + (f" p{pages}" if pages else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
