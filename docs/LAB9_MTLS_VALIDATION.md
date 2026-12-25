# LAB9 - Mutual TLS Security

## 1. Objective

Secure internal communication between Order Service and
Shipping Service using mutual TLS and a technical JWT.

## 2. Architecture

Order Service
    -> HTTPS / mTLS (9443)
    -> NGINX sidecar
    -> Django Shipping (127.0.0.1:9192)

API Gateway
    -> HTTP Shipping Service (9192)
    -> NGINX sidecar (9080)
    -> Django Shipping (127.0.0.1:9192)

The Django application is not directly accessible from
other pods.

## 3. Certificate authority

- Private laboratory CA: RSA 3072 bits.
- Server certificate: RSA 2048 bits.
- Client certificate: RSA 2048 bits.
- CA validity: 365 days.
- Server and client validity: 90 days.
- Supported protocols: TLS 1.2 and TLS 1.3.
- Expected client identity: CN=order-service.

Private keys are excluded from Git.

## 4. Authentication and authorization

Internal Order requests require both:

1. A valid client certificate signed by the laboratory CA.
2. A valid technical JWT signed with a dedicated secret.

Technical JWT claims:

- typ: service+jwt (JWT header)
- iss: order-service
- sub: order-service
- aud: shipping-service
- scope: shipping:status:read
- iat: issuance timestamp
- exp: expiration timestamp

Maximum JWT lifetime: 60 seconds.

The technical JWT secret must be different from the
user authentication JWT secret.

Order can only access:

GET /api/shipments/order/{orderId}

The response contains only orderId and status.

Listing, creating and modifying shipments are forbidden
for the Order technical identity.

## 5. Protection against bypass

- Django listens on the loopback interface.
- NGINX removes mTLS identity headers from HTTP requests.
- NGINX verifies the client certificate and identity.
- Django independently validates the technical JWT.
- Technical JWT requests over plain HTTP are rejected.

## 6. Certificate generation

From the repository root:

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/lab9/generate-mtls-certs.ps1

Certificates are generated under runtime-data/lab9-mtls.

The script refuses to overwrite a non-empty directory.

## 7. Kubernetes secrets

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/lab9/create-mtls-secrets.ps1

The script creates missing certificate secrets and verifies
existing secrets without automatically replacing them.

Required certificate secrets:

- lab9-mtls-ca
- shipping-mtls-server
- order-mtls-client

Additional required JWT secret:

- order-shipping-jwt-secret
- Key: ORDER_SERVICE_JWT_SECRET

The technical JWT secret must be provisioned separately.

## 8. Kubernetes deployment

Prerequisites:

- PostgreSQL and Kafka available.
- Auth and Shipping application secrets configured.
- Technical JWT secret configured.
- Shipping image dsbd-shipping:lab9-mtls available in Minikube.
- Metrics Server enabled.

Apply the manifests:

    kubectl apply -f kubernetes/shipping/mtls/
    kubectl apply -f kubernetes/shipping/deployment.yaml
    kubectl apply -f kubernetes/shipping/service.yaml
    kubectl apply -f kubernetes/shipping/hpa.yaml

    kubectl rollout status deployment/shipping-deployment

## 9. Security validation

| Scenario | Expected | Observed |
|---|---:|---:|
| Valid certificate and JWT | 200 | 200 |
| Valid certificate without JWT | 401 | 401 |
| Missing client certificate | 400 | 400 |
| Untrusted certificate | 400 | 400 |
| Incorrect certificate identity | 403 | 403 |
| Expired technical JWT | 401 | 401 |
| Forged mTLS headers | 401 | 401 |
| Technical JWT over HTTP | 401 | 401 |
| Forbidden shipment list | 403 | 403 |
| Forbidden PATCH method | 405 | 405 |
| Unknown order | 404 | 404 |
| Direct Django network access | Refused | Refused |

Test executions:

- SQLite application tests: 40/40.
- PostgreSQL application tests: 40/40.
- Initial network security tests: 12/12.
- Post-rotation network tests: 7/7.

Total: 99 successful test executions.
Repeated executions are not counted as distinct scenarios.

## 10. HPA validation after mTLS deployment

The HPA monitors only the Shipping application container.

- CPU request: 200m.
- Target CPU utilization: 70%.
- Minimum replicas: 1.
- Maximum replicas: 6.

Authenticated HTTP load test:

- Target throughput: 25 requests/second.
- Concurrent connections: 4.
- Duration: 240 seconds.
- Successful HTTP requests: 6000/6000.
- Average latency: 35.53 ms.
- P99 latency: 193.53 ms.
- Automatic scaling: 1 -> 2 -> 1.

This benchmark measures the authenticated HTTP path,
not HTTPS/mTLS handshake performance.

Final idle resource measurements:

| Container | CPU | Memory |
|---|---:|---:|
| Shipping | 19m | 49 Mi |
| NGINX mTLS | 1m | 3 Mi |

## 11. Certificate rotation

The certificate rotation was validated on Minikube.

- Existing Kubernetes secrets were backed up locally.
- New certificates and private keys were verified.
- Kubernetes secrets were updated.
- Certificate fingerprints were synchronized.
- Shipping was restarted using a rolling update.
- Seven post-rotation security tests passed.
- PostgreSQL retained all eight shipment records.
- PostgreSQL and Kafka persistent volumes remained bound.

Rotation is not atomic and can temporarily interrupt mTLS.

## 12. Remaining integration work

The Order client was simulated using a temporary
Kubernetes pod.

The actual Order Service must integrate:

- HTTPS endpoint shipping-mtls-service:9443.
- Client certificate and private key.
- Trusted CA certificate.
- Dedicated technical JWT.
- Certificate hostname verification.
- Request timeout and error handling.

Docker Compose mTLS integration remains pending.

Production improvements include certificate automation,
private key protection, certificate revocation, network
policies and stronger secret management.