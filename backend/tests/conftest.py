"""Register shared model modules before tests create schemas from Base.metadata."""

from importlib import import_module

import_module("app.core_models")
import_module("app.yacht_booking_models")
