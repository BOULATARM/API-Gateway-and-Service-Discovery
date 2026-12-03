package com.msoa.catalog.event;

import java.time.Instant;
import java.util.UUID;

public record ProductEvent(int schemaVersion, UUID eventId, ProductEventType eventType,
                           Instant occurredAt, String source, String aggregateType,
                           String aggregateId, ProductEventData data) {}
