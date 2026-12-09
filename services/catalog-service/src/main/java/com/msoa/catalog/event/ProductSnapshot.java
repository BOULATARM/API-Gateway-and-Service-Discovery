package com.msoa.catalog.event;

import com.msoa.catalog.model.Product;
import java.math.BigDecimal;

public record ProductSnapshot(Long id, String name, String category, BigDecimal price,
                              String image, String description) {
    public static ProductSnapshot from(Product product) {
        return new ProductSnapshot(product.id(), product.name(), product.category(),
                product.price(), product.image(), product.description());
    }
}
