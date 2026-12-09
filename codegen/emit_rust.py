"""Rust output (generated.rs): layout-checked types and panic-safe wrappers."""
from spec_loader import includes

def _doc(doc):
    return [f"/// {doc}"] if doc else []

def _enum(e):
    name = e["name"]
    body = [f"    {v['name']} = {v['value']}," for v in e["variants"]]
    return "\n".join([
        *_doc(e.get("doc")),
        "#[repr(i32)]",
        "#[derive(Debug, Clone, Copy, PartialEq, Eq)]",
        f"pub enum {name} {{",
        *body,
        "}",
        f"const _: () = assert!(core::mem::size_of::<{name}>() == 4);",
    ])

def _struct(s, R):
    name = s["name"]
    size, align, offsets = R.struct_layout(name)
    fields = [f"    pub {f['name']}: {R.spell(f['type'], 'rs')}," for f in s["fields"]]
    checks = [
        f"const _: () = assert!(core::mem::size_of::<{name}>() == {size});",
        f"const _: () = assert!(core::mem::align_of::<{name}>() == {align});",
        *[f"const _: () = assert!(core::mem::offset_of!({name}, {fld}) == {off});"
          for fld, off in offsets],
    ]
    return "\n".join([
        *_doc(s.get("doc")),
        "#[repr(C)]",
        "#[derive(Debug, Clone, Copy)]",
        f"pub struct {name} {{",
        *fields,
        "}",
        *checks,
    ])

def _sig(fn, R):
    params = ", ".join(f"{p['name']}: {R.spell(p['type'], 'rs')}" for p in fn.get("params", []))
    ret = "" if fn["return"] == "void" else f" -> {R.spell(fn['return'], 'rs')}"
    return params, ret

def _fallback(ret, R):
    """Value returned if the Rust implementation panics."""
    if ret in R.enums:
        return f"{ret}::{R.enums[ret]['variants'][0]['name']}"
    return "unsafe { core::mem::zeroed() }"

def _function(fn, R):
    name, ret = fn["name"], fn["return"]
    params, ret_s = _sig(fn, R)
    if fn["from"] == "cpp":
        # Implemented in C++ (generated.cpp); only declare it here.
        # Edition 2024 requires the extern block itself to be `unsafe`.
        return f'unsafe extern "C" {{\n    pub fn {name}({params}){ret_s};\n}}'

    # Implemented in Rust: the user writes `<name>_impl`, and this wrapper catches panics
    args = ", ".join(p["name"] for p in fn.get("params", []))
    guarded = f"std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| unsafe " + "{ " + f"{name}_impl({args})" + " }" + "))"
    if ret == "void":
        body = f"    let _ = {guarded};"
    else:
        body = (
            f"    match {guarded} {{\n"
            f"        Ok(v) => v,\n"
            f"        Err(_) => {_fallback(ret, R)},\n"
            f"    }}"
        )
    return f'#[unsafe(no_mangle)]\npub extern "C" fn {name}({params}){ret_s} {{\n{body}\n}}'

def render(spec, R):
    head = [inc["raw"] if "raw" in inc else f"use {inc['path']};"
            for inc in includes(spec, "rs")]
    chunks = [_enum(e) for e in spec["enum"]]
    chunks += [_struct(s, R) for s in spec["struct"]]
    chunks += [_function(fn, R) for fn in spec["function"]]
    prefix = "\n".join(head) + "\n\n" if head else ""
    return prefix + "\n\n".join(chunks) + "\n"