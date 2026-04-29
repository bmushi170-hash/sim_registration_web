import random
import time
import hashlib

def vodacom_api(payload):
    """
    Simulate Vodacom API with realistic logic
    Validates NIDA format, checks if number exists, etc.
    """
    print('Sent to Vodacom:', payload)
    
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
    
    # 85% success rate for valid format
    if random.random() < 0.85:
        return {
            'status': 'APPROVED',
            'message': f'Vodacom SIM successfully activated for {full_name}',
            'transaction_id': f'VOD-{nida_number[-4:]}-{sim_serial[-4:]}'
        }
    else:
        reasons = [
            'NIDA verification failed - records mismatch',
            'Account already has active SIM',
            'NIDA flagged - contact support'
        ]
        return {
            'status': 'REJECTED',
            'message': random.choice(reasons)
        }
