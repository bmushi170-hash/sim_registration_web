# this function validates sim serial based on network
def validate_sim_serial(network, sim_serial):
    prefixes = {
        'vodacom': '8925501',
        'airtel': '8925507',
        'tigo': '8925506'
    }
    expected_prefix = prefixes.get(network)

    if not expected_prefix:
        return False, 'Unknown network'
    
    if not sim_serial.startswith(expected_prefix):
        return False, f'Invalid SIM for {network.upper()}'
    
    return True, 'SIM is valid'