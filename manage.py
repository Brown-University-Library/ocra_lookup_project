#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""

import os
import sys


def main() -> None:
    """
    Runs Django management commands.
    Called by: manage.py
    """
    if sys.argv[1:2] == ['test']:
        from run_tests import run_tests

        run_tests(sys.argv[2:])
        return

    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError('Django is missing. Run uv sync --locked --group local and use uv run ./manage.py.') from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
