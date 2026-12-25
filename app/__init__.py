import os

from flask import Flask, jsonify
from dotenv import load_dotenv


def create_app():
    load_dotenv()

    app = Flask(__name__)

    from app.models.database import init_db
    init_db()

    app.config["SECRET_KEY"] = os.getenv(
        "SECRET_KEY",
        "development-only-secret",
    )

    app.config["ENABLE_EVAL_ENDPOINTS"] = (
        os.getenv("ENABLE_EVAL_ENDPOINTS", "false").lower()
        == "true"
    )

    from app.routes.ops import ops_bp
    app.register_blueprint(ops_bp)

    from app.routes.eval import eval_bp

    if app.config["ENABLE_EVAL_ENDPOINTS"]:
        app.register_blueprint(eval_bp)

    @app.get("/health")
    def health():
        return jsonify({
            "status": "ok",
            "service": "Dellivery NDR Rescue",
        }), 200

    return app