"""Spec type names -> Rust and C++ spellings, plus size and alignment for layout checks."""

# spec name: (rust, cpp, size in bytes). Sizes assume a 64-bit target.
PRIMITIVES = {
    "bool":   ("bool", "bool", 1),
    "u8":     ("u8", "uint8_t", 1),
    "u16":    ("u16", "uint16_t", 2),
    "u32":    ("u32", "uint32_t", 4),
    "u64":    ("u64", "uint64_t", 8),
    "i8":     ("i8", "int8_t", 1),
    "i16":    ("i16", "int16_t", 2),
    "i32":    ("i32", "int32_t", 4),
    "i64":    ("i64", "int64_t", 8),
    "f32":    ("f32", "float", 4),
    "f64":    ("f64", "double", 8),
    "size_t": ("usize", "size_t", 8),
}
POINTER_SIZE = 8
ENUM_SIZE = 4  # enums are always i32

def parse(t):
    """'const Pair*' -> (True, 'Pair', True). Only one pointer level is supported."""
    t = t.strip()
    const = t.startswith("const ")
    if const:
        t = t[len("const "):].strip()
    ptr = t.endswith("*")
    if ptr:
        t = t[:-1].strip()
    if t.endswith("*"):
        raise ValueError(f"{t!r}: only one level of pointer is supported")
    if const and not ptr:
        raise ValueError(f"'const' needs a pointer, got {t!r}")
    return const, t, ptr

def round_up(n, a):
    return (n + a - 1) // a * a

class Resolver:
    def __init__(self, spec):
        self.structs = {s["name"]: s for s in spec["struct"]}
        self.enums = {e["name"]: e for e in spec["enum"]}

    def _base(self, base, lang):
        if base == "void":
            return "core::ffi::c_void" if lang == "rs" else "void"
        if base in PRIMITIVES:
            return PRIMITIVES[base][0 if lang == "rs" else 1]
        if base in self.structs or base in self.enums:
            return base
        raise ValueError(f"unknown type {base!r}")

    def spell(self, t, lang):
        const, base, ptr = parse(t)
        if base == "c_str":
            if ptr or const:
                raise ValueError("use plain 'c_str' for a const char*")
            return "*const core::ffi::c_char" if lang == "rs" else "const char*"
        inner = self._base(base, lang)
        if not ptr:
            if base == "void":
                raise ValueError("'void' is only valid as a return type or pointee")
            return inner
        if lang == "rs":
            return f"*{'const' if const else 'mut'} {inner}"
        return f"{'const ' if const else ''}{inner}*"

    def size_align(self, t):
        const, base, ptr = parse(t)
        if ptr or base == "c_str":
            return POINTER_SIZE, POINTER_SIZE
        if base in PRIMITIVES:
            size = PRIMITIVES[base][2]
            return size, size
        if base in self.enums:
            return ENUM_SIZE, ENUM_SIZE
        if base in self.structs:
            size, align, _ = self.struct_layout(base)
            return size, align
        raise ValueError(f"unknown type {base!r}")

    def struct_layout(self, name):
        """C layout: (size, align, [(field, offset), ...])."""
        offset, align, offsets = 0, 1, []
        for f in self.structs[name]["fields"]:
            size, a = self.size_align(f["type"])
            offset = round_up(offset, a)
            offsets.append((f["name"], offset))
            offset += size
            align = max(align, a)
        return round_up(offset, align), align, offsets