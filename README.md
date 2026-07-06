# 🎓 Harvy AI Classroom

Harvy is a lightweight, local-first AI tutor built with Python, Flask, and SQLite. It features a completely self-contained Retrieval-Augmented Generation (RAG) system, allowing you to upload PDF textbooks and chat with them using local memory.

Designed with a sleek "Chalkboard & Pencil" dark-mode UI, Harvy is fully optimized for mobile terminals (like Termux on Android) and desktop environments alike.

## ✨ Features
* **Isolated Desk Memory:** Upload a PDF to a specific "desk" (chat session). Harvy will only reference that specific document for that lesson, preventing context bleeding.
* **Knowledge Vault (Semantic Cache):** Harvy saves answers locally. If you ask a similar question later, Harvy instantly recalls the answer from local SQLite memory (saving API costs and working offline).
* **Zero Heavy Vector DBs:** Uses a lightweight BM25-style keyword matching system running entirely inside standard SQLite.
* **Model Selector:** Switch between different Groq LLMs (Llama 3, Mixtral, Gemma) seamlessly from the UI.
* **Secure Setup:** Built-in defenses against path traversal and SQL injection.

## 🚀 Installation

**1. Clone the repository and navigate to the folder:**
```bash
git clone [https://github.com/YOUR_USERNAME/Harvy-Project.git](https://github.com/YOUR_USERNAME/Harvy-Project.git)
cd Harvy-Project
```

**2. Set up a virtual environment:**
```bash
python -m venv env
source env/bin/activate  # On Windows use: env\Scripts\activate
```

**3. Install the required dependencies:**
```bash
pip install -r requirements.txt
```

**4. Add your API Key:**
```bash
export GROQ_API_KEY="gsk_your_actual_key_here"
```

**5. Usage — Start the Flask server:**
```bash
python Harvy.py
```

Open your web browser and navigate to:
👉 http://0.0.0.0:5000 (or http://localhost:5000)
​📱 Mobile Tip: If running on Termux, we highly recommend rotating your device to landscape mode for the best classroom UI experience!
