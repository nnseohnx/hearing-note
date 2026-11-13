package com.hearingnote.backend.core;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.catchThrowableOfType;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.hearingnote.backend.common.ApiException;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import okhttp3.mockwebserver.SocketPolicy;
import okio.Buffer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;

/**
 * CoreClient가 Core를 약속대로 부르고, Core의 오류를 약속대로 바꾸는지 확인한다.
 * 진짜 Core 대신 MockWebServer(가짜 서버)를 띄워서 쓴다.
 */
class CoreClientTest {

    /** 테스트가 오래 걸리지 않게 제한 시간을 1초로 둔다. */
    private static final long TIMEOUT_SECONDS = 1;

    private MockWebServer core;
    private CoreClient coreClient;

    @BeforeEach
    void setUp() throws IOException {
        core = new MockWebServer();
        core.start();
        String coreUrl = "http://" + core.getHostName() + ":" + core.getPort();
        WebClient webClient = new CoreClientConfig()
                .coreWebClient(WebClient.builder(), coreUrl, TIMEOUT_SECONDS);
        coreClient = new CoreClient(webClient, new ObjectMapper());
    }

    @AfterEach
    void tearDown() throws IOException {
        core.shutdown();
    }

    private MockResponse jsonResponse(int status, String body) {
        return new MockResponse()
                .setResponseCode(status)
                .setHeader("Content-Type", "application/json")
                .setBody(body);
    }

    // ---------- 정상 호출 ----------

    @Test
    void getJson은_Core의_JSON을_그대로_돌려준다() throws Exception {
        core.enqueue(jsonResponse(200, "{\"provider\": \"AI 없음(기본 안내)\", \"ai_enabled\": false}"));

        JsonNode result = coreClient.getJson("/v1/provider");

        assertThat(result.get("provider").asText()).isEqualTo("AI 없음(기본 안내)");
        assertThat(result.get("ai_enabled").asBoolean()).isFalse();
        RecordedRequest request = core.takeRequest();
        assertThat(request.getMethod()).isEqualTo("GET");
        assertThat(request.getPath()).isEqualTo("/v1/provider");
    }

    @Test
    void postJson은_본문_없이_POST로_부른다() throws Exception {
        core.enqueue(jsonResponse(200, "{\"error\": null, \"ai\": null, \"score\": null}"));

        JsonNode result = coreClient.postJson("/v1/dataset/{id}/describe", "34872");

        assertThat(result.get("error").isNull()).isTrue();
        RecordedRequest request = core.takeRequest();
        assertThat(request.getMethod()).isEqualTo("POST");
        assertThat(request.getPath()).isEqualTo("/v1/dataset/34872/describe");
        assertThat(request.getBodySize()).isZero();
    }

    @Test
    void convert는_pdf_파일과_lecture_글자를_multipart로_전달한다() throws Exception {
        core.enqueue(jsonResponse(200, "{\"job\": \"3f2a9c01be\"}"));
        byte[] pdfBytes = "%PDF-1.4 test".getBytes(StandardCharsets.UTF_8);

        JsonNode result = coreClient.convert(new ByteArrayResource(pdfBytes), "lecture.pdf", "자료구조 5주차");

        assertThat(result.get("job").asText()).isEqualTo("3f2a9c01be");
        RecordedRequest request = core.takeRequest();
        assertThat(request.getMethod()).isEqualTo("POST");
        assertThat(request.getPath()).isEqualTo("/v1/convert");
        // 구분선(boundary)은 WebClient가 스스로 만들어 붙인다.
        assertThat(request.getHeader("Content-Type")).startsWith("multipart/form-data").contains("boundary=");
        String body = request.getBody().readUtf8();
        assertThat(body).contains("name=\"pdf\"");
        assertThat(body).contains("filename=\"lecture.pdf\"");
        assertThat(body).contains("%PDF-1.4 test");
        assertThat(body).contains("name=\"lecture\"");
        assertThat(body).contains("자료구조 5주차");
    }

    @Test
    void convert는_lecture가_없으면_pdf만_전달한다() throws Exception {
        core.enqueue(jsonResponse(200, "{\"job\": \"3f2a9c01be\"}"));

        coreClient.convert(new ByteArrayResource(new byte[] {1, 2, 3}), "a.pdf", null);

        String body = core.takeRequest().getBody().readUtf8();
        assertThat(body).contains("name=\"pdf\"");
        assertThat(body).doesNotContain("name=\"lecture\"");
    }

    @Test
    void getFile은_내용과_파일_종류를_함께_돌려준다() throws Exception {
        byte[] image = {(byte) 0xFF, (byte) 0xD8, (byte) 0xFF, 0x00};
        core.enqueue(new MockResponse()
                .setHeader("Content-Type", "image/jpeg")
                .setHeader("Content-Disposition", "inline; filename=\"34872.jpg\"")
                .setBody(new Buffer().write(image)));

        CoreFile file = coreClient.getFile("/v1/dataset/{id}/image", "34872");

        assertThat(file.bytes()).isEqualTo(image);
        assertThat(file.contentType()).isEqualTo(MediaType.IMAGE_JPEG);
        assertThat(file.contentDisposition()).isEqualTo("inline; filename=\"34872.jpg\"");
        assertThat(core.takeRequest().getPath()).isEqualTo("/v1/dataset/34872/image");
    }

    @Test
    void getFile은_Core가_Content_Disposition을_안_보내면_null로_둔다() {
        core.enqueue(new MockResponse()
                .setHeader("Content-Type", "text/html; charset=utf-8")
                .setBody("<!doctype html>"));

        CoreFile file = coreClient.getFile("/v1/results/{job}/html", "3f2a9c01be");

        assertThat(file.contentType().isCompatibleWith(MediaType.TEXT_HTML)).isTrue();
        assertThat(file.contentDisposition()).isNull();
    }

    // ---------- 오류 바꾸기 ----------

    @Test
    void Core가_code와_message를_주면_상태와_함께_그대로_옮긴다() {
        core.enqueue(jsonResponse(422, "{\"code\": \"PDF_READ_FAILED\", \"message\": \"PDF를 읽지 못했습니다.\"}"));

        ApiException error = catchThrowableOfType(
                () -> coreClient.convert(new ByteArrayResource(new byte[] {1}), "a.pdf", null),
                ApiException.class);

        assertThat(error.getStatus().value()).isEqualTo(422);
        assertThat(error.getCode()).isEqualTo("PDF_READ_FAILED");
        assertThat(error.getMessage()).isEqualTo("PDF를 읽지 못했습니다.");
    }

    @Test
    void Core의_404도_그대로_옮긴다() {
        core.enqueue(jsonResponse(404, "{\"code\": \"NOT_FOUND\", \"message\": \"차트를 찾을 수 없습니다.\"}"));

        ApiException error = catchThrowableOfType(
                () -> coreClient.getFile("/v1/dataset/{id}/image", "1"), ApiException.class);

        assertThat(error.getStatus().value()).isEqualTo(404);
        assertThat(error.getCode()).isEqualTo("NOT_FOUND");
    }

    @Test
    void Core의_오류_본문이_JSON이_아니면_502_CORE_ERROR() {
        core.enqueue(new MockResponse().setResponseCode(500).setBody("Internal Server Error"));

        ApiException error = catchThrowableOfType(() -> coreClient.getJson("/v1/provider"), ApiException.class);

        assertThat(error.getStatus().value()).isEqualTo(502);
        assertThat(error.getCode()).isEqualTo("CORE_ERROR");
    }

    @Test
    void Core의_오류_본문에_code가_없으면_502_CORE_ERROR() {
        core.enqueue(jsonResponse(500, "{\"detail\": \"boom\"}"));

        ApiException error = catchThrowableOfType(() -> coreClient.getJson("/v1/provider"), ApiException.class);

        assertThat(error.getStatus().value()).isEqualTo(502);
        assertThat(error.getCode()).isEqualTo("CORE_ERROR");
        // 내부 내용이 사용자에게 가는 문장에 섞이지 않는다.
        assertThat(error.getMessage()).doesNotContain("boom");
    }

    @Test
    void Core의_성공_응답이_JSON이_아니면_502_CORE_ERROR() {
        core.enqueue(new MockResponse()
                .setHeader("Content-Type", "application/json")
                .setBody("this is not json"));

        ApiException error = catchThrowableOfType(() -> coreClient.getJson("/v1/provider"), ApiException.class);

        assertThat(error.getStatus().value()).isEqualTo(502);
        assertThat(error.getCode()).isEqualTo("CORE_ERROR");
    }

    @Test
    void Core가_꺼져_있으면_502_CORE_ERROR() throws Exception {
        core.shutdown(); // 서버를 꺼서 "연결 거부" 상황을 만든다.

        ApiException error = catchThrowableOfType(() -> coreClient.getJson("/v1/provider"), ApiException.class);

        assertThat(error.getStatus().value()).isEqualTo(502);
        assertThat(error.getCode()).isEqualTo("CORE_ERROR");
        // 내부 주소가 사용자에게 가는 문장에 섞이지 않는다.
        assertThat(error.getMessage()).doesNotContain("127.0.0.1").doesNotContain("localhost");
    }

    @Test
    void Core가_제한_시간_안에_답하지_않으면_504_CORE_TIMEOUT() {
        core.enqueue(new MockResponse().setSocketPolicy(SocketPolicy.NO_RESPONSE));

        ApiException error = catchThrowableOfType(() -> coreClient.getJson("/v1/provider"), ApiException.class);

        assertThat(error.getStatus().value()).isEqualTo(504);
        assertThat(error.getCode()).isEqualTo("CORE_TIMEOUT");
    }
}
