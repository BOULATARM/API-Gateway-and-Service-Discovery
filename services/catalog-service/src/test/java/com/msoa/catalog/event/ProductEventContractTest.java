package com.msoa.catalog.event;

import com.msoa.catalog.model.Product;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;
import org.springframework.kafka.support.serializer.JacksonJsonSerializer;
import tools.jackson.databind.json.JsonMapper;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import static org.junit.jupiter.api.Assertions.*;

class ProductEventContractTest {
    @ParameterizedTest
    @EnumSource(ProductEventType.class)
    void threeContractsKeepSnapshotsAndNumericPrice(ProductEventType type) {
        Instant time = Instant.parse("2026-11-25T14:30:00Z");
        ProductEventFactory factory = new ProductEventFactory(Clock.fixed(time, ZoneOffset.UTC));
        Product before = new Product(42L, "Avant", "Accessories", new BigDecimal("49.90"), "", "");
        Product after = new Product(42L, "Après", "Accessories", new BigDecimal("59.90"), "", "Texte");
        ProductEvent event = switch (type) {
            case ProductCreated -> factory.created(after);
            case ProductUpdated -> factory.updated(before, after);
            case ProductDeleted -> factory.deleted(before);
        };
        assertEquals(type, event.eventType());
        assertEquals(time, event.occurredAt());
        assertNotNull(UUID.fromString(event.eventId().toString()));
        assertEquals("42", event.aggregateId());
        try (JacksonJsonSerializer<ProductEvent> serializer = new JacksonJsonSerializer<>()) {
            var json = new JsonMapper().readTree(serializer.serialize("contract-test", event));
            assertEquals(8, json.size());
            assertEquals(1, json.get("schemaVersion").asInt());
            assertEquals(type.name(), json.get("eventType").asString());
            assertEquals(time.toString(), json.get("occurredAt").asString());
            assertEquals("catalog-service", json.get("source").asString());
            assertEquals("Product", json.get("aggregateType").asString());
            assertEquals("42", json.get("aggregateId").asString());
            assertEquals(type == ProductEventType.ProductCreated, json.at("/data/before").isNull());
            assertEquals(type == ProductEventType.ProductDeleted, json.at("/data/after").isNull());
            if (type != ProductEventType.ProductDeleted) {
                assertEquals(ProductSnapshot.from(after), event.data().after());
                assertEquals(6, json.at("/data/after").size());
                assertTrue(json.at("/data/after/price").isNumber());
                assertEquals(0, new BigDecimal("59.90").compareTo(json.at("/data/after/price").decimalValue()));
            }
            if (type != ProductEventType.ProductCreated) {
                assertEquals(ProductSnapshot.from(before), event.data().before());
            }
        }
    }
}
