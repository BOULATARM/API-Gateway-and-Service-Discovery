package com.msoa.catalog.event;

public record ProductEventData(ProductSnapshot before, ProductSnapshot after) {}
