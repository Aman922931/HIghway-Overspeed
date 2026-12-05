from pathlib import Path
from flask import Flask
from .config import load_config
from .database import init_db


def create_app() -> Flask:
    app = Flask(__name__, template_folder='../templates', static_folder='../static')
    app.config.from_mapping(load_config())
    app.config['MAX_CONTENT_LENGTH'] = app.config['MAX_UPLOAD_MB'] * 1024 * 1024

    for key in ('UPLOAD_DIR', 'OUTPUT_DIR', 'CHALLAN_DIR'):
        Path(app.config[key]).mkdir(parents=True, exist_ok=True)

    with app.app_context():
        init_db(app.config['DB_PATH'])

    from .routes import bp
    app.register_blueprint(bp)
    return app
