package com.msoa.catalog.event;

import com.msoa.catalog.dto.UpdateProductRequest;
import com.msoa.catalog.service.ProductService;
import org.apache.kafka.clients.admin.Admin;
import org.apache.kafka.clients.admin.NewTopic;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfSystemProperty;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import tools.jackson.databind.json.JsonMapper;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.DriverManager;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import static org.junit.jupiter.api.Assertions.*;

/** Opt-in against an existing broker. Never touches catalog-events or data/catalog.db. */
@SpringBootTest
@EnabledIfSystemProperty(named = "catalog.kafka.integration.bootstrap", matches = ".+")
class ProductEventIntegrationTest {
    private static final String TOPIC = "catalog-producer-it-" + UUID.randomUUID();
    @Autowired ProductService service;
    @Autowired KafkaProductEventPublisher publisher;
    @Autowired PlatformTransactionManager transactionManager;

    @DynamicPropertySource
    static void isolatedResources(DynamicPropertyRegistry properties) throws Exception {
        String bootstrap = System.getProperty("catalog.kafka.integration.bootstrap");
        try (Admin admin = Admin.create(Map.of("bootstrap.servers", bootstrap))) {
            admin.createTopics(List.of(new NewTopic(TOPIC, 1, (short) 1)
                    .configs(Map.of("retention.ms", "3600000"))))
                    .all().get(15, TimeUnit.SECONDS);
        }
        Path database = Files.createTempDirectory("catalog-kafka-it-").resolve("catalog.db");
        String url = "jdbc:sqlite:" + database.toAbsolutePath();
        try (var connection = DriverManager.getConnection(url); var statement = connection.createStatement()) {
            statement.execute("""
                    CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT NOT NULL,
                    category TEXT NOT NULL, price REAL NOT NULL CHECK(price >= 0),
                    image TEXT NOT NULL DEFAULT '', description TEXT NOT NULL DEFAULT '')
                    """);
        }
        properties.add("spring.datasource.url", () -> url);
        properties.add("spring.kafka.bootstrap-servers", () -> bootstrap);
        properties.add("catalog.events.topic", () -> TOPIC);
        System.out.println("ISOLATED_KAFKA_TEST_TOPIC=" + TOPIC);
        System.out.println("ISOLATED_SQLITE_TEST_DATABASE=" + database);
    }

    @Test
    void realBootProducerCommitsCrudThenSendsThreeEventsToIsolatedKafka44Topic() {
        Map<String, Object> consumerProperties = Map.of(
                "bootstrap.servers", System.getProperty("catalog.kafka.integration.bootstrap"),
                "key.deserializer", StringDeserializer.class,
                "value.deserializer", StringDeserializer.class,
                "enable.auto.commit", false,
                "allow.auto.create.topics", false);
        try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(consumerProperties)) {
            var partition = new TopicPartition(TOPIC, 0);
            consumer.assign(List.of(partition));
            consumer.seekToBeginning(List.of(partition));
            var transaction = new TransactionTemplate(transactionManager);
            transaction.executeWithoutResult(status -> {
                service.createProduct(ProductServiceEventsTest.request());
                status.setRollbackOnly();
            });
            assertEquals(0, publisher.statistics().accepted());
            var created = service.createProduct(ProductServiceEventsTest.request());
            service.updateProduct(created.id(), new UpdateProductRequest("Modifié", "Accessories",
                    BigDecimal.TEN, "", "Après"));
            service.deleteProduct(created.id());
            List<org.apache.kafka.clients.consumer.ConsumerRecord<String, String>> records = new ArrayList<>();
            long deadline = System.nanoTime() + Duration.ofSeconds(20).toNanos();
            while (records.size() < 3 && System.nanoTime() < deadline) {
                consumer.poll(Duration.ofMillis(250)).forEach(records::add);
            }
            assertEquals(3, records.size());
            var mapper = new JsonMapper();
            List<String> types = new ArrayList<>();
            for (var record : records) {
                assertEquals(created.id().toString(), record.key());
                var json = mapper.readTree(record.value());
                types.add(json.get("eventType").asString());
                assertEquals(1, json.get("schemaVersion").asInt());
                assertEquals(created.id().toString(), json.get("aggregateId").asString());
                assertTrue(record.headers().lastHeader("__TypeId__") == null);
            }
            assertEquals(List.of("ProductCreated", "ProductUpdated", "ProductDeleted"), types);
            assertTrue(mapper.readTree(records.get(0).value()).at("/data/before").isNull());
            assertEquals("Clavier", mapper.readTree(records.get(1).value()).at("/data/before/name").asString());
            assertEquals("Modifié", mapper.readTree(records.get(1).value()).at("/data/after/name").asString());
            assertTrue(mapper.readTree(records.get(2).value()).at("/data/after").isNull());
            // Polling proves broker delivery; allow the producer callback to finish its counter update.
            long callbackDeadline = System.nanoTime() + Duration.ofSeconds(2).toNanos();
            while (publisher.statistics().succeeded() < 3 && System.nanoTime() < callbackDeadline) {
                Thread.onSpinWait();
            }
            assertEquals(new KafkaProductEventPublisher.Statistics(3, 3, 0, 0), publisher.statistics());
            assertTrue(service.getAllProducts().isEmpty());
        }
    }
}
