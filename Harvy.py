from flask import Flask, request, jsonify, render_template
import sqlite3
import os
import json
import uuid
import difflib
from werkzeug.utils import secure_filename
from pypdf import PdfReader
import openai

app = Flask(__name__)

# =========================
# CONFIG & PATH SAFETY
# =========================
openai.api_key = os.environ.get("GROQ_API_KEY")
openai.api_base = "https://api.groq.com/openai/v1"
DEFAULT_MODEL = "llama-3.3-70b-versatile"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE_DIR, "harvy.db")
UPLOAD = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD, exist_ok=True)

ALLOWED_EXTENSIONS = {'pdf'}
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# =========================
# ISOLATED DESK DATABASE
# =========================
def init_db():
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("CREATE TABLE IF NOT EXISTS chats (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS messages (chat_id INTEGER, role TEXT, content TEXT)")
    # Documents now belong to a specific chat_id
    c.execute("CREATE TABLE IF NOT EXISTS documents (chat_id INTEGER, name TEXT, content TEXT)")
    # Cache now isolated per chat desk
    c.execute("CREATE TABLE IF NOT EXISTS knowledge_cache (chat_id INTEGER, query TEXT, response TEXT, UNIQUE(chat_id, query))")
    conn.commit()
    conn.close()

def create_chat(first_message):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    title = first_message[:30].strip() + "..." if len(first_message) > 30 else first_message.strip()
    c.execute("INSERT INTO chats (title) VALUES (?)", (title or "New Class",))
    chat_id = c.lastrowid
    conn.commit()
    conn.close()
    return chat_id

def get_chats():
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    rows = c.execute("SELECT id, title FROM chats ORDER BY id DESC").fetchall()
    conn.close()
    return [{"id": r[0], "title": r[1]} for r in rows]

def save_message(chat_id, role, content):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("INSERT INTO messages VALUES (?,?,?)", (chat_id, role, content))
    conn.commit()
    conn.close()

def get_messages(chat_id):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    msgs = c.execute("SELECT role, content FROM messages WHERE chat_id=?", (chat_id,)).fetchall()
    conn.close()
    return [{"role": m[0], "content": m[1]} for m in msgs]

def delete_chat_from_db(chat_id):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    # Cascading delete wipes EVERYTHING related to this specific lesson
    c.execute("DELETE FROM chats WHERE id=?", (chat_id,))
    c.execute("DELETE FROM messages WHERE chat_id=?", (chat_id,))
    c.execute("DELETE FROM documents WHERE chat_id=?", (chat_id,))
    c.execute("DELETE FROM knowledge_cache WHERE chat_id=?", (chat_id,))
    conn.commit()
    conn.close()

# =========================
# ISOLATED RAG & KNOWLEDGE
# =========================
def get_cached_response(user_input, chat_id):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    rows = c.execute("SELECT query, response FROM knowledge_cache WHERE chat_id=?", (chat_id,)).fetchall()
    conn.close()
    if not rows: return None
    
    queries = [r[0] for r in rows]
    matches = difflib.get_close_matches(user_input, queries, n=1, cutoff=0.7)
    
    if matches:
        for r in rows:
            if r[0] == matches[0]: return r[1]
    return None

def save_to_cache(chat_id, query, response):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO knowledge_cache (chat_id, query, response) VALUES (?,?,?)", (chat_id, query, response))
    conn.commit()
    conn.close()

# Retrieve now filters by chat_id so older PDFs are strictly ignored
def retrieve(query, chat_id):
    if not chat_id: return []
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    docs = c.execute("SELECT content FROM documents WHERE chat_id=?", (chat_id,)).fetchall()
    conn.close()
    
    words = query.lower().split()
    scored = []
    for d in docs:
        try:
            chunks = json.loads(d[0])
            for ch in chunks:
                score = sum(1 for w in words if w in ch.lower())
                if score > 0: scored.append((score, ch))
        except json.JSONDecodeError: continue
    scored.sort(reverse=True)
    return [c[1] for c in scored[:5]]

def generate(user_input, model_name, chat_id):
    chunks = retrieve(user_input, chat_id)
    context = "\n\n".join(chunks) if chunks else "No background classroom documents found for this specific lesson."
    
    prompt = (
        f"You are Harvy, an expert AI classroom tutor. Use the context provided to answer accurately.\n"
        f"IMPORTANT: Always use clean Markdown formatting.\n"
        f"- Use ### for section titles.\n"
        f"- Use **Bold** for definitions.\n"
        f"- Use explicit code blocks (like ```python) for scripts.\n\n"
        f"Classroom Context:\n{context}\n\n"
        f"Student Query: {user_input}"
    )
    try:
        res = openai.ChatCompletion.create(
            model=model_name,
            messages=[{"role": "user", "content": prompt}]
        )
        return res["choices"][0]["message"]["content"]
    except Exception as e:
        return f"⚠️ **Tutor Error:** ({str(e)})"

# =========================
# ENDPOINTS
# =========================
@app.route("/")
def home():
    return render_template("index.html")

@app.route("/chats")
def list_chats():
    return jsonify(get_chats())

@app.route("/messages/<int:chat_id>")
def list_messages(chat_id):
    return jsonify(get_messages(chat_id))

@app.route("/chat", methods=["POST"])
def chat():
    data = request.json or {}
    msg = data.get("message", "").strip()
    chat_id = data.get("chat_id")
    selected_model = data.get("model", DEFAULT_MODEL)
    
    if not msg: return jsonify({"error": "Blank"}), 400
    if not chat_id: chat_id = create_chat(msg)
        
    cached_reply = get_cached_response(msg, chat_id)
    if cached_reply:
        reply = f"{cached_reply}\n\n*(💡 Recalled from memory)*"
    else:
        reply = generate(msg, selected_model, chat_id)
        save_to_cache(chat_id, msg, reply)
        
    save_message(chat_id, "user", msg)
    save_message(chat_id, "assistant", reply)
    return jsonify({"reply": reply, "chat_id": chat_id})

@app.route("/delete/<int:chat_id>", methods=["DELETE"])
def delete_chat(chat_id):
    delete_chat_from_db(chat_id)
    return jsonify({"success": True})

@app.route("/upload", methods=["POST"])
def upload():
    if 'file' not in request.files: return jsonify({"reply": "⚠️ No file."}), 400
    f = request.files["file"]
    
    # Check if frontend passed an active chat_id
    chat_id = request.form.get("chat_id")
    
    safe_name = secure_filename(f.filename)
    unique_name = f"{uuid.uuid4().hex}_{safe_name}"
    path = os.path.join(UPLOAD, unique_name)
    f.save(path)
    
    # If no chat exists, create a new lesson titled after the PDF!
    if not chat_id or chat_id == "null":
        chat_id = create_chat(f"📚 {safe_name}")
    else:
        chat_id = int(chat_id)
    
    try:
        reader = PdfReader(path)
        text = "".join([p.extract_text() for p in reader.pages if p.extract_text()])
        chunks = [text[i:i+800] for i in range(0, len(text), 800) if len(text[i:i+800]) > 100]
        
        conn = sqlite3.connect(DB)
        c = conn.cursor()
        c.execute("INSERT INTO documents VALUES (?,?,?)", (chat_id, safe_name, json.dumps(chunks[:30])))
        conn.commit()
        conn.close()
        
        reply_text = f"📝 **Classroom update:** '{safe_name}' is now locked into this desk."
        # Save the upload directly into chat history so it shows up on reload!
        save_message(chat_id, "user", f"📎 Uploaded Reference Document: {safe_name}")
        save_message(chat_id, "assistant", reply_text)
        
        return jsonify({"reply": reply_text, "chat_id": chat_id})
    except Exception as e:
        return jsonify({"reply": f"⚠️ Failed. {str(e)}"}), 500

if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
