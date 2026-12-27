use zed_extension_api::{self as zed, settings::LspSettings};

struct Cooklang;

impl zed::Extension for Cooklang {
    fn new() -> Self {
        Self
    }

    fn language_server_command(
        &mut self,
        id: &zed::LanguageServerId,
        worktree: &zed::Worktree,
    ) -> zed::Result<zed::Command> {
        let settings = LspSettings::for_worktree(id.as_ref(), worktree)?;
        command(settings.binary, || worktree.which("cook"))
    }
}

zed::register_extension!(Cooklang);

fn command(
    binary: Option<zed::settings::CommandSettings>,
    find_cook: impl FnOnce() -> Option<String>,
) -> zed::Result<zed::Command> {
    let (path, args, env) = match binary {
        Some(settings) => (settings.path, settings.arguments, settings.env),
        None => (None, None, None),
    };
    let command = match path {
        Some(path) if path.trim().is_empty() => {
            return Err(
                "Set lsp.cooklang.binary.path to the cook executable or remove it to use PATH."
                    .into(),
            );
        }
        Some(path) => path,
        None => find_cook()
            .filter(|p| !p.trim().is_empty())
            .ok_or("Install CookCLI with LSP support on PATH or set lsp.cooklang.binary.path.")?,
    };
    Ok(zed::Command {
        command,
        args: args.unwrap_or_else(|| vec!["lsp".into()]),
        env: env.unwrap_or_default().into_iter().collect(),
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use zed::settings::CommandSettings;

    #[test]
    fn uses_worktree_path() {
        let cmd = command(None, || Some("/bin/cook".into())).unwrap();
        assert_eq!(cmd.command, "/bin/cook");
        assert_eq!(cmd.args, ["lsp"]);
    }

    #[test]
    fn preserves_explicit_command_and_arguments() {
        let binary = CommandSettings {
            path: Some("/My Tools/cook".into()),
            arguments: Some(vec!["lsp".into(), "-v".into()]),
            env: Some([("RUST_LOG".into(), "info".into())].into()),
        };
        let cmd = command(Some(binary), || panic!()).unwrap();
        assert_eq!(cmd.command, "/My Tools/cook");
        assert_eq!(cmd.args, ["lsp", "-v"]);
        assert_eq!(cmd.env, [("RUST_LOG".into(), "info".into())]);
    }

    #[test]
    fn blank_override_explains_how_to_restore_path_discovery() {
        let binary = CommandSettings {
            path: Some("  ".into()),
            arguments: None,
            env: None,
        };
        let error = command(Some(binary), || panic!()).unwrap_err();
        assert!(error.contains("lsp.cooklang.binary.path"));
        assert!(error.contains("remove"));
    }

    #[test]
    fn respects_empty_arguments_without_path() {
        let binary = CommandSettings {
            path: None,
            arguments: Some(vec![]),
            env: None,
        };
        assert!(command(Some(binary), || Some("cook".into()))
            .unwrap()
            .args
            .is_empty());
    }

    #[test]
    fn missing_cli_explains_override() {
        assert!(command(None, || None)
            .unwrap_err()
            .contains("lsp.cooklang.binary.path"));
    }
}
