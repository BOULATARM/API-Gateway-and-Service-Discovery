"""Client gRPC d'Order vers Inventory (Lab 4).

Utilise le contrat propose par Inventory : proto/order_inventory.proto
(service OrderInventory). Seule l'operation CheckAvailability est utilisee.

Les fichiers order_inventory_pb2.py et order_inventory_pb2_grpc.py sont
generes avec :
python -m grpc_tools.protoc -I proto --python_out=. --grpc_python_out=. proto/order_inventory.proto
"""
import os

import grpc

import order_inventory_pb2
import order_inventory_pb2_grpc

GRPC_ADDRESS = os.getenv("INVENTORY_GRPC_ADDRESS", "localhost:50051")
TIMEOUT_SECONDS = float(os.getenv("INVENTORY_GRPC_TIMEOUT", "2"))

# Un canal reste ouvert et se reconnecte tout seul si Inventory redemarre.
_channel = grpc.insecure_channel(GRPC_ADDRESS)
_stub = order_inventory_pb2_grpc.OrderInventoryStub(_channel)


def check_availability(items):
    """items : liste de {"productId": int, "quantity": int}.

    Retourne True si tout le stock demande est disponible, sinon False.
    - ValueError : requete invalide (INVALID_ARGUMENT)
    - ConnectionError : Inventory injoignable ou trop lent
    """
    request = order_inventory_pb2.CheckAvailabilityRequest(
        items=[
            order_inventory_pb2.StockItem(
                product_id=int(i["productId"]), quantity=int(i["quantity"])
            )
            for i in items
        ]
    )
    try:
        response = _stub.CheckAvailability(request, timeout=TIMEOUT_SECONDS)
    except grpc.RpcError as e:
        code = e.code()
        if code == grpc.StatusCode.INVALID_ARGUMENT:
            raise ValueError(e.details() or "Invalid availability request.")
        # UNAVAILABLE, DEADLINE_EXCEEDED et autres erreurs reseau
        raise ConnectionError(f"Inventory gRPC error: {code.name}")
    return response.available
