from app.services.vodacom import vodacom_api
from app.services.airtel import airtel_api
from app.services.tigo import tigo_api
from app.services.halotel import halotel

def send_to_telco(network, payload):

    if network == 'Vodacom':
        return vodacom_api(payload)
    
    elif network == 'airtel':
        return airtel_api(payload)
    
    elif network == 'tigo':
        return tigo_api(payload)
    
    elif network == 'halotel':
        return halotel(payload)
    
    else:
        return {
            'status': 'REJECTED',
            'message': 'Unknown network'
        }