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
# 32 WebAssembly 1.0 Self-Check Conformance Vectors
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

    return cases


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
        print(f"[{'PASS' if ok else 'FAIL'}] {name:32s} -> {detail}")
        if ok:
            passed += 1
        else:
            failures.append({"name": name, "rc": rc, "got": out, "expected": expected, "expect_trap": expect_trap, "stderr": err})

    print(f"\nWasm 1.0 self-check: {passed}/{len(cases)} passed")
    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps({
            "suite": "wasm-spec-self-check",
            "passed": passed,
            "total": len(cases),
            "failures": failures,
        }, indent=2))
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())
