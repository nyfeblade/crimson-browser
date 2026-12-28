# Crimson extensions for engine embedders

The policy, runtime bindings, DOM bridge and host are written in Blood. An embedder can omit the host entirely. Ordinary page VMs never receive the extension globals. Extension authors supply a local manifest and JavaScript or CSS resources. [Paper Trail](../examples/paper-trail) is the reference extension.

**Use trusted code and test data only.** Privileged scripts have separate JavaScript heaps but share the application process with web content. Treat an extension with site access as able to read and alter that site's displayed content. Only load a folder that you control. Close and reopen the host to review changes.

## Try Paper Trail

Build the binaries as described in the [quick start](../README.md#quick-start). From the repository root, inspect the request without executing it.

```sh
./bin/crimson-cli extension examples/paper-trail
```

For the desktop test host, open **Extensions**, review each requested permission, choose **Grant access**, then run **Toggle star on this visit**. The tab title changes to `Starred | Visit 1 | Example Domain` on the first visit with an empty profile. Use **Revoke** to withdraw grants or **Disable** to turn the extension off.

```sh
./bin/crimson-browser https://example.org/ --extension examples/paper-trail
```

For an offline test with repeatable inputs, the CLI assigns a synthetic URL to a local fixture. Only use this option with trusted fixtures and disposable profiles.

```sh
profile=$(mktemp -d)
printf '%s' '<!doctype html><title>Example Domain</title><p>Sample</p>' > "$profile/example.html"
./bin/crimson-cli extension examples/paper-trail --grant --action \
  --url https://example.org/ --fixture "$profile/example.html" --profile "$profile"
python3 -B tests/regressions/test_extensions.py
```

## Embedding and lifecycle

1. `crimson.host.ExtensionHost.open` reads each referenced file into a bounded, immutable bundle. Review `name()`, `version()`, `signed()` and `requested()` in host-controlled UI.
2. Call `grant()` only on explicit approval. The reference hosts grant all reviewed permissions together. Every restart requires fresh approval.
3. Create one `crimson.host.ExtensionDocument.new()` per document. Replace it on every navigation, including reloads of the same URL. Call `visit` with a true action flag only for a user gesture in the active document. The background session is shared within one host. The content session belongs to the current document.
4. Call `stop()` and `detach` on each document to revoke access. These discard sessions, pending messages and injected CSS. Already-applied DOM edits may persist until reload. Profile data stays on disk until removed.
5. `crimson.extensions.Registry` checks the extension ID and generation, and requires increasing versions for active updates. A disabled entry may be reinstalled at its current version with fresh grants. This registry is in memory. There is no persistent rollback protection or automatic update service.

## Supported surface

| Feature | Current behavior |
| --- | --- |
| Manifest | Restricted version 3 fields. Local background service worker script, static JS and CSS matches and exclusions, and one toolbar action. |
| Site access | Public HTTP and HTTPS host patterns. Top-level documents only. File, private literal, local and internal schemes are rejected. Match checks are lexical and do not authorize network requests. |
| Timing | The host attaches after page load. It orders matching rules by `document_start`, `document_end`, then `document_idle`. There is no pre-parser injection. |
| Messaging | `browser.runtime.sendMessage`, `runtime.onMessage`, `tabs.sendMessage` and `action.onClicked`. JSON only, within the extension. Promise replies must resolve within the dispatch turn. |
| Tabs | Background `tabs.query` returns the active tab. URL and title require `tabs` or a temporary `activeTab` grant during a click. A content session must also exist for delivery. |
| Storage | `storage.local.get/set/remove/clear` needs `storage`. In memory unless an explicit `--profile DIR` is supplied. The profile contains per-extension JSON in plain text. Never store secrets. |
| Page edits | Title, selected text-by-ID operations, class additions/removals, title, data and ARIA attributes, and static CSS. Unsupported edits, including raw HTML or event attributes, fail the turn. |
| Compatibility | `chrome` aliases the implemented `browser` APIs. No Chrome Web Store packages, popups, cross-extension messaging, direct extension network I/O, or programmatic `scripting` API. The registry reserves `scripting` for host authorization. |

The sample hosts load one extension at a time. Limits include a 64 KiB manifest, 128 distinct assets, 1 MiB per asset, 4 MiB total, 64 selected content scripts, 1 MiB per message, 64 pending messages per VM, eight relay rounds and 10 MiB of storage JSON. The DOM bridge accepts up to 1,024 edits per result.

## Locally signed folders

`crimson-cli extension-payload FOLDER` writes binary signing input to stdout. Sign those exact bytes with an external Ed25519 signer. Place the 64-byte detached signature at `FOLDER/manifest.sig`. Supply the corresponding **32-byte raw public key** through `--extension-key FILE`, outside the folder and from a trusted source. A signed folder without a key, a missing signature with a key, or invalid signatures are rejected. Verification never grants permissions.

The signed bytes start with `Crimson extension v1` and a newline. Each subsequent field has a decimal byte length, a colon and raw bytes. Fields are the original manifest, then path and content for each unique referenced resource in first-declaration order. Binary PNG assets are included. Unsigned storage identity follows the canonical folder path. Signed identity follows the public key and manifest name. Keep signing keys outside the host.
