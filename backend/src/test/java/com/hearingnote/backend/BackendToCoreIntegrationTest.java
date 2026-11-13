package com.hearingnote.backend;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;

/**
 * 진짜 서버(Tomcat)를 임시 포트로 띄우고, Core 자리에 가짜 서버를 두어
 * "브라우저 → Backend → Core" 흐름 전체를 한 번에 확인한다.
 * 업로드 한도는 테스트가 빨리 끝나도록 10KB로 줄였다. (실제 설정은 250MB)
 */
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = {
                "hearing-note.require-auth=false",
                "spring.servlet.multipart.max-file-size=10KB",
                "spring.servlet.multipart.max-request-size=10KB"
        })
class BackendToCoreIntegrationTest {

    private static final String BASE = "/api/tools/hearing-note";
    private static MockWebServer core;

    @Autowired
    private TestRestTemplate browser;

    private final ObjectMapper objectMapper = new ObjectMapper();

    @BeforeAll
    static void startFakeCore() throws IOException {
        core = new MockWebServer();
        core.start();
    }

    @AfterAll
    static void stopFakeCore() throws IOException {
        core.shutdown();
    }

    /** Core 주소 설정을 가짜 서버 주소로 바꾼다. */
    @DynamicPropertySource
    static void coreUrl(DynamicPropertyRegistry registry) {
        registry.add("hearing-note.core-url", () -> "http://" + core.getHostName() + ":" + core.getPort());
    }

    private HttpEntity<MultiValueMap<String, Object>> upload(String filename, byte[] content, String lecture) {
        MultiValueMap<String, Object> form = new LinkedMultiValueMap<>();
        form.add("pdf", new ByteArrayResource(content) {
            @Override
            public String getFilename() {
                return filename;
            }
        });
        if (lecture != null) {
            form.add("lecture", lecture);
        }
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.MULTIPART_FORM_DATA);
        return new HttpEntity<>(form, headers);
    }

    @Test
    void 올린_PDF가_Core까지_그대로_전달되고_결과가_data에_담겨_돌아온다() throws Exception {
        core.enqueue(new MockResponse()
                .setHeader("Content-Type", "application/json")
                .setBody("{\"job\": \"3f2a9c01be\", \"provider\": \"AI 없음(기본 안내)\", \"result\": {\"n_pages\": 1}}"));
        byte[] pdf = "%PDF-1.4 integration".getBytes(StandardCharsets.UTF_8);

        ResponseEntity<String> response = browser.postForEntity(
                BASE + "/convert", upload("강의자료 5주차.pdf", pdf, "자료구조 5주차"), String.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.OK);
        JsonNode body = objectMapper.readTree(response.getBody());
        assertThat(body.get("success").asBoolean()).isTrue();
        assertThat(body.get("code").asText()).isEqualTo("OK");
        assertThat(body.get("data").get("job").asText()).isEqualTo("3f2a9c01be");
        assertThat(body.get("data").get("provider").asText()).isEqualTo("AI 없음(기본 안내)");
        assertThat(body.has("payload")).isFalse();

        RecordedRequest toCore = core.takeRequest();
        assertThat(toCore.getMethod()).isEqualTo("POST");
        assertThat(toCore.getPath()).isEqualTo("/v1/convert");
        // Backend → Core 호출에는 인증을 붙이지 않는다.
        assertThat(toCore.getHeader("Authorization")).isNull();
        String forwarded = toCore.getBody().readUtf8();
        assertThat(forwarded).contains("name=\"pdf\"");
        assertThat(forwarded).contains("filename=\"강의자료 5주차.pdf\"");
        assertThat(forwarded).contains("%PDF-1.4 integration");
        assertThat(forwarded).contains("name=\"lecture\"");
        assertThat(forwarded).contains("자료구조 5주차");
    }

    @Test
    void 한도를_넘는_파일은_413_FILE_TOO_LARGE() throws Exception {
        byte[] tooBig = new byte[50 * 1024];

        ResponseEntity<String> response = browser.postForEntity(
                BASE + "/convert", upload("big.pdf", tooBig, null), String.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.PAYLOAD_TOO_LARGE);
        JsonNode body = objectMapper.readTree(response.getBody());
        assertThat(body.get("success").asBoolean()).isFalse();
        assertThat(body.get("code").asText()).isEqualTo("FILE_TOO_LARGE");
        assertThat(body.get("payload").isNull()).isTrue();
    }

    @Test
    void 없는_주소는_404_NOT_FOUND_JSON() throws Exception {
        ResponseEntity<String> response = browser.getForEntity(BASE + "/nothing-here", String.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.NOT_FOUND);
        JsonNode body = objectMapper.readTree(response.getBody());
        assertThat(body.get("code").asText()).isEqualTo("NOT_FOUND");
        assertThat(body.has("data")).isFalse();
    }

    @Test
    void Core의_오류는_같은_상태와_code로_돌아온다() throws Exception {
        core.enqueue(new MockResponse()
                .setResponseCode(404)
                .setHeader("Content-Type", "application/json")
                .setBody("{\"code\": \"NOT_FOUND\", \"message\": \"결과 파일이 없습니다.\"}"));

        ResponseEntity<String> response =
                browser.getForEntity(BASE + "/results/0123456789/html", String.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.NOT_FOUND);
        JsonNode body = objectMapper.readTree(response.getBody());
        assertThat(body.get("code").asText()).isEqualTo("NOT_FOUND");
        assertThat(body.get("message").asText()).isEqualTo("결과 파일이 없습니다.");
        assertThat(core.takeRequest().getPath()).isEqualTo("/v1/results/0123456789/html");
    }
}
