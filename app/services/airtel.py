
import random
import time
import hashlib

def airtel_api(payload):
    """
    Simulate Airtel API with realistic logic
    Validates NIDA format, checks if number exists, etc.
    """
    print('Sent to Airtel:', payload)
    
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
    
    # 80% success rate for valid format
    if random.random() < 0.80:
        return {
            'status': 'APPROVED',
            'message': f'Airtel SIM successfully activated for {full_name}',
            'transaction_id': f'AIRTEL-{nida_number[-4:]}-{sim_serial[-4:]}'
        }
    else:
        reasons = [
            'NIDA not found in system',
            'Age verification failed',
            'SIM limit exceeded for this NIDA'
        ]
        return {
            'status': 'REJECTED',
            'message': random.choice(reasons)
        }
