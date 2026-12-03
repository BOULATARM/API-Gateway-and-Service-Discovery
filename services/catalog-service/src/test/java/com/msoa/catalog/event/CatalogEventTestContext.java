package com.msoa.catalog.event;

import com.msoa.catalog.repository.ProductRepository;
import com.msoa.catalog.service.ProductService;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.jdbc.support.JdbcTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;
import org.springframework.transaction.support.TransactionTemplate;
import javax.sql.DataSource;
import java.nio.file.Path;
import java.time.Clock;

/** Every context has a new file under JUnit's temporary directory, never data/catalog.db. */
final class CatalogEventTestContext implements AutoCloseable {
    final AnnotationConfigApplicationContext context;
    final ProductService service;
    final JdbcTemplate jdbc;
    final TransactionTemplate transaction;
    final DataSource dataSource;

    CatalogEventTestContext(Path database, KafkaProductEventPublisher publisher) {
        this(database, publisher, false);
    }

    CatalogEventTestContext(Path database, KafkaProductEventPublisher publisher, boolean failCommit) {
        DriverManagerDataSource source = new DriverManagerDataSource("jdbc:sqlite:" + database.toAbsolutePath());
        source.setDriverClassName("org.sqlite.JDBC");
        dataSource = source;
        jdbc = new JdbcTemplate(source);
        jdbc.execute("""
                CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT NOT NULL,
                category TEXT NOT NULL, price REAL NOT NULL CHECK(price >= 0),
                image TEXT NOT NULL DEFAULT '', description TEXT NOT NULL DEFAULT '')
                """);
        JdbcTransactionManager manager = failCommit ? new JdbcTransactionManager(source) {
            @Override
            protected void doCommit(org.springframework.transaction.support.DefaultTransactionStatus status) {
                throw new org.springframework.transaction.TransactionSystemException("Simulated commit failure");
            }
        } : new JdbcTransactionManager(source);
        manager.setRollbackOnCommitFailure(true);
        transaction = new TransactionTemplate(manager);
        context = new AnnotationConfigApplicationContext();
        context.registerBean(DataSource.class, () -> source);
        context.registerBean(JdbcTemplate.class, () -> jdbc);
        context.registerBean("transactionManager", JdbcTransactionManager.class, () -> manager);
        context.registerBean(Clock.class, Clock::systemUTC);
        context.registerBean(KafkaProductEventPublisher.class, () -> publisher);
        context.register(TransactionConfiguration.class, ProductRepository.class, ProductService.class,
                ProductEventFactory.class, ProductEventListener.class);
        context.refresh();
        service = context.getBean(ProductService.class);
    }

    int count() {
        return jdbc.queryForObject("SELECT count(*) FROM products", Integer.class);
    }

    @Override
    public void close() {
        context.close();
    }

    @Configuration(proxyBeanMethods = false)
    @EnableTransactionManagement
    static class TransactionConfiguration {}
}
