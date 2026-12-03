package com.msoa.catalog.event;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class ProductEventListener {
    private static final Logger log = LoggerFactory.getLogger(ProductEventListener.class);
    private final KafkaProductEventPublisher publisher;

    public ProductEventListener(KafkaProductEventPublisher publisher) {
        this.publisher = publisher;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT, fallbackExecution = false)
    public void afterCommit(ProductEvent event) {
        try {
            publisher.publish(event);
        } catch (RuntimeException exception) {
            // Defensive boundary: a committed CRUD result must not become a misleading HTTP 500.
            log.error("catalog_event_dispatch_failed eventId={} eventType={} aggregateId={}",
                    event.eventId(), event.eventType(), event.aggregateId(), exception);
        }
    }
}
