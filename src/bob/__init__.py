from pkgutil import extend_path

__path__ = extend_path(__path__, __name__)


def main() -> None:
    from bob.cli import cli

    cli()
