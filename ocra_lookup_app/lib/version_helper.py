import datetime
import subprocess

from django.conf import settings
from django.http import HttpRequest


def make_context(request: HttpRequest, rq_now: datetime.datetime, info_txt: str) -> dict[str, dict[str, str]]:
    """
    Builds the JSON response for the version endpoint.
    Called by: views.version()
    """
    host = request.get_host()
    uri = request.META.get('REQUEST_URI', request.META['PATH_INFO'])
    return {
        'request': {
            'url': f'{request.scheme}://{host}{uri}',
            'timestamp': str(rq_now),
        },
        'response': {
            'ip': request.META.get('REMOTE_ADDR', 'unknown'),
            'version': info_txt,
            'timetaken': str(datetime.datetime.now() - rq_now),
        },
    }


def get_version() -> str:
    """
    Reads the active branch or detached HEAD description and the current commit.
    Called by: views.version()
    """
    log = subprocess.check_output(['git', 'log', '-1'], cwd=settings.BASE_DIR, encoding='utf-8')
    branches = subprocess.check_output(['git', 'branch'], cwd=settings.BASE_DIR, encoding='utf-8')
    branch = next((line[2:] for line in branches.splitlines() if line.startswith('* ')), 'init')
    return log.splitlines()[0].replace('commit', branch)
