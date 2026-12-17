"""Settings shared by Django management commands and WSGI."""

import json
import os
from pathlib import Path

from dotenv import load_dotenv

## standard django settings ----------------------
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR.parent / '.env', override=False, interpolate=False)

## Access
SECRET_KEY = os.environ['OCRA_LKP__SECRET_KEY']
DEBUG = json.loads(os.environ['OCRA_LKP__DEBUG_JSON'])
ADMINS = json.loads(os.environ['OCRA_LKP__ADMINS_JSON'])
ALLOWED_HOSTS = json.loads(os.environ['OCRA_LKP__ALLOWED_HOSTS_JSON'])

## Applications and templates
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'ocra_lookup_app',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'ocra_lookup_app/templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'


## Database
DATABASES = json.loads(os.environ['OCRA_LKP__DATABASES_JSON'])
_default = DATABASES['default']
if _default['ENGINE'] == 'django.db.backends.sqlite3' and _default['NAME'] != ':memory:':
    _default['NAME'] = BASE_DIR / _default['NAME']
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

## Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


## Local time
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'America/New_York'
USE_I18N = True
USE_TZ = False

## Static files
STATIC_URL = os.environ['OCRA_LKP__STATIC_URL']
STATIC_ROOT = str(BASE_DIR / os.environ['OCRA_LKP__STATIC_ROOT'])

## Email
SERVER_EMAIL = os.environ['OCRA_LKP__SERVER_EMAIL']
EMAIL_HOST = os.environ['OCRA_LKP__EMAIL_HOST']
EMAIL_PORT = int(os.environ['OCRA_LKP__EMAIL_PORT'])

## Logging
LOGGING = {
    'version': 1,
    'disable_existing_loggers': True,
    'formatters': {
        'standard': {
            'format': '[%(asctime)s] %(levelname)s [%(module)s-%(funcName)s()::%(lineno)d] %(message)s',
            'datefmt': '%d/%b/%Y %H:%M:%S',
        },
    },
    'handlers': {
        'mail_admins': {
            'level': 'ERROR',
            'class': 'django.utils.log.AdminEmailHandler',
            'include_html': True,
        },
        'logfile': {
            'level': 'DEBUG',
            'class': 'logging.FileHandler',  # note: configure server to use system's log-rotate to avoid permissions issues
            'filename': str(BASE_DIR / os.environ['OCRA_LKP__LOG_PATH']),
            'formatter': 'standard',
        },
        'console': {'level': 'DEBUG', 'class': 'logging.StreamHandler', 'formatter': 'standard'},
    },
    'loggers': {
        'django.request': {
            'handlers': ['mail_admins'],
            'level': 'ERROR',
            'propagate': False,
        },
        'ocra_lookup_app': {'handlers': ['logfile'], 'level': os.environ['OCRA_LKP__LOG_LEVEL'], 'propagate': False},
    },
}

## application settings --------------------------

## Scanned files
PDF_JSON_PATH = str(BASE_DIR / os.environ['OCRA_LKP__PDF_JSON_PATH'])
PDF_DATA = json.loads(Path(PDF_JSON_PATH).read_text(encoding='utf-8'))
PDF_OLDER_THAN_DAYS = int(os.environ['OCRA_LKP__PDF_OLDER_THAN_DAYS'])
PDF_SQL = os.environ['OCRA_LKP__PDF_SQL']
FILES_URL_PATTERN = os.environ['OCRA_LKP__FILES_URL_PATTERN']

## Reading list downloads
TSV_OUTPUT_DIR_PATH = str(BASE_DIR / os.environ['OCRA_LKP__TSV_OUTPUT_DIR_PATH'])
