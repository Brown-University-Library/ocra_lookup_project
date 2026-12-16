#!/usr/bin/env python
"""Run Django tests with in-memory SQLite, temporary files and no direct OCRA or CDL connections."""

import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.management import execute_from_command_line


def reject_connection(*args: object, **kwargs: object) -> None:
    """
    Stops a direct lookup before either driver opens a connection.
    Called by: application code that calls MySQLdb.connect() or pymysql.connect()
    """
    raise AssertionError('Tests must mock OCRA and CDL lookups.')


def setup_worker() -> None:
    """
    Applies the same restriction in a fresh Python process for parallel tests.
    Called by: Django's parallel test runner
    """
    patch('MySQLdb.connect', reject_connection).start()
    patch('pymysql.connect', reject_connection).start()


def run_tests(args: list[str]) -> None:
    """
    Overrides the database and file paths before Django reads the outer .env.
    Called by: main() and manage.main()
    """
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    with TemporaryDirectory(prefix='ocra-tests-') as folder:
        pdf_index = Path(folder) / 'pdf_data.json'
        pdf_index.write_text('{}', encoding='utf-8')
        overrides = {
            'OCRA_LKP__DATABASES_JSON': json.dumps(
                {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
            ),
            'OCRA_LKP__PDF_JSON_PATH': str(pdf_index),
            'OCRA_LKP__TSV_OUTPUT_DIR_PATH': folder,
            'OCRA_LKP__STATIC_ROOT': str(Path(folder) / 'static'),
            'OCRA_LKP__LOG_PATH': os.devnull,
        }
        ## Both lookups open connections outside Django's database settings.
        with (
            patch.dict(os.environ, overrides),
            patch('MySQLdb.connect', reject_connection),
            patch('pymysql.connect', reject_connection),
            patch('django.test.runner.ParallelTestSuite.process_setup', setup_worker),
        ):
            execute_from_command_line([sys.argv[0], 'test', *args])


def main() -> None:
    """
    Passes test labels and command options to Django.
    Called by: run_tests.py
    """
    run_tests(sys.argv[1:])


if __name__ == '__main__':
    main()
