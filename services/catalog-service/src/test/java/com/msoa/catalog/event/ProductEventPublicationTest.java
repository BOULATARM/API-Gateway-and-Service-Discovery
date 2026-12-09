package com.msoa.catalog.event;

import com.msoa.catalog.controller.ProductController;
import com.msoa.catalog.model.Product;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.apache.kafka.common.TopicPartition;
import org.springframework.http.MediaType;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.SendResult;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import java.math.BigDecimal;
import java.nio.file.Path;
import java.time.Clock;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class ProductEventPublicationTest {
    @TempDir Path temporary;

    @SuppressWarnings("unchecked")
    @ParameterizedTest
    @ValueSource(strings = {"immediate", "asynchronous", "rejected", "listener"})
    void publicationFailureNeverChangesCommittedCrudHttpStatuses(String mode) throws Exception {
        KafkaTemplate<String, ProductEvent> template = mock(KafkaTemplate.class);
        CompletableFuture<SendResult<String, ProductEvent>> future = new CompletableFuture<>();
        if (mode.equals("immediate")) {
            when(template.send(anyString(), anyString(), any(ProductEvent.class)))
                    .thenThrow(new IllegalStateException("Simulated metadata/serialization failure"));
        } else {
            when(template.send(anyString(), anyString(), any(ProductEvent.class))).thenReturn(future);
        }
        Executor executor = mode.equals("rejected") ? task -> {
            throw new RejectedExecutionException("Simulated full bounded queue");
        } : Runnable::run;
        KafkaProductEventPublisher publisher = new KafkaProductEventPublisher(template, executor, "isolated-unit-topic");
        if (mode.equals("listener")) {
            publisher = mock(KafkaProductEventPublisher.class);
            doThrow(new IllegalStateException("Defensive listener boundary")).when(publisher).publish(any());
        }
        try (var test = new CatalogEventTestContext(temporary.resolve(mode + ".db"), publisher)) {
            var mvc = MockMvcBuilders.standaloneSetup(new ProductController(test.service)).build();
            String body = "{\"name\":\"Clavier\",\"category\":\"Accessories\",\"price\":49.9}";
            mvc.perform(post("/products").contentType(MediaType.APPLICATION_JSON).content(body))
                    .andExpect(status().isCreated()).andExpect(jsonPath("$.id").value(1))
                    .andExpect(jsonPath("$.price").value(49.9)).andExpect(jsonPath("$.image").value(""));
            assertEquals(1, test.count());
            mvc.perform(put("/products/1").contentType(MediaType.APPLICATION_JSON).content(body))
                    .andExpect(status().isOk()).andExpect(jsonPath("$.id").value(1));
            mvc.perform(get("/products/1")).andExpect(status().isOk());
            mvc.perform(get("/products")).andExpect(status().isOk()).andExpect(jsonPath("$.length()").value(1));
            mvc.perform(delete("/products/1")).andExpect(status().isNoContent()).andExpect(content().string(""));
            assertEquals(0, test.count());
            if (mode.equals("asynchronous")) future.completeExceptionally(new IllegalStateException("Late broker failure"));
            if (!mode.equals("listener")) {
                assertEquals(3, publisher.statistics().failed());
                assertEquals(0, publisher.statistics().succeeded());
                assertEquals(mode.equals("rejected") ? 3 : 0, publisher.statistics().rejected());
            }
        }
    }

    @SuppressWarnings("unchecked")
    @Test
    void acknowledgedSendUsesAggregateIdAndTracksSuccess() {
        KafkaTemplate<String, ProductEvent> template = mock(KafkaTemplate.class);
        var event = new ProductEventFactory(Clock.systemUTC()).created(new Product(12L, "X", "Y", BigDecimal.ONE, "", ""));
        var record = new ProducerRecord<String, ProductEvent>("isolated-unit-topic", event.aggregateId(), event);
        var metadata = new RecordMetadata(new TopicPartition("isolated-unit-topic", 0), 7L, 0, 0L, 0, 0);
        when(template.send("isolated-unit-topic", "12", event))
                .thenReturn(CompletableFuture.completedFuture(new SendResult<>(record, metadata)));
        var publisher = new KafkaProductEventPublisher(template, Runnable::run, "isolated-unit-topic");
        publisher.publish(event);
        verify(template).send("isolated-unit-topic", "12", event);
        assertEquals(new KafkaProductEventPublisher.Statistics(1, 1, 0, 0), publisher.statistics());
    }

    @Test
    void productionExecutorRejectsOverflowInsteadOfRunningOnCaller() throws Exception {
        var executor = new com.msoa.catalog.config.CatalogEventsConfig().catalogEventExecutor();
        executor.initialize();
        var started = new java.util.concurrent.CountDownLatch(1);
        var release = new java.util.concurrent.CountDownLatch(1);
        try {
            executor.execute(() -> {
                started.countDown();
                try { release.await(); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
            });
            assertTrue(started.await(2, java.util.concurrent.TimeUnit.SECONDS));
            for (int i = 0; i < 128; i++) executor.execute(() -> {});
            assertThrows(org.springframework.core.task.TaskRejectedException.class, () -> executor.execute(() -> {}));
        } finally {
            release.countDown();
            executor.shutdown();
        }
    }
}
