import os
import sys
import json
sys.path.insert(0, os.path.dirname(__file__))

from flask import Flask, request, jsonify, render_template, send_file
import config
from modules.database import DatabaseManager
from modules.llm_client import LLMClient
from modules.extractor import DocumentExtractor
from modules.template_filler import TemplateFiller

# Ensure directories exist
os.makedirs(config.UPLOAD_FOLDER, exist_ok=True)
os.makedirs(os.path.join(config.UPLOAD_FOLDER, "filled"), exist_ok=True)
os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = config.MAX_CONTENT_LENGTH

db = DatabaseManager()
llm = LLMClient()
extractor = DocumentExtractor()
filler = TemplateFiller()


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in config.ALLOWED_EXTENSIONS


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/upload", methods=["POST"])
def upload():
    files = request.files.getlist("files")
    if not files:
        return jsonify({"error": "未选择文件"}), 400
    results = []
    for f in files:
        if not f or not f.filename:
            continue
        if not allowed_file(f.filename):
            results.append({"filename": f.filename, "error": "不支持的文件类型"})
            continue
        save_path = os.path.join(config.UPLOAD_FOLDER, f.filename)
        f.save(save_path)
        try:
            result = extractor.extract_and_store(save_path, f.filename, db, llm)
            results.append(result)
        except Exception as e:
            results.append({"filename": f.filename, "error": str(e)})
    return jsonify({"results": results})


@app.route("/api/documents", methods=["GET"])
def list_documents():
    docs = db.get_all_documents()
    return jsonify({"documents": docs})


@app.route("/api/documents/<int:doc_id>", methods=["DELETE"])
def delete_document(doc_id):
    db.delete_document(doc_id)
    return jsonify({"success": True})


@app.route("/api/extracted-data", methods=["GET"])
def get_extracted_data():
    doc_id = request.args.get("doc_id", type=int)
    data = db.get_extracted_data(doc_id=doc_id)
    return jsonify({"data": data})


@app.route("/api/fill-template", methods=["POST"])
def fill_template():
    if "template" not in request.files:
        return jsonify({"error": "未上传模板文件"}), 400
    template_file = request.files["template"]
    if not template_file.filename:
        return jsonify({"error": "文件名为空"}), 400
    ext = os.path.splitext(template_file.filename)[1].lower()
    if ext not in (".docx", ".xlsx"):
        return jsonify({"error": "模板文件必须是 .docx 或 .xlsx"}), 400

    template_path = os.path.join(config.UPLOAD_FOLDER, "template_" + template_file.filename)
    template_file.save(template_path)

    extracted_data = db.get_extracted_data()
    try:
        filled_path = filler.fill_template(template_path, extracted_data, llm)
        filled_filename = os.path.basename(filled_path)
        return jsonify({"success": True, "download_url": f"/api/download/{filled_filename}", "filename": filled_filename})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/download/<filename>")
def download(filename):
    filled_dir = os.path.join(config.UPLOAD_FOLDER, "filled")
    path = os.path.join(filled_dir, filename)
    if not os.path.exists(path):
        return jsonify({"error": "文件不存在"}), 404
    return send_file(path, as_attachment=True)


@app.route("/api/query", methods=["POST"])
def query():
    body = request.get_json(silent=True) or {}
    user_query = body.get("query", "").strip()
    if not user_query:
        return jsonify({"error": "查询内容为空"}), 400

    # Search extracted data relevant to query
    relevant = db.search_extracted_data(user_query)
    all_data = db.get_extracted_data() if not relevant else relevant

    context = json.dumps(all_data[:config.QUERY_MAX_RECORDS], ensure_ascii=False, indent=2)
    messages = [
        {"role": "system", "content": "你是一个文档智能助手，根据数据库中已提取的文档数据回答用户问题。回答要简洁、准确、专业。"},
        {"role": "user", "content": f"数据库中的提取数据如下：\n{context}\n\n用户问题：{user_query}"}
    ]
    answer = llm.chat(messages, max_tokens=1000)
    return jsonify({"answer": answer, "sources": len(all_data)})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
