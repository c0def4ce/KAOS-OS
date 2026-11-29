"""Allow `python -m kaos` to invoke the CLI."""

from kaos.core.cli import main

raise SystemExit(main())
