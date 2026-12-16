## Use the Python 3.12.16 image based on Debian Bookworm.
## Docker downloads it from Docker Hub if it isn't available locally.
FROM python:3.12.16-bookworm

## Copy the uv executable from Astral's image so the container can install packages and run Django.
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv

## PYTHONDONTWRITEBYTECODE keeps Python from writing .pyc files into the mounted checkout.
## PYTHONUNBUFFERED makes Python output and errors appear immediately in the container logs.
## UV_PROJECT_ENVIRONMENT keeps the container's virtual environment outside the mounted checkout
## so it stays separate from the local .venv.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_PROJECT_ENVIRONMENT=/app/venv

## Set the working directory for the commands that follow. Docker creates it if necessary.
WORKDIR /app/project

## Copy the dependency files first so Docker can reuse the installed packages when only application code changes.
COPY pyproject.toml uv.lock ./

## Install the locked dependencies, including the local group. Stop the build if uv.lock is out of date.
RUN uv sync --locked --group local

## Copy the application into the working directory, skipping files listed in .dockerignore.
COPY . .
