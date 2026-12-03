package com.msoa.catalog.event;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;
import java.util.concurrent.Executor;
import java.util.concurrent.atomic.AtomicLong;

@Component
public class KafkaProductEventPublisher {
    private static final Logger log = LoggerFactory.getLogger(KafkaProductEventPublisher.class);
    private final KafkaTemplate<String, ProductEvent> template;
    private final Executor executor;
    private final String topic;
    private final AtomicLong accepted = new AtomicLong();
    private final AtomicLong succeeded = new AtomicLong();
    private final AtomicLong failed = new AtomicLong();
    private final AtomicLong rejected = new AtomicLong();

    public KafkaProductEventPublisher(KafkaTemplate<String, ProductEvent> template,
            @Qualifier("catalogEventExecutor") Executor executor,
            @Value("${catalog.events.topic:catalog-events}") String topic) {
        this.template = template;
        this.executor = executor;
        this.topic = topic;
    }

    /** Best effort only: every failure after the database commit must stay outside HTTP. */
    public void publish(ProductEvent event) {
        accepted.incrementAndGet();
        try {
            executor.execute(() -> send(event));
        } catch (RuntimeException exception) {
            rejected.incrementAndGet();
            failure(event, "executor-rejected", exception);
        }
    }

    private void send(ProductEvent event) {
        try {
            template.send(topic, event.aggregateId(), event).whenComplete((result, exception) -> {
                if (exception != null) {
                    failure(event, "send-async", exception);
                } else {
                    succeeded.incrementAndGet();
                    log.info("catalog_event_sent eventId={} eventType={} aggregateId={} topic={} partition={} offset={} counters={}",
                            event.eventId(), event.eventType(), event.aggregateId(), topic,
                            result.getRecordMetadata().partition(), result.getRecordMetadata().offset(), statistics());
                }
            });
        } catch (RuntimeException exception) {
            failure(event, "send-immediate", exception);
        }
    }

    private void failure(ProductEvent event, String stage, Throwable exception) {
        failed.incrementAndGet();
        log.error("catalog_event_failed eventId={} eventType={} aggregateId={} topic={} stage={} counters={}",
                event.eventId(), event.eventType(), event.aggregateId(), topic, stage, statistics(), exception);
    }

    public Statistics statistics() {
        return new Statistics(accepted.get(), succeeded.get(), failed.get(), rejected.get());
    }

    public record Statistics(long accepted, long succeeded, long failed, long rejected) {}
}
