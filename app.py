import os
from flask import Flask, jsonify, request, abort
from functools import wraps
import db

app = Flask(__name__, static_folder='static', static_url_path='')
app.secret_key = os.urandom(24).hex()

# Helper decorator to secure admin API endpoints using database-backed session tokens
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({'error': 'Unauthorized access. Token missing.'}), 401
        
        token = auth_header.split(' ')[1]
        username = db.verify_session(token)
        if not username:
            return jsonify({'error': 'Unauthorized access. Invalid or expired token.'}), 401
            
        # Store username in request context if needed
        request.admin_user = username
        return f(*args, **kwargs)
    return decorated_function

# Serve index.html at root
@app.route('/')
def index():
    return app.send_static_file('index.html')

# ----------------- PUBLIC API ENDPOINTS -----------------

# Submit contact form (from website.html)
@app.route('/api/leads', methods=['POST'])
def public_submit_lead():
    data = request.json
    if not data:
        return jsonify({'error': 'No data provided'}), 400
        
    name = data.get('name')
    email = data.get('email')
    phone = data.get('phone', '')
    company = data.get('company', '')
    source = data.get('source', 'Website')
    message = data.get('message')
    
    if not name or not email or not message:
        return jsonify({'error': 'Missing required fields (name, email, message)'}), 400
        
    try:
        lead_id = db.create_lead(
            name=name,
            email=email,
            phone=phone,
            company=company,
            message=message,
            source=source,
            status='new'
        )
        # Log initial system note for the new lead
        db.add_note_to_lead(lead_id, "Lead submitted via public contact form.")
        
        return jsonify({
            'success': True,
            'message': 'Lead received successfully!',
            'lead_id': lead_id
        }), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ----------------- ADMIN AUTH ENDPOINTS -----------------

# Login endpoint
@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.json
    if not data or 'username' not in data or 'password' not in data:
        return jsonify({'error': 'Username and password required'}), 400
        
    user = db.verify_admin_user(data['username'], data['password'])
    if user:
        token = db.create_session(user['username'])
        return jsonify({
            'success': True,
            'message': 'Logged in successfully',
            'token': token,
            'username': user['username']
        }), 200
        
    return jsonify({'error': 'Invalid username or password'}), 401

# Logout endpoint
@app.route('/api/auth/logout', methods=['POST'])
def logout():
    auth_header = request.headers.get('Authorization')
    if auth_header and auth_header.startswith('Bearer '):
        token = auth_header.split(' ')[1]
        db.delete_session(token)
    return jsonify({'success': True, 'message': 'Logged out successfully'}), 200

# Check login session status
@app.route('/api/auth/session', methods=['GET'])
def check_session():
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return jsonify({'logged_in': False}), 200
        
    token = auth_header.split(' ')[1]
    username = db.verify_session(token)
    if username:
        return jsonify({'logged_in': True, 'username': username}), 200
        
    return jsonify({'logged_in': False}), 200

# ----------------- SECURED ADMIN ENDPOINTS -----------------

# Get dashboard metrics
@app.route('/api/admin/metrics', methods=['GET'])
@admin_required
def get_metrics():
    try:
        metrics = db.get_dashboard_metrics()
        return jsonify(metrics), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Get all leads with sorting/filtering
@app.route('/api/admin/leads', methods=['GET'])
@admin_required
def get_admin_leads():
    try:
        search = request.args.get('search')
        status = request.args.get('status')
        source = request.args.get('source')
        sort_by = request.args.get('sort_by', 'created_at')
        sort_order = request.args.get('sort_order', 'desc')
        
        leads = db.get_leads(
            search=search,
            status=status,
            source=source,
            sort_by=sort_by,
            sort_order=sort_order
        )
        return jsonify(leads), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Create a lead manually (from admin dashboard)
@app.route('/api/admin/leads', methods=['POST'])
@admin_required
def manual_create_lead():
    data = request.json
    if not data:
        return jsonify({'error': 'No data provided'}), 400
        
    name = data.get('name')
    email = data.get('email')
    phone = data.get('phone', '')
    company = data.get('company', '')
    source = data.get('source', 'Manual')
    message = data.get('message', '')
    status = data.get('status', 'new')
    
    if not name or not email:
        return jsonify({'error': 'Name and Email are required'}), 400
        
    try:
        lead_id = db.create_lead(
            name=name,
            email=email,
            phone=phone,
            company=company,
            message=message,
            source=source,
            status=status
        )
        # Log system note
        creator = request.admin_user
        db.add_note_to_lead(lead_id, f"Lead manually created by admin '{creator}' with status '{status}'.")
        
        return jsonify({
            'success': True,
            'message': 'Lead created successfully!',
            'lead_id': lead_id
        }), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Get a single lead's details
@app.route('/api/admin/leads/<int:lead_id>', methods=['GET'])
@admin_required
def get_single_lead(lead_id):
    try:
        lead = db.get_lead_by_id(lead_id)
        if not lead:
            return jsonify({'error': 'Lead not found'}), 404
        return jsonify(lead), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Update a lead's full details (Admin Edit)
@app.route('/api/admin/leads/<int:lead_id>', methods=['PUT'])
@admin_required
def edit_lead(lead_id):
    data = request.json
    if not data:
        return jsonify({'error': 'No update parameters provided'}), 400
        
    name = data.get('name')
    email = data.get('email')
    phone = data.get('phone', '')
    company = data.get('company', '')
    message = data.get('message', '')
    source = data.get('source', 'Manual')
    status = data.get('status', 'new')
    
    if not name or not email:
        return jsonify({'error': 'Name and Email are required'}), 400
        
    try:
        old_lead = db.get_lead_by_id(lead_id)
        if not old_lead:
            return jsonify({'error': 'Lead not found'}), 404
            
        db.update_lead_details(lead_id, name, email, phone, company, message, source, status)
        
        # Track changes and write a note
        changes = []
        if old_lead['name'] != name: changes.append(f"Name: '{old_lead['name']}' -> '{name}'")
        if old_lead['email'] != email: changes.append(f"Email: '{old_lead['email']}' -> '{email}'")
        if old_lead['phone'] != phone: changes.append(f"Phone: '{old_lead['phone']}' -> '{phone}'")
        if old_lead['company'] != company: changes.append(f"Company: '{old_lead['company']}' -> '{company}'")
        if old_lead['source'] != source: changes.append(f"Source: '{old_lead['source']}' -> '{source}'")
        if old_lead['status'] != status: changes.append(f"Status: '{old_lead['status']}' -> '{status}'")
        
        creator = request.admin_user
        if changes:
            change_msg = f"Lead details updated by admin '{creator}': " + ", ".join(changes)
            db.add_note_to_lead(lead_id, change_msg)
            
        return jsonify({'success': True, 'message': 'Lead details updated successfully'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Update a lead's status directly (inline update)
@app.route('/api/admin/leads/<int:lead_id>/status', methods=['PATCH'])
@admin_required
def update_lead_status(lead_id):
    data = request.json
    if not data or 'status' not in data:
        return jsonify({'error': 'Status field required'}), 400
        
    status = data['status'].lower()
    valid_statuses = ['new', 'contacted', 'converted']
    if status not in valid_statuses:
        return jsonify({'error': f'Invalid status. Must be one of {valid_statuses}'}), 400
        
    try:
        old_lead = db.get_lead_by_id(lead_id)
        if not old_lead:
            return jsonify({'error': 'Lead not found'}), 404
            
        if old_lead['status'] != status:
            db.update_lead_status(lead_id, status)
            creator = request.admin_user
            db.add_note_to_lead(lead_id, f"Lead status updated from '{old_lead['status']}' to '{status}' by admin '{creator}'.")
            
        return jsonify({'success': True, 'message': f'Lead status updated to {status}'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Delete a lead
@app.route('/api/admin/leads/<int:lead_id>', methods=['DELETE'])
@admin_required
def delete_lead(lead_id):
    try:
        lead = db.get_lead_by_id(lead_id)
        if not lead:
            return jsonify({'error': 'Lead not found'}), 404
            
        db.delete_lead(lead_id)
        return jsonify({'success': True, 'message': f"Lead '{lead['name']}' deleted successfully"}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Get follow-up notes for a lead
@app.route('/api/admin/leads/<int:lead_id>/notes', methods=['GET'])
@admin_required
def get_lead_notes(lead_id):
    try:
        lead = db.get_lead_by_id(lead_id)
        if not lead:
            return jsonify({'error': 'Lead not found'}), 404
            
        notes = db.get_notes_for_lead(lead_id)
        return jsonify(notes), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Add a follow-up note for a lead
@app.route('/api/admin/leads/<int:lead_id>/notes', methods=['POST'])
@admin_required
def add_lead_note(lead_id):
    data = request.json
    if not data or 'content' not in data or not data['content'].strip():
        return jsonify({'error': 'Note content required'}), 400
        
    try:
        lead = db.get_lead_by_id(lead_id)
        if not lead:
            return jsonify({'error': 'Lead not found'}), 404
            
        note_id = db.add_note_to_lead(lead_id, data['content'].strip())
        return jsonify({
            'success': True,
            'message': 'Note added successfully',
            'note_id': note_id
        }), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Change admin password
@app.route('/api/admin/change-password', methods=['POST'])
@admin_required
def change_password():
    data = request.json
    if not data or 'new_password' not in data or not data['new_password'].strip():
        return jsonify({'error': 'New password required'}), 400
        
    try:
        db.change_admin_password(request.admin_user, data['new_password'].strip())
        return jsonify({'success': True, 'message': 'Password changed successfully!'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
