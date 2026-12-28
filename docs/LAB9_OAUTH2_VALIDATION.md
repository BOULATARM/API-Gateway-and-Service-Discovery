# LAB9 - OAuth2 Security and Validation

## 1. Objective

Implement secure machine-to-machine authorization for external
applications using the OAuth2 Client Credentials grant.

The Auth Service acts as the Authorization Server.

This document addresses Q11 and Q12 within the Auth Service scope.

## 2. Architecture

External Application
        |
        | HTTPS - Client Credentials
        v
Auth OAuth2 Service (9443)
        |
        v
NGINX TLS Proxy
        |
        v
Django Auth (127.0.0.1:8081)
        |
        v
PostgreSQL (auth_db)

Resource Servers validate opaque access tokens through the
authenticated OAuth2 introspection endpoint.

The regular Auth HTTP service remains available on port 8081,
forwarding requests to NGINX on port 9080.

OAuth2 endpoints are blocked on this HTTP interface.

## 3. Q11 - Actors and authorization requirements

The external applications are confidential OAuth2 clients.
The organizations controlling the protected business resources
are the resource owners.

The Auth Service is the Authorization Server.

Payment, Inventory and Catalog are the intended Resource Servers.

| Client | Resource Server | Authorized scopes |
|---|---|---|
| accounting-client | Payment | payments:read |
| inventory-client | Inventory | inventory:read inventory:write |
| supplier-client | Catalog | products:write |

Accounting applications have read-only financial permissions.

Inventory applications can consult and update stock.

Supplier applications can request product write permissions.
Catalog must additionally enforce product ownership and restrict
suppliers to the permitted creation and update operations.

A scope alone does not establish ownership of a product.

## 4. Q12 - OAuth2 grant selection

The Client Credentials grant is used because the external
applications authenticate as machine clients rather than
interactive users.

Only confidential, registered and authorized clients can
request access tokens.

The authorization server rejects:

- Unsupported grant types.
- Public clients.
- Unknown clients.
- Invalid client secrets.
- Missing or empty scopes.
- Unauthorized scopes.
- Mixed authorized and unauthorized scopes.

## 5. Token issuance

Endpoint:

POST https://auth-oauth-service:9443/oauth/token/

Authentication:

HTTP Basic authentication using client credentials over TLS.

Request parameters:

- grant_type=client_credentials
- scope=<authorized scopes>

Token properties:

- Opaque access token.
- Bearer token type.
- Lifetime of 300 seconds.
- Explicit authorized scopes.
- Persistent storage in PostgreSQL.

OAuth2 machine tokens are separated from user JWT authentication.

## 6. Token introspection

Endpoint:

POST https://auth-oauth-service:9443/oauth/introspect/

Resource Server identities:

| Identity | Accepted scopes |
|---|---|
| payments-resource-server | payments:read |
| inventory-resource-server | inventory:read inventory:write |
| catalog-resource-server | products:write |

Introspection requires authenticated Resource Server credentials.

The server validates:

- Resource Server identity and credentials.
- Token existence and integrity.
- Token expiration and revocation.
- Associated client application.
- Authorized client scopes.
- Resource Server scope restrictions.

Valid responses contain active status, client identity,
scope, token type and expiration.

Invalid or unauthorized tokens return active=false.

Responses are protected against caching.

Malformed, duplicated and oversized token parameters are rejected.

## 7. TLS and bypass protection

OAuth2 communication uses HTTPS on port 9443.

The NGINX proxy enforces TLS 1.2 or TLS 1.3.

The server certificate is issued by DSBD-LAB9-OAUTH-CA.

Certificate validity:

- Start: 2026-12-25
- End: 2027-03-25

The certificate includes the internal Kubernetes DNS names
required for hostname verification.

The Django application listens exclusively on loopback.

OAuth2 requests through the regular HTTP service are rejected.

Only POST requests are accepted on the token and
introspection endpoints.

TLS provides server authentication and transport encryption.
OAuth2 client authentication uses confidential client secrets.

This OAuth2 interface does not require client TLS certificates.

## 8. Kubernetes deployment

Auth image:

dsbd-auth:lab9-oauth2-v8

Main Kubernetes resources:

- kubernetes/auth/deployment.yaml
- kubernetes/auth/service.yaml
- kubernetes/auth/oauth/configmap.yaml
- kubernetes/auth/oauth/service.yaml
- kubernetes/lab9/auth-oauth2-migrate-job.yaml
- kubernetes/lab9/auth-oauth2-provision-job.yaml

Kubernetes Secrets:

| Secret | Purpose |
|---|---|
| auth-oauth-tls | Server certificate and private key |
| lab9-oauth-ca | Trusted CA certificate |
| lab9-oauth-client-secrets | Six confidential client credentials |

Client secrets are hashed in the application database.

TLS and provisioning secrets are mounted read-only.

Local private keys, credentials and database backups are
excluded from Git.

The OAuth2 database migrations and provisioning jobs completed
successfully. Their manifests reference the current Auth image.

## 9. Implementation files

- users/oauth_scopes.py
- users/oauth_validator.py
- users/oauth_introspection.py
- users/provision_oauth_clients.py
- users/test_oauth2.py
- users/test_oauth_introspection.py

These files are located under services/auth-service.

## 10. Automated regression tests

Validation date: 2026-12-28.

Tests were executed inside the deployed Auth container using
temporary SQLite test databases.

| Test suite | Passed | Failed | Duration |
|---|---:|---:|---:|
| Token issuance | 17 | 0 | 157.708 s |
| Token introspection | 25 | 0 | 74.504 s |
| Total | 42 | 0 | 232.212 s |

Both test suites returned exit code 0.

Temporary databases were destroyed after execution.

PostgreSQL application and token counts remained unchanged
during these regression tests.

## 11. Kubernetes HTTPS network validation

A temporary Kubernetes Pod simulated the three external
applications and the three Resource Servers.

The Pod used the trusted CA and read-only credential mounts.

| Test category | Passed | Failed |
|---|---:|---:|
| Authorized token issuance | 3 | 0 |
| Forbidden scopes | 4 | 0 |
| Invalid client secret | 1 | 0 |
| Authorized introspection | 3 | 0 |
| Resource Server isolation | 6 | 0 |
| Invalid introspection | 4 | 0 |
| HTTP and GET protection | 4 | 0 |
| Total | 25 | 0 |

Network test exit code: 0.

The following introspection matrix was verified:

| Client | Payment | Inventory | Catalog |
|---|---|---|---|
| Accounting | Active | Inactive | Inactive |
| Inventory | Inactive | Active | Inactive |
| Supplier | Inactive | Inactive | Active |

This matrix represents Authorization Server decisions,
not actual business operations on the Resource Servers.

## 12. TLS trust validation

| Scenario | Observed result | Status |
|---|---|---|
| Trusted CA | HTTP 405 on GET request | PASS |
| CA not trusted | SSLCertVerificationError | PASS |

The HTTP 405 response confirms successful TLS establishment
followed by rejection of the unsupported HTTP method.

TLS tests: 2/2 passed.

Exit code: 0.

## 13. Infrastructure and data integrity

After validation:

- Six deployments were available.
- Kafka and PostgreSQL PVCs remained Bound.
- Six OAuth2 applications remained registered.
- Access token count increased from 16 to 19.
- Three newly issued tokens were active at the final check.
- Sixteen previous tokens were expired.
- Eight shipment records remained available.
- The temporary OAuth2 audit Pod was deleted.
- The Git working tree was clean.

The three additional tokens were expected results of the
successful network issuance tests.

Their validity is limited to 300 seconds.
No existing token records were deleted.

## 14. HPA observations

Auth scaled from one to four replicas during the regression
test phase.

Kubernetes events confirmed CPU utilization above the
configured 70 percent target.

After the workload decreased, Auth scaled down to two replicas.

At the final infrastructure check:

| Service | CPU utilization | Target | Replicas |
|---|---:|---:|---:|
| Auth | 14% | 70% | 2 |
| Shipping | 11% | 70% | 1 |

This observation confirms HPA activity but is not a controlled
reproduction of the LAB9 Flash Sale workload.

## 15. Reproduction

Start the existing Minikube environment and verify that the
Auth deployment, OAuth2 service and required Secrets exist.

Run the isolated regression suites:

    kubectl exec deployment/auth-deployment -c auth -- env POSTGRES_HOST= python manage.py test users.test_oauth2 --verbosity=2

    kubectl exec deployment/auth-deployment -c auth -- env POSTGRES_HOST= python manage.py test users.test_oauth_introspection --verbosity=2

For network validation, use a temporary client Pod with:

- The current Auth image.
- The OAuth2 CA mounted read-only.
- Required client credentials mounted read-only.
- Service Account token mounting disabled.
- TLS certificate and hostname verification enabled.

Never print access tokens or client secret values.

Successful network issuance creates temporary access token
records in PostgreSQL.

Delete the temporary client Pod after validation.

## 16. Remaining integration work

The Authorization Server implementation has been validated.

The actual Payment, Inventory and Catalog applications were
not deployed in this individual validation environment.

Their integration must independently verify:

- Authenticated token introspection.
- Rejection of inactive tokens.
- Enforcement of endpoint-specific scopes.
- Accounting read-only permissions.
- Inventory read and update permissions.
- Supplier product ownership.
- Rejection of unauthorized business operations.
- Failure handling when introspection is unavailable.

Additional production improvements include automated
certificate rotation, credential rotation, secret management,
network policies and a production-grade application server.

## 17. Conclusion

| Validation category | Passed | Failed |
|---|---:|---:|
| Django regression tests | 42 | 0 |
| HTTPS network tests | 25 | 0 |
| TLS trust tests | 2 | 0 |
| Total | 69 | 0 |

All 69 OAuth2 test executions passed.

The Auth Service provides validated OAuth2 Client Credentials,
scope restrictions, authenticated introspection and TLS
transport protection.

The individual Authorization Server scope is validated.

Complete application-level validation of Q12 remains dependent
on integration with the actual Resource Servers.
