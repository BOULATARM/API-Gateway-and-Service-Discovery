"""Test du client gRPC Order -> Inventory (Lab 4, Step 6).

Usage :
    python test_grpc.py [productId] [quantiteSuffisante] [quantiteTropGrande]

Par defaut : produit 1, quantites 1 et 999999.
Le serveur gRPC d'Inventory doit tourner (localhost:50051 par defaut).
Pour une autre adresse : $env:INVENTORY_GRPC_ADDRESS="192.168.1.XX:50051"
"""
import sys

import inventory_grpc

product_id = int(sys.argv[1]) if len(sys.argv) > 1 else 1
ok_qty = int(sys.argv[2]) if len(sys.argv) > 2 else 1
big_qty = int(sys.argv[3]) if len(sys.argv) > 3 else 999999


def check(label, quantity):
    try:
        available = inventory_grpc.check_availability(
            [{"productId": product_id, "quantity": quantity}]
        )
        print(f"{label} (produit {product_id}, quantite {quantity}) -> available = {available}")
    except ValueError as e:
        print(f"{label} -> requete invalide : {e}")
    except ConnectionError as e:
        print(f"{label} -> Inventory injoignable : {e}")


check("1) Stock suffisant", ok_qty)
check("2) Stock insuffisant", big_qty)
check("3) Quantite invalide", 0)
