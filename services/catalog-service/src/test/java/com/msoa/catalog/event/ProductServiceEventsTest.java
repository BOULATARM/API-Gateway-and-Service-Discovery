package com.msoa.catalog.event;

import com.msoa.catalog.controller.ProductController;
import com.msoa.catalog.dto.CreateProductRequest;
import com.msoa.catalog.dto.UpdateProductRequest;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.server.ResponseStatusException;
import java.math.BigDecimal;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class ProductServiceEventsTest {
    @TempDir Path temporary;
    static CreateProductRequest request() {
        return new CreateProductRequest("Clavier", "Accessories", new BigDecimal("49.90"), null, null);
    }

    @Test
    void crudPublishesActualBeforeAfterOnlyOnceTheRowIsCommitted() {
        KafkaProductEventPublisher publisher = mock(KafkaProductEventPublisher.class);
        Path file = temporary.resolve("crud.db");
        List<ProductEvent> events = new ArrayList<>();
        // Independent connection proves database visibility outside the transaction-bound connection.
        doAnswer(invocation -> {
            ProductEvent event = invocation.getArgument(0);
            var observer = new JdbcTemplate(new DriverManagerDataSource("jdbc:sqlite:" + file.toAbsolutePath()));
            assertEquals(event.eventType() == ProductEventType.ProductDeleted ? 0 : 1,
                    observer.queryForObject("SELECT count(*) FROM products", Integer.class));
            events.add(event);
            return null;
        }).when(publisher).publish(any());
        try (var test = new CatalogEventTestContext(file, publisher)) {
            var created = test.service.createProduct(request());
            assertNotNull(created.id());
            assertEquals("", created.image());
            var updated = test.service.updateProduct(created.id(),
                    new UpdateProductRequest("Modifié", "Accessories", BigDecimal.TEN, null, "Nouveau"));
            test.service.deleteProduct(created.id());
            assertEquals(0, test.count());
            assertEquals(List.of(ProductEventType.ProductCreated, ProductEventType.ProductUpdated,
                    ProductEventType.ProductDeleted), events.stream().map(ProductEvent::eventType).toList());
            assertNull(events.get(0).data().before());
            assertEquals(ProductSnapshot.from(created), events.get(0).data().after());
            assertEquals(ProductSnapshot.from(created), events.get(1).data().before());
            assertEquals(ProductSnapshot.from(updated), events.get(1).data().after());
            assertEquals(ProductSnapshot.from(updated), events.get(2).data().before());
            assertNull(events.get(2).data().after());
            assertEquals(3, events.stream().map(ProductEvent::eventId).distinct().count());
        }
    }

    @Test
    void outerRollbackAndSqlFailureNeverPublish() {
        KafkaProductEventPublisher publisher = mock(KafkaProductEventPublisher.class);
        try (var test = new CatalogEventTestContext(temporary.resolve("rollback.db"), publisher)) {
            test.transaction.executeWithoutResult(status -> {
                test.service.createProduct(request());
                verifyNoInteractions(publisher);
                status.setRollbackOnly();
            });
            assertEquals(0, test.count());
            assertThrows(RuntimeException.class, () -> test.service.createProduct(
                    new CreateProductRequest("Invalide", "Category", BigDecimal.valueOf(-1), "", "")));
            assertEquals(0, test.count());
            verifyNoInteractions(publisher);
        }
    }

    @Test
    void failedCommitNeverPublishes() {
        KafkaProductEventPublisher publisher = mock(KafkaProductEventPublisher.class);
        try (var test = new CatalogEventTestContext(temporary.resolve("commit-failure.db"), publisher, true)) {
            assertThrows(org.springframework.transaction.TransactionSystemException.class,
                    () -> test.service.createProduct(request()));
            assertEquals(0, test.count());
            verifyNoInteractions(publisher);
        }
    }

    @ParameterizedTest
    @ValueSource(strings = {"update", "delete"})
    void rollbackRestoresExistingProductWithoutPublishing(String operation) {
        KafkaProductEventPublisher publisher = mock(KafkaProductEventPublisher.class);
        try (var test = new CatalogEventTestContext(temporary.resolve(operation + "-rollback.db"), publisher)) {
            var product = test.service.createProduct(request());
            clearInvocations(publisher);
            test.transaction.executeWithoutResult(status -> {
                if (operation.equals("update")) {
                    test.service.updateProduct(product.id(), new UpdateProductRequest("Annulé", "Category",
                            BigDecimal.ONE, "", ""));
                } else {
                    test.service.deleteProduct(product.id());
                }
                verifyNoInteractions(publisher);
                status.setRollbackOnly();
            });
            assertEquals(product, test.service.getProductById(product.id()));
            verifyNoInteractions(publisher);
        }
    }

    @Test
    void refusedBusinessOperationsAndInvalidHttpBodyNeverPublish() throws Exception {
        KafkaProductEventPublisher publisher = mock(KafkaProductEventPublisher.class);
        try (var test = new CatalogEventTestContext(temporary.resolve("refused.db"), publisher)) {
            assertThrows(ResponseStatusException.class, () -> test.service.deleteProduct(999L));
            assertThrows(ResponseStatusException.class, () -> test.service.updateProduct(999L,
                    new UpdateProductRequest("X", "Y", BigDecimal.ONE, "", "")));
            assertThrows(ResponseStatusException.class, () -> test.service.getAllProducts(null, null,
                    BigDecimal.TEN, BigDecimal.ONE, null, null));
            var mvc = MockMvcBuilders.standaloneSetup(new ProductController(test.service)).build();
            mvc.perform(post("/products").contentType(MediaType.APPLICATION_JSON)
                    .content("{\"name\":\" \",\"category\":\"X\",\"price\":-1}"))
                    .andExpect(status().isBadRequest());
            mvc.perform(get("/products/999")).andExpect(status().isNotFound());
            mvc.perform(get("/products")).andExpect(status().isOk()).andExpect(content().json("[]"));
            verifyNoInteractions(publisher);
        }
    }

    @Test
    void eventsOutsideTransactionsAreIgnored() {
        KafkaProductEventPublisher publisher = mock(KafkaProductEventPublisher.class);
        try (var test = new CatalogEventTestContext(temporary.resolve("outside.db"), publisher)) {
            test.context.publishEvent(test.context.getBean(ProductEventFactory.class).created(
                    new com.msoa.catalog.model.Product(1L, "X", "Y", BigDecimal.ONE, "", "")));
            verifyNoInteractions(publisher);
        }
    }
}
