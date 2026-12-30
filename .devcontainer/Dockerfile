# GRASS 8.6 matches software.grass.version in _variables.yml. The osgeo image
# ships GRASS built against GDAL and PDAL (r.in.pdal, v.in.pdal, the pdal CLI).
FROM osgeo/grass-gis:8.6.0-ubuntu

ENV DEBIAN_FRONTEND=noninteractive

# Devcontainer basics and the toolchain g.extension needs to build addons.
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        ca-certificates \
        curl \
        git \
        less \
        nano \
        openssh-client \
        procps \
        python3-dev \
        unzip \
        vim \
        wget \
        zip \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.9.6 /uv /uvx /usr/local/bin/

# Makes `import grass.script` work from any interpreter, including the .venv,
# without the `grass --config python_path` step the notebooks use on Colab.
ENV PYTHONPATH=/usr/local/grass86/etc/python \
    UV_LINK_MODE=copy

WORKDIR /workspaces/geospatial-modeling-course

CMD ["/bin/bash"]
