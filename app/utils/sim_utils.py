"""
Network detection and SIM utilities
"""

# SIM prefixes for each network
NETWORK_PREFIXES = {
    'vodacom': ['892550', '892551', '892552'],
    'airtel': ['892550', '892553', '892554'],
    'tigo': ['892550', '892555', '892556'],
    'halotel': ['892550', '892557', '892558']
}

# Reverse mapping: prefix -> network
PREFIX_TO_NETWORK = {
    '892550': 'vodacom',  # Most common, check exact match later
    '892551': 'vodacom',
    '892552': 'vodacom',
    '892553': 'airtel',
    '892554': 'airtel',
    '892555': 'tigo',
    '892556': 'tigo',
    '892557': 'halotel',
    '892558': 'halotel',
}

def detect_network_from_sim(sim_serial):
    """
    Detect network from SIM serial number prefix
    Returns: (network_name, prefix) or (None, None) if not found
    """
    if not sim_serial or len(sim_serial) < 6:
        return None, None
    
    # Get first 6 digits (standard prefix)
    prefix = sim_serial[:6]
    
    # Check exact match
    if prefix in PREFIX_TO_NETWORK:
        return PREFIX_TO_NETWORK[prefix], prefix
    
    # Check shorter prefixes
    for i in range(6, 0, -1):
        check_prefix = sim_serial[:i]
        for net, prefixes in NETWORK_PREFIXES.items():
            if check_prefix in prefixes:
                return net, check_prefix
    
    return None, None


def validate_sim_for_network(network, sim_serial):
    """
    Validate SIM serial matches the network
    Returns: (is_valid, message)
    """
    detected_network, detected_prefix = detect_network_from_sim(sim_serial)
    
    if not detected_network:
        return False, f'Unknown SIM prefix: {sim_serial[:6]}'
    
    if detected_network.lower() != network.lower():
        return False, f'SIM is registered for {detected_network.upper()}, not {network.upper()}'
    
    return True, 'SIM is valid'


def validate_sim_serial(network, sim_serial):
    """Legacy function for backward compatibility"""
    return validate_sim_for_network(network, sim_serial)


def is_valid_sim_format(sim_serial):
    """Check if SIM has valid format"""
    if not sim_serial:
        return False
    sim_serial = str(sim_serial).strip()
    # SIM serials are usually 19-20 digits
    if not sim_serial.isdigit():
        return False
    if len(sim_serial) < 15:
        return False
    return True
