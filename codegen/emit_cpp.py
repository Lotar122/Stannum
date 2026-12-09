"""C++ output: generated.hpp (types and declarations) and generated.cpp (exception-safe entry points)."""
from spec_loader import includes

BASE_INCLUDES = ["<stdint.h>", "<stddef.h>", "<stdbool.h>"]

def _doc(doc):
    return [f"// {doc}"] if doc else []

def _enum(e):
    name = e["name"]
    body = [f"    {v['name']} = {v['value']}," for v in e["variants"]]
    return "\n".join([
        *_doc(e.get("doc")),
        "#ifdef __cplusplus",
        f"enum {name} : int32_t {{",
        *body,
        "};",
        f'static_assert(sizeof({name}) == 4, "layout: {name}");',
        "#else",
        f"typedef enum {name} {{",
        *body,
        f"}} {name};",
        "#endif",
    ])

def _struct(s, R):
    name = s["name"]
    size, align, offsets = R.struct_layout(name)
    fields = [f"    {R.spell(f['type'], 'cpp')} {f['name']};" for f in s["fields"]]
    checks = [
        f'static_assert(sizeof({name}) == {size}, "layout: {name}");',
        f'static_assert(alignof({name}) == {align}, "layout: {name}");',
        *[f'static_assert(offsetof({name}, {fld}) == {off}, "layout: {name}.{fld}");'
          for fld, off in offsets],
    ]
    return "\n".join([
        *_doc(s.get("doc")),
        "#ifdef __cplusplus",
        f"struct {name} {{",
        *fields,
        "};",
        *checks,
        "#else",
        f"typedef struct {name} {{",
        *fields,
        f"}} {name};",
        "#endif",
    ])

def _sig(fn, R):
    params = ", ".join(f"{R.spell(p['type'], 'cpp')} {p['name']}"
                       for p in fn.get("params", [])) or "void"
    ret = "void" if fn["return"] == "void" else R.spell(fn["return"], "cpp")
    return ret, params

def _declare(fn, R):
    name = fn["name"]
    ret, params = _sig(fn, R)
    lines = [
        "#ifdef __cplusplus",
        f'extern "C" {ret} {name}({params}) noexcept;',
        "#else",
        f"{ret} {name}({params});",
        "#endif",
    ]
    if fn["from"] == "cpp":
        # The user implements this in C++; generated.cpp wraps it
        lines += ["#ifdef __cplusplus", f"{ret} {name}_impl({params});", "#endif"]
    return "\n".join(lines)

def _entry(fn, R):
    """extern "C" entry point for a C++-provided function; exceptions stop here."""
    name = fn["name"]
    ret, params = _sig(fn, R)
    args = ", ".join(p["name"] for p in fn.get("params", []))
    if ret == "void":
        body = f"    try {{\n        {name}_impl({args});\n    }} catch (...) {{\n    }}"
    else:
        body = (f"    try {{\n        return {name}_impl({args});\n"
                f"    }} catch (...) {{\n        return {{}};\n    }}")
    return f'extern "C" {ret} {name}({params}) noexcept {{\n{body}\n}}'

def render_header(spec, R):
    head = ["#pragma once", *[f"#include {h}" for h in BASE_INCLUDES]]
    for inc in includes(spec, "cpp"):
        if "raw" in inc:
            if inc["raw"].strip() != "#pragma once":
                head.append(inc["raw"])
        else:
            head.append(f"#include {inc['path']}")
    chunks = [_enum(e) for e in spec["enum"]]
    chunks += [_struct(s, R) for s in spec["struct"]]
    chunks += [_declare(fn, R) for fn in spec["function"]]
    return "\n".join(head) + "\n\n" + "\n\n".join(chunks) + "\n"

def render_source(spec, R):
    entries = [_entry(fn, R) for fn in spec["function"] if fn["from"] == "cpp"]
    return '#include "generated.hpp"\n\n' + "\n\n".join(entries) + "\n"