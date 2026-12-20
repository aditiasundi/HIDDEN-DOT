from pathlib import Path
import os

from flask import Flask, jsonify, request, send_from_directory

from database import init_db
from api.routes import api
from data.seed_data import ensure_fallback_data
from services.data_loader import seed_database
from analytics.process_mining import seed_history


FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"


def create_app() -> Flask:
    ensure_fallback_data()
    init_db()
    seed_database()
    seed_history()

    app = Flask(__name__)
    app.config["JSON_SORT_KEYS"] = True
    app.config["PUBLIC_READ_ONLY"] = os.getenv("PUBLIC_READ_ONLY", "false").lower() in ("1", "true", "yes")
    app.register_blueprint(api)

    @app.before_request
    def enforce_public_read_only():
        if app.config["PUBLIC_READ_ONLY"] and request.method in ("POST", "PUT", "PATCH", "DELETE"):
            return jsonify({
                "error": "This public demo is read-only.",
                "message": "Workflow changes and approvals are disabled in public mode.",
            }), 403

    @app.get("/")
    def index():
        frontend_index = FRONTEND_DIST / "index.html"
        if frontend_index.is_file():
            return send_from_directory(FRONTEND_DIST, "index.html")
        return jsonify({
            "service": "Hidden Dot Autonomous Workflow Backend",
            "status": "ok",
            "message": "Build the frontend with `npm run build` to serve the UI here.",
            "health": "/api/health",
        })

    @app.get("/assets/<path:asset_path>")
    def frontend_asset(asset_path: str):
        assets_dir = FRONTEND_DIST / "assets"
        if not (assets_dir / asset_path).is_file():
            return jsonify({"error": "Frontend asset not found"}), 404
        return send_from_directory(assets_dir, asset_path)

    @app.errorhandler(400)
    def bad_request(exc):
        return jsonify({"error": "Bad request", "details": str(exc.description)}), 400

    @app.errorhandler(404)
    def not_found(exc):
        return jsonify({"error": "Not found"}), 404

    @app.errorhandler(409)
    def conflict(exc):
        return jsonify({"error": "Conflict", "details": str(exc.description)}), 409

    @app.errorhandler(500)
    def server_error(exc):
        app.logger.exception("Unhandled server error")
        return jsonify({"error": "Internal server error"}), 500

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
