# Inventory on LAB8

These two opt-in overlays connect the official Inventory release to one existing LAB8 Gateway. No Inventory source is copied. The Orders overlay activates real network calls and currently exposes a missing orderId in Orders. Keep it out of the default stack until the Orders owner fixes the contract.

## Layout and isolation

Use Docker Compose 5.8.1 or a version supporting !reset and !override. Run from the collective repository root in a clean PowerShell session with COMPOSE_PROFILES unset. Clone into an unused sibling directory.

```powershell
git clone https://github.com/ghazlio00o/inventory-service.git ../inventory-service
git -C ../inventory-service checkout --detach 1597bf30e3d14b720a607fcb4d48a40f780b096d
git -C ../inventory-service status --short
```

Choose a fresh LAB8 project with port 18091 free. Follow [the integration guide](../../docs/LAB8_INTEGRATION_GUIDE.md) to provision local credentials. The current LAB8 file also needs ORDERS_DB_PASSWORD and the two CATALOG_POSTGRES_*_PASSWORD_FILE paths. Use LF line endings for Catalog PostgreSQL init scripts. Ensure loopback ports for Orders PostgreSQL and Catalog are unused or override ORDERS_DB_PORT and CATALOG_HTTP_PORT. Never launch a second Gateway on a used port.

The following example targets a **new disposable LAB8 project**. For an existing team deployment skip its startup and use its actual default network and unique aliases. Coordinate any Orders restart with its owner. Do not attach two Inventory stacks to one network.

```powershell
$lab = @('-p','invcol01lab','-f','compose.lab8.yaml','-f','compose.lab8.orders-inventory.yaml')
docker compose @lab config -q
docker compose @lab up -d --build --wait --wait-timeout 300
$env:LAB8_NETWORK = 'invcol01lab_default'
docker network inspect $env:LAB8_NETWORK --format '{{.Name}}'
```

Use a **separate** Inventory project. The order of the Compose files sets the Inventory build context. Check the service list before starting. It should include registration and exclude gateway. Never enable the gateway profile here.

```powershell
$stock = @('-p','invcol01stock','-f','../inventory-service/compose.inventory.yaml','-f','compose.lab8.inventory.yaml')
docker compose @stock config --services
docker compose @stock up -d --build --wait --wait-timeout 200
docker compose @stock ps -a
Invoke-RestMethod http://127.0.0.1:18091/registry/services
Invoke-RestMethod http://127.0.0.1:18091/inventory/health/ready
Invoke-RestMethod http://127.0.0.1:18091/orders/health
```

Only inventory-service:8083, grpc:50051 and registration join the LAB8 network. Neither application publishes a host port. The existing helper checks the in-memory registry every five seconds and posts inventory-service with address http://inventory-service:8083 when absent. It leaves conflicting entries untouched. Restart the disposable LAB8 Gateway with `docker compose @lab restart --no-deps gateway` and recheck the registry.

The internal backend isolates db, kafka, publisher, consumer and dashboard. The writer relays authenticated dashboard requests. Keep the seven project volumes together. The private bootstrap assumes fresh storage and creates its own roles, two databases and a three-partition topic. Never target LAB8 infrastructure with this installer. Inventory publishes inventory.events.v1.history with aggregateVersion and payload. The collective dashboard needs an agreed mapping to aggregateType and data.before/after plus an approved transport before it can consume these events.

## Contract test

Use Python 3.11 on a disposable stack only. The example assumes Catalog product 1 exists. Check that Inventory is empty and seed exactly once with ten units. This test fixture does not synchronize Catalog.

```powershell
docker compose @stock exec -T db psql -U lab8_owner -d lab8_history -v ON_ERROR_STOP=1 -c "INSERT INTO inventory(id,product_id,quantity,updated_at) SELECT gen_random_uuid(),1,10,now() WHERE NOT EXISTS (SELECT 1 FROM inventory)"
py -3.11 services/inventory-service/verify_lab8.py --lab invcol01lab --inventory invcol01stock --disposable
```

The test requires Docker access. It checks both clients' DNS and TCP connectivity, the real Orders gRPC client, Gateway REST, idempotence, rejection of missing orderId and authenticated projection convergence. Each successful run leaves a released reservation, two movements and their event history. The test caller supplies its own ID. This is not an Orders checkout. Stop the disposable projects with `docker compose @stock stop` followed by `docker compose @lab stop`. Retain the volumes.

## Orders handoff

- Keep STANDALONE=0 and USE_GRPC=1 for integration tests. Resolve Catalog through catalog-service:8082 and Shipping through shipping-service:9192. The previous localhost defaults target Orders itself.
- Allocate a stable order ID before reserve_stock and retain it across client retries. Persist an idempotency key and the basket so an uncertain outcome can be reconciled. Use the same ID for the orders row.
- Change reserve_stock, release_stock and _compensate to accept order_id and items. Send `{"orderId": order_id, "items": items}` to both REST mutations. Pass the same normalized basket to compensation and cancellation. Distinguish HTTP 400 contract errors from HTTP 409 stock conflicts.
- Route administrative CANCELLED and customer cancellation through the same shipment check and idempotent release. Record failed compensations durably and retry them. Check the committed order before compensating a failed post-commit read.
- Verify creation, payment failure, persistence failure, both cancellation paths and duplicate retries. Catalog uses Long IDs. Orders and Inventory require positive IDs no larger than 2147483647. Establish the stock provisioning policy with Catalog.

Local validation used a targeted subset with one real Gateway, Orders, Catalog, fresh PostgreSQL instances and the full Inventory stack. Auth, Shipping and the shared event infrastructure were outside the test. Orders currently returns HTTP 409 for an available product because its reserve request omits orderId.
