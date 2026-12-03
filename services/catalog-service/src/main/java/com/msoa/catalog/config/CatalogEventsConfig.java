package com.msoa.catalog.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import java.time.Clock;

@Configuration(proxyBeanMethods = false)
public class CatalogEventsConfig {
    @Bean
    public Clock catalogEventClock() {
        return Clock.systemUTC();
    }

    @Bean("catalogEventExecutor")
    public ThreadPoolTaskExecutor catalogEventExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(1);
        executor.setMaxPoolSize(1);
        executor.setQueueCapacity(128);
        executor.setThreadNamePrefix("catalog-kafka-");
        // Default AbortPolicy: never run a blocked Kafka send on the HTTP thread.
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(15);
        return executor;
    }
}
