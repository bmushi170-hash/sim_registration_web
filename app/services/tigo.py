import random
import time
import hashlib

def tigo_api(payload):
    """
    Simulate Tigo API with realistic logic
    Validates NIDA format, checks if number exists, etc.
    """
    print('Sent to Tigo:', payload)
    
    # Simulate API latency
    time.sleep(0.5)
    
    full_name = payload.get('full_name', '').strip()
    nida_number = payload.get('nida_number', '').strip()
    sim_serial = payload.get('sim_serial', '').strip()
    
    # Validation checks with realistic logic
    if not full_name or len(full_name) < 3:
        return {
            'status': 'REJECTED',
            'message': 'Invalid full name format'
        }
    
    if not nida_number or len(nida_number) < 10:
        return {
            'status': 'REJECTED',
            'message': 'Invalid NIDA number'
        }
    
    # Simulate NIDA verification - certain NIDs might fail
    nida_hash = hashlib.md5(nida_number.encode()).hexdigest()
    random.seed(nida_hash)  # Consistent results for same NIDA
    
    # 82% success rate for valid format
    if random.random() < 0.82:
        return {
            'status': 'APPROVED',
            'message': f'Tigo SIM successfully activated for {full_name}',
            'transaction_id': f'TIGO-{nida_number[-4:]}-{sim_serial[-4:]}'
        }
    else:
        reasons = [
            'Invalid name format',
            'NIDA blocked - contact support',
            'Database connection error'
        ]
        return {
            'status': 'REJECTED',
            'message': random.choice(reasons)
        }