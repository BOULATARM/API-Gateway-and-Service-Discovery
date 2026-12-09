package com.msoa.catalog.event;

import com.msoa.catalog.model.Product;
import org.springframework.stereotype.Component;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

@Component
public class ProductEventFactory {
    private final Clock clock;

    public ProductEventFactory(Clock catalogEventClock) {
        this.clock = catalogEventClock;
    }

    public ProductEvent created(Product product) {
        return event(ProductEventType.ProductCreated, null, product);
    }

    public ProductEvent updated(Product before, Product after) {
        return event(ProductEventType.ProductUpdated, before, after);
    }

    public ProductEvent deleted(Product product) {
        return event(ProductEventType.ProductDeleted, product, null);
    }

    private ProductEvent event(ProductEventType type, Product before, Product after) {
        Product product = after == null ? before : after;
        return new ProductEvent(1, UUID.randomUUID(), type, Instant.now(clock),
                "catalog-service", "Product", product.id().toString(),
                new ProductEventData(before == null ? null : ProductSnapshot.from(before),
                        after == null ? null : ProductSnapshot.from(after)));
    }
}
