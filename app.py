from flask import Flask, render_template, request, jsonify, session
from flask_cors import CORS  # ← ADD THIS
import pickle
from datetime import datetime
import bcrypt
from collections import defaultdict

app = Flask(__name__)
app.secret_key = 'super-secret-key-2026-change-in-production'
CORS(app)  # ← ADD THIS LINE (fixes NetworkError!)

# Load ML model
with open('models/spamdetector.pkl', 'rb') as f:
    spam_detector = pickle.load(f)

# In-memory storage
users = {}
predictions_db = defaultdict(list)

def require_login(f):
    def wrapper(*args, **kwargs):
        if 'user' not in session:
            return jsonify({"error": "Not authenticated"}, 401)
        return f(*args, **kwargs)
    wrapper.__name__ = f.__name__
    return wrapper

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/api/register', methods=['POST', 'OPTIONS'])  # ← ADD OPTIONS
def register():
    if request.method == 'OPTIONS':
        return '', 200
    data = request.get_json()
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')
   
    if not email or not password or len(password) < 3:
        return jsonify({"error": "Valid email and password required"}), 400
   
    if email in users:
        return jsonify({"error": "Email already exists"}), 400
   
    hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
    users[email] = hashed
    return jsonify({"message": "Registration successful! Please login."}), 201

@app.route('/api/login', methods=['POST', 'OPTIONS'])  # ← ADD OPTIONS
def login():
    if request.method == 'OPTIONS':
        return '', 200
    data = request.get_json()
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')
   
    if email not in users or not bcrypt.checkpw(password.encode('utf-8'), users[email]):
        return jsonify({"error": "Invalid credentials"}), 401
   
    session['user'] = email
    return jsonify({"message": "Login successful!", "user": email}), 200

@app.route('/api/logout', methods=['POST', 'OPTIONS'])  # ← ADD OPTIONS
def logout():
    if request.method == 'OPTIONS':
        return '', 200
    session.pop('user', None)
    return jsonify({"message": "Logged out successfully"}), 200

@app.route('/api/check-auth', methods=['GET', 'OPTIONS'])  # ← ADD OPTIONS
def check_auth():
    if request.method == 'OPTIONS':
        return '', 200
    return jsonify({
        "authenticated": 'user' in session,
        "user": session.get('user')
    }), 200

@app.route('/api/detect-spam', methods=['POST', 'OPTIONS'])  # ← ADD OPTIONS
@require_login
def detect_spam():
    if request.method == 'OPTIONS':
        return '', 200
    data = request.get_json()
    message = data.get('message', '').strip()
   
    if not message or len(message) < 3:
        return jsonify({"error": "Message too short"}), 400
   
    prediction = spam_detector.predict([message])[0]
    probabilities = spam_detector.predict_proba([message])[0]
    label = "SPAM" if prediction == 1 else "HAM"
    spam_conf = float(probabilities[1])
    ham_conf = float(probabilities[0])
   
    pred_record = {
        'id': len(predictions_db[session['user']]) + 1,
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'message': message[:100] + ('...' if len(message) > 100 else ''),
        'full_message': message,
        'prediction': label,
        'spam_confidence': spam_conf,
        'ham_confidence': ham_conf,
        'message_length': len(message),
        'word_count': len(message.split())
    }
    predictions_db[session['user']].append(pred_record)
   
    return jsonify({
        "prediction": label,
        "spam_confidence": f"{spam_conf*100:.2f}",
        "ham_confidence": f"{ham_conf*100:.2f}",
        "record_id": pred_record['id']
    }), 200

@app.route('/api/history', methods=['GET', 'OPTIONS'])  # ← ADD OPTIONS
@require_login
def get_history():
    if request.method == 'OPTIONS':
        return '', 200
    user = session['user']
    limit = int(request.args.get('limit', 10))
    recent = predictions_db[user][-limit:]
    return jsonify(recent), 200

@app.route('/api/stats', methods=['GET', 'OPTIONS'])  # ← ADD OPTIONS
@require_login
def get_stats():
    if request.method == 'OPTIONS':
        return '', 200
    user = session['user']
    preds = predictions_db[user]
    total = len(preds)
   
    if total == 0:
        return jsonify({
            "total_messages": 0, "spam_count": 0, "ham_count": 0,
            "spam_percentage": 0, "avg_spam_confidence": "0.00%", "avg_message_length": "0"
        })
   
    spam_count = sum(1 for p in preds if p['prediction'] == 'SPAM')
    ham_count = total - spam_count
    spam_pct = (spam_count / total) * 100
    avg_spam_conf = sum(p['spam_confidence'] for p in preds) / total * 100
    avg_len = sum(p['message_length'] for p in preds) / total
   
    return jsonify({
        "total_messages": total, "spam_count": spam_count, "ham_count": ham_count,
        "spam_percentage": f"{spam_pct:.1f}", "avg_spam_confidence": f"{avg_spam_conf:.1f}%",
        "avg_message_length": f"{avg_len:.0f}"
    })

# --- Do not modify any code above this ---

# Replace the block at the end of your code with this:
if __name__ == '__main__':
    # Get debug status from environment variables, default to False for production [cite: 1131, 1174]
    debug = os.getenv('FLASK_DEBUG', 'False').lower() == 'true'
    
    # Render requires the app to listen on a port provided by the environment [cite: 1131]
    port = int(os.getenv('PORT', 5000))
    
    app.run(debug=debug, host='0.0.0.0', port=port)