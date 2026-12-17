# OCRA Lookup

Staff enter a course code and instructor email to find an OCRA reading list. The application saves the results and produces a tab-separated file for Leganto.

- [Local setup](#local-setup)
- [Tests](#tests)
- [Primary dependencies](#primary-dependencies)

## Local setup

Install the [MySQL client libraries and development headers](https://pypi.org/project/mysqlclient/2.1.1/) before the first sync. The app uses `mysqlclient` for OCRA and PyMySQL for CDL even when Django uses SQLite. You can build `mysqlclient` with MySQL client libraries or MariaDB Connector/C. Make sure `mysql_config` or `mariadb_config` is on your `PATH` when building the driver. You don't need a local MySQL server.

Run these commands from the Git checkout. [uv](https://docs.astral.sh/uv/) uses the Python range in `pyproject.toml` and installs the versions in `uv.lock`.

```sh
uv sync --locked --group local
cp -n example.env ../.env
mkdir -p ../DBs ../logs ../tsv_output
test -e ../pdf_data.json || printf '{}\n' > ../pdf_data.json
```

The setup keeps an existing `../.env` and PDF index. Django reads the file one directory above the checkout. Variables already set in the shell take precedence. Relative paths in the settings start at the checkout. Keep the private file, database, PDF index and generated lists outside Git.

Check that `OCRA_LKP__DATABASES_JSON` in your local settings selects SQLite before continuing. The first two commands below check the configuration and show the pending migrations. The third applies them to the configured database.

```sh
uv run ./manage.py check
uv run ./manage.py migrate --plan
uv run ./manage.py migrate
uv run ./manage.py runserver
```

Open [the lookup form](http://127.0.0.1:8000/find/). The example settings let you open the form. A lookup without saved results needs access to OCRA and CDL and the corresponding connection settings. The app reads a JSON index of scanned files at startup. To refresh that index, it also needs the lookup query and file URL pattern.

## Tests

```sh
uv run ./run_tests.py
uv run ./run_tests.py ocra_lookup_app.tests.LookupTest
```

The first command runs all tests in `ocra_lookup_app/tests.py`. The second runs just the lookup and download tests in `LookupTest`. You can also run the full suite with `uv run ./manage.py test`. Both entry points use the same setup in `run_tests.py`.

Both test commands use an in-memory SQLite database in every environment, even when the app uses MySQL. Before Django reads `../.env`, `run_tests.py` overrides `OCRA_LKP__DATABASES_JSON` for the test process only. The tests need no MySQL permissions and leave the application database untouched. They do not check MySQL-specific behavior.

The test runner also redirects the PDF index, TSV output and static files to a temporary directory and discards file logs. It blocks direct calls to `MySQLdb.connect()` and `pymysql.connect()` so tests cannot reach OCRA or CDL through the lookup code. The lookup tests supply sample readings.

## Primary dependencies

`pyproject.toml` lists the packages the app uses directly. Compatible release ranges allow patch updates when you refresh the lock. `uv.lock` records the exact versions of those packages and their supporting libraries.

| Package | What uses it |
| --- | --- |
| Django | The views, forms, templates, database model and tests in `ocra_lookup_app/`. Django also brings in `asgiref` and `sqlparse`. |
| python-dotenv | `config/settings.py` reads `../.env` without expanding variables inside values. |
| fuzzywuzzy | `ocra_lookup_app/lib/cdl.py` compares reading titles with CDL titles. |
| mysqlclient | `ocra_lookup_app/lib/query_ocra.py` imports this driver as `MySQLdb` for OCRA. Django uses the same driver when its database is MySQL. |
| PyMySQL | `DbStuff.get_CDL_db_connection()` uses this driver for CDL. The `rsa` extra installs `cryptography` for authentication. |

The version page needs Git and a checkout. The test suite uses Django’s built-in test tools. The older `config/requirements*` files record the previous setup. The application no longer uses shellvars or pip-tools, and no Python code imports the previously listed Requests package. Use `uv tree --locked --universal --all-groups` to see how the current packages depend on each other.
