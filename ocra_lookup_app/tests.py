"""Tests for OCRA Lookup."""

import json
import os
from datetime import date
from pathlib import Path
from runpy import run_path
from shutil import copyfile
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from MySQLdb.cursors import DictCursor
from django.conf import settings
from django.core.exceptions import ValidationError
from django.http import FileResponse, HttpResponse
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from pymysql.cursors import DictCursor as CDLDictCursor

from ocra_lookup_app.lib.cdl import CDL_Checker
from ocra_lookup_app.lib.query_ocra import DbStuff, QueryOcra
from ocra_lookup_app.models import CourseInfo

TestCase.maxDiff = 1000


class ErrorCheckTest(TestCase):
    @override_settings(DEBUG=True)
    def test_dev_errorcheck(self) -> None:
        """
        Checks that the error page raises the intentional exception in debug mode.
        """
        with self.assertRaises(Exception) as error:
            self.client.get('/error_check/')
        self.assertEqual(str(error.exception), 'Raising intentional exception.')

    def test_prod_errorcheck(self) -> None:
        """
        Checks that the error page returns 404 with debugging disabled.
        """
        response = self.client.get('/error_check/')
        if not isinstance(response, HttpResponse):
            self.fail('Expected an HTTP error response')
        self.assertEqual(response.status_code, 404)


class CourseInfoTest(TestCase):
    def test_courseinfo(self) -> None:
        """
        Checks that CourseInfo accepts valid JSON and empty values and rejects invalid JSON.
        """
        ## Valid json -----------------------------------------------
        valid_json = json.dumps({'foo': 'bar'})
        courseinfo = CourseInfo(course_code='foo_bar', email_address='z@z.edu', data=valid_json)
        courseinfo.save()
        courseinfo.refresh_from_db()
        self.assertEqual(valid_json, courseinfo.data)
        ## Invalid json ---------------------------------------------
        invalid_json = 42
        courseinfo = CourseInfo(course_code='foo_bar', email_address='z@z.edu', data=invalid_json)
        with self.assertRaises(ValidationError):
            courseinfo.save()
        ## More invalid json ---------------------------------------------
        invalid_json = {'some_key': 'some_val'}
        courseinfo = CourseInfo(course_code='foo_bar', email_address='z@z.edu', data=invalid_json)
        with self.assertRaises(ValidationError):
            courseinfo.save()
        ## No json --------------------------------------------------
        courseinfo = CourseInfo(course_code='foo_bar', email_address='z@z.edu', data=None)
        courseinfo.save()
        courseinfo.refresh_from_db()
        self.assertIsNone(courseinfo.data)
        ## Empty json --------------------------------------------------
        courseinfo = CourseInfo(course_code='foo_bar', email_address='z@z.edu', data='')
        courseinfo.save()
        courseinfo.refresh_from_db()
        self.assertEqual('', courseinfo.data)


class LookupTest(TestCase):
    def test_cdl_title_match_with_transposed_letters(self) -> None:
        """
        Checks that a transposed pair of letters still yields a possible CDL match.
        """
        checker = CDL_Checker()
        checker.CDL_TITLES = [{'title': 'The Seasons'}, {'title': 'Light and Sound'}]

        ## Levenshtein scores this typo above the cutoff of 80. The fallback scores it below.
        matches = checker.search_cdl('The Sensoas')
        self.assertEqual([match['title'] for match in matches], ['The Seasons'])

    def test_lookup_and_download(self) -> None:
        """
        Checks form protection, the results redirect, saved data and the downloaded reading list.
        """
        client = Client(enforce_csrf_checks=True)
        find = reverse('find_url')
        self.assertRedirects(client.get('/'), find)
        form = client.get(find)
        self.assertContains(form, 'csrfmiddlewaretoken')
        values = {
            'course_code': 'HIST_1234',
            'email_address': 'Instructor@example.invalid',
            'term': 'fall',
            'year': str(date.today().year),
            'course_title': 'Test course',
        }
        self.assertContains(client.post(find, values), 'CSRF', status_code=403)
        self.assertFalse(CourseInfo._default_manager.exists())
        values['csrfmiddlewaretoken'] = client.cookies['csrftoken'].value
        response = client.post(find, values)
        course = CourseInfo._default_manager.get()
        self.assertEqual(course.course_code, 'hist_1234')
        self.assertEqual(course.email_address, 'instructor@example.invalid')
        results = reverse('results_url', args=[course.uuid])
        self.assertRedirects(response, results, fetch_redirect_response=False)

        readings = [{'citation_title': 'Example reading', 'citation_library_note': ''}]
        with TemporaryDirectory() as folder, self.settings(TSV_OUTPUT_DIR_PATH=folder):
            with patch('ocra_lookup_app.lib.results_view_helper.query_ocra', return_value=readings) as lookup:
                self.assertContains(client.get(results), 'Download Results')
                self.assertContains(client.get(results, {'format': 'json'}), 'Example reading', status_code=200)
                lookup.assert_called_once_with(
                    'hist_1234', 'instructor@example.invalid', values['year'], 'fall', 'Test course'
                )

            download = client.get(reverse('download_tsv', args=[course.uuid]))
            if not isinstance(download, FileResponse):
                self.fail('Expected a downloadable TSV file')
            self.assertEqual(download['Content-Disposition'], f'attachment; filename="{course.uuid}.tsv"')
            self.assertEqual(download['Content-Type'], 'text/tab-separated-values')
            content = b''.join(download)
            self.assertIn(b'Example reading', content)
            self.assertIn(b'\t', content)
            inline = client.get(reverse('view_tsv', args=[course.uuid]))
            if not isinstance(inline, FileResponse):
                self.fail('Expected an inline TSV file')
            self.assertEqual(inline['Content-Disposition'], f'inline; filename="{course.uuid}.tsv"')
            self.assertEqual(b''.join(inline), content)

    def test_missing_results(self) -> None:
        """
        Checks that missing courses, malformed IDs and missing files return 404.
        """
        urls = [
            reverse('results_url', args=[uuid4()]),
            reverse('results_url', args=['invalid']),
            reverse('view_tsv', args=[uuid4()]),
            reverse('download_tsv', args=[uuid4()]),
        ]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                if not isinstance(response, HttpResponse):
                    self.fail('Expected an HTTP error response')
                self.assertEqual(response.status_code, 404)


class EnvironmentTest(SimpleTestCase):
    def test_in_memory_database(self) -> None:
        """
        Checks that both test commands override the normal database before Django starts.
        """
        database = json.loads(os.environ['OCRA_LKP__DATABASES_JSON'])['default']
        self.assertEqual(database, {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'})
        self.assertEqual(settings.DATABASES['default']['ENGINE'], 'django.db.backends.sqlite3')

    @patch.dict(os.environ, {'OCRA_LKP__EMAIL_PORT': '1027'}, clear=True)
    def test_outer_file(self) -> None:
        """
        Checks that Django reads the outer file, preserves literal values and honors process overrides.
        """
        with TemporaryDirectory() as folder:
            outer = Path(folder)
            config = outer / 'project' / 'config'
            config.mkdir(parents=True)
            source = Path(__file__).resolve().parents[1]
            copyfile(source / 'config/settings.py', config / 'settings.py')
            sample = (source / 'example.env').read_text(encoding='utf-8')
            (outer / '.env').write_text(sample + '\nEXAMPLE="${OCRA_LKP__EMAIL_PORT}"\n', encoding='utf-8')
            (outer / 'pdf_data.json').write_text('{"sample": true}', encoding='utf-8')
            loaded = run_path(str(config / 'settings.py'))
            self.assertEqual(loaded['EMAIL_PORT'], 1027)
            self.assertEqual(loaded['PDF_DATA'], {'sample': True})
            self.assertEqual(os.environ['EXAMPLE'], '${OCRA_LKP__EMAIL_PORT}')

    def test_temporary_files(self) -> None:
        """
        Checks that the test runner redirects file access before Django loads settings.
        """
        folder = Path(settings.TSV_OUTPUT_DIR_PATH)
        self.assertTrue(folder.name.startswith('ocra-tests-'))
        self.assertEqual(Path(settings.PDF_JSON_PATH).parent, folder)
        self.assertEqual(settings.PDF_DATA, {})
        self.assertEqual(Path(settings.STATIC_ROOT).parent, folder)
        self.assertEqual(settings.LOGGING['handlers']['logfile']['filename'], os.devnull)

    def test_direct_connections_are_blocked(self) -> None:
        """
        Checks that the test runner blocks both lookups before either driver connects.
        """
        databases = DbStuff()
        with (
            patch('MySQLdb.connections.Connection') as mysql_connection,
            patch('pymysql.connections.Connection.connect') as pymysql_connection,
        ):
            for connect in (databases.get_db_connection, databases.get_CDL_db_connection):
                with self.subTest(connect=connect.__name__), self.assertRaisesRegex(AssertionError, 'mock OCRA and CDL'):
                    connect()
            mysql_connection.assert_not_called()
            pymysql_connection.assert_not_called()

    def test_lookup_connections(self) -> None:
        """
        Checks that OCRA and CDL use their own drivers and credentials and read rows by column name.
        """
        sample = {
            'OCRA_LKP__DB_HOST': 'localhost',
            'OCRA_LKP__OCRA_DB_USERNAME': 'course_reader',
            'OCRA_LKP__OCRA_DB_PASSWORD': 'sample-course',
            'OCRA_LKP__OCRA_DB_DATABASE_NAME': 'courses',
            'OCRA_LKP__CDL_DB_USERNAME': 'title_reader',
            'OCRA_LKP__CDL_DB_PASSWORD': 'sample-title',
            'OCRA_LKP__CDL_DB_DATABASE_NAME': 'titles',
        }
        with patch.dict(os.environ, sample), patch('MySQLdb.connect') as connect, patch('pymysql.connect') as cdl_connect:
            connection = connect.return_value
            cursor = connection.cursor.return_value.__enter__.return_value
            cursor.fetchall.return_value = ({'classid': 42},)
            options = {'host': 'localhost', 'charset': 'utf8mb4', 'cursorclass': DictCursor, 'multi_statements': False}
            ocra = QueryOcra()
            self.assertEqual(ocra.get_class_id_entries('HIST', '1234'), ['42'])
            self.assertIn('HIST', cursor.execute.call_args.args[0])
            self.assertIn('1234', cursor.execute.call_args.args[0])
            connect.assert_called_once_with(user='course_reader', password='sample-course', database='courses', **options)

            cursor.fetchall.return_value = ({'email': 'teacher@example.invalid'}, {'email': None})
            self.assertEqual(ocra.get_ocra_instructor_email_from_classid('42'), ['teacher@example.invalid'])
            self.assertIn('42', cursor.execute.call_args.args[0])

            cdl_connect.assert_not_called()
            cdl_cursor = cdl_connect.return_value.cursor.return_value.__enter__.return_value
            cdl_cursor.fetchall.return_value = [{'title': 'Sample book'}]
            with patch('ocra_lookup_app.lib.cdl.db_stuff', DbStuff()):
                self.assertEqual(CDL_Checker().populate_cdl_titles(), [{'title': 'Sample book'}])
            cdl_connect.assert_called_once_with(
                host='localhost',
                user='title_reader',
                password='sample-title',
                database='titles',
                charset='utf8mb4',
                cursorclass=CDLDictCursor,
            )
            self.assertEqual(connect.call_count, 2)


class VersionTest(SimpleTestCase):
    def test_version_response(self) -> None:
        """
        Checks the version response on a named branch and a detached HEAD.
        """
        commit = 'a' * 40
        for branch in ('main', '(HEAD detached at aaaaaaa)'):
            git_output = [f'commit {commit}\n', f'  another-branch\n* {branch}\n']
            with self.subTest(branch=branch), patch('subprocess.check_output', side_effect=git_output):
                response = self.client.get(reverse('version_url'))
                if not isinstance(response, HttpResponse):
                    self.fail('Expected a JSON response')
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response['Content-Type'], 'application/json; charset=utf-8')
                body = json.loads(response.content)
                self.assertEqual(set(body), {'request', 'response'})
                self.assertEqual(set(body['request']), {'url', 'timestamp'})
                self.assertEqual(set(body['response']), {'ip', 'version', 'timetaken'})
                self.assertEqual(body['response']['version'], f'{branch} {commit}')
