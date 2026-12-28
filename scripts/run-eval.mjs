import { spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const projectRoot = fileURLToPath(new URL("..", import.meta.url));
const promptfoo = fileURLToPath(
  new URL("../node_modules/promptfoo/dist/src/entrypoint.js", import.meta.url),
);
const suppliedArguments = process.argv.slice(2);
const outputIndex = suppliedArguments.indexOf("--output");
const outputPath = outputIndex >= 0 ? suppliedArguments[outputIndex + 1] : "evals/runs/latest.json";
if (
  suppliedArguments.length > 0 &&
  (outputIndex !== 0 || suppliedArguments.length !== 2 || !outputPath)
) {
  process.stderr.write("Usage: node scripts/run-eval.mjs [--output <local-json-path>]\n");
  process.exit(2);
}
// Pass only what Node, Promptfoo and the `uv run python` provider need (DR-0038): API keys,
// OTEL_* settings and PROMPTFOO_* overrides in the caller's shell stay out.
function allowedEnvironment(source) {
  const names = new Set([
    "PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "OS",
    "TEMP", "TMP", "TMPDIR", "HOME", "USERPROFILE", "HOMEDRIVE", "HOMEPATH",
    "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)",
    "COMMONPROGRAMFILES", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE",
    "LANG", "LANGUAGE", "TZ", "TERM", "NO_COLOR", "PYTHONUTF8", "PYTHONIOENCODING",
    "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME",
  ]);
  return Object.fromEntries(
    Object.entries(source).filter(([key]) => {
      const name = key.toUpperCase();
      return names.has(name) || name.startsWith("LC_") || name.startsWith("UV_");
    }),
  );
}

const result = spawnSync(
  process.execPath,
  [
    promptfoo,
    "eval",
    "--no-share",
    "--no-write",
    "--no-table",
    "--output",
    outputPath,
    "--config",
    "evals/promptfooconfig.yaml",
  ],
  {
    stdio: "inherit",
    env: {
      ...allowedEnvironment(process.env),
      PROMPTFOO_DISABLE_TELEMETRY: "1",
      PROMPTFOO_DISABLE_UPDATE: "1",
      PROMPTFOO_DISABLE_SHARING: "1",
      PROMPTFOO_DISABLE_WAL_MODE: "true",
      PROMPTFOO_CONFIG_DIR: path.join(projectRoot, ".evalid", "promptfoo"),
      UV_OFFLINE: "1",
      UV_NO_SYNC: "1",
      UV_CACHE_DIR: path.join(projectRoot, ".evalid", "uv-cache"),
      UV_PYTHON_DOWNLOADS: "never",
    },
  },
);

process.exit(result.status ?? 1);
