"""Composition root: build the adapters and use cases, hand them to the HTTP services, create the app.

This module sits outside the four layers, so it is the one place that may import all of them.
"""

from {{PACKAGE}}.entrypoints.http.generated import create_app
from {{PACKAGE}}.entrypoints.http.services.health import Health

app = create_app(health=Health())
