"""
法律服务外包工单管理系统 - Flask应用工厂
"""
import os
from flask import Flask, jsonify
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy

from config import get_config

db = SQLAlchemy()


def create_app(config_name=None):
    app = Flask(__name__, instance_relative_config=True)

    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'development')

    app.config.from_object(get_config(config_name))

    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    db.init_app(app)
    CORS(app)

    from app.routes.teams import teams_bp
    from app.routes.tasks import tasks_bp
    from app.routes.quality import quality_bp
    from app.routes.work_logs import work_logs_bp
    from app.routes.drafts import drafts_bp

    app.register_blueprint(teams_bp, url_prefix='/api/teams')
    app.register_blueprint(tasks_bp, url_prefix='/api/tasks')
    app.register_blueprint(quality_bp, url_prefix='/api/quality')
    app.register_blueprint(work_logs_bp, url_prefix='/api/work-logs')
    app.register_blueprint(drafts_bp, url_prefix='/api/drafts')

    @app.route('/api/health')
    def health_check():
        return jsonify({
            'status': 'ok',
            'message': 'Legal Outsource Task Manager API is running'
        })

    @app.errorhandler(404)
    def not_found(error):
        return jsonify({'code': 404, 'message': 'Resource not found'}), 404

    @app.errorhandler(500)
    def internal_error(error):
        return jsonify({'code': 500, 'message': 'Internal server error'}), 500

    if not app.config.get('TESTING', False):
        with app.app_context():
            from app import models
            db.create_all()

    return app
