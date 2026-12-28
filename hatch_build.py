"""Hatch build hook: refuse to build a package without the labelling page (DR-0039).

The page is built by npm into a gitignored folder. Without this check a wheel built before
`npm run build` would install a `label` command with no page to serve."""

from pathlib import Path
from typing import Any

PAGE = Path("src") / "evalid" / "adapters" / "labelling_web" / "index.html"


def missing_page(root: Path) -> str | None:
    """The reason a build must stop, or None when the page is there."""
    if (root / PAGE).is_file():
        return None
    return (
        f"The labelling page ({PAGE.as_posix()}) has not been built. Run "
        "`npm ci --prefix labelling-ui` and `npm run build --prefix labelling-ui` first."
    )


def ships_the_page(target: str, version: str) -> bool:
    """Only builds that ship the package need the page: a wheel and an sdist. An editable
    install (`uv sync` in a fresh clone) serves from the checkout, where `label` refuses to
    start until the page is built."""
    return (target, version) in {("wheel", "standard"), ("sdist", "standard")}


try:
    from hatchling.builders.hooks.plugin.interface import BuildHookInterface
except ImportError:  # Imported by the tests, where hatchling is not installed.
    pass
else:

    class LabellingPageHook(BuildHookInterface):  # type: ignore[misc]
        PLUGIN_NAME = "custom"

        def initialize(self, version: str, build_data: dict[str, Any]) -> None:
            if not ships_the_page(self.target_name, version):
                return
            reason = missing_page(Path(self.root))
            if reason is not None:
                raise RuntimeError(reason)
