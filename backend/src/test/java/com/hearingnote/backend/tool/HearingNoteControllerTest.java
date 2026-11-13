package com.hearingnote.backend.tool;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.hasKey;
import static org.hamcrest.Matchers.not;
import static org.hamcrest.Matchers.nullValue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.hearingnote.backend.common.ApiException;
import com.hearingnote.backend.common.ErrorCode;
import com.hearingnote.backend.core.CoreClient;
import com.hearingnote.backend.core.CoreFile;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.core.io.Resource;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.multipart.MaxUploadSizeExceededException;

/**
 * 주소 7개가 약속(API 명세)대로 답하는지 확인한다.
 * 진짜 Core 대신 가짜 CoreClient를 넣어서, Core가 꺼져 있어도 테스트가 돈다.
 * 인증 검사는 꺼 둔다. (켰을 때의 동작은 BearerTokenFilterTest에서 확인)
 */
@WebMvcTest(controllers = HearingNoteController.class, properties = "hearing-note.require-auth=false")
class HearingNoteControllerTest {

    private static final String BASE = "/api/tools/hearing-note";

    @Autowired
    private MockMvc mockMvc;

    @MockBean
    private CoreClient coreClient;

    private final ObjectMapper objectMapper = new ObjectMapper();

    private JsonNode json(String text) throws Exception {
        return objectMapper.readTree(text);
    }

    // ---------- 성공 응답 모양 ----------

    @Test
    void provider_성공하면_data에_Core의_JSON을_그대로_담는다() throws Exception {
        when(coreClient.getJson("/v1/provider"))
                .thenReturn(json("{\"provider\": \"Claude\", \"ai_enabled\": true}"));

        mockMvc.perform(get(BASE + "/provider"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.code").value("OK"))
                .andExpect(jsonPath("$.message").value("정상 처리되었습니다."))
                .andExpect(jsonPath("$.data.provider").value("Claude"))
                .andExpect(jsonPath("$.data.ai_enabled").value(true))
                .andExpect(jsonPath("$", not(hasKey("payload"))));
    }

    @Test
    void 인증_검사가_꺼져_있으면_토큰_없이도_된다() throws Exception {
        when(coreClient.getJson("/v1/dataset")).thenReturn(json("{\"total\": 0, \"groups\": []}"));

        mockMvc.perform(get(BASE + "/dataset"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.total").value(0));
    }

    // ---------- /convert ----------

    @Test
    void convert_PDF를_올리면_Core로_전달하고_결과를_돌려준다() throws Exception {
        when(coreClient.convert(any(Resource.class), eq("강의자료.PDF"), eq("자료구조 5주차")))
                .thenReturn(json("{\"job\": \"3f2a9c01be\", \"result\": {\"n_pages\": 3}}"));
        MockMultipartFile pdf = new MockMultipartFile(
                "pdf", "강의자료.PDF", "application/pdf", "%PDF-1.4".getBytes(StandardCharsets.UTF_8));

        mockMvc.perform(multipart(BASE + "/convert").file(pdf).param("lecture", "자료구조 5주차"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.job").value("3f2a9c01be"))
                .andExpect(jsonPath("$.data.result.n_pages").value(3));
    }

    @Test
    void convert_PDF가_아니면_400_INVALID_REQUEST() throws Exception {
        MockMultipartFile notPdf = new MockMultipartFile(
                "pdf", "notes.txt", "text/plain", "hello".getBytes(StandardCharsets.UTF_8));

        mockMvc.perform(multipart(BASE + "/convert").file(notPdf))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.success").value(false))
                .andExpect(jsonPath("$.code").value("INVALID_REQUEST"))
                .andExpect(jsonPath("$.message").isNotEmpty())
                .andExpect(jsonPath("$", hasKey("payload")))
                .andExpect(jsonPath("$.payload").value(nullValue()))
                .andExpect(jsonPath("$", not(hasKey("data"))));
        verifyNoInteractions(coreClient);
    }

    @Test
    void convert_파일이_없으면_400_INVALID_REQUEST() throws Exception {
        mockMvc.perform(multipart(BASE + "/convert").param("lecture", "자료구조"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("INVALID_REQUEST"));
        verifyNoInteractions(coreClient);
    }

    @Test
    void convert_빈_파일이면_400_INVALID_REQUEST() throws Exception {
        MockMultipartFile empty = new MockMultipartFile("pdf", "empty.pdf", "application/pdf", new byte[0]);

        mockMvc.perform(multipart(BASE + "/convert").file(empty))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("INVALID_REQUEST"));
        verifyNoInteractions(coreClient);
    }

    @Test
    void convert_Core의_오류는_상태와_code를_그대로_전달한다() throws Exception {
        when(coreClient.convert(any(Resource.class), any(), any()))
                .thenThrow(new ApiException(
                        HttpStatus.UNPROCESSABLE_ENTITY, "PDF_READ_FAILED", "PDF를 읽지 못했습니다."));
        MockMultipartFile pdf = new MockMultipartFile(
                "pdf", "broken.pdf", "application/pdf", "x".getBytes(StandardCharsets.UTF_8));

        mockMvc.perform(multipart(BASE + "/convert").file(pdf))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.success").value(false))
                .andExpect(jsonPath("$.code").value("PDF_READ_FAILED"))
                .andExpect(jsonPath("$.message").value("PDF를 읽지 못했습니다."))
                .andExpect(jsonPath("$.payload").value(nullValue()));
    }

    // ---------- 경로 변수 검사 ----------

    @Test
    void 작업_번호_형식이_틀리면_400_INVALID_REQUEST() throws Exception {
        for (String badJob : new String[] {"abc", "3F2A9C01BE", "3f2a9c01bez", "zzzzzzzzzz"}) {
            mockMvc.perform(get(BASE + "/results/" + badJob + "/html"))
                    .andExpect(status().isBadRequest())
                    .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
                    .andExpect(jsonPath("$.code").value("INVALID_REQUEST"));
        }
        verifyNoInteractions(coreClient);
    }

    @Test
    void 차트_번호_형식이_틀리면_400_INVALID_REQUEST() throws Exception {
        mockMvc.perform(get(BASE + "/dataset/abc"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("INVALID_REQUEST"));
        mockMvc.perform(get(BASE + "/dataset/1234567890123/image"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("INVALID_REQUEST"));
        mockMvc.perform(post(BASE + "/dataset/12a/describe"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("INVALID_REQUEST"));
        verifyNoInteractions(coreClient);
    }

    // ---------- 데이터셋 ----------

    @Test
    void dataset_상세와_describe는_Core의_같은_경로를_부른다() throws Exception {
        when(coreClient.getJson("/v1/dataset/{id}", "34872"))
                .thenReturn(json("{\"item\": {\"id\": \"34872\"}, \"nav\": {\"prev\": null}}"));
        when(coreClient.postJson("/v1/dataset/{id}/describe", "34872"))
                .thenReturn(json("{\"error\": null, \"ai\": {\"kind\": \"꺾은선그래프\"}}"));

        mockMvc.perform(get(BASE + "/dataset/34872"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.item.id").value("34872"))
                .andExpect(jsonPath("$.data.nav.prev").value(nullValue()));
        mockMvc.perform(post(BASE + "/dataset/34872/describe"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.ai.kind").value("꺾은선그래프"));
    }

    @Test
    void 없는_차트는_Core의_404를_그대로_전달한다() throws Exception {
        when(coreClient.getJson("/v1/dataset/{id}", "999"))
                .thenThrow(new ApiException(HttpStatus.NOT_FOUND, "NOT_FOUND", "차트를 찾을 수 없습니다."));

        mockMvc.perform(get(BASE + "/dataset/999"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("NOT_FOUND"))
                .andExpect(jsonPath("$.message").value("차트를 찾을 수 없습니다."));
    }

    // ---------- 파일 응답 ----------

    @Test
    void 결과_HTML은_첨부_파일로_내려준다() throws Exception {
        byte[] html = "<!doctype html><title>결과</title>".getBytes(StandardCharsets.UTF_8);
        when(coreClient.getFile("/v1/results/{job}/html", "3f2a9c01be"))
                .thenReturn(new CoreFile(html, MediaType.parseMediaType("text/html;charset=utf-8"), null));

        mockMvc.perform(get(BASE + "/results/3f2a9c01be/html"))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaType.TEXT_HTML))
                .andExpect(header().string(HttpHeaders.CONTENT_DISPOSITION, containsString("attachment")))
                // 한글 파일 이름 "들리는강의노트_결과.html"을 UTF-8로 인코딩한 모양
                .andExpect(header().string(HttpHeaders.CONTENT_DISPOSITION,
                        containsString("filename*=UTF-8''%EB%93%A4%EB%A6%AC%EB%8A%94")))
                .andExpect(content().bytes(html));
    }

    @Test
    void 차트_이미지는_Core의_파일_종류_그대로_내려준다() throws Exception {
        byte[] image = {(byte) 0xFF, (byte) 0xD8, (byte) 0xFF};
        when(coreClient.getFile("/v1/dataset/{id}/image", "34872"))
                .thenReturn(new CoreFile(image, MediaType.IMAGE_JPEG, null));

        mockMvc.perform(get(BASE + "/dataset/34872/image"))
                .andExpect(status().isOk())
                .andExpect(content().contentType(MediaType.IMAGE_JPEG))
                .andExpect(content().bytes(image));
    }

    @Test
    void 파일_주소도_실패하면_JSON_실패_응답을_준다() throws Exception {
        when(coreClient.getFile("/v1/results/{job}/html", "0000000000"))
                .thenThrow(new ApiException(HttpStatus.NOT_FOUND, "NOT_FOUND", "결과 파일이 없습니다."));

        mockMvc.perform(get(BASE + "/results/0000000000/html").accept(MediaType.TEXT_HTML))
                .andExpect(status().isNotFound())
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
                .andExpect(jsonPath("$.success").value(false))
                .andExpect(jsonPath("$.code").value("NOT_FOUND"));
    }

    // ---------- 그 밖의 오류 ----------

    @Test
    void Core가_꺼져_있으면_502_CORE_ERROR() throws Exception {
        when(coreClient.getJson("/v1/provider")).thenThrow(ApiException.of(ErrorCode.CORE_ERROR));

        mockMvc.perform(get(BASE + "/provider"))
                .andExpect(status().isBadGateway())
                .andExpect(jsonPath("$.code").value("CORE_ERROR"));
    }

    @Test
    void 파일이_너무_크면_413_FILE_TOO_LARGE() throws Exception {
        // 진짜 250MB 파일을 올릴 수는 없어서, 스프링이 던지는 예외를 흉내 내어 응답 모양만 확인한다.
        when(coreClient.getJson("/v1/provider")).thenThrow(new MaxUploadSizeExceededException(1));

        mockMvc.perform(get(BASE + "/provider"))
                .andExpect(status().isPayloadTooLarge())
                .andExpect(jsonPath("$.code").value("FILE_TOO_LARGE"));
    }

    @Test
    void 예상하지_못한_오류는_500이고_내부_내용을_보여_주지_않는다() throws Exception {
        when(coreClient.getJson("/v1/provider"))
                .thenThrow(new IllegalStateException("secret http://internal-host:8000/v1"));

        mockMvc.perform(get(BASE + "/provider"))
                .andExpect(status().isInternalServerError())
                .andExpect(jsonPath("$.code").value("INTERNAL_ERROR"))
                .andExpect(jsonPath("$.message", not(containsString("internal-host"))))
                .andExpect(jsonPath("$.payload").value(nullValue()));
    }

    @Test
    void 없는_주소는_404_NOT_FOUND() throws Exception {
        mockMvc.perform(get(BASE + "/nothing-here"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.success").value(false))
                .andExpect(jsonPath("$.code").value("NOT_FOUND"));
    }

    @Test
    void 허용하지_않는_방식으로_부르면_400_INVALID_REQUEST() throws Exception {
        mockMvc.perform(post(BASE + "/provider"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("INVALID_REQUEST"));
    }

    @Test
    void convert_폴더_경로는_떼고_파일_이름만_전달한다() throws Exception {
        when(coreClient.convert(any(Resource.class), any(), any())).thenReturn(json("{\"job\": \"0123456789\"}"));
        MockMultipartFile pdf = new MockMultipartFile(
                "pdf", "C:\\Users\\me\\lecture.pdf", "application/pdf", "x".getBytes(StandardCharsets.UTF_8));

        mockMvc.perform(multipart(BASE + "/convert").file(pdf)).andExpect(status().isOk());

        // 폴더 경로는 떼고 파일 이름만 전달한다. lecture는 보내지 않았으므로 null.
        verify(coreClient).convert(any(Resource.class), eq("lecture.pdf"), isNull());
    }
}
