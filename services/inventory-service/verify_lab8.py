"""Exercise a disposable LAB8 stack with product 1 seeded to ten units."""
import argparse
import json
import subprocess
import time
import urllib.error
import urllib.request
import uuid


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def run_in(project, service, script):
    ids = subprocess.check_output([
        'docker', 'ps', '-q', '--filter', 'label=com.docker.compose.project=' + project,
        '--filter', 'label=com.docker.compose.service=' + service
    ], text=True).split()
    require(len(ids) == 1, 'Expected one running ' + service)
    return subprocess.check_output(['docker', 'exec', '-i', ids[0], 'python', '-'],
                                   input=script, text=True, timeout=30).strip()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def call(path, body=None, token=None, expected=200):
    headers = {'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request('http://127.0.0.1:18091' + path, data, headers)
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        result = client.open(req, timeout=15)
    except urllib.error.HTTPError as error:
        result = error
    with result:
        require(result.status == expected, f'{path} returned {result.status}')
        return json.load(result)


DNS = """
import json, socket, urllib.request
for name, port in [('inventory-service', 8083), ('grpc', 50051)]:
    print(name, socket.gethostbyname(name))
    with socket.create_connection((name, port), 5):
        pass
with urllib.request.urlopen('http://inventory-service:8083/health/ready', timeout=5) as r:
    if json.load(r)['status'] != 'ready':
        raise RuntimeError('Writer unavailable')
"""
CLIENT = """
import app, inventory_grpc
if app.STANDALONE or not app.USE_GRPC:
    raise RuntimeError('Orders must call Inventory')
if app.INVENTORY_URL != 'http://inventory-service:8083' or inventory_grpc.GRPC_ADDRESS != 'grpc:50051':
    raise RuntimeError('Unexpected Orders configuration')
for units, expected in [(10, True), (11, False)]:
    actual = inventory_grpc.check_availability([dict(productId=1, quantity=units)])
    if actual != expected:
        raise RuntimeError('Unexpected gRPC availability')
    print('Orders CheckAvailability', units, actual)
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lab', required=True)
    parser.add_argument('--inventory', required=True)
    parser.add_argument('--disposable', required=True, action='store_true')
    args = parser.parse_args()
    for project in [args.lab, args.inventory]:
        require(project.startswith('invcol') and project.isalnum(), 'Use isolated invcol projects')
    require(args.lab != args.inventory, 'Use distinct projects')
    port = subprocess.check_output(['docker', 'ps', '--filter', 'label=com.docker.compose.project=' + args.lab,
                                    '--filter', 'label=com.docker.compose.service=gateway',
                                    '--format', '{{.Ports}}'], text=True)
    require('127.0.0.1:18091->8080/tcp' in port, 'Unexpected Gateway binding')
    registry = call('/registry/services')['services']
    require(registry.get('inventory-service') == 'http://inventory-service:8083', 'Inventory registration')
    health = call('/orders/health')
    require(health['standalone'] is False and health['grpc'] is True, 'Orders integration disabled')
    print('Gateway', run_in(args.lab, 'gateway', DNS))
    print('Orders', run_in(args.lab, 'orders-service', DNS + CLIENT))
    api = '/inventory/api/inventory/'
    dashboard = '/inventory/api/dashboard/inventory'
    call(dashboard, expected=401)
    token = run_in(args.inventory, 'dashboard',
                   "import json; print(json.load(open('/run/role/config'))['READ_TOKEN'])")

    def verify(reserved):
        stock = call(api + '1')
        require(stock['quantity'] == 10 and stock['reservedQuantity'] == reserved, 'Unexpected stock')
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            products = call(dashboard, token=token)['products']
            if any(p['productId'] == 1 and p['quantity'] == 10 and
                   p['reservedQuantity'] == reserved for p in products):
                print('Gateway REST and dashboard reserved', reserved)
                return
            time.sleep(.5)
        raise RuntimeError('Projection timeout')

    verify(0)
    for qty in [10, 11]:
        result = call(api + 'check', {'items': [dict(productId=1, quantity=qty)]})
        require(result['available'] == (qty == 10), 'REST availability')
    items = [dict(productId=1, quantity=2)]
    for action in ['reserve', 'release']:
        call(api + action, {'items': items}, expected=400)
    # This ID belongs to the test caller. It does not represent an Orders transaction.
    cart = dict(orderId='lab8-' + str(uuid.uuid4()), items=items)
    print('Test order', cart['orderId'], flush=True)
    try:
        for _ in range(2):
            require(call(api + 'reserve', cart)['success'], 'Reserve')
        verify(2)
        call(api + 'reserve', dict(cart, items=[dict(productId=1, quantity=3)]), expected=409)
        call(api + 'reserve', dict(orderId=str(uuid.uuid4()), items=[dict(productId=1, quantity=11)]),
             expected=409)
    finally:
        require(call(api + 'release', cart)['success'], 'Release')
    require(call(api + 'release', cart)['success'], 'Release retry')
    verify(0)
    call(api + 'reserve', cart, expected=409)
    print('PASS Inventory contract and Orders gRPC only')


if __name__ == '__main__':
    main()
