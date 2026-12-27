# Cooklang Next for Zed

Write recipes (`.cook`) and plan menus (`.menu`) in [Zed](https://zed.dev) using [Cooklang](https://cooklang.org), a plain-text format for recipes.

## Features

- **Syntax highlighting** makes ingredients, quantities, cookware and timers easy to spot.
- **Document outline** lets you jump between recipe sections.
- **Autocomplete** suggests recipes and menus from your collection when you type `@./`.
- **Hover information** shows ingredient details and quantities.
- **Diagnostics** flag syntax errors as you type.

Highlighting and the outline work out of the box. Install [CookCLI](https://cooklang.org/cli/) for autocomplete, hover information and diagnostics.

## Development installation

1. From the repository root, run `mise install` to install stable Rust, the `wasm32-wasip2` target and uv. Without mise, install stable Rust with rustup and run `rustup target add wasm32-wasip2`. Make sure Zed can find Cargo and rustup.
2. Disable any other Cooklang extension. In Zed's Extensions view, choose **Install Dev Extension** and select a local clone of [this repository](https://github.com/bmaland/zed-cooklang-next). The first build downloads the grammar and WASI SDK.
3. For completions and diagnostics, install [CookCLI](https://cooklang.org/cli/) and verify `cook lsp --help`. Open the collection directory and trust it if appropriate. Restricted worktrees can prevent the server from starting.

If installation stops at **compiling Rust extension**, check `zed: open log`. Zed probes `rustc` before switching to the extension directory. If the log says `No version is set for shim: rustc`, the project’s `mise.toml` alone is insufficient. Set a default with `mise use -g rust@stable` or fully quit Zed and launch it with `MISE_RUST_VERSION=stable zed --foreground` for one session. Retry **Install Dev Extension**.

The extension searches the worktree PATH for `cook` and runs `cook lsp`. For a different installation, merge the following into Zed settings and replace the example path. Arguments replace the entire default argument list. Keep paths containing spaces in one string without shell quotes.

```json
{
  "lsp": {
    "cooklang": {
      "binary": {
        "path": "/opt/My Tools/bin/cook",
        "arguments": ["lsp", "-v"]
      }
    }
  },
  "languages": {
    "Cooklang": {
      "soft_wrap": "editor_width",
      "semantic_tokens": "off"
    }
  }
}
```

The example keeps Tree-sitter highlighting for quantities, units, preparations and YAML. With CookCLI 0.43.1, [combined semantic highlighting](https://zed.dev/docs/reference/all-settings#semantic-tokens) can color a whole ingredient or timer as one token. Full mode also loses YAML and heading colors. Turning semantic tokens off keeps completion, hover and diagnostics available.

Run `editor: restart language server` after changing settings or rebuilding the dev extension. The native installer stopped the running server during a reload in Zed 1.33.0. Check `dev: open language server logs` and `zed: open log` for launch errors. If the executable starts and exits, check that it supports the configured arguments. To edit without CookCLI, set `"enable_language_server": false` under `languages.Cooklang`.

## Recipe references

Type `@./` to suggest recipes and menus relative to the folder you opened in Zed. For example, opening the collection gives `@./recipes/mains/red soup{}`, while opening its `recipes/` directory gives `@./mains/red soup{}`. Opening a file alone limits suggestions to its directory and descendants. Open the collection folder to include sibling directories.

## Known issues

- With CookCLI 0.43.1, accept a recipe reference before adding braces. Completing immediately before `{}` can duplicate them. Timer units including `min` produced errors in the test workspace. Diagnostics after non-ASCII text can shift, and hover can show the first occurrence of a repeated ingredient.
- Use Undo if you toggle a line comment on a YAML delimiter. Toggling twice can turn `---` into `-- -`.
- Braces, square brackets and parentheses auto-close and wrap selections. Matching jumps work for preparation parentheses only. Zed’s outline lists headings and can include YAML keys. CookVSCode also groups ingredients, cookware and timers.
- Separate a note from following `>>` metadata with a blank line so the grammar recognizes both.

See the [release review and manual checks](PARITY.md#v010-release-review) for workarounds and test results.

## Checks

With Git and a C compiler installed, run `mise run check`. Without mise, install uv, run `rustup component add rustfmt clippy` and then run `scripts/check` after the Rust setup above. This builds the Rust extension, fetches the manifest's exact grammar revision and compiles its C parser and scanner natively for query tests. Zed builds the grammar to WASM separately.

For the Python tests, `mise run check:python` creates a local `.venv` from `uv.lock`, runs Ruff and ty, then tests the queries and fixtures. Select `.venv/bin/python` in Zed if it cannot resolve `tree_sitter`. Use `mise run fmt:python` to apply safe Ruff fixes and format the scripts.

To run the GitHub Actions job locally with Docker and act, use a clean checkout. This command passed on Apple silicon with OrbStack using a Linux ARM64 runner.

```sh
act push -j check -P ubuntu-latest=catthehacker/ubuntu:act-latest \
  --container-architecture linux/arm64 --container-daemon-socket -
```

## License and release status

The extension code and locally authored queries are available under the [MIT License](LICENSE). The upstream grammar has its own licensing terms.

The [registry](https://github.com/zed-industries/extensions/blob/main/extensions.toml) already lists `cooklang` 1.3.3. This independent development package uses `cooklang-next`. Both target the same language.

The [official grammar](https://github.com/cooklang/tree-sitter-cooklang/tree/e156545d31b807ebd765f60f17eab968c94e2964) reports MIT in some bindings and ISC in package metadata. No license file was present at the pinned revision. All queries here were written locally.
