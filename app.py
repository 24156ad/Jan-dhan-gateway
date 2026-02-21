from flask import Flask, render_template, request, jsonify, send_file
from flask_cors import CORS
import pandas as pd
import hashlib
from datetime import datetime
import os
import json

app = Flask(__name__)
CORS(app)
app.config['SECRET_KEY'] = 'jan-dhan-gateway-secret-key-2024'
app.config['TEMPLATES_AUTO_RELOAD'] = True

# Import your JanDhanGateway class
from jan_dhan_gateway import JanDhanGateway

# Initialize the gateway
gateway = JanDhanGateway("C:\\Users\\AKSHAYA\\OneDrive\\Documents\\Jan_Dhan\\jan_dhan_registry_advanced.xlsx", initial_budget=1000000)
@app.route('/')
def index():
    return render_template('dashboard.html')

@app.route('/api/dashboard')
def get_dashboard():
    """Get dashboard data"""
    try:
        dashboard = gateway.get_dashboard()
        return jsonify({
            'success': True,
            'data': dashboard
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/process_transaction', methods=['POST'])
def process_transaction():
    """Process a new transaction"""
    try:
        data = request.json
        citizen_id = data.get('citizen_id')
        scheme = data.get('scheme')
        
        result = gateway.process_transaction(citizen_id, scheme)
        return jsonify({
            'success': True,
            'data': result
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/emergency_pause', methods=['POST'])
def emergency_pause():
    """Emergency pause the system"""
    try:
        gateway.emergency_pause()
        return jsonify({'success': True, 'message': 'System paused'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/resume_system', methods=['POST'])
def resume_system():
    """Resume the system"""
    try:
        gateway.resume_system()
        return jsonify({'success': True, 'message': 'System resumed'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/ledger')
def get_ledger():
    """Get recent ledger entries"""
    try:
        lines = int(request.args.get('lines', 20))
        ledger_entries = []
        
        with open(gateway.ledger_file, 'r') as f:
            all_lines = f.readlines()
            for line in all_lines[-lines:]:
                parts = line.strip().split('|')
                if len(parts) == 6 and parts[1] != 'CitizenHash':
                    ledger_entries.append({
                        'timestamp': parts[0],
                        'citizen_hash': parts[1][:15] + '...' + parts[1][-10:],
                        'scheme': parts[2],
                        'amount': float(parts[3]),
                        'prev_hash': parts[4][:8] + '...' + parts[4][-8:],
                        'curr_hash': parts[5][:8] + '...' + parts[5][-8:]
                    })
        
        return jsonify({
            'success': True,
            'data': ledger_entries[::-1]  # Show newest first
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/citizen_status', methods=['POST'])
def citizen_status():
    """Check citizen status"""
    try:
        data = request.json
        citizen_id = data.get('citizen_id')
        citizen_hash = gateway.hash_citizen_id(citizen_id)
        
        if citizen_hash in gateway.registry_lookup:
            citizen = gateway.registry_lookup[citizen_hash]
            citizen_data = {
                'account_status': citizen['Account_Status'],
                'aadhaar_linked': citizen['Aadhaar_Linked'],
                'claim_count': citizen['Claim_Count'],
                'last_claim': str(citizen['Last_Claim_Date']),
                'income_tier': citizen['Income_Tier'],
                'scheme_eligibility': citizen['Scheme_Eligibility'],
                'region': citizen['Region_Code']
            }
            return jsonify({'success': True, 'data': citizen_data})
        else:
            return jsonify({'success': False, 'error': 'Citizen not found'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/stats')
def get_stats():
    """Get system statistics"""
    try:
        active_accounts = sum(1 for c in gateway.registry_lookup.values() 
                            if c['Account_Status'] == 'Active')
        aadhaar_linked = sum(1 for c in gateway.registry_lookup.values() 
                            if c['Aadhaar_Linked'])
        total_citizens = len(gateway.registry_lookup)
        
        # Get scheme distribution
        schemes_count = {}
        for citizen in gateway.registry_lookup.values():
            schemes = str(citizen['Scheme_Eligibility']).split(',')
            for scheme in schemes:
                scheme = scheme.strip()
                schemes_count[scheme] = schemes_count.get(scheme, 0) + 1
        
        stats = {
            'total_citizens': total_citizens,
            'active_accounts': active_accounts,
            'inactive_accounts': total_citizens - active_accounts,
            'aadhaar_linked': aadhaar_linked,
            'aadhaar_pending': total_citizens - aadhaar_linked,
            'budget_utilization': ((gateway.initial_budget - gateway.remaining_budget) / gateway.initial_budget * 100),
            'schemes_distribution': schemes_count
        }
        return jsonify({'success': True, 'data': stats})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})
@app.route('/api/schemes')
def get_schemes():
    """Get all unique schemes from registry"""
    try:
        all_schemes = set()
        for citizen in gateway.registry_lookup.values():
            schemes = str(citizen['Scheme_Eligibility']).split(',')
            for scheme in schemes:
                scheme = scheme.strip()
                if scheme:  # Only add non-empty schemes
                    all_schemes.add(scheme)
        
        return jsonify({
            'success': True,
            'schemes': list(all_schemes)
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})
@app.route('/api/export_ledger')
def export_ledger():
    """Export ledger as CSV"""
    try:
        return send_file(gateway.ledger_file, as_attachment=True)
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

if __name__ == '__main__':
    # Create necessary folders
    os.makedirs('templates', exist_ok=True)
    os.makedirs('static', exist_ok=True)
    os.makedirs('static/css', exist_ok=True)
    os.makedirs('static/js', exist_ok=True)
    os.makedirs('static/img', exist_ok=True)
    
    app.run(debug=True, port=5000, host='0.0.0.0')