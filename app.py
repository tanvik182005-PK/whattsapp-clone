from flask import Flask, render_template, request, redirect, url_for, send_from_directory, jsonify, session
import os
import json
import uuid

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'  # Add a secret key for session management

# Directories
UPLOAD_FOLDER = 'static/profile_pics'
CHAT_UPLOAD_FOLDER = 'static/chat_uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['CHAT_UPLOAD_FOLDER'] = CHAT_UPLOAD_FOLDER

# Ensure upload directories exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(CHAT_UPLOAD_FOLDER, exist_ok=True)

# JSON storage files
USERS_FILE = 'users.json'
MESSAGES_FILE = 'messages.json'

# Load users safely
try:
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, 'r') as f:
            users = json.load(f)
    else:
        users = []
except Exception as e:
    print(f"Error loading {USERS_FILE}: {e}")
    users = []

# Add Clementine AI bot user if not present
if "Clementine" not in users:
    users.append("Clementine")
    try:
        with open(USERS_FILE, 'w') as f:
            json.dump(users, f)
    except Exception as e:
        print(f"Error saving users: {e}")

# Load messages safely
try:
    if os.path.exists(MESSAGES_FILE):
        with open(MESSAGES_FILE, 'r') as f:
            messages = json.load(f)
    else:
        messages = {}
except Exception as e:
    print(f"Error loading {MESSAGES_FILE}: {e}")
    messages = {}

# Allowed file types
ALLOWED_EXTENSIONS_CHAT = {'jpg', 'jpeg', 'png', 'gif', 'pdf', 'doc', 'docx', 'txt'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in {'jpg', 'jpeg', 'png'}

def allowed_file_chat(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS_CHAT

# Login
@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        if username and username not in users:
            users.append(username)
            try:
                with open(USERS_FILE, 'w') as f:
                    json.dump(users, f)
            except Exception as e:
                print(f"Error saving users: {e}")
        session['username'] = username
        return redirect(url_for('select_user'))
    return render_template('login.html')

# Select user
@app.route('/select_user')
def select_user():
    if 'username' not in session:
        return redirect(url_for('login'))
    current_user = session['username']
    available_users = [u for u in users if u != current_user]
    # Ensure Clementine is first in the list if present
    if "Clementine" in available_users:
        available_users.remove("Clementine")
        available_users.insert(0, "Clementine")
    online_users = users
    return render_template('select_user.html', current_user=current_user, users=available_users, online_users=online_users)

# Chat
@app.route('/chat/<target_user>', methods=['GET', 'POST'])
def chat(target_user):
    if 'username' not in session:
        return redirect(url_for('login'))
    current_user = session['username']
    chat_key = '_'.join(sorted([current_user, target_user]))
    if request.method == 'POST':
        message_text = request.form['message']
        import datetime
        timestamp = datetime.datetime.utcnow().isoformat() + 'Z'
        new_message = {'sender': current_user, 'text': message_text, 'timestamp': timestamp}
        messages.setdefault(chat_key, []).append(new_message)
        try:
            with open(MESSAGES_FILE, 'w') as f:
                json.dump(messages, f, indent=4)
        except Exception as e:
            print(f"Error saving messages: {e}")
        return redirect(url_for('chat', target_user=target_user))
    chat_messages = messages.get(chat_key, [])
    return render_template('chat.html', current_user=current_user, target_user=target_user, messages=chat_messages)

# Removed duplicate chat route to fix endpoint overwrite error

# AJAX send
@app.route('/send_message', methods=['POST'])
def send_message():
    data = request.get_json()
    current_user = data['current_user']
    target_user = data['target_user']
    message_text = data['message']
    chat_key = '_'.join(sorted([current_user, target_user]))
    import datetime
    timestamp = datetime.datetime.utcnow().isoformat() + 'Z'
    new_message = {'sender': current_user, 'text': message_text, 'timestamp': timestamp}
    messages.setdefault(chat_key, []).append(new_message)

    # If target_user is Clementine, generate bot response
    bot_response = None
    if target_user == "Clementine":
        import random
        message_lower = message_text.lower()
        if any(greet in message_lower for greet in ['hi', 'hello', 'hey', 'hola']):
            bot_response_text = random.choice([
                "Hey there! How can I help you today? 😊",
                "Hello! What's on your mind?",
                "Hi! I'm here to chat with you."
            ])
        elif any(bye in message_lower for bye in ['bye', 'goodbye', 'see you']):
            bot_response_text = random.choice([
                "Goodbye! Talk to you later! 😊",
                "See you soon! Take care!",
                "Bye! Have a great day!"
            ])
        elif '?' in message_text:
            bot_response_text = random.choice([
                "That's an interesting question!",
                "Let me think about that...",
                "I don't have all the answers, but I'm here to listen!"
            ])
        else:
            bot_response_text = random.choice([
                "Oh, really? Tell me more!",
                "That's cool! What else?",
                "I love hearing from you!",
                "You're so interesting!",
                "Keep going, I'm listening!"
            ])
        bot_response = {'sender': 'Clementine', 'text': bot_response_text}
        timestamp = datetime.datetime.utcnow().isoformat() + 'Z'
        bot_response['timestamp'] = timestamp
        messages.setdefault(chat_key, []).append(bot_response)

    try:
        with open(MESSAGES_FILE, 'w') as f:
            json.dump(messages, f, indent=4)
            f.flush()
            os.fsync(f.fileno())
    except Exception as e:
        return {'status': 'error', 'message': str(e)}

    if bot_response:
        print(f"Bot response saved: {bot_response_text}")
        return {'status': 'success', 'bot_response': bot_response_text, 'messages': messages[chat_key]}
    else:
        return {'status': 'success', 'messages': messages[chat_key]}

# Update profile picture
@app.route('/update_profile', methods=['GET', 'POST'])
def update_profile():
    if request.method == 'POST':
        username = request.form['username']
        if 'profile_pic' not in request.files:
            return render_template('update_profile.html', current_user=username, error='No file part')
        file = request.files['profile_pic']
        if file.filename == '':
            return render_template('update_profile.html', current_user=username, error='No selected file')
        if file and allowed_file(file.filename):
            filename = f"{username}.jpg"
            try:
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            except Exception as e:
                return render_template('update_profile.html', current_user=username, error=f'File upload failed: {e}')
            return redirect(url_for('select_user', current_user=username))
    else:
        username = request.args.get('current_user')
    return render_template('update_profile.html', current_user=username)

# Chat file upload
@app.route('/upload_file', methods=['POST'])
def upload_file():
    current_user = request.form.get('current_user')
    target_user = request.form.get('target_user')
    if 'file' not in request.files:
        return {'status': 'error', 'message': 'No file part'}
    file = request.files['file']
    if file.filename == '':
        return {'status': 'error', 'message': 'No selected file'}
    if file and allowed_file_chat(file.filename):
        ext = file.filename.rsplit('.', 1)[1].lower()
        filename = f"{uuid.uuid4().hex}.{ext}"
        filepath = os.path.join(app.config['CHAT_UPLOAD_FOLDER'], filename)
        try:
            file.save(filepath)
        except Exception as e:
            return {'status': 'error', 'message': f'File saving failed: {e}'}
        chat_key = '_'.join(sorted([current_user, target_user]))
        new_message = {'sender': current_user, 'file': filename, 'file_type': ext}
        import datetime
        timestamp = datetime.datetime.utcnow().isoformat() + 'Z'
        new_message['timestamp'] = timestamp
        messages.setdefault(chat_key, []).append(new_message)
        try:
            with open(MESSAGES_FILE, 'w') as f:
                json.dump(messages, f, indent=4)
        except Exception as e:
            return {'status': 'error', 'message': f'Error saving message: {e}'}
        return {'status': 'success', 'filename': filename}
    else:
        return {'status': 'error', 'message': 'File type not allowed'}

# Clear chat
@app.route('/clear_chat', methods=['POST'])
def clear_chat():
    data = request.get_json()
    current_user = data.get('current_user')
    target_user = data.get('target_user')
    chat_key = '_'.join(sorted([current_user, target_user]))
    if chat_key in messages:
        messages[chat_key] = []
        try:
            with open(MESSAGES_FILE, 'w') as f:
                json.dump(messages, f, indent=4)
        except Exception as e:
            return {'status': 'error', 'message': f'Error clearing messages: {e}'}
    return {'status': 'success'}

# Edit message
@app.route('/edit_message', methods=['POST'])
def edit_message():
    data = request.get_json()
    current_user = data.get('current_user')
    target_user = data.get('target_user')
    message_index = data.get('message_index')
    new_text = data.get('new_text')
    chat_key = '_'.join(sorted([current_user, target_user]))
    if chat_key in messages and 0 <= message_index < len(messages[chat_key]):
        message = messages[chat_key][message_index]
        if message['sender'] == current_user:
            message['text'] = new_text
            try:
                with open(MESSAGES_FILE, 'w') as f:
                    json.dump(messages, f, indent=4)
            except Exception as e:
                return {'status': 'error', 'message': f'Error saving edited message: {e}'}
            return {'status': 'success', 'messages': messages[chat_key]}
        else:
            return {'status': 'error', 'message': 'Cannot edit message sent by others'}
    else:
        return {'status': 'error', 'message': 'Invalid message index'}

# Delete message
@app.route('/delete_message', methods=['POST'])
def delete_message():
    data = request.get_json()
    current_user = data.get('current_user')
    target_user = data.get('target_user')
    message_index = data.get('message_index')
    chat_key = '_'.join(sorted([current_user, target_user]))
    if chat_key in messages and 0 <= message_index < len(messages[chat_key]):
        message = messages[chat_key][message_index]
        if message['sender'] == current_user:
            messages[chat_key].pop(message_index)
            try:
                with open(MESSAGES_FILE, 'w') as f:
                    json.dump(messages, f, indent=4)
            except Exception as e:
                return {'status': 'error', 'message': f'Error saving after deleting message: {e}'}
            return {'status': 'success', 'messages': messages[chat_key]}
        else:
            return {'status': 'error', 'message': 'Cannot delete message sent by others'}
    else:
        return {'status': 'error', 'message': 'Invalid message index'}

# Profile view
@app.route('/profile/<username>', methods=['GET', 'POST'])
def profile(username):
    if request.method == 'POST':
        if 'profile_pic' not in request.files:
            return render_template('profile.html', username=username, profile_pic_url=None, error='No file part')
        file = request.files['profile_pic']
        if file.filename == '':
            return render_template('profile.html', username=username, profile_pic_url=None, error='No selected file')
        if file and allowed_file(file.filename):
            filename = f"{username}.jpg"
            try:
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            except Exception as e:
                return render_template('profile.html', username=username, profile_pic_url=None, error=f'File upload failed: {e}')
            return redirect(url_for('profile', username=username))
    profile_pic_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{username}.jpg")
    profile_pic_url = url_for('static', filename=f"profile_pics/{username}.jpg") if os.path.exists(profile_pic_path) else None
    return render_template('profile.html', username=username, profile_pic_url=profile_pic_url)

# Logout
@app.route('/logout/<current_user>')
def logout(current_user):
    return redirect(url_for('login'))


# New route to fetch chat messages for a user pair
@app.route('/get_messages', methods=['POST'])
def get_messages():
    data = request.get_json()
    current_user = data.get('current_user')
    target_user = data.get('target_user')
    chat_key = '_'.join(sorted([current_user, target_user]))
    chat_messages = messages.get(chat_key, [])
    return jsonify({'status': 'success', 'messages': chat_messages})

# Start server
if __name__ == '__main__':
    try:
        app.run(debug=True)
    except Exception as e:
        print(f"Failed to start app: {e}")
