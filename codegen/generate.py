#!/usr/bin/env python3
"""Render generated.rs, generated.hpp and generated.cpp from a TOML spec.

Run directly (CMake does this); the sibling modules are found next to this file.
"""
import argparse
from pathlib import Path

import emit_cpp
import emit_rust
from spec_loader import load
from types_map import Resolver

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--spec", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    args = ap.parse_args()

    spec = load(args.spec)
    resolver = Resolver(spec)
    args.out_dir.mkdir(parents=True, exist_ok=True)

    outputs = {
        "generated.rs": emit_rust.render(spec, resolver),
        "generated.hpp": emit_cpp.render_header(spec, resolver),
        "generated.cpp": emit_cpp.render_source(spec, resolver),
    }
    for name, text in outputs.items():
        (args.out_dir / name).write_text(text, encoding="utf-8")

if __name__ == "__main__":
    main()