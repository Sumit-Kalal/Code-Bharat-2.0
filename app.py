import os, sys
import json
import re
import uuid
import hashlib
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from loaders import DataLoader
from router import RequestRouter
from delay_predictor import DelayPredictor
from policy_bot import PolicyBot
from tickets import TicketSystem

app = Flask(__name__)
app.secret_key = 'commpulse_secure_key_2026_change_in_production'

# Core AI & System Engines
mock_path = os.path.join(os.path.dirname(__file__), '..', 'ps2_mock_company')
dl = DataLoader(base_path=mock_path)
router = RequestRouter()
predictor = DelayPredictor()
policy_bot = PolicyBot()
ticket_sys = TicketSystem(data_dir=os.path.join(os.path.dirname(__file__), 'data'))

# Load users from users.json which includes passwords
users_file_path = os.path.join(os.path.dirname(__file__), 'data', 'users.json')
with open(users_file_path) as f:
    users_data = json.load(f)

# Load departments from mock company data
departments = set()
for u in users_data.values():
    if u.get('department'):
        departments.add(u['department'])

def seed_initial_tickets():
    if not ticket_sys.tickets['tickets']:
        requests = dl.load_requests()
        for r in requests:
            ticket_sys.create_ticket(
                requester_id=r['from_id'],
                title=r['subject'],
                body=r['body']
            )

seed_initial_tickets()

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Authentication required', 'redirect': '/login'}), 401
        return f(*args, **kwargs)
    return decorated

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET'])
def login_page():
    return render_template('login.html')

@app.route('/register', methods=['GET'])
def register_page():
    return render_template('register.html')

@app.route('/api/auth/login', methods=['POST'])
def api_login():
    data = request.json or {}
    user_id = data.get('user_id', '')
    password = data.get('password', '')

    user = users_data.get(user_id, {})
    stored_password = user.get('password', '')
    if user:
        # Check if password is hashed (starts with pbkdf2: or sha256:) or is plaintext for backward compat
        if stored_password.startswith('pbkdf2:') or stored_password.startswith('sha256:'):
            password_valid = check_password_hash(stored_password, password)
        else:
            password_valid = stored_password == password
    else:
        password_valid = False

    if user and password_valid:
        session['user_id'] = user_id
        session['user_name'] = user.get('name', '')
        session['user_role'] = user.get('role', 'Employee')
        session['user_dept'] = user.get('department', '')
        return jsonify({
            'success': True,
            'user_id': user_id,
            'name': user.get('name'),
            'role': user.get('role'),
            'department': user.get('department')
        })
    return jsonify({'success': False, 'error': 'Invalid credentials'}), 401

@app.route('/api/auth/register', methods=['POST'])
def api_register():
    data = request.json or {}

    # Validate required fields
    full_name = data.get('full_name', '').strip()
    work_email = data.get('work_email', '').strip()
    password = data.get('password', '')
    confirm_password = data.get('confirm_password', '')
    department = data.get('department', '').strip()
    designation = data.get('designation', '').strip()

    employee_id = data.get('employee_id', '').strip() or None
    phone_number = data.get('phone_number', '').strip() or None

    errors = []

    # Validate full name
    if not full_name:
        errors.append('Full name is required')

    # Validate email format
    email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not work_email:
        errors.append('Work email is required')
    elif not re.match(email_pattern, work_email):
        errors.append('Invalid email format')

    # Check for duplicate email (user_id derived from email)
    user_id_from_email = work_email.split('@')[0].upper()
    if user_id_from_email in users_data:
        errors.append('Email already registered')

    # Validate password
    if not password:
        errors.append('Password is required')
    elif len(password) < 8:
        errors.append('Password must be at least 8 characters')
    elif password != confirm_password:
        errors.append('Passwords do not match')

    # Validate department against existing departments
    if department and department not in departments:
        errors.append(f'Invalid department. Available: {", ".join(sorted(departments))}')

    # Validate designation (non-empty if provided)
    if not designation:
        errors.append('Designation is required')

    if errors:
        return jsonify({'success': False, 'errors': errors}), 400

    # Create new user with secure password hash
    new_user_id = f"E{len(users_data) + 20:02d}"  # E21, E22, etc.
    hashed_password = generate_password_hash(password)

    new_user = {
        'id': new_user_id,
        'password': hashed_password,
        'name': full_name,
        'email': work_email,
        'department': department,
        'role': 'Employee',  # Default role - never admin or approver
        'employee_id': employee_id,
        'phone_number': phone_number,
        'designation': designation,
        'created_at': datetime.now().isoformat()
    }

    # Save to users.json (in-memory for now, but persists)
    users_data[new_user_id] = new_user
    with open(users_file_path, 'w') as f:
        json.dump(users_data, f, indent=2)

    return jsonify({
        'success': True,
        'message': 'Registration successful',
        'user_id': new_user_id,
        'name': full_name,
        'role': 'Employee',
        'department': department
    })

@app.route('/api/departments', methods=['GET'])
def get_departments():
    return jsonify(sorted(list(departments)))

@app.route('/api/auth/logout', methods=['POST'])
def api_logout():
    session.clear()
    return jsonify({'success': True})

@app.route('/api/auth/me', methods=['GET'])
def api_current_user():
    if 'user_id' not in session:
        return jsonify({'authenticated': False}), 401
    return jsonify({
        'authenticated': True,
        'user_id': session['user_id'],
        'name': session.get('user_name', ''),
        'role': session.get('user_role', ''),
        'department': session.get('user_dept', '')
    })

@app.route('/api/employees', methods=['GET'])
@login_required
def get_employees():
    # Load from users.json which has the employee data with passwords
    with open(os.path.join(os.path.dirname(__file__), 'data', 'users.json')) as f:
        users = json.load(f)
    # Remove passwords from response for security
    safe_users = {}
    for uid, data in users.items():
        safe_users[uid] = {
            'id': data.get('id'),
            'name': data.get('name'),
            'department': data.get('department'),
            'role': data.get('role'),
            'reports_to': data.get('reports_to')
        }
    return jsonify(safe_users)

@app.route('/api/pending', methods=['GET'])
@login_required
def get_pending_requests():
    """Get pending tickets for the current user based on their role and relationships."""
    user_id = session['user_id']
    user_role = session.get('user_role', 'Employee')
    user_dept = session.get('user_dept', '')

    all_tickets = list(ticket_sys.tickets['tickets'].values())
    pending = []

    for t in all_tickets:
        # Skip already completed/finalized tickets
        if t.get('status') in ['approved', 'rejected', 'resolved', 'closed']:
            continue

        status = t.get('status', 'open')
        department = t.get('department', '')
        display_status = status

        # Check user relationships to this ticket
        is_requester = user_id == t.get('requester_id')
        is_approver = user_id in t.get('approvers', [])
        is_assignee = user_id in t.get('assignee_ids', [])
        is_dept_head = user_role == 'Department Head' and user_dept == department
        is_admin = user_role == 'Administrator'
        is_director = user_role == 'Director'

        # Admin sees all pending tickets
        if is_admin:
            pending.append({**t, 'display_status': display_status})
            continue

        # Director sees all open tickets (approval authority for high-value requests)
        if is_director:
            pending.append({**t, 'display_status': display_status})
            continue

        # Department Head - sees department-related tickets and tickets they approve
        if user_role == 'Department Head':
            # Dept head can see tickets from their department OR tickets they need to approve
            if (is_dept_head or is_assignee or is_approver) and status == 'open':
                pending.append({**t, 'display_status': display_status})
            continue

        # Approver role - sees tickets they need to approve
        if user_role == 'Approver':
            if is_approver and status == 'open':
                pending.append({**t, 'display_status': display_status})
            continue

        # Employees: requester sees their submitted tickets
        # Approvers see tickets awaiting their approval
        # Assignees see tickets assigned to them
        if is_requester:
            pending.append({**t, 'display_status': display_status})
        elif is_approver and status == 'open':
            pending.append({**t, 'display_status': display_status})
        elif is_assignee:
            pending.append({**t, 'display_status': display_status})

    return jsonify(pending)

@app.route('/api/tickets', methods=['GET'])
@login_required
def get_tickets():
    user_id = session['user_id']
    tickets = ticket_sys.get_tickets_for_user(user_id)
    return jsonify(tickets)

@app.route('/api/tickets/<ticket_id>', methods=['GET'])
@login_required
def get_ticket(ticket_id):
    user_id = session['user_id']
    ticket = ticket_sys.tickets['tickets'].get(ticket_id)
    if not ticket:
        return jsonify({'error': 'Ticket not found'}), 404

    # Check authorization - user must have access to this ticket
    is_access = (
        user_id == ticket.get('requester_id') or
        user_id in ticket.get('approvers', []) or
        user_id in ticket.get('assignee_ids', [])
    )

    user_role = session.get('user_role', '')
    if not is_access and user_role not in ['Department Head', 'Director', 'Administrator']:
        return jsonify({'error': 'Not authorized to access this ticket'}), 403

    return jsonify(ticket)

@app.route('/api/analyze', methods=['POST'])
@login_required
def analyze():
    data = request.json or {}
    text = data.get('text', '')
    requester_id = session['user_id']

    mock_req = {'id': 'TMP', 'from_id': requester_id, 'body': text, 'subject': text[:30]}
    routed = router.route(mock_req)
    predicted_hours = predictor.predict_completion(mock_req)
    policy_res = policy_bot.answer_question(mock_req)

    return jsonify({
        'amount': routed.get('amount'),
        'urgency': routed.get('urgency'),
        'approval_chain': routed.get('approval_chain', []),
        'predicted_hours': round(predicted_hours, 1),
        'policy_match': policy_res.get('policy'),
        'flag': routed.get('flag')
    })

@app.route('/api/tickets/create', methods=['POST'])
@login_required
def create_ticket():
    data = request.json or {}
    requester_id = session['user_id']
    title = data.get('title', '')
    body = data.get('body', '')

    ticket_id = ticket_sys.create_ticket(requester_id, title, body)
    ticket = ticket_sys.tickets['tickets'].get(ticket_id)
    return jsonify(ticket)

@app.route('/api/tickets/<ticket_id>/action', methods=['POST'])
@login_required
def ticket_action():
    data = request.json or {}
    ticket_id = request.view_args['ticket_id']
    user_id = session['user_id']
    action = data.get('action', 'approve')
    text = data.get('text', '')
    reason = data.get('reason', '')

    ticket = ticket_sys.tickets['tickets'].get(ticket_id)
    if not ticket:
        return jsonify({'error': 'Ticket not found'}), 404

    # Check authorization: user must be requester, approver, or have relevant role
    is_requester = user_id == ticket.get('requester_id')
    is_approver = user_id in ticket.get('approvers', [])
    is_assignee = user_id in ticket.get('assignee_ids', [])
    user_role = session.get('user_role', '')

    if not (is_requester or is_approver or is_assignee or user_role in ['Department Head', 'Director']):
        return jsonify({'error': 'Not authorized to perform this action'}), 403

    # Additional authorization check for approval actions
    if action in ['approve', 'reject']:
        # Must be in the approvers list and ticket must be open
        if user_id not in ticket.get('approvers', []):
            if user_role not in ['Department Head', 'Director', 'Administrator']:
                return jsonify({'error': 'Not authorized to approve this request'}), 403
        if ticket.get('status') in ['approved', 'rejected', 'resolved', 'closed']:
            return jsonify({'error': 'Ticket not pending approval'}), 400

    if action == 'approve':
        result, err = ticket_sys.perform_approval_action(ticket_id, 'approve', user_id, comment=text)
        if err:
            return jsonify({'error': err}), 400
    elif action == 'reject':
        if not reason:
            return jsonify({'error': 'Rejection requires a reason'}), 400
        result, err = ticket_sys.perform_approval_action(ticket_id, 'reject', user_id, reason=reason)
        if err:
            return jsonify({'error': err}), 400
    elif action == 'comment':
        ticket['history'].append({
            'at': datetime.now().isoformat(),
            'action': 'comment',
            'by': user_id,
            'text': text
        })
        ticket_sys._save_tickets()
    elif action == 'request_info':
        if not reason:
            return jsonify({'error': 'Request for info requires a reason'}), 400
        result, err = ticket_sys.perform_approval_action(ticket_id, 'request_info', user_id, reason=reason, comment=text)
        if err:
            return jsonify({'error': err}), 400

    return jsonify(ticket_sys.tickets['tickets'][ticket_id])

@app.route('/api/policy/ask', methods=['POST'])
def ask_policy():
    data = request.json or {}
    question = data.get('question', '')
    mock_req = {'subject': question, 'body': question}
    res = policy_bot.answer_question(mock_req)
    return jsonify(res)

@app.route('/requests/<ticket_id>', methods=['GET'])
@login_required
def request_detail(ticket_id):
    """Serve the dedicated request detail page for a specific ticket."""
    user_id = session['user_id']
    ticket = ticket_sys.tickets['tickets'].get(ticket_id)
    if not ticket:
        return render_template('index.html', error='Ticket not found')

    # Check authorization - user must have access to this ticket
    is_requester = user_id == ticket.get('requester_id')
    is_approver = user_id in ticket.get('approvers', [])
    is_assignee = user_id in ticket.get('assignee_ids', [])
    user_role = session.get('user_role', '')

    is_access = is_requester or is_approver or is_assignee or user_role in ['Department Head', 'Director', 'Administrator']

    if not is_access:
        return render_template('index.html', error='Not authorized to access this ticket')

    # Pass request_id and employees data to frontend to auto-open the ticket detail modal
    return render_template('index.html', request_id=ticket_id, employees=employees)

@app.route('/api/bottlenecks', methods=['GET'])
def get_bottlenecks():
    return jsonify(predictor.get_bottleneck_departments())

if __name__ == '__main__':
    print('Starting CommPulse AI Web Server at http://localhost:5000')
    app.run(host='0.0.0.0', port=5000, debug=True)
