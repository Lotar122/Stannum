# rustyc++

Minimal C++ ↔ Rust interop driven by one TOML spec.

You describe the shared types and functions once in a TOML file. The generator
emits a Rust module and a C++ header/source pair, with layout checks on both
sides so mismatched structs fail at compile time instead of at runtime.

## Contents

- [How it works](#how-it-works)
- [Requirements](#requirements)
- [Repository layout](#repository-layout)
- [The spec file](#the-spec-file)
- [Using it in a project](#using-it-in-a-project)
- [Running the generator by hand](#running-the-generator-by-hand)
- [Adding an API](#adding-an-api)
- [Rules and limitations](#rules-and-limitations)

## How it works

```
codegen_config.toml ──► codegen/generate.py ──┬─► generated.rs    (Rust crate, via CODEGEN_RS)
                                              ├─► generated.hpp   (C++ types + declarations)
                                              └─► generated.cpp   (extern "C" wrappers for C++ impls)
```

- Functions marked `from = "rs"` are implemented in Rust as `<name>_impl`.
  The generated `extern "C"` wrapper catches panics and returns a fallback value.
- Functions marked `from = "cpp"` are implemented in C++ as `<name>_impl`.
  The generated `extern "C"` wrapper catches exceptions.
- Structs and enums are emitted for both languages. Enums are always `int32_t`.

## Requirements

- CMake 3.24 or newer
- Python 3.11 or newer (the generator uses `tomllib`)
- A Rust toolchain with `cargo`
- A C++20 compiler (clang, gcc or MSVC)
- Ninja is recommended but not required

Corrosion v0.5 is fetched automatically with `FetchContent` unless your project
already provides `corrosion_import_crate`.

On Windows, run CMake from a shell where `cargo` is on `PATH`
(`%USERPROFILE%\.cargo\bin`).

## Repository layout

| Path | Purpose |
|------|---------|
| `codegen/` | Generator: `generate.py`, `spec_loader.py`, `types_map.py`, `emit_rust.py`, `emit_cpp.py` |
| `codegen/templates/` | Reference templates for the generated code shapes |
| `cmake/Rustycpp.cmake` | Provides `rustycpp_add_bindings()` |
| `CMakeLists.txt` | Entry point; defines the options listed below |
| `codegen_config.toml` | The spec used by this repository |
| `codegen_config.example.toml` | A commented example covering every section |

This repository contains the generator and CMake glue only. It does not include
a Rust crate or C++ sources. Consumers provide those (see
[Using it in a project](#using-it-in-a-project)).

## The spec file

A spec is a TOML file with four kinds of tables. See
[`codegen_config.example.toml`](codegen_config.example.toml) for a complete,
commented example.

| Table | Fields | Notes |
|-------|--------|-------|
| `[[include]]` | `for = "rs"` or `"cpp"`, and `path` or `raw` | `path` becomes `use <path>;` (Rust) or `#include <path>` (C++). `raw` is copied verbatim. |
| `[[enum]]` | `name`, `variants = [{ name, value }]`, optional `doc` | Backed by `i32` on both sides. |
| `[[struct]]` | `name`, `fields = [{ name, type }]`, optional `doc` | `#[repr(C)]` in Rust, C-compatible in C++. Field order matters. |
| `[[function]]` | `name`, `from`, `return`, `params = [{ type, name }]` | `from` is `"rs"` or `"cpp"`. `return = "void"` is allowed. |

Type names accepted in fields, params and returns:

- Primitives: `bool`, `u8`, `u16`, `u32`, `u64`, `i8`, `i16`, `i32`, `i64`,
  `f32`, `f64`, `size_t`
- Declared `enum` and `struct` names
- `c_str` for a `const char*` (no other qualifiers allowed)
- Pointers: `T*`, `const T*`, `void*`, `const void*`. Only one level of pointer
  is supported.

Duplicate type names and unknown `from` or `for` values are rejected with an
error when the spec is loaded.

Layout (size, alignment and field offsets) is computed by the generator and
checked with `static_assert` in C++ and `const _: () = assert!(...)` in Rust.

## Using it in a project

Copy or submodule this repository into your project (for example into
`third_party/rustycpp`), then configure it from your own `CMakeLists.txt`:

```cmake
set(RUSTYCPP_RUST_DIR ${CMAKE_SOURCE_DIR}/mycrate)     # Cargo crate, crate-type = ["staticlib"]
set(RUSTYCPP_CPP_DIR  ${CMAKE_SOURCE_DIR}/mycpp/src)   # your C++ implementations
set(RUSTYCPP_SPEC     ${CMAKE_SOURCE_DIR}/bindings.toml)
add_subdirectory(third_party/rustycpp)

target_link_libraries(my_target PRIVATE rustycpp::rustycpp)
```

Options, set before `add_subdirectory` (or with `-D`):

| Variable | Default | Meaning |
|----------|---------|---------|
| `RUSTYCPP_RUST_DIR` | `<root>/rust` | Crate directory containing `Cargo.toml` |
| `RUSTYCPP_SPEC` | `<root>/codegen_config.toml` | The binding spec |
| `RUSTYCPP_CPP_DIR` | `<root>/cpp/src` | Directory globbed for `*.cpp` |
| `RUSTYCPP_CPP_SOURCES` | empty | Explicit source list; overrides the glob |
| `RUSTYCPP_CPP_EXCLUDE` | `/main\.cpp$` | Regex of globbed files to leave out |
| `RUSTYCPP_INCLUDE_DIRS` | `RUSTYCPP_CPP_DIR` | Extra public include directories |
| `RUSTYCPP_CRATE` | read from `Cargo.toml` | Cargo package name |
| `RUSTYCPP_CXX_STANDARD` | `20` | C++ standard for the public headers |
| `RUSTYCPP_BUILD_APP` | `OFF` | Also build a demo executable |
| `RUSTYCPP_APP_MAIN` | `<root>/cpp/src/main.cpp` | Entry file for the demo executable |

Relative paths are resolved against the consuming project's root.

What this gives you:

- A static library `rustycpp` (alias `rustycpp::rustycpp`) that contains your
  C++ sources and the generated C++ code. It links your Rust crate transitively.
- `#include "generated.hpp"` in any target that links `rustycpp::rustycpp`.
- Generated files in `<build>/<name>_generated/`, created at configure time and
  regenerated on build when the spec, the generator or the templates change.
- The Rust crate receives the path of `generated.rs` through `CODEGEN_RS`. Your
  crate must include it:

  ```rust
  include!(env!("CODEGEN_RS"));
  ```

- The Cargo package name is used as the CMake target name. Set `RUSTYCPP_CRATE`
  only if you need to override what is read from `Cargo.toml`.

If your project already imports the crate with Corrosion, the existing target is
reused.

## Running the generator by hand

CMake normally runs the generator. To run it yourself:

```sh
python3 codegen/generate.py --spec codegen_config.toml --out-dir build/generated
```

This writes `generated.rs`, `generated.hpp` and `generated.cpp` into the output
directory. It is useful for checking a spec before a build:

```sh
python3 codegen/generate.py --spec codegen_config.example.toml --out-dir /tmp/rustycpp-check
```

## Adding an API

1. Add a `[[function]]` entry (and any new `[[struct]]` or `[[enum]]`) to your spec.
2. Implement the `_impl` side:
   - `from = "rs"`: write `pub fn <name>_impl(...) -> ...` in the Rust crate.
   - `from = "cpp"`: write `<ret> <name>_impl(...)` in one of the C++ sources.
3. Rebuild. Regeneration happens automatically when the spec changes.

Rust `_impl` signatures must match the generated `extern "C"` types. Use the
spec's names for the Rust types (`u8`, `*mut Point`, and so on).

## Rules and limitations

- Only one level of pointer is supported. `Point**` is rejected.
- Enums are always 32-bit. Variant values are written as literals, so values
  outside `i32` fail to compile on the C++ or Rust side.
- Rust functions catch panics and return a fallback value (the first enum
  variant, or zeroed memory). C++ functions catch exceptions and return a
  zeroed value. Errors are not reported to the caller beyond that value, so
  use return codes for failures you need to see (as `broadcast_event_c` does).
- The generator targets 64-bit platforms. Pointer and `size_t` sizes are fixed
  at 8 bytes in the layout checks.
- The generated `generated.hpp` uses C++-only syntax inside `#ifdef __cplusplus`
  blocks and is meant for C++ translation units. Extra `[[include]]` entries
  for `cpp` are written into the header as given.
