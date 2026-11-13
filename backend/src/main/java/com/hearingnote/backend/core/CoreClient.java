package com.hearingnote.backend.core;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.hearingnote.backend.common.ApiException;
import com.hearingnote.backend.common.ErrorCode;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.io.Resource;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.client.MultipartBodyBuilder;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

/**
 * Core(파이썬 분석 서버)를 부르는 일만 하는 클래스.
 *
 * <p>Core의 성공 JSON은 내용을 바꾸지 않고 그대로 돌려준다.
 * Core가 실패를 알려 주거나 연결이 안 되면 ApiException으로 바꿔서 던진다.
 * <ul>
 *   <li>Core 오류 본문이 {"code", "message"} 모양 → 같은 HTTP 상태, 같은 code·message</li>
 *   <li>Core 오류 본문을 읽을 수 없음 → 502 CORE_ERROR</li>
 *   <li>Core가 꺼져 있음(연결 거부) → 502 CORE_ERROR</li>
 *   <li>제한 시간을 넘김 → 504 CORE_TIMEOUT</li>
 * </ul>
 */
@Component
public class CoreClient {

    private static final Logger log = LoggerFactory.getLogger(CoreClient.class);

    private final WebClient webClient;
    private final ObjectMapper objectMapper;

    public CoreClient(WebClient coreWebClient, ObjectMapper objectMapper) {
        this.webClient = coreWebClient;
        this.objectMapper = objectMapper;
    }

    /** GET 요청을 보내고 JSON을 받는다. 예: getJson("/v1/dataset/{id}", "34872") */
    public JsonNode getJson(String path, Object... pathValues) {
        return await(webClient.get()
                .uri(path, pathValues)
                .retrieve()
                .onStatus(HttpStatusCode::isError, this::toApiException)
                .bodyToMono(JsonNode.class));
    }

    /** 본문 없이 POST 요청을 보내고 JSON을 받는다. */
    public JsonNode postJson(String path, Object... pathValues) {
        return await(webClient.post()
                .uri(path, pathValues)
                .retrieve()
                .onStatus(HttpStatusCode::isError, this::toApiException)
                .bodyToMono(JsonNode.class));
    }

    /**
     * 올라온 PDF를 Core의 변환 주소로 그대로 전달한다.
     *
     * @param pdf      PDF 파일 내용
     * @param filename 사용자가 올린 원래 파일 이름
     * @param lecture  강의 이름(선택). 없으면 null
     */
    public JsonNode convert(Resource pdf, String filename, String lecture) {
        MultipartBodyBuilder form = new MultipartBodyBuilder();
        form.part("pdf", pdf).filename(filename).contentType(MediaType.APPLICATION_PDF);
        if (lecture != null) {
            form.part("lecture", lecture);
        }
        // Content-Type은 직접 쓰지 않는다. 구분선(boundary)은 WebClient가 만들어 붙인다.
        return await(webClient.post()
                .uri("/v1/convert")
                .body(BodyInserters.fromMultipartData(form.build()))
                .retrieve()
                .onStatus(HttpStatusCode::isError, this::toApiException)
                .bodyToMono(JsonNode.class));
    }

    /** 파일(HTML, 이미지)을 받는다. 내용과 함께 파일 종류(Content-Type)도 가져온다. */
    public CoreFile getFile(String path, Object... pathValues) {
        return await(webClient.get()
                .uri(path, pathValues)
                .retrieve()
                .onStatus(HttpStatusCode::isError, this::toApiException)
                .toEntity(byte[].class)
                .map(this::toCoreFile));
    }

    private CoreFile toCoreFile(ResponseEntity<byte[]> response) {
        if (response.getBody() == null) {
            throw ApiException.of(ErrorCode.CORE_ERROR);
        }
        HttpHeaders headers = response.getHeaders();
        MediaType contentType = headers.getContentType();
        return new CoreFile(
                response.getBody(),
                contentType != null ? contentType : MediaType.APPLICATION_OCTET_STREAM,
                headers.getFirst(HttpHeaders.CONTENT_DISPOSITION));
    }

    /**
     * Core의 응답이 올 때까지 기다린다.
     * 기다리다 생긴 문제(연결 실패, 시간 초과, JSON이 아닌 응답)는 ApiException으로 바꾼다.
     */
    private <T> T await(Mono<T> request) {
        T result;
        try {
            result = request.block();
        } catch (ApiException e) {
            throw e;
        } catch (RuntimeException e) {
            if (isTimeout(e)) {
                log.warn("Core 응답이 제한 시간을 넘겼습니다.");
                throw ApiException.of(ErrorCode.CORE_TIMEOUT);
            }
            // 자세한 원인(내부 주소 포함)은 로그에만 남긴다.
            log.warn("Core 호출에 실패했습니다: {}", e.toString());
            throw ApiException.of(ErrorCode.CORE_ERROR);
        }
        if (result == null) {
            log.warn("Core가 빈 응답을 보냈습니다.");
            throw ApiException.of(ErrorCode.CORE_ERROR);
        }
        return result;
    }

    /** 예외의 원인을 따라가며 "시간 초과"가 있는지 본다. */
    private boolean isTimeout(Throwable error) {
        for (Throwable cause = error; cause != null; cause = cause.getCause()) {
            if (cause instanceof io.netty.handler.timeout.TimeoutException
                    || cause instanceof java.util.concurrent.TimeoutException) {
                return true;
            }
        }
        return false;
    }

    /** Core가 4xx·5xx로 답했을 때: 본문을 읽어서 ApiException으로 바꾼다. */
    private Mono<ApiException> toApiException(ClientResponse response) {
        HttpStatusCode status = response.statusCode();
        return response.bodyToMono(String.class)
                .defaultIfEmpty("")
                .map(body -> parseCoreError(status, body));
    }

    private ApiException parseCoreError(HttpStatusCode status, String body) {
        try {
            JsonNode json = objectMapper.readTree(body);
            if (json != null && json.path("code").isTextual() && json.path("message").isTextual()
                    && !json.path("code").asText().isBlank()) {
                return new ApiException(status, json.path("code").asText(), json.path("message").asText());
            }
        } catch (JsonProcessingException e) {
            // JSON이 아니면 아래에서 CORE_ERROR로 처리한다.
        }
        log.warn("Core가 약속한 모양이 아닌 오류를 보냈습니다. HTTP 상태: {}", status.value());
        return ApiException.of(ErrorCode.CORE_ERROR);
    }
}
