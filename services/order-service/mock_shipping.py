"""FAUX Shipping pour tester le client sur ton PC (à ne pas déployer).
Il imite l'exigence du vrai : certificat client signé par la CA + CN=order-service + JWT technique.
"""
import json
import os
import ssl
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

import jwt

SECRET = os.environ["ORDER_SERVICE_JWT_SECRET"]


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        cert = self.connection.getpeercert()
        cn = dict(x[0] for x in cert["subject"]).get("commonName") if cert else None
        if cn != "order-service":
            return self._send(403, {"error": "identité du certificat incorrecte"})
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return self._send(401, {"error": "JWT manquant"})
        try:
            token = auth[7:]
            if jwt.get_unverified_header(token).get("typ") != "service+jwt":
                raise jwt.InvalidTokenError("typ")
            claims = jwt.decode(token, SECRET, algorithms=["HS256"],
                                audience="shipping-service", issuer="order-service")
            if claims.get("scope") != "shipping:status:read" or claims["exp"] - claims["iat"] > 60:
                raise jwt.InvalidTokenError("scope/durée")
        except jwt.InvalidTokenError:
            return self._send(401, {"error": "JWT technique invalide"})
        prefix = "/api/shipments/order/"
        if not self.path.startswith(prefix):
            return self._send(403, {"error": "interdit"})
        order_id = self.path[len(prefix):]
        if order_id == "inconnu":
            return self._send(404, {"error": "commande inconnue"})
        self._send(200, {"orderId": order_id, "status": "SHIPPED"})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    d = sys.argv[1]
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(f"{d}/server.crt", f"{d}/server.key")
    ctx.load_verify_locations(f"{d}/ca.crt")
    ctx.verify_mode = ssl.CERT_REQUIRED
    srv = HTTPServer(("127.0.0.1", 9443), Handler)
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    srv.serve_forever()
