"""简单的 Web 界面 - 使用 Flask"""

import os
import threading
from datetime import datetime

from flask import Flask, render_template_string, redirect, url_for, request, flash
from flask.json import jsonify

from .config import load_pipeline
from .pipeline import run_pipeline
from .logger import log_info, log_error

app = Flask(__name__)
app.secret_key = "ci-engine-dev-key"

# 存储执行历史
execution_history = []
history_lock = threading.Lock()


def _get_pipeline(config_path=".ci-pipeline.yml"):
    """加载流水线"""
    try:
        return load_pipeline(config_path)
    except Exception as e:
        log_error(f"加载流水线失败: {e}")
        return None


HTML_STYLE = """
<style>
    body { font-family: Arial, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }
    .container { max-width: 1000px; margin: 0 auto; background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
    h1 { color: #333; border-bottom: 2px solid #4CAF50; padding-bottom: 10px; }
    h2 { color: #555; margin-top: 30px; }
    .btn { display: inline-block; padding: 10px 20px; margin: 5px; text-decoration: none; border-radius: 4px; cursor: pointer; border: none; font-size: 14px; }
    .btn-primary { background: #4CAF50; color: white; }
    .btn-primary:hover { background: #45a049; }
    .btn-secondary { background: #2196F3; color: white; }
    .btn-secondary:hover { background: #0b7dda; }
    table { width: 100%; border-collapse: collapse; margin: 20px 0; }
    th, td { padding: 12px; text-align: left; border-bottom: 1px solid #ddd; }
    th { background-color: #4CAF50; color: white; }
    tr:hover { background-color: #f5f5f5; }
    .status-success { color: green; font-weight: bold; }
    .status-failed { color: red; font-weight: bold; }
    .card { background: #f9f9f9; padding: 15px; margin: 10px 0; border-left: 4px solid #4CAF50; }
    .alert { padding: 15px; margin: 10px 0; border-radius: 4px; }
    .alert-info { background: #d1ecf1; color: #0c5460; border: 1px solid #bee5eb; }
    .nav { margin: 20px 0; }
    form { margin: 20px 0; }
    label { display: block; margin: 10px 0; }
    input[type="text"] { padding: 8px; width: 400px; }
</style>
"""


@app.route("/")
def index():
    """首页"""
    pipeline = _get_pipeline()
    total_steps = sum(len(s.steps) for s in pipeline.stages) if pipeline else 0

    with history_lock:
        recent = execution_history[-5:] if execution_history else []
        recent_executions = [
            {
                "time": exec.get("time", ""),
                "pipeline_name": exec.get("pipeline_name", ""),
                "success": exec.get("success", False),
            }
            for exec in recent
        ]

    html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>CI/CD 流水线引擎</title>
    {HTML_STYLE}
</head>
<body>
    <div class="container">
        <h1>CI/CD 流水线引擎</h1>

        <div class="nav">
            <a href="{url_for('index')}" class="btn btn-secondary">首页</a>
            <a href="{url_for('run_pipeline_route')}" class="btn btn-primary">运行流水线</a>
            <a href="{url_for('history')}" class="btn btn-secondary">执行历史</a>
        </div>

        <h2>流水线状态</h2>
        <div class="card">
            <p><strong>配置文件:</strong> .ci-pipeline.yml</p>
            {'<p><strong>流水线名称:</strong> ' + pipeline.name + '</p>' if pipeline else '<p class="status-failed">未加载流水线配置</p>'}
            {'<p><strong>阶段数:</strong> ' + str(len(pipeline.stages)) + '</p>' if pipeline else ''}
            {'<p><strong>总步骤数:</strong> ' + str(total_steps) + '</p>' if pipeline else ''}
        </div>

        <h2>最近执行</h2>
        {'<table><tr><th>时间</th><th>流水线</th><th>状态</th></tr>' +
         ''.join(f'<tr><td>{e["time"]}</td><td>{e["pipeline_name"]}</td>'
                 f'<td class="{"status-success" if e["success"] else "status-failed"}">'
                 f'{"成功" if e["success"] else "失败"}</td></tr>' for e in recent_executions) +
         '</table>' if recent_executions else '<p>暂无执行记录</p>'}
    </div>
</body>
</html>
"""
    return html


@app.route("/run", methods=["GET", "POST"])
def run_pipeline_route():
    """运行流水线"""
    if request.method == "POST":
        config_path = request.form.get("config_path", ".ci-pipeline.yml")

        def run_in_background():
            try:
                pipeline = load_pipeline(config_path)
                exit_code = run_pipeline(pipeline)

                with history_lock:
                    execution_history.append({
                        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "pipeline_name": pipeline.name,
                        "success": exit_code == 0,
                        "exit_code": exit_code,
                    })
                log_info(f"流水线执行完成: {pipeline.name}, 退出码: {exit_code}")
            except Exception as e:
                log_error(f"流水线执行失败: {e}")

        thread = threading.Thread(target=run_in_background)
        thread.start()

        flash("流水线已在后台启动")
        return redirect(url_for("index"))

    return f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>运行流水线</title>
    {HTML_STYLE}
</head>
<body>
    <div class="container">
        <h1>运行流水线</h1>
        <div class="nav">
            <a href="{url_for('index')}" class="btn btn-secondary">返回首页</a>
        </div>
        <form method="POST">
            <label>配置文件路径:<br>
                <input type="text" name="config_path" value=".ci-pipeline.yml" style="width: 400px; padding: 8px;">
            </label>
            <div style="margin-top: 20px;">
                <button type="submit" class="btn btn-primary">开始运行</button>
                <a href="{url_for('index')}" class="btn btn-secondary">取消</a>
            </div>
        </form>
    </div>
</body>
</html>
"""


@app.route("/history")
def history():
    """执行历史"""
    with history_lock:
        executions = list(reversed(execution_history))

    html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>执行历史</title>
    {HTML_STYLE}
</head>
<body>
    <div class="container">
        <h1>执行历史</h1>
        <div class="nav">
            <a href="{url_for('index')}" class="btn btn-secondary">返回首页</a>
        </div>
"""
    if executions:
        html += "<table><tr><th>序号</th><th>时间</th><th>流水线</th><th>状态</th></tr>"
        for i, exec in enumerate(executions, 1):
            status_class = "status-success" if exec.get("success") else "status-failed"
            status_text = "成功" if exec.get("success") else "失败"
            html += f"<tr><td>{i}</td><td>{exec.get('time', '')}</td>"
            html += f"<td>{exec.get('pipeline_name', '')}</td>"
            html += f'<td class="{status_class}">{status_text}</td></tr>'
        html += "</table>"
    else:
        html += "<p>暂无执行记录</p>"

    html += """
    </div>
</body>
</html>
"""
    return html


@app.route("/api/status")
def api_status():
    """API: 获取状态"""
    pipeline = _get_pipeline()
    with history_lock:
        return jsonify({
            "pipeline_loaded": pipeline is not None,
            "pipeline_name": pipeline.name if pipeline else None,
            "stages": len(pipeline.stages) if pipeline else 0,
            "execution_count": len(execution_history),
        })


def start_web_server(host="127.0.0.1", port=5000, debug=False):
    """启动 Web 服务器"""
    print(f"启动 Web 界面: http://{host}:{port}")
    app.run(host=host, port=port, debug=debug)


if __name__ == "__main__":
    start_web_server()
