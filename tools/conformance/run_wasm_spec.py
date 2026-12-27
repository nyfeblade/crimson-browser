#!/usr/bin/env python3
"""
Crimson WebAssembly 1.0 Binary Conformance Runner.

Generates valid WebAssembly 1.0 `.wasm` modules on the fly and verifies execution
and trap semantics against `crimson-cli wasm`.

Usage:
  python3 tools/conformance/run_wasm_spec.py --self-check
  python3 tools/conformance/run_wasm_spec.py --self-check --cli /path/to/crimson-cli --json-out out.json
"""
from __future__ import annotations

import argparse
import json
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CLI = ROOT / "bin" / "crimson-cli"

# Wasm 1.0 value type codes
I32 = 0x7F
I64 = 0x7E
F32 = 0x7D
F64 = 0x7C
VOID = 0x40


def resolve_cli(explicit: str = "") -> Path:
    if explicit:
        return Path(explicit)
    env_cli = os.environ.get("CRIMSON_CLI", "").strip()
    if env_cli:
        return Path(env_cli)
    if DEFAULT_CLI.exists():
        return DEFAULT_CLI
    try:
        r = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "--git-common-dir"],
            capture_output=True,
            text=True,
            timeout=2,
        )
        if r.returncode == 0:
            common = Path(r.stdout.strip())
            if not common.is_absolute():
                common = (ROOT / common).resolve()
            cand = common.parent / "bin" / "crimson-cli"
            if cand.exists():
                return cand
    except OSError:
        pass
    return DEFAULT_CLI


# ============================================================================
# Minimal WebAssembly 1.0 Binary Assembler
# ============================================================================

def uleb(val: int) -> bytes:
    assert val >= 0
    out = bytearray()
    while True:
        b = val & 0x7F
        val >>= 7
        if val:
            out.append(b | 0x80)
        else:
            out.append(b)
            break
    return bytes(out)


def sleb(val: int) -> bytes:
    out = bytearray()
    while True:
        b = val & 0x7F
        val >>= 7
        sign = (b & 0x40) != 0
        if (val == 0 and not sign) or (val == -1 and sign):
            out.append(b)
            break
        out.append(b | 0x80)
    return bytes(out)


def f32_const(v: float) -> bytes:
    return b"\x43" + struct.pack("<f", v)


def f64_const(v: float) -> bytes:
    return b"\x44" + struct.pack("<d", v)


def i32_const(v: int) -> bytes:
    return b"\x41" + sleb(v)


def i64_const(v: int) -> bytes:
    return b"\x42" + sleb(v)


def encode_name(s: str) -> bytes:
    raw = s.encode("utf-8")
    return uleb(len(raw)) + raw


def encode_vec(items: list[bytes]) -> bytes:
    return uleb(len(items)) + b"".join(items)


def encode_section(sec_id: int, payload: bytes) -> bytes:
    return bytes([sec_id]) + uleb(len(payload)) + payload


def encode_functype(params: list[int], results: list[int]) -> bytes:
    return bytes([0x60]) + uleb(len(params)) + bytes(params) + uleb(len(results)) + bytes(results)


def encode_body(locals_decl: list[tuple[int, int]], body_ops: bytes) -> bytes:
    inner = bytearray()
    inner += uleb(len(locals_decl))
    for count, vtype in locals_decl:
        inner += uleb(count)
        inner.append(vtype)
    inner += body_ops
    inner.append(0x0B)  # end
    return uleb(len(inner)) + bytes(inner)


def build_module(
    *,
    types: list[tuple[list[int], list[int]]],
    funcs: list[int],
    bodies: list[tuple[list[tuple[int, int]], bytes]],
    exports: list[tuple[str, int, int]],
    imports: list[bytes] | None = None,
    tables: list[bytes] | None = None,
    memories: list[bytes] | None = None,
    globals_list: list[bytes] | None = None,
    start_idx: int | None = None,
    elements: list[bytes] | None = None,
    data_segments: list[bytes] | None = None,
) -> bytes:
    out = bytearray(b"\x00asm\x01\x00\x00\x00")
    if types:
        out += encode_section(1, encode_vec([encode_functype(p, r) for p, r in types]))
    if imports:
        out += encode_section(2, encode_vec(imports))
    if funcs:
        out += encode_section(3, encode_vec([uleb(ti) for ti in funcs]))
    if tables:
        out += encode_section(4, encode_vec(tables))
    if memories:
        out += encode_section(5, encode_vec(memories))
    if globals_list:
        out += encode_section(6, encode_vec(globals_list))
    if exports:
        exp_items = [encode_name(name) + bytes([kind]) + uleb(idx) for name, kind, idx in exports]
        out += encode_section(7, encode_vec(exp_items))
    if start_idx is not None:
        out += encode_section(8, uleb(start_idx))
    if elements:
        out += encode_section(9, encode_vec(elements))
    if bodies:
        out += encode_section(10, encode_vec([encode_body(locs, ops) for locs, ops in bodies]))
    if data_segments:
        out += encode_section(11, encode_vec(data_segments))
    return bytes(out)


def single_fn(
    export_name: str,
    params: list[int],
    results: list[int],
    ops: bytes,
    locals_decl: list[tuple[int, int]] | None = None,
    memories: list[bytes] | None = None,
    globals_list: list[bytes] | None = None,
    data_segments: list[bytes] | None = None,
) -> bytes:
    return build_module(
        types=[(params, results)],
        funcs=[0],
        bodies=[(locals_decl or [], ops)],
        exports=[(export_name, 0x00, 0)],
        memories=memories,
        globals_list=globals_list,
        data_segments=data_segments,
    )


# ============================================================================
# WebAssembly 1.0 Self-Check Conformance Vectors
# ============================================================================

def build_wasm_cases() -> list[tuple[str, bytes, str, list[int], str | None, bool]]:
    """
    Each case: (name, wasm_bytes, export_fn, i32_args, expected_stdout_or_None, expect_trap)
    """
    cases: list[tuple[str, bytes, str, list[int], str | None, bool]] = []

    # 1. i32 add / sub / mul: (a + b) * (a - b)
    cases.append((
        "i32_add_sub_mul",
        single_fn("f", [I32, I32], [I32], bytes([
            0x20, 0, 0x20, 1, 0x6A,  # a + b
            0x20, 0, 0x20, 1, 0x6B,  # a - b
            0x6C,                    # mul
        ])),
        "f", [13, 5], "144", False,
    ))

    # 2. i32 wrapping overflow: i32::MAX + 1 == i32::MIN
    cases.append((
        "i32_wrapping_overflow",
        single_fn("wrap", [I32, I32], [I32], bytes([0x20, 0, 0x20, 1, 0x6A])),
        "wrap", [2147483647, 1], "-2147483648", False,
    ))

    # 3. i32 signed div_s and rem_s: (-25 / 4) * 10 + (-25 % 4) = -61
    cases.append((
        "i32_div_rem_signed",
        single_fn("dr", [I32, I32], [I32], bytes([
            0x20, 0, 0x20, 1, 0x6D,  # div_s
        ]) + i32_const(10) + bytes([0x6C]) + bytes([
            0x20, 0, 0x20, 1, 0x6F,  # rem_s
            0x6A,
        ])),
        "dr", [-25, 4], "-61", False,
    ))

    # 4. i32 unsigned div_u and rem_u: div_u(-1, 2) == 2147483647
    cases.append((
        "i32_div_unsigned",
        single_fn("du", [I32, I32], [I32], bytes([0x20, 0, 0x20, 1, 0x6E])),
        "du", [-1, 2], "2147483647", False,
    ))

    # 5. i32 bitwise and / or / xor
    cases.append((
        "i32_bitwise_and_or_xor",
        single_fn("bw", [I32, I32], [I32], bytes([
            0x20, 0, 0x20, 1, 0x71,  # a & b = 0x0F00
            0x20, 0, 0x20, 1, 0x73,  # a ^ b = 0xF0F0
            0x72,                    # or = 0xFFF0 = 65520
        ])),
        "bw", [0xFF00, 0x0FF0], "65520", False,
    ))

    # 6. i32 shifts: shl, shr_s, shr_u
    cases.append((
        "i32_shifts_signed_unsigned",
        single_fn("sh", [I32], [I32], bytes([
            0x20, 0, 0x41, 2, 0x75,  # shr_s(-16, 2) = -4
            0x20, 0, 0x41, 28, 0x76, # shr_u(-16, 28) = 15
            0x6A,                    # 11
            0x41, 3, 0x74,           # shl(11, 3) = 88
        ])),
        "sh", [-16], "88", False,
    ))

    # 7. i32 rotl & rotr
    cases.append((
        "i32_rotl_rotr",
        single_fn("rot", [I32, I32], [I32], bytes([
            0x20, 0, 0x20, 1, 0x77,  # rotl(0x80000001, 1) = 3
            0x41, 1, 0x78,           # rotr(3, 1) = 0x80000001 = -2147483647
            0x41, 1, 0x77,           # rotl(-2147483647, 1) = 3
        ])),
        "rot", [-2147483647, 1], "3", False,
    ))

    # 8. i32 clz, ctz, popcnt
    cases.append((
        "i32_clz_ctz_popcnt",
        single_fn("bits", [I32], [I32], bytes([
            0x20, 0, 0x67,           # clz(0x00F00000) = 8
            0x20, 0, 0x68,           # ctz(0x00F00000) = 20
            0x6A,
            0x20, 0, 0x69,           # popcnt(0x00F00000) = 4
            0x6A,                    # 32
        ])),
        "bits", [0x00F00000], "32", False,
    ))

    # 9. i32 comparisons (eqz, lt_s, lt_u, gt_u, ge_s)
    cases.append((
        "i32_comparisons",
        single_fn("cmp", [I32, I32], [I32], bytes([
            0x20, 0, 0x20, 1, 0x48,  # (-1 <s 1) = 1
            0x20, 0, 0x20, 1, 0x4B,  # (-1 >u 1) = 1
            0x6A,                    # 2
            0x20, 1, 0x45,           # eqz(1) = 0
            0x6A,                    # 2
            0x41, 0, 0x45,           # eqz(0) = 1
            0x6A,                    # 3
            0x20, 0, 0x20, 0, 0x46,  # (-1 == -1) = 1
            0x6A,                    # 4
        ])),
        "cmp", [-1, 1], "4", False,
    ))

    # 10. i32 sign-extension instructions (extend8_s, extend16_s)
    cases.append((
        "i32_sign_extend_8_16",
        single_fn("sext", [I32, I32], [I32], bytes([
            0x20, 0, 0xC0,           # i32.extend8_s(0xFF) = -1
            0x20, 1, 0xC1,           # i32.extend16_s(0x8000) = -32768
            0x6A,                    # -32769
        ])),
        "sext", [0xFF, 0x8000], "-32769", False,
    ))

    # 11. i64 arithmetic, bitwise, and signed right shift
    cases.append((
        "i64_arith_bitwise_shifts",
        single_fn("calc64", [], [I64],
            i64_const(-160) + i64_const(1000000) + bytes([0x7E]) +  # -160000000
            i64_const(1) + bytes([0x7C]) +                          # -159999999
            i64_const(-160) + i64_const(4) + bytes([0x87]) +        # -10
            bytes([0x85]),                                          # xor = 160000007? Wait: (-159999999) ^ (-10) = 159999991
        ),
        "calc64", [], str(((-160 * 1000000) + 1) ^ (-10)), False,
    ))

    # 12. i64 clz / ctz / popcnt
    cases.append((
        "i64_clz_ctz_popcnt",
        single_fn("bits64", [], [I64],
            i64_const(1) + bytes([0x79]) +    # clz(1) = 63
            i64_const(8) + bytes([0x7A]) +    # ctz(8) = 3
            bytes([0x7C]) +                   # 66
            i64_const(255) + bytes([0x7B]) +  # popcnt(255) = 8
            bytes([0x7C]),                    # 74
        ),
        "bits64", [], "74", False,
    ))

    # 13. i64 extend_i32_u vs extend_i32_s
    cases.append((
        "i64_extend_u_vs_s",
        single_fn("ext", [I32], [I64], bytes([
            0x20, 0, 0xAD,  # i64.extend_i32_u(-1) = 4294967295
            0x20, 0, 0xAC,  # i64.extend_i32_s(-1) = -1
            0x7D,           # sub = 4294967296
        ])),
        "ext", [-1], "4294967296", False,
    ))

    # 14. f32 arithmetic, abs, floor, ceil, neg, sqrt, copysign -> i32.trunc_f32_s
    cases.append((
        "f32_math_ops_and_copysign",
        single_fn("f32ops", [], [I32],
            f32_const(-3.7) + bytes([0x8B, 0x8E]) +  # floor(abs(-3.7)) = 3.0
            f32_const(-3.7) + bytes([0x8D, 0x8C]) +  # neg(ceil(-3.7)) = 3.0
            bytes([0x92]) +                          # 6.0
            f32_const(3.0) + bytes([0x92, 0x91]) +   # sqrt(9.0) = 3.0
            f32_const(-1.0) + bytes([0x98]) +        # copysign(3.0, -1.0) = -3.0
            bytes([0xA8]),                           # i32.trunc_f32_s = -3
        ),
        "f32ops", [], "-3", False,
    ))

    # 15. f64 hypot + nearest ties-to-even -> i32.trunc_f64_s
    cases.append((
        "f64_hypot_and_nearest_ties_even",
        single_fn("f64ops", [], [I32],
            f64_const(3.0) + f64_const(3.0) + bytes([0xA2]) +
            f64_const(4.0) + f64_const(4.0) + bytes([0xA2]) +
            bytes([0xA0, 0x9F]) +                    # sqrt(25.0) = 5.0
            f64_const(2.5) + bytes([0x9E, 0xA0]) +   # + nearest(2.5)=2.0 -> 7.0
            f64_const(3.5) + bytes([0x9E, 0xA0]) +   # + nearest(3.5)=4.0 -> 11.0
            bytes([0xAA]),                           # i32.trunc_f64_s = 11
        ),
        "f64ops", [], "11", False,
    ))

    # 16. f64 promote_f32, div, comparisons, and trunc_f64_s
    cases.append((
        "f64_promote_compare_trunc",
        single_fn("f64cmp", [], [I32],
            f32_const(1.5) + bytes([0xBB]) +         # promote 1.5 -> f64
            f64_const(2.25) + bytes([0xA0]) +        # 3.75
            f64_const(0.25) + bytes([0xA3]) +        # 3.75 / 0.25 = 15.0
            f64_const(15.0) + bytes([0x61]) +        # f64.eq -> 1
            f64_const(-42.9) + bytes([0xAA]) +       # trunc(-42.9) = -42
            bytes([0x6A]),                           # -41
        ),
        "f64cmp", [], "-41", False,
    ))

    # 17. Nested if/else (clamp x to [lo, hi])
    cases.append((
        "control_nested_if_else",
        single_fn("clamp", [I32, I32, I32], [I32], bytes([
            0x20, 0, 0x20, 1, 0x48,  # x < lo
            0x04, I32,
            0x20, 1,                 # lo
            0x05,
            0x20, 0, 0x20, 2, 0x4A,  # x > hi
            0x04, I32,
            0x20, 2,                 # hi
            0x05,
            0x20, 0,                 # x
            0x0B,
            0x0B,
        ])),
        "clamp", [150, 10, 100], "100", False,
    ))

    # 18. Iterative loop factorial (10! == 3628800)
    # locals: 0=n, 1=acc, 2=i
    cases.append((
        "control_loop_iter_factorial",
        single_fn("fact_iter", [I32], [I32], bytes([
            0x41, 1, 0x21, 1,        # acc = 1
            0x41, 2, 0x21, 2,        # i = 2
            0x02, VOID,              # block $exit
            0x03, VOID,              #   loop $cont
            0x20, 2, 0x20, 0, 0x4A,  #     i > n
            0x0D, 1,                 #     br_if $exit
            0x20, 1, 0x20, 2, 0x6C,  #     acc * i
            0x21, 1,                 #     acc = ...
            0x20, 2, 0x41, 1, 0x6A,  #     i + 1
            0x22, 2, 0x1A,           #     local.tee 2; drop
            0x0C, 0,                 #     br $cont
            0x0B,
            0x0B,
            0x20, 1,
        ]), locals_decl=[(2, I32)]),
        "fact_iter", [10], "3628800", False,
    ))

    # 19. Iterative loop Fibonacci (fib(20) == 6765)
    # locals: 0=n, 1=a, 2=b, 3=tmp, 4=i
    cases.append((
        "control_loop_iter_fibonacci",
        single_fn("fib_iter", [I32], [I32], bytes([
            0x41, 0, 0x21, 1,        # a = 0
            0x41, 1, 0x21, 2,        # b = 1
            0x41, 0, 0x21, 4,        # i = 0
            0x02, VOID,
            0x03, VOID,
            0x20, 4, 0x20, 0, 0x4E,  # i >= n
            0x0D, 1,
            0x20, 1, 0x20, 2, 0x6A,  # tmp = a + b
            0x21, 3,
            0x20, 2, 0x21, 1,        # a = b
            0x20, 3, 0x21, 2,        # b = tmp
            0x20, 4, 0x41, 1, 0x6A, 0x21, 4,
            0x0C, 0,
            0x0B,
            0x0B,
            0x20, 1,
        ]), locals_decl=[(4, I32)]),
        "fib_iter", [20], "6765", False,
    ))

    # 20. br_table switch dispatch (case match)
    br_table_ops = bytes([
        0x02, I32,
        0x02, VOID,
        0x02, VOID,
        0x02, VOID,
        0x02, VOID,
        0x20, 0,
        0x0E, 3, 0, 1, 2, 3,  # br_table [0,1,2] default=3
        0x0B,
        0x41, 10, 0x0C, 3,
        0x0B,
        0x41, 20, 0x0C, 2,
        0x0B,
        0x41, 30, 0x0C, 1,
        0x0B,
    ]) + i32_const(99) + bytes([0x0B])
    br_table_wasm = single_fn("sw", [I32], [I32], br_table_ops)
    cases.append(("control_br_table_case", br_table_wasm, "sw", [2], "30", False))

    # 21. br_table switch dispatch (default fallback for out-of-range index)
    cases.append(("control_br_table_default", br_table_wasm, "sw", [42], "99", False))

    # 22. Recursive call Fibonacci (fib(14) == 377)
    cases.append((
        "control_recursive_call_fib",
        single_fn("fib", [I32], [I32], bytes([
            0x20, 0, 0x41, 2, 0x48,  # n < 2
            0x04, I32,
            0x20, 0,
            0x05,
            0x20, 0, 0x41, 1, 0x6B, 0x10, 0,
            0x20, 0, 0x41, 2, 0x6B, 0x10, 0,
            0x6A,
            0x0B,
        ])),
        "fib", [14], "377", False,
    ))

    # 23. Multi-function helper calls + early return
    cases.append((
        "control_multi_fn_helper_call",
        build_module(
            types=[([I32], [I32]), ([I32, I32], [I32])],
            funcs=[0, 1],
            exports=[("sum_sq", 0x00, 1)],
            bodies=[
                # func 0: sq(x) = x * x
                ([], bytes([0x20, 0, 0x20, 0, 0x6C])),
                # func 1: sum_sq(a, b) = sq(a) + sq(b)
                ([], bytes([0x20, 0, 0x10, 0, 0x20, 1, 0x10, 0, 0x6A, 0x0F, 0x00])),
            ],
        ),
        "sum_sq", [5, 12], "169", False,
    ))

    # 24. Parametric select + drop
    cases.append((
        "parametric_select_and_drop",
        single_fn("sel", [I32, I32, I32], [I32], bytes([
            0x41, 77, 0x1A,          # i32.const 77; drop
            0x20, 0, 0x20, 1, 0x20, 2, 0x1B,  # select(a, b, c)
            0x20, 0, 0x20, 1, 0x41, 0, 0x1B,  # select(a, b, 0) -> b
            0x6A,                    # a + b when c != 0
        ])),
        "sel", [17, 25, 1], "42", False,
    ))

    # 25. Linear memory load/store + active data segment + sub-width load8_s
    cases.append((
        "linear_memory_load_store_data",
        single_fn(
            "mem_test", [I32], [I32],
            # store (arg0) at addr 104, load32 at addr 100 offset=4, add load8_s at addr 19 (0xFE == -2)
            i32_const(104) + bytes([0x20, 0, 0x36, 2, 0]) +
            i32_const(100) + bytes([0x28, 2, 4]) +
            i32_const(19) + bytes([0x2C, 0, 0]) +
            bytes([0x6A]),
            memories=[bytes([0x01, 1, 2])],
            data_segments=[bytes([0x00]) + i32_const(16) + bytes([0x0B, 4, 0x48, 0x69, 0x21, 0xFE])],
        ),
        "mem_test", [500], "498", False,
    ))

    # 26. memory.size & memory.grow + access grown page
    cases.append((
        "linear_memory_size_and_grow",
        single_fn(
            "grow_rw", [I32], [I32],
            # grow by 2 pages (old=1 -> new=3), write arg0 at byte 131072 (page 2), return old*1000 + new*100 + loaded
            bytes([0x41, 2, 0x40, 0, 0x21, 1]) +           # local 1 = old size (1)
            i32_const(131072) + bytes([0x20, 0, 0x36, 2, 0]) +
            bytes([0x20, 1]) + i32_const(1000) + bytes([0x6C]) +
            bytes([0x3F, 0]) + i32_const(100) + bytes([0x6C, 0x6A]) +
            i32_const(131072) + bytes([0x28, 2, 0, 0x6A]),
            locals_decl=[(1, I32)],
            memories=[bytes([0x01, 1, 4])],
        ),
        "grow_rw", [42], "1342", False,
    ))

    # 27. Mutable globals + start function automatic execution
    cases.append((
        "globals_mutable_and_start",
        build_module(
            types=[([], []), ([I32], [I32])],
            funcs=[0, 1],
            globals_list=[bytes([I32, 0x01]) + i32_const(10) + bytes([0x0B])],
            exports=[("add_g", 0x00, 1)],
            start_idx=0,
            bodies=[
                # start: global 0 = 40
                ([], i32_const(40) + bytes([0x24, 0])),
                # add_g(x): global 0 += x; return global 0
                ([], bytes([0x23, 0, 0x20, 0, 0x6A, 0x24, 0, 0x23, 0])),
            ],
        ),
        "add_g", [2], "42", False,
    ))

    # 28. call_indirect via table & element section
    indirect_wasm = build_module(
        types=[([I32], [I32]), ([I32, I32], [I32])],
        funcs=[0, 0, 1],
        tables=[bytes([0x70, 0x00, 3])],
        exports=[("dispatch", 0x00, 2)],
        elements=[bytes([0x00, 0x41, 0x00, 0x0B, 2, 0, 1])],
        bodies=[
            # func 0: x * 2
            ([], bytes([0x20, 0, 0x41, 2, 0x6C])),
            # func 1: x * x
            ([], bytes([0x20, 0, 0x20, 0, 0x6C])),
            # func 2: dispatch(x, idx) -> call_indirect type 0
            ([], bytes([0x20, 0, 0x20, 1, 0x11, 0, 0])),
        ],
    )
    cases.append(("call_indirect_table_dispatch", indirect_wasm, "dispatch", [9, 1], "81", False))

    # 29. Trap: i32.div_s by zero MUST fail with non-zero exit
    cases.append((
        "trap_i32_div_by_zero",
        single_fn("div0", [I32, I32], [I32], bytes([0x20, 0, 0x20, 1, 0x6D])),
        "div0", [10, 0], None, True,
    ))

    # 30. Trap: i32.div_s signed overflow (INT32_MIN / -1) MUST fail
    cases.append((
        "trap_i32_div_overflow",
        single_fn("divov", [I32, I32], [I32], bytes([0x20, 0, 0x20, 1, 0x6D])),
        "divov", [-2147483648, -1], None, True,
    ))

    # 31. Trap: out-of-bounds linear memory load MUST fail
    cases.append((
        "trap_oob_memory_load",
        single_fn(
            "oob", [I32], [I32],
            bytes([0x20, 0, 0x28, 2, 0]),
            memories=[bytes([0x01, 1, 1])],
        ),
        "oob", [65536], None, True,
    ))

    # 32. Trap: unreachable & uninitialized call_indirect table slot
    cases.append((
        "trap_unreachable",
        single_fn("boom", [], [], bytes([0x00])),
        "boom", [], None, True,
    ))
    cases.append((
        "trap_call_indirect_uninit",
        indirect_wasm,
        "dispatch", [9, 2], None, True,
    ))

    # 33. Memory sub-width loads: i32.load8_u, i32.load16_s, i32.load16_u
    cases.append((
        "mem_i32_load8_u_load16_s_u",
        single_fn(
            "m8_16", [], [I32],
            # data at addr 0: [0xFF, 0x80, 0x7F, 0x01]
            # load8_u(0)=255, load16_s(0)=0x80FF=-32513, load16_u(2)=0x017F=383
            # sum = 255 + (-32513) + 383 = -31875
            i32_const(0) + bytes([0x2D, 0, 0]) +
            i32_const(0) + bytes([0x2E, 1, 0, 0x6A]) +
            i32_const(2) + bytes([0x2F, 1, 0, 0x6A]),
            memories=[bytes([0x01, 1, 1])],
            data_segments=[bytes([0x00]) + i32_const(0) + bytes([0x0B, 4, 0xFF, 0x80, 0x7F, 0x01])],
        ),
        "m8_16", [], "-31875", False,
    ))

    # 34. i64 linear memory store/load and sub-width store8/16/32 + load8_s/8_u/16_u/32_u
    cases.append((
        "mem_i64_load_store_subwidth",
        single_fn(
            "m64", [], [I64],
            # store full i64 at 0, store8(0xFE) at 16, store16(0x1234) at 24, store32(0xFFFFFFFF) at 32
            i32_const(0) + i64_const(10000000000) + bytes([0x37, 3, 0]) +
            i32_const(16) + i64_const(0xFE) + bytes([0x3C, 0, 0]) +
            i32_const(24) + i64_const(0x1234) + bytes([0x3D, 1, 0]) +
            i32_const(32) + i64_const(0xFFFFFFFF) + bytes([0x3E, 2, 0]) +
            # load64(0) + load8_s(16)=-2 + load8_u(16)=254 + load16_u(24)=4660 + load32_u(32)=4294967295
            i32_const(0) + bytes([0x29, 3, 0]) +
            i32_const(16) + bytes([0x30, 0, 0, 0x7C]) +
            i32_const(16) + bytes([0x31, 0, 0, 0x7C]) +
            i32_const(24) + bytes([0x33, 1, 0, 0x7C]) +
            i32_const(32) + bytes([0x35, 2, 0, 0x7C]),
            memories=[bytes([0x01, 1, 1])],
        ),
        "m64", [], str(10000000000 - 2 + 254 + 0x1234 + 0xFFFFFFFF), False,
    ))

    # 35. f32 & f64 memory store/load
    cases.append((
        "mem_f32_f64_load_store",
        single_fn(
            "mf", [], [I32],
            i32_const(0) + f32_const(12.5) + bytes([0x38, 2, 0]) +
            i32_const(8) + f64_const(29.5) + bytes([0x39, 3, 0]) +
            i32_const(0) + bytes([0x2A, 2, 0, 0xBB]) +  # f64.promote_f32(load_f32(0))
            i32_const(8) + bytes([0x2B, 3, 0, 0xA0, 0xAA]),  # + load_f64(8) -> i32.trunc_f64_s = 42
            memories=[bytes([0x01, 1, 1])],
        ),
        "mf", [], "42", False,
    ))

    # 36. memory.grow exceeding max pages returns -1 and preserves size
    cases.append((
        "mem_grow_past_max_neg1",
        single_fn(
            "grow_fail", [], [I32],
            bytes([0x41, 5, 0x40, 0]) +   # memory.grow(5) -> -1
            bytes([0x3F, 0]) +            # memory.size -> 1
            bytes([0x41, 10, 0x6C, 0x6A]),  # -1 + 10 = 9
            memories=[bytes([0x01, 1, 2])],
        ),
        "grow_fail", [], "9", False,
    ))

    # 37. Multiple active data segments in linear memory
    cases.append((
        "mem_multi_data_segments",
        single_fn(
            "multi_data", [], [I32],
            i32_const(0) + bytes([0x2D, 0, 0]) +
            i32_const(64) + bytes([0x2D, 0, 0, 0x6A]) +
            i32_const(65) + bytes([0x2D, 0, 0, 0x6A]),
            memories=[bytes([0x01, 1, 1])],
            data_segments=[
                bytes([0x00]) + i32_const(0) + bytes([0x0B, 2, 10, 20]),
                bytes([0x00]) + i32_const(64) + bytes([0x0B, 2, 12, 20]),
            ],
        ),
        "multi_data", [], "42", False,
    ))

    # 38. i64 mutable & f64 immutable globals shared across functions
    cases.append((
        "globals_i64_f64_multi_fn",
        build_module(
            types=[([], []), ([], [I64])],
            funcs=[0, 1],
            globals_list=[
                bytes([I64, 0x01]) + i64_const(100) + bytes([0x0B]),
                bytes([F64, 0x00]) + f64_const(2.5) + bytes([0x0B]),
            ],
            exports=[("run", 0x00, 1)],
            bodies=[
                # func 0: g0 = g0 * 10
                ([], bytes([0x23, 0]) + i64_const(10) + bytes([0x7E, 0x24, 0])),
                # func 1: call 0; return g0 + i64.trunc_f64_s(g1 * 4.0) = 1000 + 10 = 1010
                ([], bytes([0x10, 0, 0x23, 0, 0x23, 1]) + f64_const(4.0) + bytes([0xA2, 0xB0, 0x7C])),
            ],
        ),
        "run", [], "1010", False,
    ))

    # 39. Nested block returning i32 via br_if and br with value
    cases.append((
        "control_block_value_br_if",
        single_fn("bv", [I32], [I32], bytes([
            0x02, I32,              # block $out (result i32)
            0x02, I32,              #   block $in (result i32)
            0x41, 42,               #     push 42
            0x20, 0,                #     cond = arg0
            0x0D, 1,                #     br_if $out (returns 42 if arg0 != 0)
            0x1A,                   #     drop 42
            0x41, 7,                #     push 7
            0x0C, 0,                #     br $in (returns 7)
            0x0B,                   #   end $in
            0x41, 1, 0x6A,          #   + 1 -> 8
            0x0B,                   # end $out
        ])),
        "bv", [1], "42", False,
    ))

    # 40. Loop with br_if continue summing odd numbers 1..19 == 100
    # locals: 0=i, 1=sum
    cases.append((
        "control_loop_br_if_odd_sum",
        single_fn("odd_sum", [], [I32], bytes([
            0x41, 1, 0x21, 0,        # i = 1
            0x41, 0, 0x21, 1,        # sum = 0
            0x03, VOID,              # loop $L
            0x20, 1, 0x20, 0, 0x6A, 0x21, 1,  # sum += i
            0x20, 0, 0x41, 2, 0x6A, 0x22, 0,  # i += 2 (tee)
            0x41, 20, 0x48,          # i < 20
            0x0D, 0,                 # br_if $L
            0x0B,
            0x20, 1,
        ]), locals_decl=[(2, I32)]),
        "odd_sum", [], "100", False,
    ))

    # 41. if without else (void block type)
    cases.append((
        "control_if_without_else",
        single_fn("if_no_else", [I32], [I32], bytes([
            0x41, 10, 0x21, 1,       # local 1 = 10
            0x20, 0,                 # if (arg0)
            0x04, VOID,
            0x41, 42, 0x21, 1,       #   local 1 = 42
            0x0B,
            0x20, 1,
        ]), locals_decl=[(1, I32)]),
        "if_no_else", [0], "10", False,
    ))

    # 42. Early return from deeply nested blocks
    cases.append((
        "control_early_return_deep",
        single_fn("early", [I32], [I32], bytes([
            0x02, VOID,
            0x02, VOID,
            0x20, 0, 0x41, 5, 0x4A,  # arg0 > 5
            0x04, VOID,
        ]) + i32_const(99) + bytes([
            0x0F,                    # return 99
            0x0B,
            0x0B,
            0x0B,
            0x41, 1,
        ])),
        "early", [10], "99", False,
    ))

    # 43. Multi-value block using explicit type index () -> (i32, i32)
    cases.append((
        "control_multi_value_block",
        build_module(
            types=[([], [I32]), ([], [I32, I32])],
            funcs=[0],
            exports=[("mv", 0x00, 0)],
            bodies=[([], bytes([
                0x02, 1,             # block (type 1: () -> (i32, i32))
                0x41, 19,
                0x41, 23,
                0x0B,
                0x6A,                # i32.add -> 42
            ]))],
        ),
        "mv", [], "42", False,
    ))

    # 44. call_indirect across 4 table slots (add, sub, mul, xor)
    multi_indirect_wasm = build_module(
        types=[([I32, I32], [I32]), ([I32, I32, I32], [I32]), ([I32], [I32])],
        funcs=[0, 0, 0, 0, 1, 2],
        tables=[bytes([0x70, 0x00, 5])],
        exports=[("op", 0x00, 4), ("bad_sig", 0x00, 5)],
        elements=[bytes([0x00, 0x41, 0x00, 0x0B, 5, 0, 1, 2, 3, 5])],
        bodies=[
            ([], bytes([0x20, 0, 0x20, 1, 0x6A])),  # 0: add
            ([], bytes([0x20, 0, 0x20, 1, 0x6B])),  # 1: sub
            ([], bytes([0x20, 0, 0x20, 1, 0x6C])),  # 2: mul
            ([], bytes([0x20, 0, 0x20, 1, 0x73])),  # 3: xor
            # 4: op(a, b, idx) -> call_indirect type 0
            ([], bytes([0x20, 0, 0x20, 1, 0x20, 2, 0x11, 0, 0])),
            # 5: bad_sig(x) -> x (type 2: (i32)->(i32), placed at table slot 4)
            ([], bytes([0x20, 0])),
        ],
    )
    cases.append(("call_indirect_multi_slot_mul", multi_indirect_wasm, "op", [6, 7, 2], "42", False))
    cases.append(("call_indirect_multi_slot_xor", multi_indirect_wasm, "op", [0x3F, 0x15, 3], "42", False))
    cases.append(("trap_call_indirect_type_mismatch", multi_indirect_wasm, "op", [6, 7, 4], None, True))
    cases.append(("trap_call_indirect_oob_index", multi_indirect_wasm, "op", [6, 7, 99], None, True))

    # 48. i64 div_s, rem_s, div_u, rem_u
    cases.append((
        "i64_div_rem_signed_unsigned",
        single_fn("dr64", [], [I64],
            i64_const(-100) + i64_const(7) + bytes([0x7F]) +   # -14
            i64_const(-100) + i64_const(7) + bytes([0x81, 0x7C]) +  # + (-2) = -16
            i64_const(100) + i64_const(9) + bytes([0x80, 0x7C]) +   # + 11 = -5
            i64_const(100) + i64_const(9) + bytes([0x82, 0x7C]),    # + 1 = -4
        ),
        "dr64", [], "-4", False,
    ))

    # 49. i64 rotl, rotr, shl, shr_u
    cases.append((
        "i64_rotl_rotr_shifts",
        single_fn("rot64", [], [I64],
            i64_const(1) + i64_const(63) + bytes([0x86]) +    # 1 << 63 (sign bit)
            i64_const(1) + bytes([0x89]) +                    # rotl(..., 1) = 1
            i64_const(1) + bytes([0x8A]) +                    # rotr(1, 1) = 1 << 63
            i64_const(60) + bytes([0x88]),                    # shr_u(..., 60) = 8
        ),
        "rot64", [], "8", False,
    ))

    # 50. i64 comparisons (eqz, eq, ne, lt_s, lt_u, gt_s, gt_u, le_s, ge_u)
    cases.append((
        "i64_comparisons_suite",
        single_fn("cmp64", [], [I32],
            i64_const(0) + bytes([0x50]) +                            # eqz(0)=1
            i64_const(-1) + i64_const(1) + bytes([0x53, 0x6A]) +      # (-1 <s 1)=1 -> 2
            i64_const(-1) + i64_const(1) + bytes([0x56, 0x6A]) +      # (-1 >u 1)=1 -> 3
            i64_const(5) + i64_const(5) + bytes([0x51, 0x6A]) +       # (5 == 5)=1 -> 4
            i64_const(5) + i64_const(6) + bytes([0x52, 0x6A]) +       # (5 != 6)=1 -> 5
            i64_const(-5) + i64_const(-5) + bytes([0x57, 0x6A]) +     # (-5 <=s -5)=1 -> 6
            i64_const(-1) + i64_const(0) + bytes([0x5A, 0x6A]),       # (-1 >=u 0)=1 -> 7
        ),
        "cmp64", [], "7", False,
    ))

    # 51. i64 sign-extension ops: extend8_s, extend16_s, extend32_s
    cases.append((
        "i64_sign_extend_8_16_32",
        single_fn("sext64", [], [I64],
            i64_const(0xFF) + bytes([0xC2]) +                 # -1
            i64_const(0x8000) + bytes([0xC3, 0x7C]) +         # -32768 -> -32769
            i64_const(0x80000000) + bytes([0xC4, 0x7C]),      # -2147483648 -> -2147516417
        ),
        "sext64", [], str(-1 - 32768 - 2147483648), False,
    ))

    # 52. f32/f64 min, max, demote, and bit reinterpret roundtrips
    cases.append((
        "float_min_max_demote_reinterpret",
        single_fn("freint", [], [I32],
            f32_const(3.5) + f32_const(7.5) + bytes([0x96]) +  # f32.min = 3.5
            f64_const(10.5) + bytes([0xB6]) +                  # f32.demote_f64(10.5) = 10.5
            bytes([0x97]) +                                    # f32.max(3.5, 10.5) = 10.5
            bytes([0xBC, 0xBE]) +                              # i32.reinterpret_f32 -> f32.reinterpret_i32
            bytes([0xBB]) +                                    # f64.promote_f32 -> 10.5
            bytes([0xBD, 0xBF]) +                              # i64.reinterpret_f64 -> f64.reinterpret_i64
            f64_const(31.5) + bytes([0xA0, 0xAA]),             # + 31.5 = 42.0 -> i32 42
        ),
        "freint", [], "42", False,
    ))

    # 53. Trap: i64.div_s by zero
    cases.append((
        "trap_i64_div_by_zero",
        single_fn("d0_64", [], [I64], i64_const(100) + i64_const(0) + bytes([0x7F])),
        "d0_64", [], None, True,
    ))

    # 54. Trap: i64.div_s signed overflow (INT64_MIN / -1)
    cases.append((
        "trap_i64_div_overflow",
        single_fn("dov_64", [], [I64], i64_const(-(1 << 63)) + i64_const(-1) + bytes([0x7F])),
        "dov_64", [], None, True,
    ))

    # 55. Trap: i32.trunc_f64_s on NaN
    cases.append((
        "trap_trunc_f64_nan",
        single_fn("tnan", [], [I32], f64_const(float("nan")) + bytes([0xAA])),
        "tnan", [], None, True,
    ))

    # 56. Trap: i32.trunc_f64_s overflow (1e20)
    cases.append((
        "trap_trunc_f64_overflow",
        single_fn("tovf", [], [I32], f64_const(1e20) + bytes([0xAA])),
        "tovf", [], None, True,
    ))

    # --- Negative Binary Decode & Static Validation Rejection Tests ---
    # 57. Invalid magic header
    cases.append(("invalid_bad_magic", b"\x00BAD\x01\x00\x00\x00", "f", [], None, True))

    # 58. Unsupported version (2)
    cases.append(("invalid_bad_version", b"\x00asm\x02\x00\x00\x00", "f", [], None, True))

    # 59. Sections out of order (Export section 7 before Function section 3)
    bad_order = (
        b"\x00asm\x01\x00\x00\x00"
        + encode_section(1, encode_vec([encode_functype([], [])]))
        + encode_section(7, encode_vec([encode_name("f") + bytes([0x00, 0])]))
        + encode_section(3, encode_vec([uleb(0)]))
        + encode_section(10, encode_vec([encode_body([], b"")]))
    )
    cases.append(("invalid_section_order", bad_order, "f", [], None, True))

    # 60. Duplicate export name
    dup_export = build_module(
        types=[([], [I32])],
        funcs=[0],
        exports=[("dup", 0x00, 0), ("dup", 0x00, 0)],
        bodies=[([], i32_const(1))],
    )
    cases.append(("invalid_duplicate_export", dup_export, "dup", [], None, True))

    # 61. Operand stack underflow (function declares result i32 but body is empty)
    underflow = single_fn("u", [], [I32], b"")
    cases.append(("invalid_stack_underflow", underflow, "u", [], None, True))

    # 62. Operand type mismatch (function declares result i32 but returns i64)
    type_mismatch = single_fn("tm", [], [I32], i64_const(1))
    cases.append(("invalid_type_mismatch", type_mismatch, "tm", [], None, True))

    # 63. Mutation of immutable global via global.set
    imm_global_set = single_fn(
        "ig", [], [],
        i32_const(5) + bytes([0x24, 0]),
        globals_list=[bytes([I32, 0x00]) + i32_const(1) + bytes([0x0B])],
    )
    cases.append(("invalid_immutable_global_set", imm_global_set, "ig", [], None, True))

    # 64. Memory limits min > max
    bad_mem_limits = single_fn("bm", [], [], b"", memories=[bytes([0x01, 4, 2])])
    cases.append(("invalid_memory_min_gt_max", bad_mem_limits, "bm", [], None, True))

    # 65. Start function with non-empty signature
    bad_start = build_module(
        types=[([I32], [I32])],
        funcs=[0],
        exports=[("s", 0x00, 0)],
        start_idx=0,
        bodies=[([], bytes([0x20, 0]))],
    )
    cases.append(("invalid_start_non_empty_sig", bad_start, "s", [1], None, True))

    return cases


def build_js_wasm_cases() -> list[tuple[str, str, str]]:
    """
    Live end-to-end JS `WebAssembly` API interop tests executed via `crimson-cli js`
    using freshly assembled Wasm 1.0 binary bytecode.
    Each case: (name, js_source, expected_stdout)
    """
    def js_bytes(bs: bytes) -> str:
        return "new Uint8Array([" + ",".join(str(b) for b in bs) + "])"

    add_wasm = single_fn("add", [I32, I32], [I32], bytes([0x20, 0, 0x20, 1, 0x6A]))
    fib_wasm = single_fn("fib", [I32], [I32], bytes([
        0x20, 0, 0x41, 2, 0x48,
        0x04, I32,
        0x20, 0,
        0x05,
        0x20, 0, 0x41, 1, 0x6B, 0x10, 0,
        0x20, 0, 0x41, 2, 0x6B, 0x10, 0,
        0x6A,
        0x0B,
    ]))
    mem_wasm = build_module(
        types=[([I32, I32], [I32]), ([I32], [I32])],
        funcs=[0, 1],
        memories=[bytes([0x01, 1, 4])],
        exports=[("memory", 0x02, 0), ("sum_pair", 0x00, 0), ("grow_and_tag", 0x00, 1)],
        bodies=[
            # sum_pair(a_off, b_off): load32(a_off) + load32(b_off)
            ([], bytes([0x20, 0, 0x28, 2, 0, 0x20, 1, 0x28, 2, 0, 0x6A])),
            # grow_and_tag(delta): old = memory.grow(delta); store32(65536, 777); return old
            ([], bytes([0x20, 0, 0x40, 0]) + i32_const(65536) + i32_const(777) + bytes([0x36, 2, 0])),
        ],
    )
    host_wasm = build_module(
        types=[([I32, I32], [I32]), ([I32], [I32])],
        imports=[encode_name("env") + encode_name("combine") + bytes([0x00, 0])],
        funcs=[1],
        exports=[("run", 0x00, 1)],
        bodies=[
            # run(x): combine(x, x + 1) + combine(x + 2, 5)
            ([], bytes([
                0x20, 0, 0x20, 0, 0x41, 1, 0x6A, 0x10, 0,
                0x20, 0, 0x41, 2, 0x6A, 0x41, 5, 0x10, 0,
                0x6A,
            ])),
        ],
    )
    i64_wasm = single_fn("mul_add64", [I64, I64, I64], [I64], bytes([0x20, 0, 0x20, 1, 0x7E, 0x20, 2, 0x7C]))
    f64_wasm = single_fn("dist", [F64, F64], [F64], bytes([
        0x20, 0, 0x20, 0, 0xA2, 0x20, 1, 0x20, 1, 0xA2, 0xA0, 0x9F,
    ]))
    div_wasm = single_fn("div", [I32, I32], [I32], bytes([0x20, 0, 0x20, 1, 0x6D]))
    underflow_wasm = single_fn("bad", [], [I32], b"")

    return [
        (
            "js_wasm_instantiate_add",
            f"WebAssembly.instantiate({js_bytes(add_wasm)}).then(r => console.log(r.instance.exports.add(19, 23)));",
            "42",
        ),
        (
            "js_wasm_instantiate_fib",
            f"WebAssembly.instantiate({js_bytes(fib_wasm)}).then(r => console.log(r.instance.exports.fib(14)));",
            "377",
        ),
        (
            "js_wasm_memory_rw_grow",
            (
                f"WebAssembly.instantiate({js_bytes(mem_wasm)}).then(({{instance}}) => {{"
                " const v1 = new Int32Array(instance.exports.memory.buffer);"
                " v1[0] = 17; v1[1] = 25;"
                " const s = instance.exports.sum_pair(0, 4);"
                " const old = instance.exports.grow_and_tag(1);"
                " const v2 = new Int32Array(instance.exports.memory.buffer);"
                " console.log(`${s}:${old}:${instance.exports.memory.buffer.byteLength}:${v2[16384]}`);"
                "});"
            ),
            "42:1:131072:777",
        ),
        (
            "js_wasm_host_import_callback",
            (
                f"WebAssembly.instantiate({js_bytes(host_wasm)}, {{env: {{combine: (a, b) => a * 10 + b}}}})"
                ".then(({instance}) => console.log(instance.exports.run(3)));"
            ),
            "89",
        ),
        (
            "js_wasm_i64_bigint_interop",
            (
                f"WebAssembly.instantiate({js_bytes(i64_wasm)})"
                ".then(({instance}) => console.log(instance.exports.mul_add64(1000000n, 1000000n, 42n).toString()));"
            ),
            "1000000000042",
        ),
        (
            "js_wasm_f64_math_interop",
            (
                f"WebAssembly.instantiate({js_bytes(f64_wasm)})"
                ".then(({instance}) => console.log(instance.exports.dist(5, 12)));"
            ),
            "13",
        ),
        (
            "js_wasm_runtime_trap_error",
            (
                f"WebAssembly.instantiate({js_bytes(div_wasm)}).then(({{instance}}) => {{"
                " try { instance.exports.div(10, 0); console.log('no-trap'); }"
                " catch (e) { console.log((e instanceof WebAssembly.RuntimeError) + ':' + e.name); }"
                "});"
            ),
            "true:RuntimeError",
        ),
        (
            "js_wasm_validate_and_compile_err",
            (
                f"const bad = {js_bytes(underflow_wasm)};"
                " const v1 = WebAssembly.validate(bad);"
                " let ce = '';"
                " try { new WebAssembly.Module(bad); } catch (e) { ce = e.name; }"
                " console.log(`${v1}:${ce}`);"
            ),
            "false:CompileError",
        ),
    ]


def run_wasm_case(cli_path: Path, wasm_bytes: bytes, fn_name: str, args: list[int], timeout_s: float = 5.0) -> tuple[int, str, str]:
    with tempfile.NamedTemporaryFile("wb", suffix=".wasm", delete=False) as tf:
        tf.write(wasm_bytes)
        p = tf.name
    try:
        cmd = [str(cli_path), "wasm", p, fn_name] + [str(a) for a in args]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)
        return res.returncode, res.stdout.strip(), res.stderr.strip()
    except subprocess.TimeoutExpired:
        return 124, "", "TIMEOUT"
    finally:
        try:
            os.unlink(p)
        except OSError:
            pass


def run_js_wasm_case(cli_path: Path, js_code: str, timeout_s: float = 5.0) -> tuple[int, str, str]:
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
        tf.write(js_code)
        p = tf.name
    try:
        res = subprocess.run([str(cli_path), "js", p], capture_output=True, text=True, timeout=timeout_s)
        return res.returncode, res.stdout.strip(), res.stderr.strip()
    except subprocess.TimeoutExpired:
        return 124, "", "TIMEOUT"
    finally:
        try:
            os.unlink(p)
        except OSError:
            pass


def main() -> int:
    ap = argparse.ArgumentParser(description="Crimson WebAssembly 1.0 conformance runner")
    ap.add_argument("--cli", default="", help="Path to crimson-cli binary")
    ap.add_argument("--self-check", action="store_true", help="Run built-in Wasm 1.0 binary conformance suite")
    ap.add_argument("--timeout", type=float, default=5.0, help="Per-test timeout seconds")
    ap.add_argument("--json-out", default="", help="Optional path to save JSON report")
    args = ap.parse_args()

    cli_path = resolve_cli(args.cli)
    if not cli_path.exists():
        print(f"Missing {cli_path}. Build with: blood build apps/crimson-cli --release -o bin/crimson-cli", file=sys.stderr)
        return 2

    if not args.self_check:
        print("Pass --self-check to execute the built-in WebAssembly 1.0 binary conformance suite.")
        return 0

    cases = build_wasm_cases()
    js_cases = build_js_wasm_cases()
    total = len(cases) + len(js_cases)
    passed = 0
    failures = []
    for name, wasm_bytes, fn_name, call_args, expected, expect_trap in cases:
        rc, out, err = run_wasm_case(cli_path, wasm_bytes, fn_name, call_args, timeout_s=args.timeout)
        if expect_trap:
            ok = rc != 0
            detail = f"rc={rc} stderr={err!r}"
        else:
            ok = (rc == 0) and (out == expected)
            detail = f"got={out!r} (expected {expected!r})"
        print(f"[{'PASS' if ok else 'FAIL'}] {name:34s} -> {detail}")
        if ok:
            passed += 1
        else:
            failures.append({"name": name, "rc": rc, "got": out, "expected": expected, "expect_trap": expect_trap, "stderr": err})

    for name, js_code, expected in js_cases:
        rc, out, err = run_js_wasm_case(cli_path, js_code, timeout_s=args.timeout)
        lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
        ok = (rc == 0) and (out == expected or expected in lines)
        detail = f"got={lines!r} (expected {expected!r})"
        print(f"[{'PASS' if ok else 'FAIL'}] {name:34s} -> {detail}")
        if ok:
            passed += 1
        else:
            failures.append({"name": name, "rc": rc, "got": lines, "expected": expected, "stderr": err})

    print(f"\nWasm 1.0 self-check: {passed}/{total} passed")
    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps({
            "suite": "wasm-spec-self-check",
            "passed": passed,
            "total": total,
            "failures": failures,
        }, indent=2))
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
