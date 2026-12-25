# LAB 9 - JWT Security: Auth and Shipping

## 1. Scope

Student: Mouad Boulatar

Services:
- Auth Service
- Shipping Service
- API Gateway integration

Validation date: 25 December 2026

## 2. Q4 - Public and protected endpoints

| Service | Method | Endpoint | Authorization |
|---|---|---|---|
| Auth | POST | /api/auth/register/ | Public |
| Auth | POST | /api/auth/login/ | Public |
| Auth | GET | /api/auth/me/ | Authenticated user |
| Auth | POST | /api/auth/logout/ | Authenticated user |
| Shipping | GET | /api/shipments | ADMIN |
| Shipping | POST | /api/shipments | ADMIN |
| Shipping | GET | /api/shipments/order/{orderId} | ADMIN or technical Order identity |
| Shipping | PATCH | /api/shipments/{id}/status | ADMIN |

CUSTOMER users cannot access Shipping endpoints because
the current shipment model does not contain a user
ownership field.

This conservative policy prevents unauthorized access
to shipment information.

## 3. Q5 - JWT claims and validation

Auth generates user JWTs using HS256.

User claims:
- sub: user identifier
- role: user role
- iat: issuance timestamp
- exp: expiration timestamp

User token lifetime: 3600 seconds.

Shipping validates:
- Bearer authentication header
- HS256 signature
- Required claims
- Expiration
- Subject and role format
- Endpoint permissions

Auth additionally checks that the user exists.

## 4. Q6 - Validation architecture

The API Gateway forwards the Authorization header
to the destination microservice.

Auth and Shipping independently validate JWTs.

The Gateway is not the sole security boundary.

Direct access to Shipping without a JWT returns 401,
even when the API Gateway is bypassed.

Kubernetes services:
- auth-service:8081
- shipping-service:9192
- gateway-service:8080
- nginx-service:80

Local test access:
- NGINX: localhost:8080
- FastAPI Gateway: localhost:8082

## 5. Technical service identity

Shipping supports a dedicated technical JWT for Order.

Technical token claims:
- iss: order-service
- sub: order-service
- aud: shipping-service
- scope: shipping:status:read
- iat: issuance timestamp
- exp: expiration timestamp

JWT header type: service+jwt

Maximum token lifetime: 60 seconds.

The technical signing key is independent of the
user JWT signing key.

The technical identity can only read shipment status
by order identifier.

The response contains only:
- orderId
- status

Recipient names and addresses are excluded.

The Order client was simulated during validation.
The actual Order service still requires integration.

## 6. Secret management

User JWT verification key:
- Kubernetes secret: auth-secret
- Key: DJANGO_SECRET_KEY
- Shipping environment variable: JWT_SECRET_KEY

Technical JWT key:
- Kubernetes secret: order-shipping-jwt-secret
- Key: ORDER_SERVICE_JWT_SECRET

Docker Compose configuration uses environment variables.

Actual secret values are excluded from Git.

The Shipping Django secret remains independent.

## 7. Q7 - Automated tests

Final automated test results:

| Service | Database | Passed |
|---|---|---|
| Auth | SQLite | 12/12 |
| Shipping | SQLite | 35/35 |
| Shipping | PostgreSQL | 35/35 |

Total: 82 successful test executions.
Distinct tests: 47.

Tests include:
- Missing JWT
- Invalid JWT
- Expired JWT
- Invalid signature
- Insufficient role
- Authorized ADMIN
- Invalid technical issuer
- Invalid technical audience
- Invalid technical subject
- Invalid technical scope
- Excessive technical token lifetime
- Invalid timestamp format
- Missing technical signing key
- Independent signing keys
- Technical identity endpoint restrictions
- Existing Kafka and shipment behavior

## 8. Runtime validation through NGINX

| Scenario | Expected | Actual |
|---|---|---|
| Auth without JWT | 401 | 401 |
| Shipping without JWT | 401 | 401 |
| Shipping invalid JWT | 401 | 401 |
| Shipping expired JWT | 401 | 401 |
| CUSTOMER Auth profile | 200 | 200 |
| CUSTOMER Shipping list | 403 | 403 |
| CUSTOMER Shipping by order | 403 | 403 |
| ADMIN Auth profile | 200 | 200 |
| ADMIN Shipping list | 200 | 200 |
| ADMIN Shipping by order | 200 | 200 |

All listed runtime tests passed.

## 9. Runtime technical JWT validation

| Scenario | Expected | Actual |
|---|---|---|
| Read shipment status | 200 | 200 |
| List shipments | 401 | 401 |
| Create shipment | 401 | 401 |
| Modify shipment | 401 | 401 |
| Unknown order | 404 | 404 |

Minimal response verified.
Personal data excluded.
All five tests passed with exit code 0.

## 10. FastAPI Gateway validation

Both Auth and Shipping were registered successfully.

| Scenario | Expected | Actual |
|---|---|---|
| Gateway health | 200 | 200 |
| Auth without JWT | 401 | 401 |
| Shipping without JWT | 401 | 401 |
| Shipping invalid JWT | 401 | 401 |
| CUSTOMER Auth profile | 200 | 200 |
| CUSTOMER Shipping | 403 | 403 |
| ADMIN Shipping | 200 | 200 |
| ADMIN Shipping by order | 200 | 200 |

The existing Gateway forwards Authorization headers
without requiring a proxy implementation change.

## 11. Infrastructure and data integrity

Final Kubernetes validation:
- Auth: 1/1 available
- Shipping: 1/1 available
- Gateway: 1/1 available
- PostgreSQL: 1/1 available
- Kafka: 1/1 available
- NGINX: 1/1 available

Both persistent volume claims remain Bound.

HPA:
- Auth: 1 percent CPU, target 70 percent
- Shipping: 1 percent CPU, target 70 percent
- Minimum replicas: 1
- Maximum replicas: 6

Final database counts:
- Auth users: 4
- Shipments: 8

The temporary ADMIN test account was deleted.
Its absence was verified in PostgreSQL.

## 12. Reproduction

Build local images:
    docker build -t dsbd-auth:lab9-jwt ./services/auth-service
    docker build -t dsbd-shipping:lab9-jwt-v2 ./services/shipping-service
    docker build -t dsbd-gateway:lab9 ./api-gateway

Load images:
    minikube image load dsbd-auth:lab9-jwt
    minikube image load dsbd-shipping:lab9-jwt-v2
    minikube image load dsbd-gateway:lab9

Prerequisites:
- Existing LAB8 PostgreSQL and Kafka infrastructure
- Existing Auth and Shipping Kubernetes secrets
- Independent technical JWT secret
- Metrics Server for HPA

Apply manifests:
    kubectl apply -f kubernetes/auth/
    kubectl apply -f kubernetes/shipping/
    kubectl apply -f kubernetes/gateway/

Expose Gateway:
    kubectl port-forward service/gateway-service 8082:8080

Register Auth and Shipping through /registry/register.

Registration addresses:
- http://auth-service:8081
- http://shipping-service:9192

## 13. Known limitations

- The actual Order client integration remains pending.
- Gateway registration is in memory and unauthenticated.
- Gateway registration must be repeated after restart.
- Gateway health checks do not verify service registration.
- User JWTs use a shared symmetric signing key.
- Immediate token revocation is not implemented.
- Deleting a user does not immediately invalidate
  previously issued JWTs in Shipping.
- The temporary test account may have a retained
  UserCreated Kafka event.
- Direct SQL test account changes do not publish events.
- Internal HTTP transport is not yet encrypted.
- Django development servers are used for the local LAB.
- Production deployment requires additional hardening.

mTLS and OAuth 2.0 are separate LAB9 phases.

## 14. Conclusion

JWT authentication and role-based authorization were
implemented and validated for Auth and Shipping.

The FastAPI Gateway successfully forwards JWTs.

Shipping enforces authentication independently,
including direct access that bypasses the Gateway.

A restricted technical identity was validated for
shipment status consultation.

Existing PostgreSQL data and HPA functionality
were preserved.

These results validate the individual JWT implementation
and tested integration scope, not every microservice
of the complete group application.
