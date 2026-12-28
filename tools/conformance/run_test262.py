#!/usr/bin/env python3
"""
Crimson TC39 Test262 Conformance Runner.

Usage:
  python3 tools/conformance/run_test262.py --self-check
  python3 tools/conformance/run_test262.py --suite vendor/test262 --filter language/expressions --limit 500 --jobs 8
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CLI = ROOT / "bin" / "crimson-cli"


def resolve_cli(explicit: str = "") -> Path:
    if explicit:
        return Path(explicit)
    env_cli = os.environ.get("CRIMSON_CLI", "").strip()
    if env_cli:
        return Path(env_cli)
    if DEFAULT_CLI.exists():
        return DEFAULT_CLI
    # Worktree fallback: locate main repo's bin/crimson-cli if running inside a git worktree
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


CLI = DEFAULT_CLI

SELF_CHECK_CASES = [
    # --- Closures, Scope & Functions ---
    ("closures_let_loop", "const fns = []; for (let i = 0; i < 20; i++) fns.push(() => i * i); fns[9]()", "81"),
    ("closure_counter_state", "function make(n){ return () => ++n; } const c = make(10); c(); c(); c()", "13"),
    ("default_params_expr", "function f(a, b = a * 3, c = b + 1) { return a + b + c; } f(4)", "29"),
    ("arrow_lexical_this", "const obj = { v: 15, getFn() { return (x) => this.v + x; } }; obj.getFn()(27)", "42"),
    ("higher_order_compose", "const comp = (f, g) => x => f(g(x)); const fn = comp(x => x * 2, x => x + 5); fn(16)", "42"),
    ("iife_block_shadow", "let x = 1; const r = (() => { let x = 5; { let x = 9; } return x; })(); x * 10 + r", "15"),

    # --- Classes & Inheritance ---
    ("class_extends_super", "class A{constructor(x){this.x=x} f(){return this.x}} class B extends A{constructor(x){super(x*2)} f(){return super.f()+1}} new B(10).f()", "21"),
    ("class_static_getter_setter", "class C { static factor = 3; constructor(v){ this._v = v; } get val(){ return this._v * C.factor; } set val(x){ this._v = x + 1; } } const c = new C(2); c.val = 6; c.val", "21"),
    ("class_private_field", "class Box { #secret = 10; add(x) { this.#secret += x; return this.#secret; } } new Box().add(32)", "42"),
    ("error_subclass", "class HttpErr extends Error { constructor(code, m){ super(m); this.code = code; } } const e = new HttpErr(404, 'nope'); (e instanceof Error) && (e instanceof HttpErr) && e.code === 404", "true"),

    # --- Destructuring, Rest & Spread ---
    ("destructuring_nested_rest", "const {a, b: [c, ...rest]} = {a: 1, b: [2, 3, 4]}; a + c + rest.length", "5"),
    ("destructuring_defaults_rename", "const { x: px = 10, y: py = 20 } = { x: 7 }; px + py", "27"),
    ("destructuring_param", "function area({w, h = 5}) { return w * h; } area({w: 8})", "40"),
    ("spread_array_concat", "const a = [1, 2]; const b = [0, ...a, 3, ...[4, 5]]; b.join('-')", "0-1-2-3-4-5"),
    ("spread_object_override", "const base = {a: 1, b: 2}; const merged = {...base, b: 9, c: 3}; `${merged.a}:${merged.b}:${merged.c}`", "1:9:3"),
    ("rest_args_sum", "function sum(first, ...nums) { return nums.reduce((acc, n) => acc + n, first); } sum(10, 5, 15, 12)", "42"),

    # --- Optional Chaining, Nullish & Logical Assignment ---
    ("optional_nullish", "const o = {a: null}; (o?.a?.b ?? 'ok') + ':' + (o?.missing?.() ?? 7)", "ok:7"),
    ("optional_index_call", "const o = { arr: [10, 20], fn: (x) => x + 1 }; (o?.arr?.[1] ?? 0) + (o?.fn?.(21) ?? 0)", "42"),
    ("nullish_keeps_falsy", "(0 ?? 99) + ':' + ('' ?? 'x') + ':' + (false ?? true) + ':' + (undefined ?? 7)", "0::false:7"),
    ("logical_assignment", "let a = null, b = 0, c = 5; a ??= 10; b ||= 20; c &&= 30; a + b + c", "60"),

    # --- Template Literals ---
    ("template_literal_expr", "const name = 'Crimson'; const n = 6; `${name} v0.${n}.0 -> ${n * 7}`", "Crimson v0.6.0 -> 42"),
    ("template_literal_nested", "const a = 3, b = 4; `outer:${`(${a}+${b}=${a + b})`}`", "outer:(3+4=7)"),

    # --- Array ES2023/2025 ---
    ("array_map_filter_reduce", "[1, 2, 3, 4, 5, 6].filter(x => x % 2 === 0).map(x => x * x).reduce((a, b) => a + b, 0)", "56"),
    ("array_flat_flatmap", "[[1, [2, 3]], [4]].flat(2).flatMap(x => [x, x * 10]).join(',')", "1,10,2,20,3,30,4,40"),
    ("array_find_last", "const xs = [{id:1,v:5},{id:2,v:9},{id:3,v:9}]; xs.findLast(x => x.v === 9).id + ':' + xs.findLastIndex(x => x.v === 9)", "3:2"),
    ("array_to_sorted_immutable", "const a = [3, 1, 4, 2]; const b = a.toSorted((x, y) => x - y); a.join('') + '/' + b.join('')", "3142/1234"),
    ("array_to_reversed_immutable", "const a = [1, 2, 3]; const b = a.toReversed(); a.join('') + '/' + b.join('')", "123/321"),
    ("array_to_spliced_immutable", "const a = [1, 2, 3, 4]; const b = a.toSpliced(1, 2, 9, 8); a.join('') + '/' + b.join('')", "1234/1984"),
    ("array_with_immutable", "const a = [10, 20, 30]; const b = a.with(-1, 99); a.join(',') + '/' + b.join(',')", "10,20,30/10,20,99"),
    ("array_at_from", "Array.from({length: 5}, (_, i) => i * 2).at(-2)", "6"),

    # --- Object & Prototypes ---
    ("object_keys_values_entries", "const o = {a: 1, b: 2, c: 3}; Object.keys(o).join('') + ':' + Object.values(o).reduce((x,y)=>x+y,0) + ':' + Object.entries(o).length", "abc:6:3"),
    ("object_assign_hasown", "const o = Object.assign({a: 1}, {b: 2}); Object.hasOwn(o, 'b') && !Object.hasOwn(o, 'toString')", "true"),
    ("object_from_entries", "const o = Object.fromEntries([['k1', 10], ['k2', 32]]); o.k1 + o.k2", "42"),
    ("object_group_by", "const g = Object.groupBy([1, 2, 3, 4, 5], n => n % 2 === 0 ? 'even' : 'odd'); g.even.join(',') + '|' + g.odd.join(',')", "2,4|1,3,5"),
    ("for_in_proto", "const p = {a: 1}; const c = Object.create(p); c.b = 2; const ks = []; for (let k in c) ks.push(k); ks.join(',')", "b,a"),

    # --- String ---
    ("string_replace_all_pad", "'a-b-c'.replaceAll('-', '_').padStart(8, '0')", "000a_b_c"),
    ("string_trim_split_slice", "'  alpha,beta,gamma  '.trim().split(',').map(s => s.slice(0, 2)).join(':')", "al:be:ga"),
    ("string_match_all", "[...'a1b22c333'.matchAll(/([a-z])(\\d+)/g)].map(m => m[1] + '=' + m[2]).join(';')", "a=1;b=22;c=333"),
    ("string_starts_ends_repeat", "'crimson'.startsWith('cri') && 'crimson'.endsWith('son') && 'ab'.repeat(3) === 'ababab'", "true"),

    # --- RegExp ---
    ("regexp_capture_replace", "'foo-123-bar'.replace(/([a-z]+)-(\\d+)/g, '$2:$1')", "123:foo-bar"),
    ("regexp_named_groups", "const m = '2026-12-27'.match(/(?<y>\\d{4})-(?<m>\\d{2})-(?<d>\\d{2})/); `${m.groups.d}/${m.groups.m}/${m.groups.y}`", "27/12/2026"),
    ("regexp_backreference", "/^([a-z]+)-\\1$/.test('echo-echo') && !/^([a-z]+)-\\1$/.test('echo-diff')", "true"),
    ("regexp_lookahead", "'10px 20em 30px'.match(/\\d+(?=px)/g).join(',')", "10,30"),
    ("regexp_neg_lookahead_flags", "/^crimson/i.test('CRIMSON') && 'a1 b2 c3'.match(/[a-z](?!2)/g).join('') === 'ac'", "true"),

    # --- Map & Set ---
    ("map_set_iter", "const m = new Map([['k', 10]]); m.set('k', m.get('k') + 5); const s = new Set([1,1,2,3]); m.get('k') + s.size", "18"),
    ("map_entries_delete", "const m = new Map([['a', 1], ['b', 2], ['c', 3]]); m.delete('b'); [...m.entries()].map(([k, v]) => k + v).join(',')", "a1,c3"),
    ("set_membership_spread", "const s = new Set(['x', 'y', 'x', 'z']); s.delete('y'); s.has('z') + ':' + [...s].join('')", "true:xz"),

    # --- Promises & Async/Await ---
    ("async_await_promise", "(async () => { const a = await Promise.resolve(19); const b = await Promise.resolve(23); console.log(a + b); })();", "42"),
    ("promise_all", "Promise.all([Promise.resolve(2), Promise.resolve(5)]).then(a => console.log(a.join('+')));", "2+5"),
    ("promise_reject_catch_finally", "let fin = 0; Promise.reject('boom').catch(e => e + '!').finally(() => { fin = 1; }).then(v => console.log(v + ':' + fin));", "boom!:1"),
    ("promise_race", "Promise.race([Promise.resolve('first'), Promise.resolve('second')]).then(v => console.log(v));", "first"),
    ("promise_all_settled", "Promise.allSettled([Promise.resolve(1), Promise.reject('no')]).then(rs => console.log(rs.map(r => r.status).join(',')));", "fulfilled,rejected"),
    ("promise_any", "Promise.any([Promise.reject('e1'), Promise.resolve('winner'), Promise.resolve('late')]).then(v => console.log(v));", "winner"),
    ("promise_with_resolvers", "const {promise, resolve} = Promise.withResolvers(); resolve(42); promise.then(v => console.log('pwr:' + v));", "pwr:42"),

    # --- JSON ---
    ("json_stringify_replacer_indent", "JSON.stringify({a: 1, b: 2, c: 3}, ['a', 'c'], 2).replace(/\\n/g, '|')", "{|  \"a\": 1,|  \"c\": 3|}"),
    ("json_stringify_replacer_fn", "JSON.stringify({a: 2, b: 3, skip: 9}, (k, v) => k === 'skip' ? undefined : (typeof v === 'number' ? v * 10 : v))", "{\"a\":20,\"b\":30}"),
    ("json_parse_nested_roundtrip", "const o = JSON.parse('{\"x\":10,\"arr\":[true,null,\"hi\"],\"nested\":{\"y\":32}}'); `${o.x + o.nested.y}:${o.arr[0]}:${o.arr[1]}:${o.arr[2]}`", "42:true:null:hi"),

    # --- URL, URLSearchParams & structuredClone ---
    ("url_parse_components", "const u = new URL('https://example.com:8443/docs/api?lang=en&v=6#top'); `${u.protocol}|${u.hostname}|${u.port}|${u.pathname}|${u.hash}`", "https:|example.com|8443|/docs/api|#top"),
    ("url_search_params", "const p = new URLSearchParams('a=1&b=2'); p.append('c', '3'); p.set('a', '9'); p.delete('b'); p.toString()", "a=9&c=3"),
    ("structured_clone_deep", "const src = {a: 1, nested: [10, 20]}; const cp = structuredClone(src); cp.nested.push(30); src.nested.length + ':' + cp.nested.length", "2:3"),

    # --- BigInt & Symbol ---
    ("bigint_large_arith", "(100000000000000000000n * 2n + 42n).toString()", "200000000000000000042"),
    ("symbol_unique_and_for", "const s1 = Symbol('id'); const s2 = Symbol('id'); const o = {[s1]: 42}; (s1 !== s2) && (Symbol.for('k') === Symbol.for('k')) && o[s1] === 42", "true"),

    # --- Proxy & Reflect ---
    ("proxy_get_set_reflect", "const target = {a: 10}; const p = new Proxy(target, { get(t, k) { return k in t ? Reflect.get(t, k) * 2 : -1; }, set(t, k, v) { return Reflect.set(t, k, v + 1); } }); p.b = 5; `${p.a}:${p.b}:${p.missing}`", "20:12:-1"),
    ("proxy_has_and_reflect_apply", "const p = new Proxy({x: 1}, { has(t, k) { return k === 'magic' || Reflect.has(t, k); } }); ('magic' in p) && ('x' in p) && !('nope' in p) && Reflect.apply((a, b) => a + b, null, [20, 22]) === 42", "true"),

    # --- Control Flow, Exceptions, Generators & Iterators ---
    ("try_catch_finally_order", "const log = []; try { log.push('t'); throw new Error('x'); } catch (e) { log.push('c:' + e.message); } finally { log.push('f'); } log.join('>')", "t>c:x>f"),
    ("switch_fallthrough_default", "function f(n){ let s=''; switch(n){ case 1: s+='a'; case 2: s+='b'; break; default: s+='z'; } return s; } f(1) + ':' + f(2) + ':' + f(9)", "ab:b:z"),
    ("generator_yield_star", "function* sub(){ yield 2; yield 3; } function* gen(){ yield 1; yield* sub(); yield 4; } [...gen()].join(',')", "1,2,3,4"),
    ("custom_iterator_for_of", "const range = { [Symbol.iterator]() { let i = 1; return { next() { return i <= 4 ? {value: i++, done: false} : {done: true}; } }; } }; let s = 0; for (const v of range) s += v; s", "10"),
    ("array_some_every_includes", "const a = [2, 4, 6]; a.every(x => x % 2 === 0) && a.some(x => x > 5) && a.includes(4) && !a.includes(5)", "true"),
    ("object_is_and_math_spread", "Object.is(NaN, NaN) && !Object.is(+0, -0) && Math.max(...[3, 9, 2]) + Math.min(...[7, 4, 8]) === 13", "true"),

    # --- ES2025 Set Methods ---
    ("set_es2025_union", "[...new Set([1, 2, 3]).union(new Set([3, 4, 5]))].join(',')", "1,2,3,4,5"),
    ("set_es2025_intersection", "[...new Set([1, 2, 3, 4]).intersection(new Set([2, 4, 6]))].join(',')", "2,4"),
    ("set_es2025_difference", "[...new Set([1, 2, 3, 4]).difference(new Set([2, 4]))].join(',')", "1,3"),
    ("set_es2025_symmetric_difference", "[...new Set([1, 2, 3]).symmetricDifference(new Set([2, 3, 4]))].join(',')", "1,4"),
    ("set_es2025_is_subset_of", "new Set([1, 2]).isSubsetOf(new Set([1, 2, 3])) + ':' + new Set([1, 4]).isSubsetOf(new Set([1, 2, 3]))", "true:false"),
    ("set_es2025_is_superset_of", "new Set([1, 2, 3]).isSupersetOf(new Set([2, 3])) + ':' + new Set([1, 2]).isSupersetOf(new Set([1, 2, 3]))", "true:false"),
    ("set_es2025_is_disjoint_from", "new Set([1, 2]).isDisjointFrom(new Set([3, 4])) + ':' + new Set([1, 2]).isDisjointFrom(new Set([2, 3]))", "true:false"),
    ("set_es2025_empty_edge_cases", "new Set().isSubsetOf(new Set([1])) && new Set().isDisjointFrom(new Set([1])) && new Set([1, 2]).difference(new Set([1, 2])).size === 0", "true"),

    # --- Date API ---
    ("date_utc_epoch_ms", "Date.UTC(2026, 0, 15, 12, 30, 0)", "1768480200000"),
    ("date_parse_iso_z", "Date.parse('2026-01-15T12:30:00.000Z') === Date.UTC(2026, 0, 15, 12, 30, 0)", "true"),
    ("date_to_iso_string", "new Date(Date.UTC(2026, 0, 15, 12, 30, 0)).toISOString()", "2026-01-15T12:30:00.000Z"),
    ("date_utc_getters", "const d = new Date(Date.UTC(2026, 5, 15, 8, 9, 10)); `${d.getUTCFullYear()}-${d.getUTCMonth()}-${d.getUTCDate()}-${d.getUTCHours()}-${d.getUTCMinutes()}-${d.getUTCSeconds()}`", "2026-5-15-8-9-10"),
    ("date_get_time_and_valueof", "const d = new Date(1700000000000); d.getTime() === 1700000000000 && d.valueOf() === 1700000000000", "true"),
    ("date_leap_year_utc", "new Date(Date.UTC(2024, 1, 29, 0, 0, 0)).toISOString()", "2024-02-29T00:00:00.000Z"),

    # --- Intl.NumberFormat ---
    ("intl_number_format_decimal", "new Intl.NumberFormat('en-US').format(1234567.89)", "1,234,567.89"),
    ("intl_number_format_currency_usd", "new Intl.NumberFormat('en-US', {style: 'currency', currency: 'USD'}).format(1234.5)", "$1,234.50"),
    ("intl_number_format_percent", "new Intl.NumberFormat('en-US', {style: 'percent'}).format(0.42)", "42%"),
    ("intl_number_format_no_grouping", "new Intl.NumberFormat('en-US', {useGrouping: false}).format(123456)", "123456"),
    ("intl_number_format_negative", "new Intl.NumberFormat('en-US').format(-9876.5)", "-9,876.5"),

    # --- Base64 (atob / btoa) & performance.now ---
    ("btoa_atob_roundtrip", "btoa('Crimson!') + ':' + atob(btoa('Crimson!'))", "Q3JpbXNvbiE=:Crimson!"),
    ("btoa_padding_variants", "btoa('a') + '|' + btoa('ab') + '|' + btoa('abc')", "YQ==|YWI=|YWJj"),
    ("atob_decode_padded", "atob('SGVsbG8gV29ybGQh')", "Hello World!"),
    ("performance_now_monotonic", "const t0 = performance.now(); const t1 = performance.now(); (typeof t0 === 'number') && t0 >= 0 && t1 >= t0", "true"),

    # --- TypedArrays, ArrayBuffer & DataView ---
    ("typed_array_uint8_wrap", "const a = new Uint8Array([0, 127, 255, 256, -1]); `${a[0]},${a[1]},${a[2]},${a[3]},${a[4]}:${a.byteLength}`", "0,127,255,0,255:5"),
    ("typed_array_int32_signed", "const a = new Int32Array([-5, 0, 42, 2147483647]); `${a[0]},${a[2]},${a[3]}:${a.BYTES_PER_ELEMENT}:${a.byteLength}`", "-5,42,2147483647:4:16"),
    ("typed_array_float64_math", "const a = new Float64Array([1.5, 2.25, -0.75]); (a[0] + a[1] + a[2]) + ':' + a.BYTES_PER_ELEMENT", "3:8"),
    ("typed_array_uint16_buffer", "const ab = new ArrayBuffer(8); const u16 = new Uint16Array(ab); u16[0] = 0x1234; u16[3] = 0xABCD; `${u16.length}:${u16[0]}:${u16[3]}`", "4:4660:43981"),
    ("typed_array_subarray_shares_mem", "const a = new Uint8Array([10, 20, 30, 40, 50]); const s = a.subarray(1, 4); s[0] = 99; `${a[1]}:${s.length}:${s[2]}`", "99:3:40"),
    ("dataview_big_endian_int32", "const ab = new ArrayBuffer(8); const dv = new DataView(ab); dv.setInt32(0, 0x12345678, false); `${dv.getUint8(0).toString(16)}:${dv.getUint8(3).toString(16)}:${dv.getInt32(0, false)}`", "12:78:305419896"),
    ("dataview_little_endian_int32", "const ab = new ArrayBuffer(8); const dv = new DataView(ab); dv.setInt32(0, 0x12345678, true); `${dv.getUint8(0).toString(16)}:${dv.getUint8(3).toString(16)}:${dv.getInt32(0, true)}`", "78:12:305419896"),
    ("dataview_float64_roundtrip", "const ab = new ArrayBuffer(16); const dv = new DataView(ab); dv.setFloat64(8, 3.25, true); dv.getFloat64(8, true)", "3.25"),
    ("arraybuffer_byte_length", "const ab = new ArrayBuffer(32); ab.byteLength + ':' + (new Uint8Array(ab).length)", "32:32"),

    # --- BigInt Bitwise, Shifts, Comparisons & Powers ---
    ("bigint_bitwise_and_or_xor", "((0xFFn & 0x0Fn) | (0xF0n ^ 0xA0n)).toString(16)", "5f"),
    ("bigint_shifts_left_right", "((1n << 40n) >> 30n).toString()", "1024"),
    ("bigint_power_large", "(2n ** 64n).toString()", "18446744073709551616"),
    ("bigint_negative_div_mod_not", "`${(-17n) / 5n}:${(-17n) % 5n}:${~5n}`", "-3:-2:-6"),
    ("bigint_comparisons_mixed", "(10n > 2n) && (10n >= 10n) && (-5n < 0n) && (0n === -0n) && (10n !== 11n)", "true"),
    ("bigint_constructor_typeof", "typeof 42n + ':' + (BigInt(123) + BigInt('877')).toString()", "bigint:1000"),

    # --- WeakMap & WeakSet ---
    ("weakmap_set_get_has_delete", "const wm = new WeakMap(); const k1 = {id:1}, k2 = {id:2}; wm.set(k1, 'a'); wm.set(k2, 'b'); const r = `${wm.has(k1)}:${wm.get(k1)}:${wm.get(k2)}`; wm.delete(k1); `${r}:${wm.has(k1)}:${wm.get(k1)}`", "true:a:b:false:undefined"),
    ("weakmap_overwrite_value", "const wm = new WeakMap(); const k = {}; wm.set(k, 10); wm.set(k, 42); wm.get(k)", "42"),
    ("weakset_add_has_delete", "const ws = new WeakSet(); const a = {}, b = {}; ws.add(a); const r1 = `${ws.has(a)}:${ws.has(b)}`; ws.delete(a); `${r1}:${ws.has(a)}`", "true:false:false"),

    # --- Promise Combinators Edge Cases ---
    ("promise_all_settled_values_reasons", "Promise.allSettled([Promise.resolve(10), Promise.reject('err')]).then(r => console.log(r[0].value + ':' + r[1].reason));", "10:err"),
    ("promise_any_all_rejected_aggregate", "Promise.any([Promise.reject('e1'), Promise.reject('e2')]).catch(e => console.log(e.name + ':' + e.errors.length));", "AggregateError:2"),
    ("promise_race_reject_wins", "Promise.race([Promise.reject('fast-err'), Promise.resolve('ok')]).catch(e => console.log('caught:' + e));", "caught:fast-err"),
    ("promise_with_resolvers_reject", "const {promise, reject} = Promise.withResolvers(); reject('fail'); promise.catch(e => console.log('rej:' + e));", "rej:fail"),
    ("promise_chaining_transform", "Promise.resolve(3).then(x => x * 4).then(x => x + 30).then(v => console.log(v));", "42"),
    ("async_try_catch_rejected_await", "(async () => { try { await Promise.reject('oops'); } catch (e) { console.log('async:' + e); } })();", "async:oops"),

    # --- Object Property Descriptors, Freeze & Seal ---
    ("object_define_property_descriptor", "const o = {}; Object.defineProperty(o, 'x', {value: 42, writable: false, enumerable: true, configurable: true}); const d = Object.getOwnPropertyDescriptor(o, 'x'); `${o.x}:${d.writable}:${d.enumerable}:${d.configurable}`", "42:false:true:true"),
    ("object_define_property_getter_setter", "const o = { _n: 5 }; Object.defineProperty(o, 'n', { get() { return this._n * 2; }, set(v) { this._n = v + 1; } }); o.n = 20; o.n", "42"),
    ("object_freeze_is_frozen", "const o = Object.freeze({a: 1, b: 2}); Object.isFrozen(o) && o.a === 1 && o.b === 2", "true"),
    ("object_seal_is_sealed", "const o = Object.seal({a: 1, b: 2}); o.a = 9; Object.isSealed(o) + ':' + o.a", "true:9"),
    ("object_get_own_property_names", "Object.getOwnPropertyNames({z: 1, a: 2, m: 3}).sort().join(',')", "a,m,z"),
    ("object_prototype_chain_lookup", "const gp = {a: 10}; const p = Object.create(gp); p.b = 20; const c = Object.create(p); c.c = 12; c.a + c.b + c.c", "42"),

    # --- Array Edge Cases ---
    ("array_find_index_hit_and_miss", "const a = [10, 20, 30, 40]; a.findIndex(x => x > 25) + ':' + a.findIndex(x => x > 99)", "2:-1"),
    ("array_fill_range_and_negative", "[1, 2, 3, 4, 5].fill(9, 1, 4).join(',') + '|' + [1, 2, 3, 4].fill(0, -2).join(',')", "1,9,9,9,5|1,2,0,0"),
    ("array_copy_within_basic", "[1, 2, 3, 4, 5].copyWithin(0, 3).join(',')", "4,5,3,4,5"),
    ("array_copy_within_overlapping", "[1, 2, 3, 4, 5].copyWithin(1, 0, 3).join(',')", "1,1,2,3,5"),
    ("array_splice_insert_remove", "const a = [1, 2, 3, 4, 5]; const rm = a.splice(1, 2, 8, 9, 10); a.join(',') + '|' + rm.join(',')", "1,8,9,10,4,5|2,3"),
    ("array_splice_negative_start", "const a = ['a', 'b', 'c', 'd']; const rm = a.splice(-2, 1, 'X'); a.join('') + ':' + rm.join('')", "abXd:c"),
    ("array_slice_negative_indices", "[10, 20, 30, 40, 50].slice(1, -1).join(',') + '|' + [10, 20, 30].slice(-2).join(',')", "20,30,40|20,30"),
    ("array_index_of_last_index_of", "const a = [1, 2, 3, 2, 1]; `${a.indexOf(2)}:${a.lastIndexOf(2)}:${a.indexOf(9)}`", "1:3:-1"),
    ("array_sort_numeric_comparator", "[10, 2, 30, 1, 5].sort((a, b) => a - b).join(',')", "1,2,5,10,30"),
    ("array_is_array_checks", "Array.isArray([]) && Array.isArray([1, 2]) && !Array.isArray({}) && !Array.isArray('abc')", "true"),
    ("array_reduce_initial_and_empty", "[10, 20, 12].reduce((a, b) => a + b, 0) + ':' + [].reduce((a, b) => a + b, 7)", "42:7"),
    ("array_concat_and_join", "[1, 2].concat([3, 4], 5).join('-')", "1-2-3-4-5"),

    # --- Number & Math Builtins ---
    ("number_is_finite_is_nan", "`${Number.isFinite(42)}:${Number.isFinite(Infinity)}:${Number.isFinite('42')}:${Number.isNaN(NaN)}:${Number.isNaN('NaN')}`", "true:false:false:true:false"),
    ("number_is_integer_safe", "`${Number.isInteger(4.0)}:${Number.isInteger(4.5)}:${Number.isSafeInteger(9007199254740991)}:${Number.isSafeInteger(9007199254740992)}`", "true:false:true:false"),
    ("number_parse_int_float", "`${Number.parseInt('0xff', 16)}:${Number.parseInt('1010', 2)}:${Number.parseFloat('3.14px')}`", "255:10:3.14"),
    ("number_to_fixed_and_radix", "(3.14159).toFixed(2) + ':' + (255).toString(16) + ':' + (10).toString(2)", "3.14:ff:1010"),
    ("math_trunc_sign_cbrt", "`${Math.trunc(-3.9)}:${Math.trunc(4.8)}:${Math.sign(-42)}:${Math.sign(0)}:${Math.cbrt(27)}`", "-3:4:-1:0:3"),
    ("math_hypot_clz32_imul", "`${Math.hypot(3, 4)}:${Math.clz32(1)}:${Math.clz32(0)}:${Math.imul(0xffffffff, 5)}`", "5:31:32:-5"),
    ("math_log2_log10_pow_sqrt", "`${Math.log2(1024)}:${Math.log10(1000)}:${Math.pow(2, 8)}:${Math.sqrt(81)}`", "10:3:256:9"),
    ("math_floor_ceil_round_abs", "`${Math.floor(-1.2)}:${Math.ceil(-1.2)}:${Math.round(2.5)}:${Math.abs(-19)}`", "-2:-1:3:19"),

    # --- Error Types & Exception Propagation ---
    ("error_builtin_types", "[new Error('e').name, new TypeError('t').name, new RangeError('r').name, new SyntaxError('s').name, new ReferenceError('ref').name].join(',')", "Error,TypeError,RangeError,SyntaxError,ReferenceError"),
    ("error_instanceof_hierarchy", "const te = new TypeError('bad'); const re = new RangeError('oob'); (te instanceof TypeError) && (te instanceof Error) && (re instanceof RangeError) && !(te instanceof RangeError)", "true"),
    ("error_nested_rethrow_finally", "const log = []; try { try { throw new RangeError('deep'); } catch (e) { log.push(e.name); throw new TypeError(e.message); } finally { log.push('f1'); } } catch (e2) { log.push(e2.name + ':' + e2.message); } finally { log.push('f2'); } log.join('|')", "RangeError|f1|TypeError:deep|f2"),

    # --- Closures, Control Flow, Break/Continue & Bitwise ---
    ("closure_mutual_state_encapsulation", "function bank(init){ let b = init; return { dep(x){ b += x; }, wd(x){ b -= x; }, bal(){ return b; } }; } const a = bank(100); a.dep(50); a.wd(30); a.bal()", "120"),
    ("closure_recursive_memoize", "const memo = new Map(); function fib(n){ if (n < 2) return n; if (memo.has(n)) return memo.get(n); const v = fib(n-1) + fib(n-2); memo.set(n, v); return v; } fib(25)", "75025"),
    ("loop_break_continue_filtering", "let s = 0; for (let i = 0; i < 20; i++) { if (i % 2 === 0) continue; if (i > 11) break; s += i; } s", "36"),
    ("while_do_while_nested_break", "let n = 0, total = 0; do { n++; let k = 0; while (k < 10) { k++; if (k === n) break; total += k; } } while (n < 5); total", "20"),
    ("bitwise_all_operators", "`${0b1100 & 0b1010}:${0b1100 | 0b1010}:${0b1100 ^ 0b1010}:${~0}:${-8 >> 1}:${-8 >>> 1}:${1 << 5}`", "8:14:6:-1:-4:2147483644:32"),
    ("bitwise_compound_assignment", "let x = 0x0F; x <<= 4; x |= 0x05; x ^= 0xFF; x &= 0xFF; x", "10"),
    ("ternary_nested_right_assoc", "const f = n => n > 0 ? 'pos' : n < 0 ? 'neg' : 'zero'; `${f(7)}:${f(-5)}:${f(0)}`", "pos:neg:zero"),
    ("for_loop_multi_init_update", "let s = 0; for (let i = 0, j = 10; i < 4; i++, j -= 2) s += i + j; s", "34"),

    # --- Inline-Cache (IC) & Shape Monomorphic/Polymorphic Loop Stress ---
    ("ic_monomorphic_shape_loop_stress", "const pts = []; for (let i = 0; i < 200; i++) pts.push({x: i, y: i * 2}); let s = 0; for (let k = 0; k < 50; k++) { for (let i = 0; i < pts.length; i++) s += pts[i].x + pts[i].y; } s", "2985000"),
    ("ic_polymorphic_shape_loop_stress", "const items = []; for (let i = 0; i < 120; i++) items.push(i % 2 === 0 ? {a: i, b: 1} : {b: 2, a: i, c: 3}); let sum = 0; for (let r = 0; r < 20; r++) { for (let i = 0; i < items.length; i++) sum += items[i].a + items[i].b; } sum", "146400"),
    ("ic_method_dispatch_loop_stress", "class Acc { constructor(v){ this.v = v; } add(x){ this.v += x; return this.v; } } const acc = new Acc(0); for (let i = 1; i <= 500; i++) acc.add(i); acc.v", "125250"),

    # --- WebAssembly JS API (Pure-Blood crimson.wasm <-> crimson.js Bridge) ---
    ("wasm_validate_valid_invalid", "WebAssembly.validate(new Uint8Array([0,97,115,109,1,0,0,0])) && !WebAssembly.validate(new Uint8Array([0,97,115,109,2,0,0,0])) && !WebAssembly.validate(new Uint8Array([1,2,3]))", "true"),
    ("wasm_validate_buffer_and_array", "WebAssembly.validate(new Uint8Array([0,97,115,109,1,0,0,0]).buffer) && WebAssembly.validate([0,97,115,109,1,0,0,0])", "true"),
    ("wasm_module_exports_imports", "const b = new Uint8Array([0,97,115,109,1,0,0,0,1,7,1,96,2,127,127,1,127,3,2,1,0,7,7,1,3,97,100,100,0,0,10,9,1,7,0,32,0,32,1,106,11]); const m = new WebAssembly.Module(b); const ex = WebAssembly.Module.exports(m); `${ex.length}:${ex[0].name}:${ex[0].kind}:${WebAssembly.Module.imports(m).length}`", "1:add:function:0"),
    ("wasm_instance_sync_add", "const b = new Uint8Array([0,97,115,109,1,0,0,0,1,7,1,96,2,127,127,1,127,3,2,1,0,7,7,1,3,97,100,100,0,0,10,9,1,7,0,32,0,32,1,106,11]); const inst = new WebAssembly.Instance(new WebAssembly.Module(b)); inst.exports.add(19, 23)", "42"),
    ("wasm_compile_and_instantiate_mod", "const b = new Uint8Array([0,97,115,109,1,0,0,0,1,7,1,96,2,127,127,1,127,3,2,1,0,7,7,1,3,97,100,100,0,0,10,9,1,7,0,32,0,32,1,106,11]); WebAssembly.compile(b).then(m => WebAssembly.instantiate(m)).then(inst => console.log(inst.exports.add(100, -58)));", "42"),
    ("wasm_instantiate_bytes_result", "const b = new Uint8Array([0,97,115,109,1,0,0,0,1,7,1,96,2,127,127,1,127,3,2,1,0,7,7,1,3,97,100,100,0,0,10,9,1,7,0,32,0,32,1,106,11]); WebAssembly.instantiate(b).then(({module, instance}) => console.log(`${module instanceof WebAssembly.Module}:${instance instanceof WebAssembly.Instance}:${instance.exports.add(7, 35)}`));", "true:true:42"),
    ("wasm_recursive_fib_interop", "const b = new Uint8Array([0,97,115,109,1,0,0,0,1,6,1,96,1,127,1,127,3,2,1,0,7,7,1,3,102,105,98,0,0,10,30,1,28,0,32,0,65,2,72,4,127,32,0,5,32,0,65,1,107,16,0,32,0,65,2,107,16,0,106,11,11]); const inst = new WebAssembly.Instance(new WebAssembly.Module(b)); inst.exports.fib(10)", "55"),
    ("wasm_memory_grow_and_buffer", "const mem = new WebAssembly.Memory({initial: 1, maximum: 4}); const u8 = new Uint8Array(mem.buffer); u8[0] = 77; const old = mem.grow(2); const u8b = new Uint8Array(mem.buffer); `${old}:${mem.buffer.byteLength}:${u8b[0]}`", "1:196608:77"),
    ("wasm_exported_memory_sync", "const b = new Uint8Array([0,97,115,109,1,0,0,0,1,11,2,96,2,127,127,0,96,1,127,1,127,3,3,2,0,1,5,4,1,1,1,4,7,29,3,6,109,101,109,111,114,121,2,0,7,119,114,105,116,101,51,50,0,0,6,114,101,97,100,51,50,0,1,10,19,2,9,0,32,0,32,1,54,2,0,11,7,0,32,0,40,2,0,11]); const inst = new WebAssembly.Instance(new WebAssembly.Module(b)); inst.exports.write32(16, 12345); const view = new Int32Array(inst.exports.memory.buffer); const fromJs = view[4]; view[8] = 9876; `${fromJs}:${inst.exports.read32(32)}`", "12345:9876"),
    ("wasm_host_js_import_callback", "const b = new Uint8Array([0,97,115,109,1,0,0,0,1,6,1,96,1,127,1,127,2,13,1,3,101,110,118,5,115,99,97,108,101,0,0,3,2,1,0,7,7,1,3,114,117,110,0,1,10,11,1,9,0,32,0,16,0,65,2,106,11]); const inst = new WebAssembly.Instance(new WebAssembly.Module(b), {env: {scale: x => x * 10}}); inst.exports.run(4)", "42"),
    ("wasm_i64_bigint_interop", "const b = new Uint8Array([0,97,115,109,1,0,0,0,1,7,1,96,2,126,126,1,126,3,2,1,0,7,9,1,5,97,100,100,54,52,0,0,10,9,1,7,0,32,0,32,1,124,11]); const inst = new WebAssembly.Instance(new WebAssembly.Module(b)); inst.exports.add64(1000000000000n, 42n).toString()", "1000000000042"),
    ("wasm_f64_math_interop", "const b = new Uint8Array([0,97,115,109,1,0,0,0,1,7,1,96,2,124,124,1,124,3,2,1,0,7,7,1,3,104,121,112,0,0,10,16,1,14,0,32,0,32,0,162,32,1,32,1,162,160,159,11]); const inst = new WebAssembly.Instance(new WebAssembly.Module(b)); inst.exports.hyp(3, 4)", "5"),
    ("wasm_global_export_read_write", "const b = new Uint8Array([0,97,115,109,1,0,0,0,1,5,1,96,0,1,127,3,2,1,0,6,6,1,127,1,65,10,11,7,13,2,1,103,3,0,5,103,101,116,95,103,0,0,10,6,1,4,0,35,0,11]); const inst = new WebAssembly.Instance(new WebAssembly.Module(b)); const g0 = inst.exports.g.value; inst.exports.g.value = 99; `${g0}:${inst.exports.get_g()}`", "10:99"),
    ("wasm_error_constructors", "[new WebAssembly.CompileError('c').name, new WebAssembly.LinkError('l').name, new WebAssembly.RuntimeError('r').name].join(',')", "CompileError,LinkError,RuntimeError"),
    ("wasm_runtime_trap_error", "const b = new Uint8Array([0,97,115,109,1,0,0,0,1,7,1,96,2,127,127,1,127,3,2,1,0,7,7,1,3,100,105,118,0,0,10,9,1,7,0,32,0,32,1,109,11]); const inst = new WebAssembly.Instance(new WebAssembly.Module(b)); let name = ''; try { inst.exports.div(10, 0); } catch (e) { name = e.name; } name", "RuntimeError"),

    # --- Shadow DOM & Custom Elements ---
    ("shadow_attach_open_and_host", "const el = document.createElement('div'); const sr = el.attachShadow({mode: 'open'}); `${sr.mode}:${el.shadowRoot === sr}:${sr.host === el}`", "open:true:true"),
    ("shadow_attach_closed_hides_root", "const el = document.createElement('div'); const sr = el.attachShadow({mode: 'closed'}); `${sr.mode}:${el.shadowRoot === null}:${sr.host === el}`", "closed:true:true"),
    ("shadow_innerhtml_queryselector", "const el = document.createElement('div'); const sr = el.attachShadow({mode: 'open'}); sr.innerHTML = '<section><span id=\"lbl\" class=\"hi\">Hello</span></section>'; `${sr.querySelector('.hi').textContent}:${sr.getElementById('lbl').tagName}`", "Hello:SPAN"),
    ("shadow_encapsulation_isolated", "const host = document.createElement('div'); document.body.appendChild(host); const sr = host.attachShadow({mode: 'open'}); sr.innerHTML = '<p id=\"secret\" class=\"inside\">hidden</p>'; `${document.querySelector('.inside')}:${sr.querySelector('.inside').textContent}`", "null:hidden"),
    ("shadow_append_remove_text", "const host = document.createElement('div'); const sr = host.attachShadow({mode: 'open'}); const a = document.createElement('span'); a.textContent = 'A'; const b = document.createElement('span'); b.textContent = 'B'; sr.appendChild(a); sr.appendChild(b); sr.removeChild(a); sr.textContent", "B"),
    ("shadow_duplicate_attach_throws", "const el = document.createElement('div'); el.attachShadow({mode: 'open'}); let threw = false; try { el.attachShadow({mode: 'open'}); } catch (e) { threw = true; } threw", "true"),
    ("custom_elements_define_lifecycle", "const log = []; class MyBadge extends HTMLElement { connectedCallback(){ log.push('conn:' + this.tagName); } } customElements.define('my-badge', MyBadge); const el = document.createElement('my-badge'); document.body.appendChild(el); `${customElements.get('my-badge') === MyBadge}:${el instanceof MyBadge}:${log.join(',')}`", "true:true:conn:MY-BADGE"),
    ("custom_elements_when_defined", "customElements.whenDefined('x-late').then(ctor => console.log('def:' + (typeof ctor))); class XLate extends HTMLElement {} customElements.define('x-late', XLate);", "def:function"),
    ("custom_elements_attr_changed", "const log = []; class XWatch extends HTMLElement { static observedAttributes = ['data-v']; attributeChangedCallback(n, o, v){ log.push(`${n}:${o}->${v}`); } } customElements.define('x-watch', XWatch); const el = document.createElement('x-watch'); el.setAttribute('data-v', '1'); el.setAttribute('data-v', '2'); log.join('|')", "data-v:null->1|data-v:1->2"),
    ("custom_elements_invalid_name", "let ok = false; try { customElements.define('nohyphen', class extends HTMLElement {}); } catch (e) { ok = true; } ok", "true"),

    # --- IndexedDB & WebSocket ---
    ("idb_open_upgrade_put_get", "const req = indexedDB.open('appdb', 1); req.onupgradeneeded = e => { e.target.result.createObjectStore('items', {keyPath: 'id'}); }; req.onsuccess = e => { const db = e.target.result; const tx = db.transaction('items', 'readwrite'); const st = tx.objectStore('items'); st.put({id: 'k1', v: 42}); const g = st.get('k1'); g.onsuccess = () => console.log('got:' + g.result.v); };", "got:42"),
    ("idb_add_duplicate_constraint", "const req = indexedDB.open('dupdb', 1); req.onupgradeneeded = e => { e.target.result.createObjectStore('s', {keyPath: 'id'}); }; req.onsuccess = e => { const st = e.target.result.transaction('s', 'readwrite').objectStore('s'); st.add({id: 1, v: 'a'}); const r2 = st.add({id: 1, v: 'b'}); r2.onerror = () => console.log(r2.error.name); };", "ConstraintError"),
    ("idb_get_all_and_keys", "const req = indexedDB.open('alldb', 1); req.onupgradeneeded = e => { e.target.result.createObjectStore('s', {keyPath: 'k'}); }; req.onsuccess = e => { const st = e.target.result.transaction('s', 'readwrite').objectStore('s'); st.put({k: 'a', v: 1}); st.put({k: 'b', v: 2}); st.put({k: 'c', v: 3}); const ra = st.getAll(); const rk = st.getAllKeys(); rk.onsuccess = () => console.log(ra.result.length + ':' + rk.result.join(',')); };", "3:a,b,c"),
    ("idb_delete_count_clear", "const req = indexedDB.open('deldb', 1); req.onupgradeneeded = e => { e.target.result.createObjectStore('s', {keyPath: 'k'}); }; req.onsuccess = e => { const st = e.target.result.transaction('s', 'readwrite').objectStore('s'); st.put({k: 'x'}); st.put({k: 'y'}); st.put({k: 'z'}); st.delete('y'); const c1 = st.count(); c1.onsuccess = () => { const n1 = c1.result; st.clear(); const c2 = st.count(); c2.onsuccess = () => console.log(`${n1}:${c2.result}`); }; };", "2:0"),
    ("idb_tx_oncomplete_order", "const log = []; const req = indexedDB.open('txdb', 1); req.onupgradeneeded = e => { e.target.result.createObjectStore('s', {keyPath: 'k'}); }; req.onsuccess = e => { const tx = e.target.result.transaction('s', 'readwrite'); const r = tx.objectStore('s').put({k: 'a', v: 7}); r.onsuccess = () => log.push('put'); tx.oncomplete = () => { log.push('done'); console.log(log.join('>')); }; };", "put>done"),
    ("idb_delete_db_and_databases", "const req = indexedDB.open('tempdb', 1); req.onsuccess = () => { indexedDB.databases().then(list => { const has1 = list.some(d => d.name === 'tempdb'); const del = indexedDB.deleteDatabase('tempdb'); del.onsuccess = () => { indexedDB.databases().then(list2 => { const has2 = list2.some(d => d.name === 'tempdb'); console.log(`${has1}:${has2}`); }); }; }); };", "true:false"),
    ("websocket_constants_and_state", "const ws = new WebSocket('wss://example.com/live', 'chat'); `${WebSocket.CONNECTING}:${WebSocket.OPEN}:${WebSocket.CLOSING}:${WebSocket.CLOSED}:${ws.readyState}:${ws.url}`", "0:1:2:3:0:wss://example.com/live"),
    ("websocket_send_connecting_throws", "const ws = new WebSocket('ws://localhost/s'); let threw = false; try { ws.send('hi'); } catch (e) { threw = true; } threw", "true"),
    ("websocket_invalid_url_throws", "const upgraded = new WebSocket('https://example.com/s').url; let threw = false; try { new WebSocket('ftp://example.com'); } catch (e) { threw = e instanceof SyntaxError; } `${upgraded}:${threw}`", "wss://example.com/s:true"),
    ("websocket_close_state", "const ws = new WebSocket('wss://example.com/s'); ws.close(1000, 'bye'); ws.readyState === WebSocket.CLOSING || ws.readyState === WebSocket.CLOSED", "true"),

    # --- ES2025 Polish (Promise.try, Iterator Helpers, RegExp.escape, Error.isError, Math.sumPrecise, Float16Array) ---
    ("promise_try_sync_value", "Promise.try((a, b) => a + b, 19, 23).then(v => console.log('pt:' + v));", "pt:42"),
    ("promise_try_sync_throw", "Promise.try(() => { throw new Error('kaboom'); }).catch(e => console.log('err:' + e.message));", "err:kaboom"),
    ("promise_try_adopts_promise", "Promise.try(() => Promise.resolve('async-ok')).then(v => console.log(v));", "async-ok"),
    ("iterator_map_filter_take", "Iterator.from([1, 2, 3, 4, 5, 6, 7]).filter(x => x % 2 === 1).map(x => x * 10).take(3).toArray().join(',')", "10,30,50"),
    ("iterator_drop_and_flatmap", "Iterator.from([1, 2, 3, 4]).drop(1).flatMap(x => [x, x * 2]).toArray().join(',')", "2,4,3,6,4,8"),
    ("iterator_reduce_and_find", "const r = Iterator.from([10, 20, 30]).reduce((a, b) => a + b, 0); const f = Iterator.from([3, 7, 12, 15]).find(x => x > 10); `${r}:${f}`", "60:12"),
    ("iterator_some_every_foreach", "const seen = []; Iterator.from([2, 4, 6]).forEach(x => seen.push(x)); `${Iterator.from([2, 4, 6]).every(x => x % 2 === 0)}:${Iterator.from([1, 3, 6]).some(x => x > 5)}:${seen.join('-')}`", "true:true:2-4-6"),
    ("iterator_array_values_lazy", "let calls = 0; const res = [1, 2, 3, 4, 5].values().map(x => { calls++; return x * 2; }).take(2).toArray(); `${res.join(',')}:${calls}`", "2,4:2"),
    ("regexp_escape_specials", "const esc = RegExp.escape('a.b*c+(d)?[e]^$'); new RegExp('^' + esc + '$').test('a.b*c+(d)?[e]^$') && !new RegExp('^' + esc + '$').test('axb*c+(d)?[e]^$')", "true"),
    ("error_is_error_variants", "[Error.isError(new Error('x')), Error.isError(new TypeError('t')), Error.isError(new WebAssembly.RuntimeError('w')), Error.isError({message: 'fake'}), Error.isError(null), Error.isError('str')].join(',')", "true,true,true,false,false,false"),
    ("math_sum_precise_cancellation", "Math.sumPrecise([1e20, 0.1, -1e20])", "0.1"),
    ("math_sum_precise_empty_normal", "Math.sumPrecise([]) + ':' + Math.sumPrecise([1.5, 2.25, 0.25])", "0:4"),
    ("math_f16round_precision", "Math.f16round(1.5) + ':' + Math.f16round(65504) + ':' + Math.f16round(100000)", "1.5:65504:Infinity"),
    ("float16array_basic_values", "const f16 = new Float16Array([1.5, -2.25, 0, 65504]); `${f16.BYTES_PER_ELEMENT}:${f16.byteLength}:${f16[0]}:${f16[1]}:${f16[3]}`", "2:8:1.5:-2.25:65504"),
    ("dataview_float16_endianness", "const ab = new ArrayBuffer(4); const dv = new DataView(ab); dv.setFloat16(0, 1.5, true); dv.setFloat16(2, -2.5, false); `${dv.getFloat16(0, true)}:${dv.getFloat16(2, false)}`", "1.5:-2.5"),

    # --- Web Platform & SPA Globals ---
    ("event_target_custom_event", "const et = new EventTarget(); let got = ''; et.addEventListener('ping', e => { got = e.detail.msg; }); et.dispatchEvent(new CustomEvent('ping', {detail: {msg: 'pong'}})); got", "pong"),
    ("event_target_once_and_remove", "const et = new EventTarget(); let n = 0; const fn = () => { n += 10; }; et.addEventListener('x', () => { n += 1; }, {once: true}); et.addEventListener('x', fn); et.dispatchEvent(new Event('x')); et.removeEventListener('x', fn); et.dispatchEvent(new Event('x')); n", "11"),
    ("abort_controller_signal_reason", "const ac = new AbortController(); let fired = false; ac.signal.addEventListener('abort', () => { fired = true; }); ac.abort('stop'); `${ac.signal.aborted}:${ac.signal.reason}:${fired}`", "true:stop:true"),
    ("abort_signal_any_combines", "const a = new AbortController(); const b = new AbortController(); const c = AbortSignal.any([a.signal, b.signal]); b.abort('boom'); `${c.aborted}:${c.reason}`", "true:boom"),
    ("text_encoder_decoder_utf8", "const enc = new TextEncoder(); const dec = new TextDecoder(); const s = 'Hello café € 🚀'; dec.decode(enc.encode(s)) === s", "true"),
    ("headers_case_insensitive_ops", "const h = new Headers({'Content-Type': 'text/plain'}); h.append('Accept', 'a'); h.append('accept', 'b'); `${h.get('content-type')}|${h.get('ACCEPT')}|${h.has('CONTENT-TYPE')}`", "text/plain|a, b|true"),
    ("form_data_append_set_getall", "const fd = new FormData(); fd.append('k', '1'); fd.append('k', '2'); const a = fd.getAll('k').join(','); fd.set('k', '9'); `${a}|${fd.get('k')}`", "1,2|9"),
    ("request_response_json_clone", "const r = Response.json({ok: 42}, {status: 201}); r.clone().json().then(d => console.log(`${r.status}:${r.ok}:${d.ok}`));", "201:true:42"),
    ("crypto_random_uuid_v4", "/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(crypto.randomUUID())", "true"),
    ("crypto_get_random_values", "const u8 = new Uint8Array(16); const r = crypto.getRandomValues(u8); (r === u8) && Array.from(u8).some(b => b !== 0)", "true"),
    ("queue_microtask_fifo", "const log = []; queueMicrotask(() => log.push('m1')); Promise.resolve().then(() => log.push('p1')); queueMicrotask(() => { log.push('m2'); console.log(log.join(',')); });", "m1,p1,m2"),
    ("storage_local_crud", "localStorage.setItem('k', 'v1'); localStorage.setItem('k2', 'v2'); const out = `${localStorage.getItem('k')}:${localStorage.getItem('k2')}:${localStorage.length}:${localStorage.key(0)}`; localStorage.removeItem('k'); `${out}:${localStorage.getItem('k')}:${localStorage.length}`", "v1:v2:2:k:null:1"),
    ("dom_classlist_and_dataset", "const d = document.createElement('div'); d.classList.add('a', 'b'); d.classList.toggle('a'); d.setAttribute('data-role', 'nav'); `${d.classList.contains('a')}:${d.classList.contains('b')}:${d.getAttribute('data-role')}`", "false:true:nav"),
    ("history_push_replace_state", "history.pushState({p: 1}, '', '/one'); history.replaceState({p: 2}, '', '/two'); `${history.state.p}:${location.pathname}`", "2:/two"),
]


def parse_frontmatter(src: str) -> dict:
    m = re.search(r"/\*---(.*?)---\*/", src, re.S)
    meta = {"negative": None, "includes": [], "flags": []}
    if not m:
        return meta
    block = m.group(1)
    if re.search(r"^\s*negative\s*:", block, re.M):
        nm = re.search(r"type\s*:\s*([A-Za-z0-9_]+)", block)
        meta["negative"] = nm.group(1) if nm else "Error"
    inc = re.search(r"includes\s*:\s*\[([^\]]+)\]", block)
    if inc:
        meta["includes"] = [x.strip().strip("'\"") for x in inc.group(1).split(",") if x.strip()]
    fl = re.search(r"flags\s*:\s*\[([^\]]+)\]", block)
    if fl:
        meta["flags"] = [x.strip().strip("'\"") for x in fl.group(1).split(",") if x.strip()]
    return meta


def run_js_source(code: str, timeout_s: float = 5.0, cli_path: Path | None = None, *, test_host: bool = False) -> tuple[int, str, str]:
    exe = cli_path or CLI
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
        tf.write(code)
        tf_path = tf.name
    try:
        p = subprocess.run([str(exe), "js-test262" if test_host else "js", tf_path], capture_output=True, text=True, timeout=timeout_s)
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except subprocess.TimeoutExpired:
        return 124, "", "TIMEOUT"
    finally:
        try:
            os.unlink(tf_path)
        except OSError:
            pass


def run_test262_file(path: Path, harness_dir: Path, timeout_s: float, cli_path: Path) -> tuple[str, str, str]:
    rel = str(path)
    try:
        src = path.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        return "skip", rel, str(e)
    meta = parse_frontmatter(src)
    flags = set(meta["flags"])
    if "module" in flags:
        return "skip", rel, "module flag"

    prelude_parts = []
    if "raw" not in flags:
        for h in ["assert.js", "sta.js"] + meta["includes"]:
            hp = harness_dir / h
            if hp.exists():
                prelude_parts.append(hp.read_text(encoding="utf-8", errors="replace"))
    if "onlyStrict" in flags:
        prelude_parts.insert(0, '"use strict";')
    full_code = "\n".join(prelude_parts) + "\n" + src

    rc, out, err = run_js_source(full_code, timeout_s=timeout_s, cli_path=cli_path)
    failed = (rc != 0) or ("JS Error:" in out) or ("Error:" in err)
    if meta["negative"]:
        return ("pass" if failed else "fail"), rel, (out or err)[:120]
    return ("pass" if not failed else "fail"), rel, (out or err)[:120]


def main() -> int:
    ap = argparse.ArgumentParser(description="Crimson TC39 Test262 runner")
    ap.add_argument("--cli", default="", help="Path to crimson-cli binary")
    ap.add_argument("--suite", default=str(ROOT / "vendor" / "test262"), help="Path to tc39/test262 checkout")
    ap.add_argument("--filter", default="", help="Substring filter on test paths (e.g. language/expressions)")
    ap.add_argument("--limit", type=int, default=0, help="Max tests to run (0 = all)")
    ap.add_argument("--jobs", type=int, default=max(2, (os.cpu_count() or 4)), help="Parallel workers")
    ap.add_argument("--timeout", type=float, default=4.0, help="Per-test timeout seconds")
    ap.add_argument("--self-check", action="store_true", help="Run built-in ES2025 self-check suite")
    ap.add_argument("--json-out", default="", help="Optional path to save JSON report")
    args = ap.parse_args()

    cli_path = resolve_cli(args.cli)
    if not cli_path.exists():
        print(f"Missing {cli_path}. Build with: blood build apps/crimson-cli --release -o bin/crimson-cli", file=sys.stderr)
        return 2

    if args.self_check:
        passed = 0
        failures = []
        for name, code, expected in SELF_CHECK_CASES:
            rc, out, err = run_js_source(code, timeout_s=args.timeout, cli_path=cli_path)
            lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
            ok = (rc == 0) and (out == expected or expected in lines)
            status = "PASS" if ok else "FAIL"
            print(f"[{status}] {name:30s} -> {lines!r} (expected {expected!r})")
            if ok:
                passed += 1
            else:
                failures.append({"name": name, "expected": expected, "got": lines, "rc": rc, "stderr": err})
        print(f"\nTest262 self-check: {passed}/{len(SELF_CHECK_CASES)} passed")
        if args.json_out:
            out_p = Path(args.json_out)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps({
                "suite": "test262-self-check",
                "passed": passed,
                "total": len(SELF_CHECK_CASES),
                "failures": failures,
            }, indent=2))
        return 0 if passed == len(SELF_CHECK_CASES) else 1

    suite_dir = Path(args.suite)
    test_dir = suite_dir / "test"
    harness_dir = suite_dir / "harness"
    if not test_dir.exists():
        print(f"Test262 suite not found at {suite_dir}.")
        print("Clone it with:\n  git clone --depth 1 https://github.com/tc39/test262.git vendor/test262")
        return 2

    files = sorted(p for p in test_dir.rglob("*.js") if "_FIXTURE" not in p.name)
    if args.filter:
        files = [p for p in files if args.filter in str(p)]
    if args.limit > 0:
        files = files[: args.limit]

    t0 = time.time()
    counts = Counter()
    fail_buckets = Counter()
    samples = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as ex:
        futs = [ex.submit(run_test262_file, p, harness_dir, args.timeout, cli_path) for p in files]
        for fut in concurrent.futures.as_completed(futs):
            status, rel, detail = fut.result()
            counts[status] += 1
            if status == "fail":
                short_rel = str(Path(rel).relative_to(test_dir))
                bucket = "/".join(short_rel.split("/")[:2])
                fail_buckets[bucket] += 1
                if len(samples) < 15:
                    samples.append((short_rel, detail))

    dt = time.time() - t0
    executed = counts["pass"] + counts["fail"]
    pct = (100.0 * counts["pass"] / executed) if executed else 0.0
    print(f"Crimson Test262 Report ({dt:.1f}s, {args.jobs} workers)")
    print(f"  Passed : {counts['pass']} / {executed} ({pct:.2f}%) | Skipped: {counts['skip']}")
    if fail_buckets:
        print("  Top failing buckets:")
        for b, c in fail_buckets.most_common(10):
            print(f"    - {b:36s}: {c} failures")
    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps({
            "passed": counts["pass"],
            "failed": counts["fail"],
            "skipped": counts["skip"],
            "pass_pct": round(pct, 2),
            "elapsed_s": round(dt, 2),
            "top_failures": fail_buckets.most_common(15),
        }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
