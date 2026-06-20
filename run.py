"""
法律服务外包公司工单流转与质量抽检管理系统
入口文件
"""
import os
from app import create_app, db
from app.models import OutsourceTeam, TaskDispatch, QualityCheck, WorkLog, DraftVersion, CheckBatch

app = create_app(os.environ.get('FLASK_ENV', 'development'))


@app.shell_context_processor
def make_shell_context():
    return {
        'db': db,
        'OutsourceTeam': OutsourceTeam,
        'TaskDispatch': TaskDispatch,
        'QualityCheck': QualityCheck,
        'WorkLog': WorkLog,
        'DraftVersion': DraftVersion,
        'CheckBatch': CheckBatch,
    }


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
