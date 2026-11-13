package com.hearingnote.backend.core;

import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

/**
 * Core를 부를 때 쓰는 WebClient를 만든다.
 * Core 주소와 제한 시간은 application.yml(환경변수)에서 받는다. 코드에 주소를 직접 쓰지 않는다.
 */
@Configuration
public class CoreClientConfig {

    /**
     * 변환 결과 JSON에는 그림이 글자(base64)로 통째로 들어 있어서 매우 클 수 있다.
     * 기본 한도(256KB)로는 받다가 끊기므로 넉넉하게 256MB로 늘린다.
     */
    private static final int MAX_IN_MEMORY_BYTES = 256 * 1024 * 1024;

    @Bean
    public WebClient coreWebClient(
            WebClient.Builder builder,
            @Value("${hearing-note.core-url}") String coreUrl,
            @Value("${hearing-note.core-timeout-seconds}") long timeoutSeconds) {

        // PDF 변환은 몇 분씩 걸리므로, Core의 응답을 기다리는 시간을 설정 값만큼 길게 준다.
        HttpClient httpClient = HttpClient.create()
                .responseTimeout(Duration.ofSeconds(timeoutSeconds));

        return builder
                .baseUrl(removeTrailingSlash(coreUrl))
                .clientConnector(new ReactorClientHttpConnector(httpClient))
                .codecs(codecs -> codecs.defaultCodecs().maxInMemorySize(MAX_IN_MEMORY_BYTES))
                .build();
    }

    /** 주소 끝에 "/"가 있으면 "//v1/..."처럼 겹치므로 뗀다. */
    private String removeTrailingSlash(String url) {
        return url.endsWith("/") ? url.substring(0, url.length() - 1) : url;
    }
}
