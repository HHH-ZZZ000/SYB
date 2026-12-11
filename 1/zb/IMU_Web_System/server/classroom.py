"""Opt-in WSGI profile for the teaching reverse proxy."""
import os
from pathlib import Path

from flask import jsonify, request
from werkzeug.utils import redirect
from werkzeug.wrappers import Response

if __package__:
    from .app import DEFAULT_DEVICE, create_app
else:
    from app import DEFAULT_DEVICE, create_app

PREFIX = "/groups/huchuning"
DEVICE_ROUTES = {"/api/upload", "/api/time"}


def mount(app, environ, start_response):
    # The proxy may preserve the path or remove the mount prefix before forwarding.
    path = environ["PATH_INFO"]
    script = environ.get("SCRIPT_NAME", "")
    if script not in ("", PREFIX):
        return Response(status=404)(environ, start_response)
    if path == PREFIX:
        target = PREFIX + "/" + ("?" + environ["QUERY_STRING"] if environ.get("QUERY_STRING") else "")
        return redirect(target, code=308)(environ, start_response)
    if path.startswith(PREFIX + "/"):
        environ["PATH_INFO"] = path[len(PREFIX):]
    elif path.startswith("/groups/") or path == "/groups":
        return Response(status=404)(environ, start_response)
    environ["SCRIPT_NAME"] = PREFIX
    return app(environ, start_response)


def create_classroom(environ=None):
    environ = os.environ if environ is None else environ
    origin = environ.get("IMU_PUBLIC_ORIGIN", "http://123.58.43.162")
    data_dir = Path(environ.get("IMU_DATA_DIR", "/data"))
    if not data_dir.is_absolute():
        raise ValueError("IMU_DATA_DIR must be absolute.")

    app = create_app({
        "DATABASE": str(data_dir / "sensor.db"),
        "IMAGE_DIRECTORY": str(data_dir / "images"),
        "DATABASE_MAX_BYTES": 96 * 1024**2,
        "DATABASE_JOURNAL": "DELETE",
        "IMAGE_RETAIN_COUNT": 8,
        "IMAGE_MAX_TOTAL_BYTES": 16 * 1024**2,
        "RECORD_EXPORT_LIMIT": 5000,
        "CAMERA_ENABLED": False,
        "VISION_ENABLED": False,
        "TELEMETRY_WEBSOCKET": False,
        "CLASSROOM_MODE": True,
    })

    @app.before_request
    def validate_request():
        # The teaching gateway authenticates every route before forwarding.
        # This application must only be reachable through that gateway.
        device_route = request.path in DEVICE_ROUTES or request.path.startswith("/api/device/")
        if device_route:
            if request.path == "/api/time":
                return None
            if request.method in ("GET", "HEAD"):
                device = request.args.get("device")
            elif request.path.endswith("/image"):
                device = request.headers.get("X-Device-ID")
            else:
                body = request.get_json(silent=True)
                device = body.get("device") if isinstance(body, dict) else None
            if device != DEFAULT_DEVICE:
                return jsonify(error="device_not_authorized"), 403
        else:
            if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("Origin") != origin:
                return jsonify(error="web_origin_required"), 403

    @app.after_request
    def protect_authenticated_response(response):
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.vary.add("Authorization")
        return response

    dispatch = app.wsgi_app
    app.wsgi_app = lambda env, start: mount(dispatch, env, start)
    return app
